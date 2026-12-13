"""Two-sided weighted box search with a stellar-radius-dependent frequency grid."""

import math

import numpy as np
from numba import njit

from competition.planet.search import photometry as ph


def grid(span, radius):
    """Approximate central transit duration ∝ P^(1/3). Bound drift per grid step."""
    if span <= 0 or not 0 < radius <= 2.5:
        raise ValueError("Check span and star radius")
    start, stop = 0.45, 16.0
    k = max(0.029, 1.82 / 24 * radius ** (2 / 3))
    # For q=P^(-1/3), dq ≈ -(dP/P)/(3 P^(1/3)). Adjacent clocks
    # differ by <= 0.63 representative widths over the observing span.
    length = int(np.ceil(3 * span * (start ** (-1 / 3) - stop ** (-1 / 3)) / (0.62 * k)))
    q = np.linspace(start ** (-1 / 3), stop ** (-1 / 3), length + 1)
    periods = q**-3
    # Trial widths in bins are 3, 5 and 7. A box can wrap the phase origin.
    bins = np.ceil(5 * periods * q / k).astype(np.int64)
    return periods, np.maximum(bins, 36)


@njit(cache=True, nogil=True)
def score_grid(t, weighted, weight, periods, bins):
    """Each sample contributes to one phase bin. Compare inside vs outside mean."""
    scores = np.zeros((len(periods), 4), dtype=np.float64)
    amplitude = np.empty(np.max(bins) + 8)
    counts = np.empty(len(amplitude))
    total = weight.sum()
    # Subtract the weighted mean in the caller. A positive residual is a light loss.
    for j in range(len(periods)):
        n = bins[j]
        for k in range(n):
            amplitude[k] = 0.0
            counts[k] = 0.0
        freq = 1.0 / periods[j]
        for i in range(len(t)):
            cycle = t[i] * freq
            pos = int((cycle - int(cycle)) * n)
            amplitude[pos] += weighted[i]
            counts[pos] += weight[i]
        for k in range(7):
            amplitude[k + n] = amplitude[k]
            counts[k + n] = counts[k]
        down = 0.0
        up = 0.0
        for width in (3, 5, 7):
            if width > 0.15 * n:
                continue
            deficit = 0.0
            inside = 0.0
            for k in range(width):
                deficit += amplitude[k]
                inside += counts[k]
            for k in range(n):
                if inside > 1.0e-6 * total and inside < 0.45 * total:
                    power = deficit * deficit * total / (inside * (total - inside))
                    if deficit > 0.0 and power > down:
                        down = power
                        scores[j, 2] = (k + 0.5 * width) / n
                        scores[j, 3] = width / n
                    elif deficit < 0.0 and power > up:
                        up = power
                deficit += amplitude[k + width] - amplitude[k]
                inside += counts[k + width] - counts[k]
        scores[j, 0] = math.sqrt(down)
        scores[j, 1] = math.sqrt(up)
    return scores


def warm():
    times = np.arange(128, dtype=np.float64) / 128
    vals = np.ones(len(times))
    return score_grid(times, vals - 1.0, vals, np.array([1.0]), np.array([55], dtype=np.int64))


def scores(curves, radius):
    sampled = []
    for c in curves:
        # A slightly finer grid for short transits on the smallest stars.
        width = np.clip(28 * radius ** (2 / 3), 8, 16)
        scale = max(ph.scatter(c.flux), np.median(c.error))
        bounded = np.clip(c.flux, -5 * scale, 5 * scale)
        sampled.append(ph.bin_curve(ph.LightCurve(c.time, bounded, c.error, c.cadence), minutes=width))
    curve = ph.join(sampled)
    t = curve.time - curve.time[0]
    wt = curve.error**-2
    loss = wt * (np.average(curve.flux, weights=wt) - curve.flux)
    periods, nbins = grid(float(t[-1]), radius)
    if not np.all(np.isfinite(loss)) or not np.all(np.isfinite(wt)) or not np.all(wt > 0):
        raise ValueError("Invalid photometric sample")
    return periods, score_grid(t, loss, wt, periods, nbins), float(curve.time[0])


def seeds(curves, radius, count=6):
    periods, results, start = scores(curves, radius)
    snr = results[:, 0].copy()
    i = int(np.argmax(results[:, 1]))
    report = {"trials": len(periods), "inverse": float(results[i, 1]), "brightening_period": float(periods[i])}
    # Median and robust spread of the maxima per test period are descriptive only.
    report.update(median=float(np.median(snr)), spread=ph.scatter(snr))
    picked = []
    for _ in range(count):
        j = int(np.argmax(snr))
        if snr[j] <= 0:
            break
        p = float(periods[j])
        picked.append(
            {
                "period": p,
                "duration": p * float(results[j, 3]),
                "epoch": start + p * float(results[j, 2] % 1),
                "grid_snr": float(snr[j]),
                "grid_inverted": float(results[j, 1]),
            }
        )
        snr[np.abs(periods - p) < 0.0017 * p] = 0.0
    return picked, report
