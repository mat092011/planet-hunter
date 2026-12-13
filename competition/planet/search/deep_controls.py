"""Report recovery of known clocks and blind injections with unaltered-light controls."""

import argparse
import json
import sys
from pathlib import Path

from competition.planet.search import deep, prospect

HERE = Path(__file__).parent
ORIGINAL = "8b195971d2c34eaddfbf0c1d80df67c8d242e0127bb1a9744d6b38aa43ad7c06"
THREADED = "c47509e572ba78a9a89510fefefd16f6e31e2a99b30364c64610eaaa27238c1a"


def read_locked(root, name, extra=False):
    lock = HERE / ("sensitivity.lock.json" if extra else "deep.lock.json")
    path = root / (name + ".json")
    if prospect.digest(path) != json.loads(lock.read_bytes())[path.name]:
        raise ValueError(f"{name} changed")
    return json.loads(path.read_bytes())


def prepare(root):
    larger = read_locked(root, "injected.jobs")
    for x in larger:
        x["add"]["size"] *= 2
        x["add"]["depth"] *= 4
    bright = list(map(deep.request, deep.samples(read_locked(root, "bright"))[0]))
    record = {}
    for group, jobs in (("injectedlarge", larger), ("injectedbright", bright)):
        path = root / (group + ".jobs.json")
        prospect.write_once(path, prospect.encode(jobs))
        record[path.name] = prospect.digest(path)
    prospect.write_once(HERE / "sensitivity.lock.json", (json.dumps(record, indent=2) + "\n").encode())


def check(row, request, accepted=(THREADED,)):
    observed = [m["sector"] for m in row["observed"]]
    if (
        row["code"] not in accepted
        or row["tic"] != request["tic"]
        or row["request"] != deep.digest(request)
        or not set(observed) <= set(request["discovery"])
        or len(set(observed)) != len(observed)
        or any(m["tic"] != request["tic"] for m in row["observed"])
    ):
        raise ValueError("Check code, identity, request, and sector selection")


def match(peaks, truth):
    p, e, w = (truth[k] for k in ("period", "epoch", "duration"))

    def rank(tolerance, multiple=1.0, phase=False):
        for i, x in enumerate(peaks):
            if abs(x["period"] / (p * multiple) - 1) >= tolerance:
                continue
            # The search reports the predicted transit closest to the median sample time.
            gap = abs((x["epoch"] - e + p / 2) % p - p / 2)
            if not phase or gap <= w / 2:
                return i + 1
        return None

    loose, strict = rank(0.01), rank(0.001)
    return {
        "first": loose == 1,
        "six": loose is not None,
        "strict": strict is not None,
        "phase": rank(0.001, phase=True) is not None,
        "harmonic_only": loose is None and (rank(0.01, 0.5) is not None or rank(0.01, 2.0) is not None),
        "rank01": loose,
        "rank001": strict,
    }


def results(root, group):
    controls = group == "known"
    fresh = group not in ("known", "injected")
    tasks = prospect.unique(read_locked(root, group + ".jobs", fresh))
    truths = json.loads((root.parent / "additional/reference.json").read_bytes()) if controls else {}
    docs = root / f"{group}-0-{len(tasks)}.jsonl"
    observed = prospect.unique([json.loads(line) for line in docs.read_text().splitlines()])
    if tasks.keys() != observed.keys():
        raise ValueError("Missing or repeated controls")
    table = []
    for tic, task in tasks.items():
        row = observed[tic]
        check(row, task, (THREADED,) if fresh else (ORIGINAL, THREADED))
        reference = truths[str(tic)] if controls else task["add"]
        for kind, data in [("search", row)] + ([] if controls else [("original", row.get("null", {}))]):
            peaks = data.get("peaks", [])
            table.append(
                {
                    "tic": tic,
                    "light": kind,
                    "size": reference.get("size"),
                    "status": row["status"],
                    "period": reference["period"],
                    "measured": [p["period"] for p in peaks],
                    **match(peaks, reference),
                }
            )
    return table


def summarize(rows):
    out = {}
    for kind in sorted({x["light"] for x in rows}):
        sample = [x for x in rows if x["light"] == kind]
        sizes = sorted({x["size"] for x in sample if x["size"]})
        for size in [None, *sizes]:
            split = [x for x in sample if size is None or x["size"] == size]
            out[f"{kind}_{size or 'all'}"] = {
                "total": len(split),
                "processed": sum(x["status"] == "searched" for x in split),
                **{k: sum(x[k] for x in split) for k in ("first", "six", "strict", "phase", "harmonic_only")},
            }
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("step", choices=("prepare", "initial", "all"))
    args = p.parse_args()
    if args.step == "prepare":
        prepare(args.root)
    else:
        groups = ["known", "injected"]
        if args.step == "all":
            groups += ["injectedlarge", "injectedbright"]
        for group in groups:
            records = results(args.root, group)
            stats = summarize(records)
            (args.root / (group + ".controls.json")).write_bytes(
                prospect.encode({"summary": stats, "records": records})
            )
            sys.stdout.write(f"{group} {stats['search_all']} vs {stats.get('original_all')}\n")
