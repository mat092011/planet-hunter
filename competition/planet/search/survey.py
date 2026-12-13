"""TESS short-period survey. The independent sector list is never passed to the first search."""

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import requests

from competition.planet.search import photometry as ph
from competition.planet.search import tess


def season(sectors):
    """Use up to three consecutive sectors, leaving at least one other for recovery."""
    ordered = sorted(set(sectors), reverse=True)
    if len(ordered) < 2:
        raise ValueError("Need a separate observing sector")
    recent = [ordered[0]]
    for sector in ordered[1:-1]:
        if sector != recent[-1] - 1 or len(recent) >= 3:
            break
        recent.append(sector)
    return recent[::-1], sorted(set(ordered) - set(recent))


def targets(paths, excluded, min_recent, max_recent=109):
    visits = defaultdict(list)
    for path in sorted(paths, reverse=True):
        sector = int(re.search(r"_S(\d{3})_", path.name)[1])
        if sector > 109:
            continue
        with path.open(encoding="utf-8-sig") as file:
            table = csv.DictReader(line for line in file if not line.startswith("#"))
            for row in table:
                tic = int(row["TICID"])
                if tic in excluded:
                    continue
                if tic not in visits and (sector < min_recent or not 6 <= float(row["Tmag"]) <= 14):
                    continue
                visits[tic].append(sector)
    result = []
    for tic, sectors in visits.items():
        if len(set(sectors)) < 2 or max(sectors) > max_recent:
            continue
        discovery, held = season(sectors)
        result.append({"tic": tic, "discovery": discovery, "held": held})
    return sorted(result, key=lambda row: (-row["discovery"][-1], -len(row["discovery"]), row["tic"]))


def usable(meta):
    if meta["n"] < 3000:
        return "few_points"
    if (meta["crowdsap"] or 0) < 0.6:
        return "crowded"
    if (meta["radius"] or 1) > 1.65 or (meta["teff"] or 5000) > 7000:
        return "large_or_hot"
    return None


def trial(curve, peak):
    stats = ph.diagnostics(curve, peak["period"], peak["transit_time"], peak["duration"])
    stats.update(grid_snr=peak["depth_snr"], power=peak["power"])
    return stats


def scan(curve):
    """Use the highest-power separated peaks and keep their independent noise diagnostics."""
    solutions = ph.peaks(curve, limits=(0.35, 10.0), count=6, resolution=2.2)
    return [trial(curve, ph.refine(curve, s)) for s in solutions]


def discover(names, client, cache=None):
    records, curves = [], []
    for name in reversed(names):
        meta, raw = tess.download(name, client, cache)
        records.append(meta)
        reason = usable(meta)
        if reason and len(records) == 1:
            return {"observed": records, "status": reason, "peaks": []}
        if not reason:
            curves.append(ph.flatten(raw["time"], raw["flux"], raw["err"]))
    curve = ph.join(curves)
    return {"observed": records, "status": "searched", "peaks": scan(curve)}


def run_batch(jobs, cache=None):
    """Run each assigned TIC once. Preserve all exclusions and failures alongside scores."""
    results = []
    with tess.session() as client:
        for tic, names in jobs:
            try:
                result = discover(names, client, cache)
                if any(obs["tic"] != tic for obs in result["observed"]):
                    raise ValueError("Unexpected target")
                json.dumps(result, allow_nan=False)
            except (requests.RequestException, OSError, ValueError, KeyError) as exc:
                result = {"status": "error", "error": str(exc)[:300], "peaks": []}
            results.append(dict(tic=tic, **result))
    return results


def configuration(folder, start, end):
    return json.loads((folder / "targets.json").read_text())[start:end], json.loads(
        (folder / "patterns.json").read_text()
    )


def jobs_for(rows, patterns):
    return [(row["tic"], [patterns[str(s)].format(tic=row["tic"]) for s in row["discovery"]]) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogs", type=Path, required=True)
    parser.add_argument("--exclude", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--first", type=int, default=95)
    parser.add_argument("--last", type=int, default=109)
    args = parser.parse_args()
    args.dest.mkdir(parents=True, exist_ok=False)
    products = tess.patterns(list(range(1, 110)), args.inputs)
    paths = sorted((args.catalogs / "targets").glob("all_targets_S???_*.csv"))
    if len({path.name.split("_")[2] for path in paths if int(path.name.split("_")[2][1:]) <= 109}) != 109:
        raise ValueError("Need all MIT target lists")
    excluded = set(map(int, args.exclude.read_text().splitlines()))
    rows = targets(paths, excluded, args.first, args.last)
    (args.dest / "patterns.json").write_text(json.dumps(products, indent=2))
    (args.dest / "targets.json").write_text(json.dumps(rows, separators=(",", ":")))
    (args.dest / "excluded.txt").write_bytes(args.exclude.read_bytes())
    total = sum(len(row["discovery"]) for row in rows)
    sys.stdout.write(f"{len(rows)} targets, {total} light curves for first pass\n")


if __name__ == "__main__":
    main()
