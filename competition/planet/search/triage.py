"""Choose an inspection queue from the discovery sectors only."""

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

from competition.planet.search.catalogs import load_catalog
from competition.planet.search.repeat import tasks


def priority(peak, radius):
    """Generous duration envelope for a dwarf, with M/Msun approximately R/Rsun."""
    p = peak["period"]
    # Missing stellar radii can also be encoded as -1. Use a generous screening scale only.
    proxy = radius if radius and radius > 0 else 1.0
    relative = peak["duration"] * 24 / (1.82 * p ** (1 / 3) * max(proxy, 0.18) ** (2 / 3))
    if (
        peak["snr"] < 5.3
        or peak["n"] < 3
        or peak["weakest_drop_snr"] < 3.5
        or peak["positive"] < 0.55 * peak["n"]
        or peak["duty"] > 0.125
        or peak["largest_share"] > 0.6
        or peak["depth_ppm"] > 35000
        or abs(peak["secondary_snr"] or 0) > 5
        or (peak["odd_even_sigma"] or 0) > 4.5
        or (peak["event_scatter"] or 0) > 3
        or relative > 1.6
    ):
        return None
    variability = max(0, (peak["event_scatter"] or 1) - 1.3)
    broad = max(0, relative - 1.1) * 2
    contrast = abs(peak["secondary_snr"] or 0) * 0.1
    return peak["snr"] - variability - broad - contrast


def shortlist(inputs, targets, index, excluded=()):
    info = {r["tic"]: r for r in targets}
    seen = set()
    counts = Counter()
    queue = []
    for path in inputs:
        with path.open() as file:
            for line in file:
                record = json.loads(line)
                tic = record["tic"]
                if tic in seen or tic not in info:
                    raise ValueError(f"Unknown or repeated TIC {tic}")
                seen.add(tic)
                counts[record["status"]] += 1
                if not record["peaks"]:
                    continue
                m = record["observed"][0]
                if tic in index.excluded:
                    counts["later_excluded"] += 1
                    continue
                if tic in excluded:
                    counts["literature_excluded"] += 1
                    continue
                valid = []
                for peak in record["peaks"]:
                    score = priority(peak, m["radius"])
                    if score is not None and math.isfinite(score):
                        valid.append((score, peak))
                if not valid:
                    continue
                score, peak = max(valid, key=lambda x: x[0])
                cat = index.match(tic, m["ra_obj"], m["dec_obj"], peak["period"])
                if cat["blocked"]:
                    counts["near_known"] += 1
                    continue
                entry = {
                    **info[tic],
                    "signal": peak,
                    "meta": m,
                    "observed": record["observed"],
                    "score": score,
                    "catalog": cat,
                }
                if set(entry["discovery"]).intersection(entry["held"]):
                    raise ValueError("Discovery and verification overlap")
                queue.append(entry)
    counts["attempts"] = len(seen)
    counts["retained"] = len(queue)
    return dict(counts), sorted(queue, key=lambda r: (-r["score"], r["tic"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--literature", type=Path)
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()
    table = json.loads((args.source / "targets.json").read_text())
    excluded = set(map(int, args.literature.read_text().splitlines())) if args.literature else set()
    summary, selected = shortlist(args.inputs, table, load_catalog(args.catalog), excluded)
    args.out.mkdir(exist_ok=False, parents=True)
    (args.out / "counts.json").write_text(json.dumps(summary, indent=2))
    (args.out / "leads.json").write_text(json.dumps(selected, separators=(",", ":"), allow_nan=False))
    patterns = json.loads((args.source / "patterns.json").read_bytes())
    reserved = list(tasks(args.out, patterns))
    (args.out / "checks.json").write_bytes(json.dumps(reserved, allow_nan=False, separators=(",", ":")).encode())
    sys.stdout.write(f"{summary}\n")
