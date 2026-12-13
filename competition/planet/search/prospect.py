"""Freeze a model-led follow-up queue using discovery sectors alone."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from competition.planet.search import scout_eval


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False, sort_keys=True).encode()


def unique(rows):
    by_id = {r["tic"]: r for r in rows}
    if len(rows) != len(by_id):
        raise ValueError("Check duplicates")
    return by_id


def write_once(path, obj):
    with path.open("xb") as file:
        file.write(obj)


def build(paths, scout, part):
    seen = set(unique(json.loads((scout / "roster.json").read_bytes())))
    signals = []
    missing = []
    for path in paths:
        if (path / "followup.jsonl").exists():
            raise ValueError("Holdout opened")
        queue = unique(json.loads((path / "leads.json").read_bytes()))
        if queue.keys() & seen:
            raise ValueError("Roster overlap")
        seen.update(queue)
        rows = unique([json.loads(s) for s in (path / "early.jsonl").read_text().splitlines()])
        if queue.keys() != rows.keys():
            raise ValueError("Incomplete feature set")
        for tic in sorted(queue):
            v = rows[tic].get("vector")
            if v is None:
                missing.append(tic)
                continue
            signals.append({"tic": tic, "survey": path.name, "vector": v})
    write_once(scout / (part + ".json"), encode(signals))
    write_once(scout / (part + ".vectors.json"), scout_eval.prepare(scout, part))
    sys.stdout.write(f"Ready {len(signals)} profiles and {len(missing)} without features\n")


def assign(signals, scores):
    results = [{"tic": r["tic"], "survey": r["survey"], "scores": {}, "ranks": {}} for r in signals]
    for key, values in scores.items():
        if len(values) != len(signals):
            raise ValueError("Check dimensions")
        order = sorted(range(len(signals)), key=lambda i: (-values[i], signals[i]["tic"]))
        for rank, ix in enumerate(order, 1):
            results[ix]["scores"][key] = float(values[ix])
            results[ix]["ranks"][key] = rank
    return sorted(results, key=lambda r: r["ranks"]["e3s3217"])


def freeze(paths, scout, part):
    for path in paths:
        if (path / "followup.jsonl").exists():
            raise ValueError("Holdout opened")
    signals = json.loads((scout / (part + ".json")).read_bytes())
    raw_path = scout / (part + ".raw.json")
    raw = json.loads(raw_path.read_bytes())
    expected = json.loads(Path(__file__).with_name("scout.lock.json").read_bytes())["sha256"][
        "e3s3217/adapter_model.safetensors"
    ]
    if expected not in raw["adapters"]["e3s3217"].values():
        raise ValueError("Unexpected adapter")
    rankings = assign(signals, scout_eval.comparisons(scout, part))
    by_tic = unique(rankings)
    if {r["survey"] for r in signals} != {p.name for p in paths}:
        raise ValueError("Wrong surveys")
    result = {
        "tag": part,
        "measured": len(signals),
        "predictions_sha256": digest(raw_path),
        "inputs_sha256": digest(scout / (part + ".json")),
        "surveys": {},
    }
    for path in paths:
        jobs = json.loads((path / "checks.json").read_bytes())
        order = sorted(
            jobs, key=lambda r: (by_tic.get(r["tic"], {}).get("ranks", {}).get("e3s3217", len(signals) + 1), r["tic"])
        )
        for r in order:
            if r["tic"] in by_tic and by_tic[r["tic"]]["survey"] != path.name:
                raise ValueError("Target assigned to the wrong cohort")
        write_once(path / "ordered.json", encode(order))
        result["surveys"][path.name] = {
            name: digest(path / name) for name in ("early.jsonl", "leads.json", "ordered.json")
        }
    write_once(scout / (part + ".ranked.json"), encode(rankings))
    result["rankings_sha256"] = digest(scout / (part + ".ranked.json"))
    result["first_twenty"] = [r["tic"] for r in rankings[:20]]
    write_once(scout / (part + ".lock.json"), (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    sys.stdout.write(f"Sealed {len(signals)} ranks. Top five {result['first_twenty'][:5]}\n")


def score(paths, scout, part):
    ranked = scout / (part + ".ranked.json")
    lock = json.loads((scout / (part + ".lock.json")).read_bytes())
    if lock["rankings_sha256"] != digest(ranked):
        raise ValueError("Changed ranking")
    rows = json.loads(ranked.read_bytes())
    repeats = {}
    for path in paths:
        for name, expected in lock["surveys"][path.name].items():
            if digest(path / name) != expected:
                raise ValueError("Files changed")
        for r in json.loads((path / "ranked.json").read_bytes()):
            repeats[r["tic"]] = r["repeat"]
    for row in rows:
        row["repeat"] = repeats[row["tic"]]
    report = {}
    for key in rows[0]["ranks"]:
        ranked_rows = sorted(rows, key=lambda r: r["ranks"][key])
        report[key] = {}
        for size in (20, 100, len(rows)):
            subset = ranked_rows[:size]
            report[key][size] = {
                name: sum(r["repeat"] == name for r in subset)
                for name in ("fixed", "independent", "refit", "absent", "unavailable")
            }
    (scout / (part + ".outcomes.json")).write_bytes(encode({"rates": report, "rows": rows}))
    sys.stdout.write(json.dumps(report) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("build", "freeze", "score"))
    parser.add_argument("--scout", type=Path, required=True)
    parser.add_argument("--part", required=True)
    parser.add_argument("paths", type=Path, nargs="+")
    args = parser.parse_args()
    {"build": build, "freeze": freeze, "score": score}[args.step](args.paths, args.scout, args.part)
