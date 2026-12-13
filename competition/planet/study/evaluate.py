"""Compare GPT-OSS and named adapters on the same logs in both reading orders."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import torch
from peft import PeftModel

from competition.planet.evidence import reverse_log
from competition.planet.inference import load_model, load_tokenizer, predict
from competition.planet.reproduce import SHA256
from competition.planet.scoring import metrics, record
from competition.planet.study.logbook import (
    CANDIDATES,
    DEV_PAIRS,
    DEV_SEED,
    TEST_PAIRS,
    TEST_SEEDS,
    log_pairs,
    training_size,
)
from competition.planet.study.science import select, study_summary


def groups(split: str):
    """The development path never constructs a test record."""
    if split == "dev":
        return {f"dev-{DEV_SEED}": log_pairs("dev", DEV_SEED, DEV_PAIRS)}
    if split == "test":
        return {f"test-{seed}": log_pairs("test", seed, TEST_PAIRS) for seed in TEST_SEEDS}
    raise ValueError(f"Unknown split {split}")


def visible(row: dict) -> dict:
    """Pass only text, candidate type, letter and target across the inference boundary."""
    return {
        "target": row["target"],
        "notes": [{key: n[key] for key in ("id", "kind", "text")} for n in row["notes"]],
    }


def digests(folder: Path) -> dict:
    """Hash the two PEFT files used by the predictor."""
    return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in SHA256}


def predictors(adapters: dict[str, Path]):
    """Score the original weights before attaching PEFT. Activate only one adapter at a time."""
    model = load_model()
    yield "base", model
    for index, (name, folder) in enumerate(adapters.items()):
        # A PEFT key shares the ModuleDict namespace with torch methods such as double.
        key = f"arm_{name}"
        if index == 0:
            model = PeftModel.from_pretrained(model, folder, adapter_name=key, is_trainable=False)
        else:
            model.load_adapter(str(folder), adapter_name=key, is_trainable=False)
        model.set_adapter(key)
        if list(model.active_adapters) != [key]:
            raise RuntimeError(f"Expected {name} as the sole active adapter")
        model.requires_grad_(False)
        yield name, model.eval()


def write_predictions(path: Path, rows: list[dict]) -> str:
    with path.open("x", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(split: str, adapters: dict[str, Path], out: Path, batch_size: int = 8):
    """Persist all predictions. The reversed records count as repeat views of the original pairs."""
    start = time.monotonic()
    files = {key: digests(folder) for key, folder in adapters.items()}
    if "legacy" in files and files["legacy"] != SHA256:
        raise ValueError("The original D adapter has changed")
    out.mkdir(exist_ok=False, parents=True)
    draws = groups(split)
    rows = [r for cohort in draws.values() for r in cohort]
    ordered = rows + [reverse_log(r) for r in rows]
    prompts = [visible(row) for row in ordered]
    tokenizer = load_tokenizer()
    results = {}
    for method, model in predictors(adapters):
        results[method] = predict(model, tokenizer, prompts, batch_size)
        if len(results[method]) != len(ordered):
            raise RuntimeError(f"Missing predictions from {method}")
        sys.stdout.write(
            f"{method} {split} {len(ordered)} rows including reversal, {time.monotonic() - start:.1f} s\n"
        )
        sys.stdout.flush()
    methods = [*results, "rule"]
    scored = [record(row, **{m: r[i] for m, r in results.items()}) for i, row in enumerate(ordered)]
    report = {
        "split": split,
        "seeds": [DEV_SEED] if split == "dev" else list(TEST_SEEDS),
        "batch_size": batch_size,
        "hardware": torch.cuda.get_device_name(),
        "adapters": files,
        "predictions": {},
        "survey": study_summary(scored[: len(rows)], scored[len(rows) :], methods),
    }
    start_row = 0
    for tag, items in draws.items():
        end = start_row + len(items)
        current = scored[start_row:end]
        reverse = scored[start_row + len(rows) : end + len(rows)]
        report[tag] = {"pairs": len(items) // 2, "scores": {name: metrics(current, name) for name in methods}}
        for name, records in ((tag, current), (f"{tag}-reverse", reverse)):
            filename = f"{name}.jsonl"
            report["predictions"][filename] = write_predictions(out / filename, records)
        start_row = end
    if split == "dev" and set(CANDIDATES) <= adapters.keys():
        report["training_rows"] = {name: training_size(name) for name in CANDIDATES}
        report["winner"] = select(report)
        sys.stdout.write(f"Development winner {report['winner']}\n")
    report["seconds"] = time.monotonic() - start
    (out / "scores.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for section in ("scores", "robustness"):
        sys.stdout.write(json.dumps(report["survey"][section]) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--adapter", action="append", default=[], metavar="NAME=PATH")
    args = parser.parse_args()
    adapters = {}
    for item in args.adapter:
        name, _, folder = item.partition("=")
        if name not in {*CANDIDATES, "legacy", "tuned", "repeat"} or name in adapters or not folder:
            parser.error("Use a unique adapter name and directory, for example --adapter tuned=/tmp/run/adapter")
        adapters[name] = Path(folder)
    compare(args.split, adapters, args.out)


if __name__ == "__main__":
    main()
