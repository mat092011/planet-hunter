"""Off-grid companion injections with new shot noise, colour, motion and centroid shifts."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import prospect, scan

RADII = (112.5, 162.5, 212.5, 262.5, 312.5, 362.5, 412.5, 437.5)
ANGLES = np.arange(5, 360, 30)
MOTION = (-1.9134715, 5.1309154)
PARALLAX = 8.41156


def blue_controls(images, astrometry, excluded):
    ids = np.unique(scan.table(images, ["source_id"])["source_id"].to_numpy())
    keys = ["source_id", "g_mag", scan.WAVE, "g_class", "blended", "multipeak"]
    astro = scan.table(astrometry, keys, ids.tolist())
    sid, mag, nu, wc, blend, multi = [astro[name].to_numpy() for name in keys]
    eligible = []
    for value in ids:
        i = int(value)
        if i in excluded:
            continue
        same = sid == i
        good = same & (wc == 2) & (mag > 14.45) & (mag < 15.95) & np.isfinite(nu)
        if good.sum() >= 45 and not np.any((blend | multi) & same):
            w, m = np.median(nu[good]), np.median(mag[good])
            eligible.append((abs(w - 1.50) + 0.01 * abs(m - 15.20), i, w))
    controls = sorted(eligible)[:24]
    if len(controls) != 24 or any(abs(w - 1.50) > 0.03 for _, _, w in controls):
        raise ValueError("Check second profile controls")
    return [i for _, i, _ in controls]


def projected_motion(astro, target, packet):
    fields = ["transit_id", "obs_time_tcb", "obs_time_bary_corr", "parallax_factor_al"]
    lookup = {}
    needed = set(packet[0])
    for row in scan.table(astro, fields, [target]).to_pylist():
        if row["transit_id"] not in needed:
            continue
        values = [t for t in row["obs_time_tcb"][1:] if t is not None and t > 0]
        if values:
            tau = (np.median(values) + row["obs_time_bary_corr"]) / (86400e9 * 365.25) - 7.5
            lookup[row["transit_id"]] = (tau, row["parallax_factor_al"])
    transit, theta = packet[:2]
    years, factor = np.array([lookup[i] for i in transit]).T
    # Example distant source at 600 pc with negligible proper motion.
    return (1000 / 600 - PARALLAX) * factor - years * (MOTION[0] * np.sin(theta) + MOTION[1] * np.cos(theta))


def inject(packet, flux, relative_motion, location, ratio, blue, rng):
    """Add counts to the raw windows before nuisance fitting. Test a flux-weighted centre."""
    transit, theta, scale, x, y = packet
    offset = (np.sin(theta) * location[0] + np.cos(theta) * location[1] + relative_motion) / scale
    image = scan.line(blue, x - offset[:, None])
    intensity = np.maximum(0, ratio * flux[:, None] * image)
    data = y + rng.poisson(intensity)
    shifted = x - (ratio / (1 + ratio)) * offset[:, None]
    primary = shifted[np.arange(len(y)), np.argmax(data, axis=1)]
    ok = (abs(primary) <= 1) & (shifted[:, 0] <= -5) & (shifted[:, -1] >= 5)
    return transit[ok], theta[ok], scale[ok], shifted[ok], data[ok]


def challenge(packet, primary, blue, motion, xy, threshold, ratio):
    rng = np.random.default_rng(942175)
    beta = scan.fit_primary(packet[4], packet[3], primary)[3]
    flux = np.maximum(beta[:, 2], 0)
    rows = []
    for radius in RADII:
        trials = []
        for angle in ANGLES:
            theta = np.radians(angle)
            truth = radius * np.array([np.sin(theta), np.cos(theta)])
            data = inject(packet, flux, motion, truth, ratio, blue, rng)
            ids, values, _, _ = scan.measurements(data, xy, primary, primary)
            peak = scan.peak(scan.scores(values), xy, truth) if len(ids) >= 8 else None
            above = peak is not None and peak["score"] > threshold
            trials.append(
                {
                    "angle": int(angle),
                    "scans": len(ids),
                    "peak": peak,
                    "strong": above,
                    "recovered": above and peak["error_mas"] <= 60,
                }
            )
        rows.append(
            {
                "radius_mas": radius,
                "above_threshold": sum(t["strong"] for t in trials),
                "recovered": sum(t["recovered"] for t in trials),
                "tested": len(trials),
                "min_scans": min(t["scans"] for t in trials),
                "trials": trials,
            }
        )
        sys.stdout.write(f"{ratio} at {radius} mas {rows[-1]['recovered']}/{len(trials)}\n")
        sys.stdout.flush()
    return rows


def run(root, result):
    plan = json.loads(scan.LOCK.read_bytes())
    original = json.loads(result.read_bytes())
    if prospect.digest(scan.LOCK) != original["plan_sha256"]:
        raise ValueError("Check original plan")
    target = int(plan["target"])
    images, astro = [scan.archive(root, plan[k], False) for k in ("epoch_image", "epoch_astrometry")]
    train, comparison, pairs = scan.controls(images, astro, target)
    if [str(i) for i in train] != original["template_ids"] or {str(i) for i in comparison} != set(
        original["comparisons"]
    ):
        raise ValueError("Check calibration sets")
    excluded = {target, *train, *comparison, *(i for i, _, _ in pairs), *(i for _, i, _ in pairs)}
    blue = blue_controls(images, astro, excluded)
    records = scan.columns(images, astro, [target, *train, *blue])
    primary, companion = [scan.template([scan.windows(records[i]) for i in ids]) for ids in [train, blue]]
    xy = scan.grid(plan)
    packet = scan.windows(records[target])
    motion = projected_motion(astro, target, packet)
    threshold = max(r["peak"]["score"] for r in original["comparisons"].values())
    if original["maximum_control"] != threshold:
        raise ValueError("Check comparison threshold")
    return {
        "bluer_stars": [str(i) for i in blue],
        "relative_motion_range_mas": [float(np.min(motion)), float(np.max(motion))],
        "peak_control": threshold,
        "results": {
            str(r): challenge(packet, primary, companion, motion, xy, threshold, r) for r in [0.1, 0.05, 0.02]
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.exists():
        p.error("Use a new report path")
    prospect.write_once(a.out, prospect.encode(run(a.root, a.original)))
