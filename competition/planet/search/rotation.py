"""Check a compact repeating dip against rotation and actual observing-window aliases."""

import math

import numpy as np
from astropy.timeseries import LombScargle

from competition.planet.search import photometry as ph
from competition.planet.search import transit_fit


def waves(time, period, peaks=1):
    phase = (time[:, None] - np.mean(time)) * 2 * np.pi * np.arange(1, peaks + 1)[None, :] / period
    return np.column_stack([np.sin(phase), np.cos(phase)])


def values(raw, field="sap"):
    good = np.isfinite(raw["time"]) & np.isfinite(raw[field]) & (raw[field] > 0)
    t, f = raw["time"][good], raw[field][good]
    return t, (1 - f / np.median(f)) * 1e6


def rotation(raw, fit, field="sap", band=(6.0, 13.0)):
    t, y = values(raw, field)
    use = np.abs(ph.phase(t, fit["period"], fit["epoch"])) > 0.75 * fit["duration"]
    keep = use & (np.abs(y - np.median(y[use])) < 7 * max(ph.scatter(y[use]), 1))
    u, v = t[keep], y[keep]
    offsets = np.column_stack([np.ones(len(t)), t - np.mean(t)])
    trend = offsets @ np.linalg.lstsq(offsets[keep], v, rcond=None)[0]
    ls = LombScargle(u, v - trend[keep])
    frequency = np.linspace(0.05, 4, 12501)
    power = ls.power(frequency)
    masked = np.where((frequency >= 1 / band[1]) & (frequency <= 1 / band[0]), power, -1.0)
    best = float(1 / frequency[np.argmax(masked)])
    # Fit the rotation outside the forecast window. Never shift transit times in this diagnostic.
    harmonic = np.column_stack([offsets, waves(t, best, 3)])
    model = harmonic @ np.linalg.lstsq(harmonic[keep], v, rcond=None)[0]
    return {
        "strongest_days": float(1 / frequency[np.argmax(power)]),
        "rotation_days": best,
        "max_power": float(np.max(power)),
        "trial_power": float(ls.power(1 / fit["period"])),
        "rotation_power": float(np.max(masked)),
        "amplitude_ppm": float(np.ptp(model) / 2),
    }, model


def contrast(t, fit, phase_offset=0.0, order=1, span=2):
    """Linear estimator with zero response to a local polynomial of the specified degree."""
    epoch, width, period = [fit[k] for k in ("epoch", "duration", "period")]
    epoch += phase_offset * period
    dt = float(np.median(np.diff(t)))
    times = np.arange(math.ceil((t[0] - epoch) / period), math.floor((t[-1] - epoch) / period) + 1)
    events = []
    for cycle in times:
        mid = epoch + period * cycle
        a, b = np.searchsorted(t, [mid - span * width, mid + span * width])
        delta = t[a:b] - mid
        if min(np.sum(delta < -0.75 * width), np.sum(delta > 0.75 * width), np.sum(np.abs(delta) < width / 2)) < max(
            2, 0.5 * width / dt
        ):
            continue
        shape = transit_fit.trapezoid(delta, width, fit["ingress_fraction"], dt)
        design = np.column_stack([np.vander(delta / width, N=order + 1), shape])
        if np.linalg.cond(design) > 1e4:
            continue
        weights = np.linalg.pinv(design)[-1]
        events.append((int(cycle), slice(int(a), int(b)), weights))
    return events


def depths(y, events):
    return np.array([y[index] @ weights for _, index, weights in events])


def projected(t, events, periods):
    """Exact response amplitude to unit sinusoids maximized over phase, including all gaps."""
    weights = np.zeros(len(t))
    for _, index, row in events:
        weights[index] += row / len(events)
    take = weights != 0
    freq = 2 * np.pi / np.asarray(periods)
    z = (t[take] - np.mean(t))[:, None] * freq[None, :]
    return np.hypot(weights[take] @ np.sin(z), weights[take] @ np.cos(z))


def assess(raw, fit, sector, field="sap"):
    t, y = values(raw, field)
    rot, model = rotation(raw, fit, field)
    ev = contrast(t, fit)
    curve = depths(y, ev)
    predicted = depths(model, ev)
    if len(ev) < 2:
        raise ValueError(f"No event coverage, sector {sector}")
    grid = np.linspace(7.5, 11, 351)
    nominal = 9.126538
    sideband = 1 / (1 / fit["period"] - 2 / 13.7)
    leakage = projected(t, ev, [nominal, sideband, rot["rotation_days"], *grid]) * 15000
    strength = []
    for n in (1, 2, 3):
        other = contrast(t, fit, order=n)
        obs = depths(y, other)
        strength.append(float(np.mean(obs)))
    other = depths(y, contrast(t, fit, phase_offset=0.5))
    return {
        "sector": int(sector),
        "field": field,
        "rotation": rot,
        "cycles": [r[0] for r in ev],
        "depths": curve.tolist(),
        "half_depths": other.tolist(),
        "local_depths_by_order_ppm": strength,
        "rotation_leak_ppm": float(np.mean(predicted)),
        "after_rotation_ppm": float(np.mean(curve - predicted)),
        "model_ppm": predicted.tolist(),
        "sine_limit_ppm": {
            "amplitude": 15000,
            "nominal_days": nominal,
            "sideband_days": sideband,
            "nominal": float(leakage[0]),
            "sideband": float(leakage[1]),
            "observed": float(leakage[2]),
            "worst_in_grid": float(np.max(leakage[3:])),
        },
    }


def aggregate(rows):
    observed = np.concatenate([r["depths"] for r in rows])
    model = np.concatenate([r["model_ppm"] for r in rows])
    counts = np.array([len(r["cycles"]) for r in rows])
    epochs = np.concatenate([r["cycles"] for r in rows])
    if len(set(epochs)) != len(epochs):
        raise ValueError("Duplicated transit")

    def error(v):
        return float(np.std(v, ddof=1) / math.sqrt(len(v)))

    half = np.concatenate([r["half_depths"] for r in rows])
    even, odd = observed[epochs % 2 == 0], observed[epochs % 2 != 0]
    return {
        "sectors": [r["sector"] for r in rows],
        "n": len(observed),
        "positive": int(sum(observed > 0)),
        "local_depths_by_order_ppm": np.average(
            [r["local_depths_by_order_ppm"] for r in rows], axis=0, weights=counts
        ).tolist(),
        "observed_sem": error(observed),
        "rotation_leak_ppm": float(np.mean(model)),
        "corrected_ppm": float(np.mean(observed - model)),
        "corrected_sem": error(observed - model),
        "odd_even_ppm": float(np.mean(odd) - np.mean(even)),
        "odd_even_sem": math.hypot(error(odd), error(even)),
        "half_n": len(half),
        "half_ppm": float(np.mean(half)),
        "half_sem": error(half),
        "sine_limits_ppm": {
            key: float(np.average([r["sine_limit_ppm"][key] for r in rows], weights=counts))
            for key in ("nominal", "sideband", "observed", "worst_in_grid")
        },
    }
