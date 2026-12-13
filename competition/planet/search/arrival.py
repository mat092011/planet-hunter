"""Time the dip in four TESS seasons and compare alternate cycles at a common clock."""

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from competition.planet.search import clock294, loss, physical, precise, prospect

MINUTES = np.arange(-40.0, 40.1, 0.5)
PERCENTILES = (2.5, 50.0, 97.5)


def terms(events, clock, shape):
    """Project out each event's intercept and slope before sharing one free depth per group."""
    tr = physical.Transit(events, clock, precise.HOST, precise.LIMB)
    data = tr.remove_line(tr.default) / tr.noise
    t0 = shape["epoch"] + tr.pivot * shape["period"]
    cross = []
    norm = []
    for shift in MINUTES:
        params = physical.parameters(
            t0 + shift / 1440, shape["period"], shape["k"], shape["impact"], shape["a_over_r"], precise.LIMB
        )
        model = tr.remove_line(tr.loss(params)) / tr.noise
        cross.append(np.bincount(tr.ids, data * model))
        norm.append(np.bincount(tr.ids, model * model))
    return np.array(cross).T, np.array(norm).T


def best(cross, norm):
    """Profile a common nonnegative depth and reject absent or grid-edge maxima."""
    cross = np.atleast_2d(cross)
    norm = np.atleast_2d(norm)
    if cross.shape != norm.shape or cross.shape[1] != len(MINUTES):
        raise ValueError("Check shift grid")
    if np.any(norm < 0) or not np.isfinite(norm).all() or not np.isfinite(cross).all():
        raise ValueError("Check projected flux")
    gain = np.divide(np.maximum(0, cross) ** 2, norm, out=np.zeros_like(cross, dtype=float), where=norm > 0)
    idx = np.argmax(gain, axis=1)
    ok = (idx > 0) & (idx < len(MINUTES) - 1)
    row = np.arange(len(gain))
    j = np.clip(idx, 1, len(MINUTES) - 2)
    a, b, c = gain[row, j - 1], gain[row, j], gain[row, j + 1]
    curvature = 2 * b - a - c
    ok &= (curvature > 0) & (b > 0)
    step = np.divide(c - a, 2 * curvature, out=np.zeros_like(b), where=ok)
    shift = MINUTES[j] + step * (MINUTES[1] - MINUTES[0])
    return np.where(ok, shift, np.nan)


def series_weights(sectors, draws, rng):
    """Draw the same multiplicity for all events within a visit, keeping seasons intact."""
    if draws < 1:
        raise ValueError("Expected at least one resample")
    visits, index = np.unique(sectors, return_inverse=True)
    counts = np.zeros((draws + 1, len(visits)), dtype=np.int16)
    counts[0] = 1
    covered = 0
    for start, end in clock294.SEASONS:
        ids = np.where((visits >= start) & (visits <= end))[0]
        if len(ids):
            counts[1:, ids] = rng.multinomial(len(ids), [1 / len(ids)] * len(ids), size=draws)
            covered += len(ids)
    if covered != len(visits):
        raise ValueError("Unexpected season")
    return counts[:, index]


def summarize(shifts):
    if not np.isfinite(shifts[0]):
        raise ValueError("No interior maximum for the observed data")
    finite = shifts[1:][np.isfinite(shifts[1:])]
    if not len(finite):
        raise ValueError("No valid resamples")
    return {
        "minutes": float(shifts[0]),
        "percentiles": np.percentile(finite, PERCENTILES).tolist(),
        "invalid_draws": int(len(shifts) - 1 - len(finite)),
    }


def measure(events, clock, shape, draws, seed):
    sectors = np.array([e["sector"] for e in events])
    parity = np.array([e["cycle"] % 2 for e in events])
    weights = series_weights(sectors, draws, np.random.default_rng(seed)).astype(float)
    cross, norm = terms(events, clock, shape)

    def fitted(use):
        return best(weights[:, use] @ cross[use], weights[:, use] @ norm[use])

    odd, even = fitted(parity == 1), fitted(parity == 0)
    seasons = []
    for start, end in clock294.SEASONS:
        use = (sectors >= start) & (sectors <= end)
        if use.any():
            seasons.append(
                {
                    "sectors": [start, end],
                    "visits": len(set(sectors[use])),
                    "events": int(use.sum()),
                    "timing": summarize(fitted(use)),
                }
            )
    return {
        "seasons": seasons,
        "odd": summarize(odd),
        "even": summarize(even),
        "odd_minus_even": summarize(odd - even),
    }


def held_season(events, clock, draws, seed):
    """Refit the template on the other three seasons. This is a retrospective check."""
    rows = []
    for start, end in clock294.SEASONS:
        keep = [e for e in events if not start <= e["sector"] <= end]
        test = [e for e in events if start <= e["sector"] <= end]
        fit, _ = physical.Transit(keep, clock, precise.HOST, precise.LIMB).fit()
        if not fit["converged"]:
            raise ValueError("Incomplete fit")
        cross, norm = terms(test, clock, fit)
        weights = series_weights(np.array([e["sector"] for e in test]), draws, np.random.default_rng(seed + start))
        delta = best(weights @ cross, weights @ norm)
        rows.append(
            {
                "sectors": [start, end],
                "training_events": len(keep),
                "held_events": len(test),
                "period": fit["period"],
                "epoch": fit["epoch"],
                "timing": summarize(delta),
            }
        )
    return rows


def refits(events, clock, start, end, draws, seed):
    """Include the uncertainty in a clock extrapolated from the other seasons."""
    keep = [e for e in events if not start <= e["sector"] <= end]
    test = [e for e in events if start <= e["sector"] <= end]
    tr = physical.Transit(keep, clock, precise.HOST, precise.LIMB)
    original, x = tr.fit()
    if not original["converged"]:
        raise ValueError("Check seasonal fit")
    rng = np.random.default_rng(seed + end)
    train = series_weights(np.array([e["sector"] for e in keep]), draws, rng)
    held = series_weights(np.array([e["sector"] for e in test]), draws, rng)
    delta = []
    unconverged = 0
    for i, (wt, wh) in enumerate(zip(train, held, strict=True)):
        if i:
            shape, _ = tr.fit(weights=wt, initial=x.copy(), max_evaluations=65)
            if not shape["converged"]:
                unconverged += 1
                delta.append(np.nan)
                continue
        else:
            shape = original
        cross, norm = terms(test, clock, shape)
        delta.append(best(wh @ cross, wh @ norm)[0])
        if i and i % 64 == 0:
            sys.stdout.write(f"Sectors {start} through {end}, {i} of {draws}\n")
            sys.stdout.flush()
    return {
        "sectors": [start, end],
        "draws": draws,
        "unconverged": unconverged,
        "timing": summarize(np.array(delta)),
    }


def run(root, draws=4000, seed=24321, refit_draws=0, jobs=1):
    series, _, clock, _ = precise.collect(root)
    scale = loss.flux_scale(13.9396)
    events = list(precise.clips(series, clock, 0, scale))
    nominal, _ = physical.Transit(events, clock, precise.HOST, precise.LIMB).fit()
    if not nominal["converged"] or nominal["n_events"] != 270 or nominal["n_flux"] != 20563:
        raise ValueError("Check the original pixels and event selection")
    result = {
        "period": nominal["period"],
        "epoch": nominal["epoch"],
        "percentile_levels": list(PERCENTILES),
        "draws": draws,
        "seed": seed,
        "nominal": measure(events, clock, nominal, draws, seed),
        "other_seasons_only": held_season(events, clock, draws, seed),
    }
    # Test the same timing and shape against different pixel weightings.
    for index, (name, *_) in enumerate(precise.CONFIGS[1:], 1):
        alternate = list(precise.clips(series, clock, index, scale))
        result[name] = measure(alternate, clock, nominal, draws, seed)
    if refit_draws:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            pending = [
                pool.submit(refits, events, clock, start, end, refit_draws, seed) for start, end in clock294.SEASONS
            ]
            result["refitting_other_seasons"] = [future.result() for future in pending]
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True, help="Raw image cache produced by reextract")
    p.add_argument("--out", type=Path, required=True, help="New JSON report")
    p.add_argument("--refit-draws", type=int, default=0, help="Also resample and refit the training visits")
    p.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    args = p.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    if args.refit_draws < 0:
        p.error("Expected a nonnegative number of resamples")
    result = run(args.root, refit_draws=args.refit_draws, jobs=args.jobs)
    with args.out.open("xb") as file:
        file.write(prospect.encode(result))
    sys.stdout.write(f"Alternate-cycle timing {result['nominal']['odd_minus_even']}\n")
