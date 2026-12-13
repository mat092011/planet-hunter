"""Check recurrence, aperture variation, secondary events and aliasing after follow-up selection."""

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from astropy.timeseries import BoxLeastSquares

from competition.planet.search import photometry as ph
from competition.planet.search import recovery, rediscover, survey


def narrow(curve, signal, *, window=0.002):
    """Fit the period and epoch jointly after the fixed and independent tests are recorded."""
    binned = ph.bin_curve(curve, minutes=min(7, signal["duration"] * 1440 / 4))
    p, w = signal["period"], signal["duration"]
    trials = min(12001, max(101, int(np.ceil(2 * window * np.ptp(curve.time) * 4 / w)) + 1))
    grid = np.linspace(p * (1 - window), p * (1 + window), trials)
    engine = BoxLeastSquares(binned.time, binned.flux, binned.error)
    result = engine.power(grid, w * np.array([0.8, 1, 1.2]), oversample=7)
    j = int(np.argmax(result.power))
    hit = {"period": float(grid[j]), "duration": float(result.duration[j])}
    guess = ph.refine(curve, hit)
    joint = survey.trial(curve, guess)
    epoch = joint["epoch"]
    joint["epoch"] = epoch + round((signal["epoch"] - epoch) / joint["period"]) * joint["period"]
    joint["trials"] = trials
    joint["window"] = window
    joint["shift_widths"] = float(ph.phase(joint["epoch"], signal["period"], signal["epoch"]) / signal["duration"])
    return joint


def folded_search(curve, signal):
    """Measure all phases with a three-box contrast. Check both dips and brightenings."""
    p, w = signal["period"], signal["duration"]
    phase = ph.phase(curve.time, p, signal["epoch"])
    order = np.argsort(phase)
    phases = phase[order]
    n = int(np.clip(np.ceil(7 * p / w), 120, 2304))
    grid = p * np.arange(n) / n
    x = np.concatenate((phases - p, phases, phases + p, phases + 2 * p))
    y = np.tile(curve.flux[order], 4)
    center, count = ph._boxes(x, y, grid, w)
    before, left = ph._boxes(x, y, grid - 1.35 * w, w)
    after, right = ph._boxes(x, y, grid + 1.35 * w, w)
    use = np.minimum(np.minimum(count, left), right) > max(3, len(phase) * w / p * 0.4)
    offset = np.minimum(grid, p - grid)
    off = (offset > min(2.5 * w, p / 3)) & use
    if off.sum() < 20 or not use[0]:
        return None
    diff = (0.5 * (before + after) - center) * 1e6
    scale = max(ph.scatter(diff[off]), signal["err_ppm"] * 0.8, 1e-6)
    weight = (diff - np.median(diff[off])) / scale
    dip = int(np.argmax(np.where(off, weight, -np.inf)))
    rise = int(np.argmin(np.where(off, weight, np.inf)))
    # Subperiods give equally spaced eclipses even when the opposite phase is quiet.
    subcycles = []
    for denominator in range(2, min(13, int(p / (4 * w)) + 1)):
        positions = np.round(np.arange(1, denominator) * n / denominator).astype(int)
        if use[positions].all():
            subcycles.append((float(np.mean(weight[positions]) * math.sqrt(denominator - 1)), denominator))
    strongest, alias = max(subcycles, default=(None, None))
    return {
        "main": float(weight[0]),
        "dip": float(weight[dip]),
        "dip_ppm": float(diff[dip]),
        "phase": float(dip / n),
        "bright": float(-weight[rise]),
        "rms": float(scale),
        "denominator": alias,
        "subcycles": strongest,
        "samples": n,
    }


def auxiliary(raw, key):
    err = raw["err"] * (np.nanmedian(raw[key]) / np.nanmedian(raw["flux"]))
    return ph.flatten(raw["time"], raw[key], err, window=0.77)


def bands(series, solution):
    results = {}
    for key in ("sap", "small", "large"):
        curves = []
        for _, _, raw, _ in series:
            if key not in raw:
                continue
            try:
                curves.append(auxiliary(raw, key))
            except ValueError:
                continue
        if curves:
            results[key] = recovery.original_ephemeris(ph.join(curves), solution)
    return results


def contrasts(values):
    if not values.get("small") or not values.get("large"):
        return None
    a, b = values["small"], values["large"]
    return (b["depth_ppm"] - a["depth_ppm"]) / math.hypot(a["err_ppm"], b["err_ppm"])


def inspect(item, cache, *, window=0.002):
    series = rediscover.collection(item, None, cache, offline=True)
    by_group = {label: ph.join([c for g, _, _, c in series if label == g]) for label in ("search", "check")}
    original = item["signal"]
    all_sectors = ph.join(list(by_group.values()))
    fit = narrow(all_sectors, original, window=window)
    # Large timing changes can be a different signal in a different star.
    values = bands(series, fit)
    profiles = {k: recovery.original_ephemeris(c, fit) for k, c in by_group.items()}
    secondary = folded_search(all_sectors, fit)
    return {
        "tic": item["tic"],
        "joint": fit,
        "profiles": profiles,
        "other": secondary,
        "bands": values,
        "change": contrasts(values),
        "sectors": [
            {"sector": m["sector"], "group": g, **recovery.original_ephemeris(c, fit)} for g, m, _, c in series
        ],
    }


def issues(report, original):
    j = report["joint"]
    problems = []
    if j["snr"] < 8 or j["weakest_drop_snr"] < 6:
        problems.append("weak combined dip")
    if min(v["snr"] for v in report["profiles"].values()) < 3:
        problems.append("supported by one campaign")
    if abs(j["shift_widths"]) > 1.3:
        problems.append("changed epoch")
    if j["duty"] > 0.12:
        problems.append("wide profile")
    if (j["odd_even_sigma"] or 0) > 3.5:
        problems.append("alternating depth")
    if (j["event_scatter"] or 0) > 2.2:
        problems.append("depth scatter")
    if abs(report["change"] or 0) > 3:
        problems.append("aperture dependence")
    if report["bands"].get("sap", {}).get("snr", 0) < 3:
        problems.append("weak in raw aperture")
    other = report["other"]
    if other is None:
        problems.append("sparse phases")
    else:
        if other["dip"] > 4.5 or (other["subcycles"] or 0) > 4.5:
            problems.append("other eclipses")
        if other["bright"] > 5 or other["main"] < 5:
            problems.append("other variability")
    if original["repeat"] == "refit":
        problems.append("only after refit")
    return problems


def task(args):
    record, cache = args
    try:
        out = inspect(record, cache)
        out["warnings"] = issues(out, record)
        return out
    except (ValueError, FileNotFoundError) as e:
        return {"tic": record["tic"], "error": str(e)}


def run(folder, cache, jobs):
    candidates = [q for q in rediscover.campaigns(folder) if q["repeat"] != "absent"]
    if not 1 <= jobs <= 8:
        raise ValueError("Check worker count")
    dest = folder / "physical.jsonl"
    seen = set()
    if dest.exists():
        with dest.open() as file:
            seen.update(json.loads(line)["tic"] for line in file)
    candidates = [q for q in candidates if q["tic"] not in seen]
    with dest.open("a", encoding="utf-8") as file, ProcessPoolExecutor(jobs) as pool:
        for i, result in enumerate(pool.map(task, ((x, cache) for x in candidates))):
            file.write(json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            if "error" in result or (i + 1) % 10 == 0 or i < 4:
                sys.stdout.write(
                    f"{i + 1}/{len(candidates)} {result['tic']} {result.get('error', result.get('warnings'))}\n"
                )
                sys.stdout.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    run(args.folder, args.cache, args.jobs)
