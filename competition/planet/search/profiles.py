"""Numerical features measured without candidate names, catalog ephemerides or dispositions."""

import math

import numpy as np

from competition.planet.search import photometry as ph


def summary(curve, fit, radius):
    """Express a local profile in percent of the measured drop. Use a missing bin indicator."""
    if not radius or radius <= 0 or fit["depth_ppm"] <= 0 or fit["n"] < 3:
        raise ValueError("Requires positive depth, stellar size and three distinct events")
    t, y = curve.time, curve.flux
    p, w = fit["period"], fit["duration"]
    depth = fit["depth_ppm"] / 1e6
    dt = ph.phase(t, p, fit["epoch"])
    off = np.abs(dt) > min(w, 0.3 * p)
    level = float(np.median(y[off]))
    dist = dt / w
    edges = np.linspace(-1.5, 1.5, 22)
    idx = np.searchsorted(edges, dist) - 1
    profile = []
    for i in range(len(edges) - 1):
        segment = y[idx == i]
        value = float(np.median(segment)) if len(segment) > 0 else None
        profile.append(int(np.clip(round(100 * (level - value) / depth), -500, 500)) if value is not None else -999)
    q = np.floor((dt[off] / p + 0.5) * 50).astype(int).clip(0, 49)
    counts = np.bincount(q, minlength=50)
    bins = np.bincount(q, (level - y[off]) / depth, minlength=50) / np.maximum(counts, 1)
    use = counts > 0
    all_depths = bins[use]
    percentiles = np.percentile(all_depths, [10, 90])
    duty = w / p
    snr = fit["snr"]
    # R^(2/3) uses a rough M/Msun = R/Rsun approximation for this descriptive feature.
    hour_ratio = 24 * w / (1.82 * p ** (1 / 3) * radius ** (2 / 3))
    err = ph.scatter(y[off]) / depth
    features = [
        round(p, 5),
        round(w * 24, 3),
        round(duty * 100, 2),
        round(fit["depth_ppm"], 1),
        round(snr, 2),
        round(radius, 3),
        round(109.1 * radius * math.sqrt(depth), 2),
        round(hour_ratio, 2),
        fit["n"],
        round(fit["positive"] / fit["n"], 2),
        round(fit["largest_share"], 2),
        round(fit["odd_even_sigma"] if fit["odd_even_sigma"] is not None else -999, 2),
        round(fit["secondary_snr"] if fit["secondary_snr"] is not None else -999, 2),
        round(fit["event_scatter"], 2),
        round(float(percentiles[1] - percentiles[0]), 2),
        round(float(max(all_depths)), 2),
        round(float(min(all_depths)), 2),
        round(err, 2),
        round(curve.cadence / w, 3),
    ]
    if not np.all(np.isfinite(features)):
        raise ValueError("Invalid features")
    return [*features, *profile]
