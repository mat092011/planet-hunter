"""Check the stability of the timing fit under changes of observing visit.

Conditional bootstrap for a circular orbit around TIC 294671640. Each draw
resamples visits within each of four seasons. Stellar inputs are perturbed
independently at the TIC scale. Does not resample the discovery selection,
light assignment, dilution, ephemeris alias or source of the eclipse.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import loss, physical, precise, prospect

SEASONS = ((1, 13), (27, 39), (61, 69), (87, 98))
FIELDS = ("epoch", "period", "k", "impact", "duration_h", "model_drop_ppm", "radius_earth")


def visit_weights(sectors, rng):
    visits, index = np.unique(sectors, return_inverse=True)
    counts = np.zeros(len(visits), dtype=int)
    covered = 0
    for start, end in SEASONS:
        ids = np.where((visits >= start) & (visits <= end))[0]
        if len(ids):
            draws = rng.choice(ids, len(ids), replace=True)
            np.add.at(counts, draws, 1)
            covered += len(ids)
    if covered != len(visits):
        raise ValueError("Check season definitions")
    return counts[index]


def solve(root, draws, seed):
    series, _, clock, _ = precise.collect(root)
    clips = list(precise.clips(series, clock, 0, loss.flux_scale(13.9396)))
    tr = physical.Transit(clips, clock, precise.HOST, precise.LIMB)
    best, x = tr.fit()
    rng = np.random.default_rng(seed)
    sectors = np.array([v["sector"] for v in clips])
    rows = []
    for i in range(draws):
        m, r = rng.normal(tr.mass, tr.dm), rng.normal(tr.radius, tr.dr)
        w = visit_weights(sectors, rng)
        initial = x.copy()
        initial[3] = (0.1, 0.3, 0.55)[i % 3]
        data, _ = tr.fit(mass=m, radius=r, weights=w, initial=initial, max_evaluations=65)
        rows.append(data)
        if (i + 1) % 24 == 0:
            sys.stdout.write(f"{i + 1} / {draws}\n")
            sys.stdout.flush()
    prob = [0.025, 0.16, 0.50, 0.84, 0.975]
    quant = {k: np.quantile([v[k] for v in rows], prob).tolist() for k in FIELDS}
    return {
        "seed": seed,
        "unconverged": sum(not r["converged"] for r in rows),
        "nominal": best,
        "quantiles": quant,
        "probabilities": prob,
        "draws": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--draws", type=int, default=240)
    p.add_argument("--seed", type=int, default=41204)
    a = p.parse_args()
    res = solve(a.root, a.draws, a.seed)
    (a.root / "exterior" / "cubes" / str(precise.TIC) / f"clock-{a.seed}.json").write_bytes(prospect.encode(res))
    sys.stdout.write(f"{res['unconverged']} unconverged\n{res['quantiles']}\n")
