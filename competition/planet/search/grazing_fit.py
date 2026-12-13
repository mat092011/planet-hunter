"""Explore TIC 269849102. Profile a dark-disk fit through the grazing regime.

Absolute flux calibration and the radial size of the star remain assumptions.
The radius grid tests sensitivity. It cannot certify a planetary companion.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from competition.planet.physics import EARTH_RADIUS, SOLAR_RADIUS
from competition.planet.search import loss, physical, precise, prospect

HERE = Path(__file__).parent
TIC = 269849102
MASS = 0.555803
RADIUS = 0.561865
MAG = 14.4279


def read(f):
    return json.loads(f.read_bytes())


def load(root):
    star = read(HERE / "grazing.lock.json")["targets"][0]
    clock = star["timing"]
    folder = root / "exterior" / "cubes" / str(TIC)
    records = read(folder / "log.json")
    sectors = set(star["used"]) | {r["sector"] for r in star["visits"]}
    if {r["sector"] for r in records} != sectors or len(records) != len(sectors):
        raise ValueError("Check coverage")
    return [precise.extract(root, r, clock, tic=TIC) for r in records if "failure" not in r], clock


def fits(events, clock, *, fixed=None, mass=MASS, radius=RADIUS, steps=100, start_k=0.16):
    """Fit b/(1+k) as a bounded coordinate. Each event gets a free local line."""
    data = physical.Transit(events, clock, (mass, 0.0, radius, 0.0), limb=precise.LIMB)

    def decode(x):
        k = float(x[3] if fixed is None else fixed)
        b = x[2] * (1 + k)
        return data.params_at([x[0], x[1], 100 * k, b], mass, radius), b

    def residual(x):
        q, _ = decode(x)
        return data.remove_line(data.default - data.loss(q)) / data.noise

    def jac(x):
        step = np.diag([0.002, 0.008, 0.000002, 0.000002][: len(x)])
        return np.column_stack([(residual(x + e) - residual(x - e)) / (2 * e.max()) for e in step])

    candidates = []
    for b0 in (0.50, 0.82, 0.94) if fixed is None else (0.80, 0.94):
        x = [0.0, 0.0, b0] + ([start_k] if fixed is None else [])
        lo = [-30, -35, 0.001] + ([0.02] if fixed is None else [])
        hi = [30, 35, 0.999] + ([0.65] if fixed is None else [])
        candidates.append(least_squares(residual, x, bounds=(lo, hi), jac=jac, max_nfev=steps))
    best = min(candidates, key=lambda r: r.cost)
    q, b = decode(best.x)
    flat = data.remove_line(data.default) / data.noise
    return {
        "period": float(q.per),
        "epoch": float(q.t0 - data.pivot * q.per),
        "k": q.rp,
        "impact": float(b),
        "grazing": bool(b > 1 - q.rp),
        "duration_h": 24 * physical.duration(q.per, q.a, b, q.rp),
        "radius_earth": q.rp * radius * SOLAR_RADIUS / EARTH_RADIUS,
        "model_peak": float(data.loss(q).max()),
        "gain": float(flat @ flat - 2 * best.cost),
        "converged": bool(best.success),
        "n_events": len(events),
        "n_samples": len(data.t),
    }


def run(root):
    obs, clock = load(root)
    series, info = zip(*obs, strict=True)
    rows = loss.fit_events(series, clock)
    half = loss.fit_events(series, clock, shift=0.5)
    scale = loss.flux_scale(MAG)
    results = {"tic": TIC, "info": info, "clock": clock, "scale": scale, "variants": {}}
    for k, (name, *_) in enumerate(precise.CONFIGS):
        sets = {
            "all": rows,
            "odd": [r for r in rows if r[1] % 2],
            "even": [r for r in rows if not r[1] % 2],
            "opposite": half,
        }
        times = list(precise.clips(series, clock, k, scale))
        summary = {key: loss.describe(sub, k) for key, sub in sets.items()}
        summary["fit"] = fits(times, clock)
        results["variants"][name] = summary
        if k == 0:
            results["events"] = [
                {"sector": s, "cycle": j, "loss_eps": float(y[k]), "err_eps": float(e[k])} for s, j, y, e in rows
            ]
            results["grid"] = [
                fits(times, clock, fixed=ratio)
                for ratio in (0.12, 0.14, 0.15, 0.16, 0.18, 0.2, 0.22, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6)
            ]
            results["even"] = fits([a for a in times if not a["cycle"] % 2], clock)
            results["odd"] = fits([a for a in times if a["cycle"] % 2], clock)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    res = run(a.root)
    (a.root / "exterior" / "cubes" / str(TIC) / "grazing-fit.json").write_bytes(prospect.encode(res))
    sys.stdout.write(f"{res['variants']['nominal']['fit']}\n")
