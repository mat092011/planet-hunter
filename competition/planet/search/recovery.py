"""Independent photometry checks. Neither the signal search nor these tests read dispositions."""

import math

import numpy as np

from competition.planet.search import photometry as ph
from competition.planet.search.survey import trial


def strongest(curve, limits=(0.65, 11.0)):
    peaks = ph.peaks(curve, limits, count=1)
    if not peaks:
        return None
    return trial(curve, ph.refine(curve, peaks[0]))


def original_ephemeris(curve, solution, *, details=False):
    return ph.diagnostics(curve, solution["period"], solution["epoch"], solution["duration"], details=details)


def folded(curve, solution, points=141, extent=3):
    """For display, bin times in transit widths. Null bins have no samples."""
    units = ph.phase(curve.time, solution["period"], solution["epoch"]) / solution["duration"]
    bins = np.floor((units + extent) / (2 * extent) * points).astype(int)
    valid = (bins >= 0) & (bins < points)
    counts = np.bincount(bins[valid], minlength=points)
    total = np.bincount(bins[valid], weights=curve.flux[valid], minlength=points)
    y = (total / np.maximum(counts, 1)) * 1e6
    return [[round(float(v), 1) if n else None, int(n)] for v, n in zip(y, counts, strict=True)]


def phase_match(first, second, midpoint):
    """Compare epochs near the midpoint of the two runs rather than comparing absolute dates."""
    p = first["period"]
    trial_time = first["epoch"] + round((midpoint - first["epoch"]) / p) * p
    phase_error = abs(math.remainder(trial_time - second["epoch"], second["period"]))
    return abs(p / second["period"] - 1) < 0.01 and phase_error < 2 * max(first["duration"], second["duration"])


def centroid(raw, solution):
    """Centroid *motion*, in pixels, between events and adjacent shoulders. This is not a source location."""
    t = raw["time"]
    delay = ph.phase(t, solution["period"], solution["epoch"])
    numbers = np.rint((t - solution["epoch"]) / solution["period"]).astype(int)
    inside = np.abs(delay) < 0.5 * solution["duration"]
    axis_results = []
    for axis in (raw["x"], raw["y"]):
        changes = []
        for number in np.unique(numbers[inside]):
            event = (numbers == number) & np.isfinite(axis)
            center = event & inside
            before = event & (delay < -0.85 * solution["duration"]) & (delay > -1.85 * solution["duration"])
            after = event & (delay > 0.85 * solution["duration"]) & (delay < 1.85 * solution["duration"])
            if center.sum() >= 2 and before.sum() >= 2 and after.sum() >= 2:
                changes.append(float(axis[center].mean() - (axis[before].mean() + axis[after].mean()) * 0.5))
        if len(changes) < 4:
            return None
        axis_results.append((float(np.mean(changes)), float(np.std(changes, ddof=1) / math.sqrt(len(changes)))))
    dx, dy = axis_results
    return {
        "dx": dx[0],
        "dy": dy[0],
        "err_x": dx[1],
        "err_y": dy[1],
        "shift": math.hypot(dx[0], dy[0]),
        "sigma": math.hypot(dx[0] / max(dx[1], 1e-8), dy[0] / max(dy[1], 1e-8)),
    }


def flags(s):
    issues = []
    if s["n"] < 3 or s["positive"] < 0.55 * s["n"]:
        issues.append("limited events")
    if s["snr"] < 6 or s["weakest_drop_snr"] < 4:
        issues.append("weak or isolated")
    if s["duty"] > 0.13:
        issues.append("broad variation")
    if (s["odd_even_sigma"] or 0) >= 5:
        issues.append("alternating depths")
    if (s["secondary_snr"] or 0) >= 6:
        issues.append("second dip")
    if (s["event_scatter"] or 0) >= 5:
        issues.append("variable depths")
    return issues


def check_pair(primary, followup, first, raw):
    """Q12 is both a test at a fixed ephemeris and a fresh search with no Q5 inputs."""
    fixed = original_ephemeris(followup, first)
    independent = strongest(followup)
    midpoint = (np.mean(primary.time) + np.mean(followup.time)) / 2
    matches = bool(independent and phase_match(first, independent, midpoint) and independent["snr"] >= 5)
    recovered = bool((fixed["snr"] >= 5 and fixed["n"] >= 3) or matches)
    shift = centroid(raw, first)
    issues = flags(first)
    if not recovered:
        issues.append("no repeat")
    if shift and shift["sigma"] > 6 and shift["shift"] > 2e-4:
        issues.append("photocenter shift")
    if matches and independent:
        for reason in flags(independent):
            if reason in ("alternating depths", "second dip") and reason not in issues:
                issues.append(reason)
    return {
        "first": first,
        "fixed": fixed,
        "independent": independent,
        "independent_match": matches,
        "recovered": recovered,
        "centroid": shift,
        "issues": issues,
        "primary_fold": folded(primary, first),
        "held_fold": folded(followup, first),
        "secondary_fold": folded(followup, independent) if independent else [],
    }
