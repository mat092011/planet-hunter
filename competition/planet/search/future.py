"""A new sector at a previously recorded ephemeris. No maximization over phase or period."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import cube, image_search, recovery, replay_cube, tess, transit_fit
from competition.planet.search import photometry as ph


def local_depths(raw, field, solution, phase=0):
    p, w = solution["period"], solution["duration"]
    time = raw["time"]
    flux = raw[field]
    epoch = solution["epoch"] + phase * p
    ex = float(np.median(np.diff(time)))
    expected = np.arange(math.ceil((time[0] - epoch) / p), math.floor((time[-1] - epoch) / p) + 1)
    results = []
    for cycle in expected:
        mid = epoch + cycle * p
        start, stop = np.searchsorted(time, [mid - 2 * w, mid + 2 * w])
        dt = time[start:stop] - mid
        y = flux[start:stop]
        use = np.isfinite(y) & (y > 0)
        dt, y = dt[use], y[use]
        valid = min(np.sum(dt < -0.75 * w), np.sum(dt > 0.75 * w), np.sum(np.abs(dt) < 0.5 * w))
        if valid < max(2, 0.5 * w / ex):
            continue
        level = np.median(y[np.abs(dt) > 0.75 * w])
        deficit = (1 - y / level) * 1e6
        shape = transit_fit.trapezoid(dt, w, solution["ingress_fraction"], ex)
        design = np.column_stack([np.ones(len(dt)), dt / w, shape])
        weights = np.ones(len(dt))
        for _ in range(4):
            coef = np.linalg.lstsq(design * weights[:, None], deficit * weights, rcond=None)[0]
            residual = deficit - design @ coef
            scatter = max(ph.scatter(residual), 1.0)
            weights = np.sqrt(np.minimum(1, 2.5 * scatter / np.maximum(np.abs(residual), 1.0)))
        noise = scatter * math.sqrt(np.linalg.pinv(design.T @ design)[2, 2])
        results.append(
            {
                "cycle": int(cycle),
                "mid": float(mid),
                "depth": float(coef[-1]),
                "floor": noise,
                "points": len(dt),
                "samples": int(np.sum(np.abs(dt) < 0.5 * w)),
            }
        )
    return results


def assess(raw, field, fit):
    events = local_depths(raw, field, fit)
    if len(events) < 2:
        return {"events": events, "status": "insufficient coverage"}
    values = np.array([r["depth"] for r in events])
    # Adjacent trial phases overlap. This is a red-noise diagnostic, never a false-alarm probability.
    controls = []
    for phase in np.arange(1, 151) / 151:
        if min(phase, 1 - phase) * fit["period"] < 2.6 * fit["duration"]:
            continue
        comparisons = local_depths(raw, field, fit, phase)
        if abs(len(comparisons) - len(events)) <= 1 and comparisons:
            controls.append([float(phase), float(np.mean([r["depth"] for r in comparisons]))])
    floor = np.linalg.norm([r["floor"] for r in events]) / len(events)
    scatter = values.std(ddof=1) / math.sqrt(len(events))
    err = ph.scatter(np.array([r[1] for r in controls])) if len(controls) >= 20 else None
    depth = float(np.mean(values))
    noise = float(max(floor, scatter, err or 0))
    return {
        "events": events,
        "controls": controls,
        "status": "measured",
        "depth_ppm": depth,
        "white_floor": float(floor),
        "event_scatter_sem": float(scatter),
        "red_sem": err,
        "err_ppm": noise,
        "snr": depth / noise,
        "positive": int(sum(values > 0)),
        "stronger_phases": sum(level >= depth for _, level in controls),
        "without_deepest": float((values.sum() - values.max()) / (len(events) - 1)),
    }


def run(plan, cache, out):
    info = json.loads(plan.read_bytes())
    tic = info["tic"]
    new = info["sector"]
    if new in info["prior_sectors"]:
        raise ValueError("This sector has already been used")
    fit = info["fit"]
    if out.exists():
        raise FileExistsError(out)
    with tess.session() as client:
        detector = cube.open_cube(new, info["camera"], info["ccd"], session=client, cache=cache / "frames")
        meta, raw = image_search.photometry(detector, info["ra"], info["dec"], tic, client)
    target = cache / f"curve-{tic}-{meta['sha256']}.npz"
    if not target.is_file():
        np.savez(target, hash=replay_cube.fingerprint(raw), stamp=meta["sha256"], **raw)
    saved = replay_cube.read(meta, cache, offline=True)
    if replay_cube.fingerprint(saved) != replay_cube.fingerprint(raw):
        raise ValueError("Cached result disagrees with observation")
    curve = ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.75)
    result = {field: assess(raw, field, fit) for field in ("flux", "small", "large")}
    report = {
        "input_sha256": hashlib.sha256(plan.read_bytes()).hexdigest(),
        "meta": meta,
        "bands": result,
        "box": recovery.original_ephemeris(curve, fit, details=True),
    }
    with out.open("xb") as file:
        file.write(json.dumps(report, indent=2, allow_nan=False).encode())
    for name, row in result.items():
        sys.stdout.write(
            f"{name} {len(row['events'])} events, depth {row.get('depth_ppm')} ± {row.get('err_ppm')} ppm, {row.get('positive')} positive\n"
        )
    sys.stdout.write(f"Fixed box {report['box']['depth_ppm']:.1f} ± {report['box']['err_ppm']:.1f} ppm\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=Path(__file__).with_name("future.lock.json"))
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.plan, args.cache, args.out)
