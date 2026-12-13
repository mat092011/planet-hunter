"""Freeze and evaluate the companion search. The model sees only the residual profiles."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from competition.planet.search import prospect, residual, scout_eval, triage


def load(root, part):
    record = json.loads((root / "manifest.json").read_bytes())[part]
    if record["sha256"] != prospect.digest(root / f"{part}.json"):
        raise ValueError(f"{part} selection changed")
    sample = prospect.unique(json.loads((root / f"{part}.json").read_bytes()))
    data = prospect.unique([json.loads(line) for line in (root / f"{part}.jsonl").read_text().splitlines()])
    if sample.keys() != data.keys():
        raise ValueError("Check coverage")
    for tic, r in data.items():
        seen = {d["sector"] for d in r["observed"]}
        if not seen <= set(sample[tic]["discovery"]) or seen & set(sample[tic]["held"]):
            raise ValueError("Sector leakage")
    return sample, data


def controls(root):
    _, detected = load(root, "controls")
    truth = json.loads((root / "reference.json").read_bytes())
    summary = []
    for tic, r in sorted(detected.items()):
        p = truth[str(tic)]["period"]
        ranked = [v["period"] for v in r["peaks"]]
        index = next((k + 1 for k, v in enumerate(ranked) if abs(v / p - 1) < 0.01), None)
        summary.append({"tic": tic, "reference": p, "periods": ranked, "hit": index})
    (root / "performance.json").write_bytes(prospect.encode(summary))
    sys.stdout.write(f"Control ranks {Counter(q['hit'] for q in summary)}\n")


def eligible(peak, radius):
    return bool(
        peak["vector"]
        and not peak["masked_alias"]
        and peak["positive_sectors"] >= 2
        and triage.priority(peak, radius) is not None
    )


def build(root, scout):
    if (root / "reserve.jsonl").exists():
        raise ValueError("Reserved input already accessed")
    jobs, data = load(root, "residual")
    examples = []
    for tic in sorted(data):
        for i, p in enumerate(data[tic]["peaks"]):
            if eligible(p, jobs[tic]["radius"]):
                # Multiple periods per star must have unique, stable keys.
                examples.append(
                    {"tic": tic * 10 + i, "host": tic, "index": i, "vector": p["vector"], "survey": "residual"}
                )
    prospect.write_once(scout / "additional.json", prospect.encode(examples))
    prospect.write_once(scout / "additional.vectors.json", scout_eval.prepare(scout, "additional"))
    sys.stdout.write(f"{len(examples)} profiles in {len({x['host'] for x in examples})} systems\n")


def freeze(root, scout):
    if (root / "reserve.jsonl").exists():
        raise ValueError("Holdout opened")
    jobs, data = load(root, "residual")
    signals = json.loads((scout / "additional.json").read_bytes())
    scores = scout_eval.comparisons(scout, "additional")
    inputs = json.loads((scout / "additional.raw.json").read_bytes())
    expected = json.loads(Path(__file__).with_name("scout.lock.json").read_bytes())["sha256"][
        "e3s3217/adapter_model.safetensors"
    ]
    if expected not in inputs["adapters"]["e3s3217"].values():
        raise ValueError("Check Scout hash")
    ranked = prospect.assign(signals, scores)
    tasks = {}
    patterns = json.loads((root / "patterns.json").read_bytes())
    for r in ranked:
        tic, i = divmod(r["tic"], 10)
        peak = data[tic]["peaks"][i]
        if tic not in tasks:
            tasks[tic] = dict(residual.task(jobs[tic], patterns, reserve=True), peaks=[])
        tasks[tic]["peaks"].append(
            {"id": r["tic"], "period": peak["period"], "epoch": peak["epoch"], "duration": peak["duration"]}
        )
    prospect.write_once(root / "predictions.json", prospect.encode(ranked))
    prospect.write_once(root / "reserved.json", prospect.encode(list(tasks.values())))
    record = {
        "hashes": {
            name: prospect.digest(root / name) for name in ("residual.jsonl", "predictions.json", "reserved.json")
        },
        "model_run_sha256": prospect.digest(scout / "additional.raw.json"),
        "n_hosts": len(tasks),
        "n_peaks": len(signals),
        "top_twenty_tic": [r["tic"] // 10 for r in ranked[:20]],
    }
    prospect.write_once(root / "additional.lock.json", (json.dumps(record, indent=2) + "\n").encode())
    sys.stdout.write(f"Frozen {len(tasks)} hosts and {len(ranked)} periods\n")


def score(root):
    lock = json.loads((root / "additional.lock.json").read_bytes())
    if not all(prospect.digest(root / k) == v for k, v in lock["hashes"].items()):
        raise ValueError("Ranking or requests changed")
    jobs, data = load(root, "residual")
    ranked = json.loads((root / "predictions.json").read_bytes())
    tasks = prospect.unique(json.loads((root / "reserved.json").read_bytes()))
    submitted = prospect.unique([json.loads(line) for line in (root / "reserve.jsonl").read_text().splitlines()])
    if submitted.keys() != tasks.keys():
        raise ValueError("Different cohort")
    responses = {}
    for tic, check in submitted.items():
        if not {d["sector"] for d in check["observed"]} <= set(jobs[tic]["held"]):
            raise ValueError("Check partition")
        for r in check["checks"]:
            if r["id"] in responses or r["id"] // 10 != tic:
                raise ValueError("Duplicate or unknown ID")
            responses[r["id"]] = r
    if responses.keys() != {r["tic"] for r in ranked}:
        raise ValueError("Missing signal")
    for row in ranked:
        key = row.pop("tic")
        tic, i = divmod(key, 10)
        y = responses[key]
        first = data[tic]["peaks"][i]
        if any(first[k] != y[k] for k in ("period", "epoch", "duration")):
            raise ValueError("Timing changed")
        fit = y.get("fit")
        depth = first["depth_ppm"]
        row.update(
            tic=tic,
            index=i,
            period=first["period"],
            depth=depth,
            check=fit,
            inversion_peak=data[tic]["inverted"][0]["bls"],
            initial_peak=first["bls"],
        )
        row["fixed"] = bool(fit and fit["n"] >= 3 and fit["snr"] >= 4 and fit["weakest_drop_snr"] >= 2.5)
        row["approximate"] = bool(
            fit and fit["n"] >= 2 and fit["snr"] >= 3 and 0.35 <= fit["depth_ppm"] / depth <= 2.5
        )
        row["raw"] = y.get("raw")
    summary = defaultdict(dict)
    for name in ranked[0]["ranks"]:
        results = sorted(ranked, key=lambda r: r["ranks"][name])
        for n in (20, 100, len(results)):
            summary[name][n] = {key: sum(r[key] for r in results[:n]) for key in ("fixed", "approximate")}
    (root / "results.json").write_bytes(prospect.encode(ranked))
    (root / "metrics.json").write_bytes(prospect.encode(summary))
    sys.stdout.write(f"{dict(summary)}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--scout", type=Path)
    p.add_argument("step", choices=("controls", "build", "freeze", "score"))
    a = p.parse_args()
    if a.step == "controls":
        controls(a.root)
    elif a.step == "build":
        build(a.root, a.scout)
    elif a.step == "freeze":
        freeze(a.root, a.scout)
    else:
        score(a.root)
