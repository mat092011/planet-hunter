"""Re-score the recorded GPT-OSS outputs and predictions from the two Hub snapshots on CPU."""

import argparse
import contextlib
import hashlib
import io
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

from competition.planet.search import (
    benchmark,
    bundle,
    field_reader,
    review,
    scout_eval,
    screen_rank,
    transfer,
    uncertainty,
)

MODEL = "e3s3217"


def read(path):
    return json.loads(path.read_bytes())


def check(a, b, level="root"):
    """Permit floating-point roundoff across platforms, including inside score reports."""
    if isinstance(b, dict):
        if not isinstance(a, dict) or set(map(str, a)) != set(b):
            raise ValueError(f"Different keys at {level}")
        for key, val in a.items():
            check(val, b[str(key)], level + "." + str(key))
    elif isinstance(b, list):
        if not isinstance(a, (list, tuple)) or len(a) != len(b):
            raise ValueError(f"Different list at {level}")
        for i, (left, right) in enumerate(zip(a, b, strict=True)):
            check(left, right, f"{level}[{i}]")
    elif isinstance(b, float):
        if not math.isclose(a, b, abs_tol=1.0e-10, rel_tol=1.0e-10):
            raise ValueError(f"Different value at {level}: {a} versus {b}")
    elif a != b:
        raise ValueError(f"Different field at {level}")


def verify_manifest(folder):
    seen = set()
    for line in (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        h, k = line.split("  ", 1)
        file = folder / k
        if not file.resolve().is_relative_to(folder.resolve()) or k in seen:
            raise ValueError("Invalid manifest entry")
        seen.add(k)
        if hashlib.sha256(file.read_bytes()).hexdigest() != h:
            raise ValueError("Check file " + k)
    return seen


def compare_kepler_ranks(rebuilt, archived):
    """Only log1p score rounding may differ by one float. Keep every observed input exact."""
    for method in review.METHODS:
        original = [row["id"] for row in review.rank(archived["rows"], method)]
        fresh = [row["id"] for row in review.rank(rebuilt["rows"], method)]
        if fresh != original:
            raise ValueError(f"Different Kepler ranking for {method}")
    changes = 0
    for row, old in zip(rebuilt["rows"], archived["rows"], strict=True):
        if set(row["scores"]) != set(review.METHODS) or row["scores"].keys() != old["scores"].keys():
            raise ValueError("Check Kepler methods")
        for key in review.METHODS:
            a, b = row["scores"][key], old["scores"][key]
            if type(a) is not type(b):
                raise ValueError(f"Different score type for {key}")
            if a == b:
                continue
            if key == "signal" or a is None or not isinstance(a, float):
                raise ValueError(f"Different score for {key}")
            if not (math.isfinite(a) and math.isfinite(b) and math.nextafter(a, b) == b):
                raise ValueError(f"Different Kepler score for {key}")
            changes += 1

    def without_scores(record):
        rows = [{k: v for k, v in row.items() if k != "scores"} for row in record["rows"]]
        return json.dumps({**record, "rows": rows}, sort_keys=True, allow_nan=False)

    if without_scores(rebuilt) != without_scores(archived):
        raise ValueError("Kepler inputs, answers or calculations changed")
    return changes


def readers(data, work):
    field = data / "display/reader"
    cards = work / "reader"
    cards.mkdir()
    for key in ("cards", "sample", "predictions", "prompts"):
        shutil.copyfile(field / (key + ".json"), cards / (key + ".json"))
    with contextlib.redirect_stdout(io.StringIO()):
        field_reader.score(cards)
    out = read(cards / "metrics.json")
    check(out, read(field / "metrics.json"))
    blind = data / "blind"
    kepler = work / "blind"
    kepler.mkdir()
    for key in ("cards", "photometry", "predictions", "prompts"):
        shutil.copyfile(blind / (key + ".json"), kepler / (key + ".json"))
    locked = benchmark.lock(kepler, kepler / "predictions.json")
    seal = read(Path(__file__).with_name("historical.lock.json"))
    if benchmark.digest(blind / "locked.json") != seal["locked"]:
        raise ValueError("Archived pre-reveal list changed")
    if benchmark.digest(kepler / "predictions.json") != seal["model_output"]:
        raise ValueError("Kepler replies changed")
    if benchmark.digest(kepler / "prompts.json") != seal["prompts"]:
        raise ValueError("Kepler prompts changed")
    changes = compare_kepler_ranks(read(kepler / "locked.json"), read(blind / "locked.json"))
    res = benchmark.reveal(kepler, data / "kepler/labels.json", locked)
    expected = read(blind / "summary.json")
    if res["lock"] != locked or expected["lock"] != seal["locked"]:
        raise ValueError("Kepler summary refers to a different prediction list")
    check(res, {**expected, "lock": locked})
    return {
        "kepler_score_roundoff": changes,
        "field": {k: out[k]["correct_pairs"] for k in ("tuned", "base", "structured")},
        "kepler": {k: res["ranking"][k]["top10"] for k in ("tuned", "base", "structured", "signal")},
    }


def rankings(data, models, work):
    screen = work / "screen"
    screen.mkdir()
    pre = data / "screen"
    prev = data / "scout2"
    scout = work / "scout2"
    scout.mkdir()
    for name in ("observed.jsonl", "roster.json"):
        shutil.copyfile(prev / name, scout / name)
    for f in pre.glob("*"):
        if f.is_file() and f.name not in ("archive.metrics.json", "archive.predictions.json"):
            shutil.copyfile(f, screen / f.name)
    (screen / "simtest").mkdir()
    shutil.copyfile(pre / "simtest/source.json", screen / "simtest/source.json")
    (screen / MODEL).mkdir()
    for f in ("adapter_model.safetensors", "adapter_config.json"):
        shutil.copyfile(models / "filter" / MODEL / f, screen / MODEL / f)
    with contextlib.redirect_stdout(io.StringIO()):
        screen_rank.evaluate(screen)
        transfer.evaluate(screen)
    for file in (
        "simtest/metrics.json",
        "simtest/predictions.json",
        "archive.metrics.json",
        "archive.predictions.json",
    ):
        check(read(screen / file), read(pre / file), file)
    selection = scout_eval.evaluate(prev, "dev")
    check(selection, read(prev / "dev.metrics.json"))
    test = scout_eval.evaluate(prev, "test", selection["selection"])
    check(test, read(prev / "test.metrics.json"))
    return {
        k: {name: round(scores[name]["auroc"], 5) for name in (MODEL, "base", "trees", "snr")}
        for k, scores in [
            ("scout", test["results"]),
            ("filter_sim", read(screen / "simtest/metrics.json")["metrics"]),
            ("filter_real", read(screen / "archive.metrics.json")["all"]["methods"]),
        ]
    }


def surveys(data, full):
    root = data / "forecast"
    names = {"forecast": MODEL, "base": "base", "trees": "trees", "snr": "snr"}
    rows = []
    for cohort in bundle.TASKS:
        raw = uncertainty.verify(root, cohort)
        records = raw["rows"]
        for key in names.values():
            if sorted(r["ranks"][key] for r in records) != list(range(1, len(records) + 1)):
                raise ValueError("Invalid ranking")
        rows.extend(
            {
                "cohort": cohort,
                "tic": r["tic"],
                "outcome": r["repeat"],
                **{"rank_" + k: r["ranks"][v] for k, v in names.items()},
            }
            for r in records
        )
    with (data / "surveys.jsonl").open(encoding="utf-8") as f:
        check(rows, [json.loads(line) for line in f])
    if len({r["tic"] for r in rows}) != len(rows):
        raise ValueError("Repeated survey ID")
    totals = {}
    for key in names:
        chosen = [r["outcome"] for r in rows if r["rank_" + key] <= 100]
        totals[key] = {
            "reviews": len(chosen),
            "repeats": sum(r in ("fixed", "independent") for r in chosen),
            "fixed": chosen.count("fixed"),
        }
    if full:
        check(uncertainty.calc(root, 3000), read(root / "uncertainty.json"))
    return totals


def run(data, models, full):
    files = verify_manifest(data)
    weights = verify_manifest(models)
    for _, (key, h) in bundle.MODELS.items():
        relative = Path(key) / "adapter_model.safetensors"
        if relative.as_posix() not in weights or benchmark.digest(models / relative) != h:
            raise ValueError("Unexpected adapter")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        bundle.messages(data, work)
        for file in (work / "messages").glob("*.jsonl"):
            if file.read_bytes() != (data / "messages" / file.name).read_bytes():
                raise ValueError("Different training example")
        return {
            "data_files": len(files),
            "model_files": len(weights),
            "readers": readers(data, work),
            "reviews": surveys(data, full),
            "auroc": rankings(data, models, work),
            "paired_resampling": full,
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True, help="Search dataset snapshot")
    p.add_argument("--models", type=Path, required=True, help="Search model snapshot")
    p.add_argument("--quick", action="store_true", help="Skip paired forecast resampling")
    args = p.parse_args()
    sys.stdout.write(json.dumps(run(args.root, args.models, not args.quick), indent=2) + "\n")
