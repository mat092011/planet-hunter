"""Independent along-scan motion diagnostics at the TESS clock and its double."""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from astropy.time import Time

from competition.planet.search import ground294, prospect, scan

FIELDS = [
    "source_id",
    "transit_id",
    "obs_time_tcb",
    "obs_time_bary_corr",
    "used_by_agis_al",
    "centroid_pos_al",
    "centroid_pos_error_al",
    "agis_source_excess_noise",
    "scan_pos_angle",
    "parallax_factor_al",
]
CLOCK = ground294.CONFIG["fit"]
CASES = {
    "period": (1, 0.0, 0),
    "double": (2, 0.0, 0),
    "alternating": (2, 0.4050132063, 0),
    "reversed": (2, 0.4050132063, 1),
}


def observations(records):
    """Treat CCDs in a focal-plane transit as one group for all resampling."""
    samples = []
    for row in records:
        for i in range(1, 10):
            if not row["used_by_agis_al"][i]:
                continue
            t = row["obs_time_tcb"][i] + row["obs_time_bary_corr"]
            e = np.hypot(row["centroid_pos_error_al"][i], row["agis_source_excess_noise"])
            samples.append(
                (
                    row["transit_id"],
                    t,
                    row["centroid_pos_al"][i],
                    e,
                    row["scan_pos_angle"][i],
                    row["parallax_factor_al"],
                )
            )
    if not samples:
        raise ValueError("No astrometric samples")
    groups, ns, y, error, theta, par = [np.asarray(c) for c in zip(*samples, strict=True)]
    if not np.isfinite([ns, y, error, theta, par]).all() or np.any(error <= 0):
        raise ValueError("Check astrometric values")
    years = ns / (86400e9 * 365.25) - 7.5
    t = Time(2455197.5, ns / 86400e9, scale="tcb", format="jd").tdb.jd - 2457000
    east, north = np.sin(np.radians(theta)), np.cos(np.radians(theta))
    design = np.column_stack([east, north, years * east, years * north, par])
    return groups, t, design, y, 1 / error**2


def displacement(t, period, epoch, e):
    """Edge-on orbit with the conjunction at apastron. The node angle and sign are free."""
    if period <= 0 or not 0 <= e < 1:
        raise ValueError("Invalid trial orbit")
    phase = (t - epoch) * (2 * np.pi / period)
    if e == 0:
        return np.sin(phase)
    m = np.remainder(phase, 2 * np.pi) + np.pi
    eccentric = m.copy()
    for _ in range(12):
        eccentric -= (eccentric - e * np.sin(eccentric) - m) / (1 - e * np.cos(eccentric))
    if np.max(abs(eccentric - e * np.sin(eccentric) - m)) > 1e-10:
        raise ValueError("Kepler solver did not converge")
    return -np.sqrt(1 - e * e) * np.sin(eccentric)


def fit(x, y, w):
    b, _, rank, _ = np.linalg.lstsq(np.sqrt(w)[:, None] * x, np.sqrt(w) * y, rcond=None)
    if rank != x.shape[1]:
        raise ValueError("Insufficient independent projections")
    return b, y - x @ b


def energy(x, w, random_rhs):
    normal = x.T @ (w[:, None] * x)
    return np.sum(np.linalg.solve(normal, random_rhs.T).T * random_rhs, axis=1)


def trial(data, name, *, draws=0):
    ids, t, x, y, w = data
    period, epoch = CLOCK["period"], CLOCK["epoch"]
    mult, e, offset = CASES[name]
    shape = displacement(t, period * mult, epoch + offset * period, e)
    v = np.column_stack([x, x[:, :2] * shape[:, None]])
    _, null = fit(x, y, w)
    beta, residual = fit(v, y, w)
    gain = float(np.sum(w * (null**2 - residual**2)))
    amp = float(np.linalg.norm(beta[-2:]))
    result = {"gain": gain, "east_north_mas": beta[-2:].tolist(), "amplitude_mas": amp}
    if not draws:
        return result

    # Randomly change the sign of a whole scan's residuals under the five-parameter fit.
    # This study is retrospective. The empirical tail is a noise check, not a discovery test.
    unique = np.unique(ids)
    score = v.T * (w * null)
    by_scan = np.array([score[:, ids == i].sum(axis=1) for i in unique])
    signs = np.random.default_rng(43335).choice([-1.0, 1.0], size=(draws, len(unique)))
    rhs = signs @ by_scan
    random_gain = energy(v, w, rhs) - energy(x, w, rhs[:, :5])
    result.update(
        random_exceedances=int((random_gain >= gain).sum()),
        draws=draws,
        noise_gain_percentiles_50_95_99=np.percentile(random_gain, [50, 95, 99]).tolist(),
    )

    def split(use):
        model, _ = fit(v[use], y[use], w[use])
        base, _ = fit(x[use], y[use], w[use])
        diff = (y[~use] - x[~use] @ base) ** 2 - (y[~use] - v[~use] @ model) ** 2
        return {"train_east_north_mas": model[-2:].tolist(), "test_gain": float(w[~use] @ diff)}

    order = sorted(unique, key=lambda i: np.median(t[ids == i]))
    early = np.isin(ids, order[: len(order) // 2])
    result["early_to_late"] = split(early)
    result["late_to_early"] = split(~early)
    result["leave_scan_out_gain"] = sum(split(ids != i)["test_gain"] for i in unique)
    return result


def event(data):
    ids, t, x, y, w = data
    period, epoch, width = (CLOCK[k] for k in ("period", "epoch", "duration"))
    offsets = (t - epoch + period / 2) % period - period / 2
    checks = []
    errors = []
    for i in np.unique(ids):
        selected = ids == i
        prediction, _ = fit(x[~selected], y[~selected], w[~selected])
        diff = float(np.average(y[selected] - x[selected] @ prediction, weights=w[selected]))
        errors.append(diff)
        if abs(np.median(offsets[selected])) <= width / 2:
            checks.append(
                {
                    "transit": str(i),
                    "ccds": int(selected.sum()),
                    "btjd": float(np.median(t[selected])),
                    "offset_minutes": float(1440 * np.median(offsets[selected])),
                    "along_scan_mas": diff,
                    "angle_deg": float(np.degrees(np.arctan2(*np.mean(x[selected, :2], axis=0)))),
                }
            )
    return {"visits": checks, "leave_scan_out_scatter_mas": float(np.std(errors))}


def run(root, fetch=False):
    plan = json.loads(scan.LOCK.read_bytes())
    target = int(plan["target"])
    images, astro = [scan.archive(root, plan[k], fetch) for k in ("epoch_image", "epoch_astrometry")]
    _, comparison, _ = scan.controls(images, astro, target)
    groups = defaultdict(list)
    for row in scan.table(astro, FIELDS, [target, *comparison]).to_pylist():
        groups[row["source_id"]].append(row)
    data = observations(groups[target])
    ids, _, x, y, w = data
    baseline, residual = fit(x, y, w)
    estimates = {name: trial(data, name, draws=50000) for name in CASES}
    reference = {}
    for i in comparison:
        check = observations(groups[i])
        reference[str(i)] = {name: trial(check, name)["gain"] for name in CASES}
    for name in CASES:
        measured = estimates[name]
        measured["controls_higher_or_equal"] = sum(r[name] >= measured["gain"] for r in reference.values())
    return {
        "target": str(target),
        "used_ccds": len(ids),
        "used_scans": len(np.unique(ids)),
        "model": ["east_mas", "north_mas", "pm_east_mas_year", "pm_north_mas_year", "parallax_mas"],
        "coefficients": baseline.tolist(),
        "sum_of_squares": float(np.sum(w * residual**2)),
        "event": event(data),
        "tests": estimates,
        "controls": reference,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.exists():
        p.error("Use a new report path")
    data = run(a.root, a.fetch)
    prospect.write_once(a.out, prospect.encode(data))
    sys.stdout.write(f"Predicted events {data['event']}\n")
    for key, d in data["tests"].items():
        sys.stdout.write(f"{key} {d['amplitude_mas']:.4f} mas, {d['random_exceedances']}/{d['draws']} sign trials\n")
