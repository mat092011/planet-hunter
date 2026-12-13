"""Freeze and inspect the remaining seasons of every repeating companion peak."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from competition.planet.search import qlp, residual, tess
from competition.planet.search.prospect import digest, encode, unique, write_once


def read(path):
    return json.loads(path.read_bytes())


def proposal(folder):
    lock = read(Path(__file__).with_name("additional.lock.json"))
    if any(digest(folder / f) != sha for f, sha in lock["hashes"].items()):
        raise ValueError("Check ranked inputs")
    sel = unique(read(folder / "residual.json"))
    signals = unique([json.loads(s) for s in (folder / "residual.jsonl").read_text().splitlines()])
    results = read(folder / "results.json")
    jobs = []
    for r in results:
        i = r["tic"]
        task = sel[i]
        unused = task["unused"]
        if not unused or not (r["fixed"] or r["approximate"]):
            continue
        if set(unused) & set(task["discovery"] + task["held"]):
            raise ValueError("Previously used observations")
        peak = signals[i]["peaks"][r["index"]]
        jobs.append(
            {
                "tic": i,
                "index": r["index"],
                "sectors": unused,
                "scout_rank": r["ranks"]["e3s3217"],
                "timing": {k: peak[k] for k in ("period", "epoch", "duration")},
                "original_depth": peak["depth_ppm"],
            }
        )
    return {
        "test": "All primary or exploratory repeats with unused sectors. Keep discovery times and masks. Measure nominal and raw flux. No local refit.",
        "inputs": {k: digest(folder / k) for k in ["residual.json", "results.json", "patterns.json", "reserve.jsonl"]},
        "targets": jobs,
    }


def run(folder, planfile):
    plan = read(planfile)
    if plan != proposal(folder):
        raise ValueError("Plan mismatch")
    patterns = read(folder / "patterns.json")
    stars = unique(read(folder / "residual.json"))
    cache = folder.parent / "photometry"
    output = []
    with tess.session() as cli:
        for record in plan["targets"]:
            i = record["tic"]
            job = residual.task({**stars[i], "held": record["sectors"]}, patterns, reserve=True)
            observed, curves, errors = residual.acquire(job, cli, cache)
            sap = []
            for o in observed:
                loader = qlp if o.get("product") == "QLP" else tess
                _, raw = loader.download(o["name"], None, cache)
                try:
                    sap.append(residual.trimmed(raw, job["mask"], "sap")[0])
                except ValueError as exc:
                    errors.append([o["sector"], "sap", str(exc)[:155]])
            result = {**record, "observed": observed, "errors": errors}
            for label, data in (("fit", curves), ("sap", sap)):
                try:
                    r = residual.details(
                        data, *[record["timing"][k] for k in ("period", "epoch", "duration")], full=True
                    )
                    result[label] = r
                    sys.stdout.write(
                        f"{i} {label} {r['positive']}/{r['n']} {r['depth_ppm']:.1f} ± {r['err_ppm']:.1f} ppm, {r['snr']:.2f}\n"
                    )
                    sys.stdout.flush()
                except ValueError as exc:
                    result[label + "_error"] = str(exc)
            output.append(result)
    return {"plan_sha256": hashlib.sha256(encode(plan)).hexdigest(), "results": output}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--prepare", action="store_true")
    args = p.parse_args()
    plan_path = Path(__file__).with_name("unused.lock.json")
    if args.prepare:
        write_once(plan_path, (json.dumps(proposal(args.root), indent=2, sort_keys=True) + "\n").encode())
    else:
        write_once(args.root / "supplement.json", encode(run(args.root, plan_path)))
