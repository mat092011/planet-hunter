"""Profile Gaia epoch velocities against timing-fixed alternatives for TIC 294671640.

Scores are conditional on single-lined velocities and pipeline uncertainties.
A heavy-tailed error law is a stress test. Very low S/N and blending make
formal exclusions from this short series unsafe.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

from competition.planet.search import ground294, precise, prospect

CASES = {
    # Period multiplier, e, whether the conjunction at the epoch is a primary,
    # phase at which to put that conjunction, illustrative expected K in km/s.
    "circular": (1.0, 0.0, True, 0.0, 0.0),
    "occultation": (1.0, 0.0, False, 0.0, 15.0),
    "alternating": (2.0, 0.4050132063, True, 0.0, 13.88756),
    "reversed": (2.0, 0.4050132063, True, 1.0, 13.88756),
    "compact": (1.0, 0.215, False, 0.0, 98.0),
}


def velocity(t, p, epoch, e, primary):
    """Edge-on conjunction at apastron for the specified orientation.
    Omega = -90 for the primary and +90 for a secondary eclipse.
    """
    if not 0 <= e < 1 or p <= 0:
        raise ValueError("Check orbit")
    m = ((t - epoch) / p % 1) * 2 * np.pi + np.pi
    eccentric = m.copy()
    for _ in range(12):
        eccentric -= (eccentric - e * np.sin(eccentric) - m) / (1 - e * np.cos(eccentric))
    if np.max(abs(eccentric - e * np.sin(eccentric) - m)) > 1.0e-9:
        raise ValueError("Check Kepler solution")
    return (1 if primary else -1) * np.sqrt(1 - e * e) * np.sin(eccentric) / (1 - e * np.cos(eccentric))


def scores(x, y, s, k, *, student=True):
    """Globally bracket the intercept even when isolated outliers give local minima."""

    def value(amp):
        z = y - amp * x
        if not student:
            return np.sum(((z - np.average(z, weights=1 / s**2)) / s) ** 2)

        def cost(v):
            return 4 * np.log1p(((z - v) / s) ** 2 / 3).sum()

        # The grid includes each observation and the interstitial points.
        grid = np.unique(np.r_[z, np.arange(z.min(), z.max(), max(1.0, min(s) / 2)), np.median(z)])
        j = np.argmin(4 * np.log1p(((z - grid[:, None]) / s) ** 2 / 3).sum(axis=1))
        return minimize_scalar(
            cost, bounds=(grid[max(0, j - 1)], grid[min(len(grid) - 1, j + 1)]), method="bounded"
        ).fun

    zero = value(0.0)
    match = value(k)
    grid = np.arange(-160, 161, 5)
    j = int(np.argmin([value(v) for v in grid]))
    fit = minimize_scalar(value, bounds=(grid[j] - 5, grid[j] + 5), method="bounded")
    return {
        "observations": len(y),
        "flat_cost": float(zero),
        "predicted_k": float(k),
        "best_k": float(fit.x),
        "free_gain": float(zero - fit.fun),
        "fixed_gain": float(zero - match),
    }


def run(rows, clock, omit=False):
    selected = [r for r in rows if r["rv_validity_flag"] and r["rv_invalid_reason"] == 0]
    if not selected or any(r["source_id"] != ground294.CONFIG["source"] for r in rows):
        raise ValueError("Check source")
    t, y, s, snr, flag = [
        np.array([r[field] for r in selected])
        for field in ["btjd", "radial_velocity", "radial_velocity_error", "expected_sig_to_noise", "outlier_status"]
    ]
    if not (np.all(np.isfinite([t, y, s])) and np.min(s) > 0):
        raise ValueError("Check RV")
    p, epoch = clock["period"], clock["epoch"]
    report = {}
    for name, (multiple, e, front, offset, k) in CASES.items():
        x = velocity(t, multiple * p, epoch + offset * p, e, front)
        scenarios = {
            "gaussian": scores(x, y, s, k, student=False),
            "student": scores(x, y, s, k),
            "student_extra10": scores(x, y, np.hypot(s, 10), k),
        }
        for key, mask in {"zero_flag": flag == 0, "snr1": snr >= 1.0}.items():
            scenarios[key] = scores(x[mask], y[mask], s[mask], k)
        if omit:
            loo = []
            for j in range(len(y)):
                keep = np.arange(len(y)) != j
                loo.append(scores(x[keep], y[keep], s[keep], k))
            for metric in ["free_gain", "fixed_gain", "best_k"]:
                vals = [r[metric] for r in loo]
                scenarios["omit_one_" + metric] = [min(vals), max(vals)]
        report[name] = scenarios
    return report


def analyze(root):
    path = root / "lead-review" / "rvs294671640" / (ground294.CONFIG["source"] + ".json")
    rows = json.loads(path.read_bytes())
    return {
        "input_hash": prospect.digest(path),
        "original": run(rows, precise.target_info()["timing"]),
        "refined": run(rows, ground294.CONFIG["fit"], omit=True),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    res = analyze(opt.root)
    (opt.root / "exterior" / "ground294" / "rv.json").write_bytes(prospect.encode(res))
    for k, out in res["refined"].items():
        sys.stdout.write(f"{k} {out['student']} leave one fixed {out['omit_one_fixed_gain']}\n")
