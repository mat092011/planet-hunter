"""Audit evenly spaced additional dips in the original discovery and reserve light curves.

These are post-selection checks. Preserve the published ranks and recovery counts.
A train of alternating eclipses and an oscillating star can both trigger a warning.
"""

import argparse
import concurrent.futures
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import deep_follow, packets, photometry, prospect


def grids(period, duration):
    """Keep local baseline boxes safely separated from the next equal-width event."""
    if not 0 < duration < period or not np.isfinite(period):
        raise ValueError("Check period and duration")
    return [d for d in range(2, 11) if period >= 3.9 * d * duration]


def cells(curve, period, epoch, width, divisors):
    result = photometry.diagnostics(curve, period, epoch, width)
    sigma = result["err_ppm"] * np.sqrt(max(result["n"], 1))
    stats = {}
    t = curve.time
    for d in divisors:
        step = period / d
        j = np.arange(np.ceil((t[0] - epoch) / step), np.floor((t[-1] - epoch) / step) + 1, dtype=int)
        y, ok = photometry._events(curve, epoch + j * step, width)
        label = j[ok] % d
        depth = np.bincount(label, weights=y[ok] * 1e6 / sigma**2, minlength=d)
        number = np.bincount(label, minlength=d)
        stats[d] = np.array([depth, number / sigma**2, number])
    return stats


def evaluate(views):
    tables = []
    for group in ("search", "check"):
        if not views[group]:
            return None
        tables.append(np.sum(views[group], axis=0))
    total, wt, n = np.sum(tables, axis=0)
    if np.min(n) < 3 or np.min(wt) <= 0 or total[0] <= 0:
        return None
    depth = total / wt
    snr = total / np.sqrt(wt)
    ratio = depth[1:] / depth[0]
    split = []
    for values, prec, _ in tables:
        alternate = prec[1:].sum()
        if alternate <= 0:
            return None
        split.append(float(values[1:].sum() / np.sqrt(alternate)))
    row = {
        "divisor": int(len(wt)),
        "events": n.astype(int).tolist(),
        "ppm": depth.tolist(),
        "error": (1 / np.sqrt(wt)).tolist(),
        "additional_snr": float(total[1:].sum() / np.sqrt(wt[1:].sum())),
        "group_snr": split,
        "weakest": float(np.min(snr[1:])),
        "relative_min": float(np.min(ratio)),
        "relative_max": float(np.max(ratio)),
    }
    # This is a conservative warning list. Many shifted boxes sample correlated noise.
    row["review"] = bool(
        row["additional_snr"] >= 6
        and min(split) >= 2
        and row["weakest"] >= 2
        and row["relative_min"] >= 0.3
        and row["relative_max"] <= 2
    )
    return row


def analyze(data, timing):
    p, e, w = [timing[key] for key in ("period", "epoch", "duration")]
    divisors = grids(p, w)
    groups = {d: {"search": [], "check": []} for d in divisors}
    for group, curve in data:
        scores = cells(curve, p, e, w, divisors)
        for d in divisors:
            groups[d][group].append(scores[d])
    return [row for d in divisors if (row := evaluate(groups[d])) is not None]


def survey(root, part, jobs):
    path = root / packets.PARTS[part] / part
    source = deep_follow.subset(path)
    cache = root / "photometry"

    def one(tic):
        s = source[tic]
        if any(not (cache / r["name"]).is_file() for r in s["observed"] + s["repeat_meta"]):
            raise FileNotFoundError(f"Need the recorded light curves for {tic}")
        curves = deep_follow.series(cache, s)
        timing = {k: s["signal"][k] for k in ("period", "epoch", "duration")}
        tested = analyze([(group, c) for group, _, _, c in curves], timing)
        return {"tic": tic, "initial": timing, "tests": tested}

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(one, sorted(source)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("parts", nargs="*")
    args = p.parse_args()
    for part in args.parts or packets.PARTS:
        out = args.root / packets.PARTS[part] / part / "divisors.json"
        records = survey(args.root, part, args.jobs)
        out.write_bytes(prospect.encode(records))
        usable = sum(bool(x["tests"]) for x in records)
        hits = sum(any(z["review"] for z in x["tests"]) for x in records)
        sys.stdout.write(f"{part} {hits} flagged, {usable} testable, {len(records)} fixed\n")
        sys.stdout.flush()
