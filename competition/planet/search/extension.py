"""Independent cool-star extension with both frozen scoring tasks."""

import argparse
import gzip
import json
import math
import sys
from pathlib import Path

from competition.planet.search import deep_sample, prospect

HERE = Path(__file__).parent
PREVIOUS = (
    "cool/targets",
    "warm/targets",
    "cadence/stars",
    "fresh/targets",
    "south/targets",
    "early/leads",
    "scout2/roster",
    "forecast/pool",
    "screen/train",
    "screen/validation",
    "additional/controls",
    "additional/hosts",
)


def exclude(root):
    seen = set()
    for name in ("excluded.txt", "literature/excluded.txt", "datacite/flagged.txt"):
        seen.update(map(int, (root / "catalogs" / name).read_text().split()))
    for name in PREVIOUS:
        rows = json.loads((root / (name + ".json")).read_bytes())
        if isinstance(rows, dict):
            seen.update(map(int, rows))
        else:
            seen.update(x["tic"] for x in rows)
    return seen


def assign(tic, visits, priority):
    ordered = sorted(set(visits))
    if len(ordered) < 5 or len(visits) != len(ordered) or not 1 <= ordered[0] <= ordered[-1] <= 98:
        raise ValueError("Check sectors")
    # Anchor in the most recent discovery sector. No prior light curves on these targets.
    split = deep_sample.partition({"discovery": [ordered[-1]], "held": ordered[:-1]})
    if split is None:
        raise ValueError("Insufficient data")
    first, test, extra = split
    if set(first + test + extra) != set(ordered) or len(first + test + extra) != len(ordered):
        raise ValueError("Imperfect partition")
    return {"tic": tic, "priority": priority, "discovery": first, "held": test, "unused": extra}


def prepare(root):
    excluded = exclude(root)
    src = root / "coverage.json.gz"
    data = json.loads(gzip.decompress(src.read_bytes()))
    if data["sources"] != json.loads((root / "cool" / "sources.json").read_bytes()):
        raise ValueError("Previous selection changed")
    scores = []
    for key, (p, cool, visits) in data["targets"].items():
        tic = int(key)
        if tic in excluded or not cool or p < 0 or len(visits) < 5:
            continue
        scores.append((-(p + 0.0004) * math.sqrt(min(len(visits), 28)), tic, p, visits))
    chosen = [assign(tic, v, p) for _, tic, p, v in sorted(scores)[:72000]]
    jobs = [{"tic": q["tic"], "discovery": q["discovery"]} for q in chosen]
    folder = root / "deep"
    files = {}
    for name, rows in [("extension.json", chosen), ("extension.jobs.json", jobs)]:
        path = folder / name
        prospect.write_once(path, prospect.encode(rows))
        files[name] = prospect.digest(path)
    report = {
        "input": prospect.digest(src),
        "excluded": len(excluded),
        "eligible": len(scores),
        "selected": len(chosen),
        "requested_visits": sum(len(r["discovery"]) for r in jobs),
        "files": files,
    }
    prospect.write_once(HERE / "extension.lock.json", (json.dumps(report, indent=2, sort_keys=True) + "\n").encode())
    sys.stdout.write(f"{report}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    prepare(opt.root)
