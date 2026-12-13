"""Measure periodic dips, retaining event-level evidence and uncertainty diagnostics."""

from dataclasses import dataclass

import bottleneck as bn
import numpy as np
from astropy.timeseries import BoxLeastSquares


@dataclass(frozen=True)
class LightCurve:
    time: np.ndarray
    flux: np.ndarray
    error: np.ndarray
    cadence: float


def scatter(values):
    return float(1.4826 * np.median(np.abs(values - np.median(values))))


def flatten(time, flux, error, window=0.8):
    """Use a centered median within each observing segment, clipping high flares only."""
    indices = np.flatnonzero(np.isfinite(time) & np.isfinite(flux) & (flux > 0) & np.isfinite(error) & (error > 0))
    t, f, e = time[indices], flux[indices], error[indices]
    if len(t) < 80 or np.any(np.diff(t) <= 0):
        raise ValueError("Insufficient or unordered samples")
    cadence = float(np.median(np.diff(t)))
    size = int(round(0.5 * window / cadence))
    baseline = np.full(len(t), np.nan)
    for section in np.split(np.arange(len(t)), np.flatnonzero(np.diff(t) > window / 4) + 1):
        if len(section) <= size:
            continue
        padded = np.pad(f[section], size, constant_values=np.nan)
        baseline[section] = bn.move_median(padded, window=size * 2 + 1, min_count=size)[size * 2 :]
    norm = f / baseline - 1
    finite = np.isfinite(norm)
    if finite.sum() < 80:
        raise ValueError("No continuous observing window")
    noise = max(scatter(norm[finite]), float(np.median((e / baseline)[finite])))
    keep = finite & (norm < 5 * noise)
    if keep.sum() < 80 or not noise > 0:
        raise ValueError("Insufficient usable data")
    return LightCurve(t[keep], norm[keep], (e / baseline)[keep], cadence)


def join(curves):
    ordered = sorted(curves, key=lambda lc: lc.time[0])
    time = np.concatenate([lc.time for lc in ordered])
    if not np.all(np.diff(time) > 0):
        raise ValueError("Overlapping observations")
    return LightCurve(
        time,
        np.concatenate([lc.flux for lc in ordered]),
        np.concatenate([lc.error for lc in ordered]),
        float(np.median([lc.cadence for lc in ordered])),
    )


def bin_curve(curve, minutes=8.0):
    """Inverse-variance binning with bounded weights for the search grid only."""
    t, y, err, dt = curve.time, curve.flux, curve.error, curve.cadence
    width = minutes / 1440.0
    if dt >= 0.8 * width:
        return curve
    group = np.floor((t - t[0]) / width).astype(int)
    weights = np.clip(err, np.median(err) / 3, 3 * np.median(err)) ** -2
    total = np.bincount(group, weights)
    have = total > 0
    x = np.bincount(group, weights * t)[have] / total[have]
    f = np.bincount(group, weights * y)[have] / total[have]
    return LightCurve(x, f, total[have] ** -0.5, width)


def phase(time, period, epoch):
    """Signed distance in days to the nearest predicted event."""
    return (time - epoch + 0.5 * period) % period - 0.5 * period


def grid(curve, limits, resolution=2.5):
    """Approximately constant drift in time across each of three frequency bands."""
    start, stop = limits
    span = float(np.ptp(curve.time))
    if span > 185:
        raise ValueError("Search contiguous blocks only. Check remote sectors by prediction.")
    for low, high, widths in (
        (0.25, 1.6, (0.025, 0.043, 0.065, 0.09)),
        (1.6, 4.0, (0.035, 0.056, 0.082, 0.116, 0.15)),
        (4.0, 20.0, (0.045, 0.07, 0.1, 0.145, 0.19, 0.235)),
    ):
        left, right = max(low, start), min(high, stop)
        if left < right:
            steps = int(np.ceil((1 / left - 1 / right) * span * resolution / widths[0]))
            periods = 1 / np.linspace(1 / left, 1 / right, steps + 1)
            yield periods, np.array(widths)


def peaks(curve, limits=(0.4, 10.0), count=4, resolution=2.5, oversample=5):
    """Select separated periodogram maxima. Keep harmonics for explicit diagnosis."""
    binned = bin_curve(curve)
    bls = BoxLeastSquares(binned.time, binned.flux, binned.error)
    candidates = []
    span = np.ptp(curve.time)
    for periods, widths in grid(binned, limits, resolution):
        result = bls.power(periods, widths, objective="likelihood", oversample=oversample)
        power = np.nan_to_num(result.power, nan=0.0, posinf=0.0, neginf=0.0)
        for _ in range(count):
            i = np.argmax(power)
            if power[i] <= 0:
                break
            candidates.append(
                {
                    key: float(result[key][i])
                    for key in ("period", "transit_time", "duration", "depth", "depth_snr", "power")
                }
            )
            power[np.abs(1 / periods - 1 / periods[i]) * span * periods[i] < 2 * result.duration[i]] = 0
    picked = []
    for peak in sorted(candidates, key=lambda r: r["power"], reverse=True):
        if any(abs(peak["period"] / other["period"] - 1) * span < 2 * peak["duration"] for other in picked):
            continue
        picked.append(peak)
        if len(picked) == count:
            break
    return picked


def refine(curve, peak):
    """Refine the best frequency on unbinned samples within one transit of drift."""
    p, w = peak["period"], peak["duration"]
    drift = 0.85 * w / np.ptp(curve.time)
    periods = p * np.linspace(1 - drift, 1 + drift, 65)
    durations = np.linspace(max(0.5 * w, curve.cadence * 1.3), min(1.6 * w, 0.29 * p, 0.26), 11)
    result = BoxLeastSquares(curve.time, curve.flux, curve.error).power(periods, durations, oversample=12)
    i = np.argmax(result.power)
    return {
        key: float(result[key][i]) for key in ("period", "transit_time", "duration", "depth", "depth_snr", "power")
    }


def _boxes(t, y, centers, width):
    starts = np.searchsorted(t, centers - width / 2)
    ends = np.searchsorted(t, centers + width / 2)
    cumulative = np.concatenate(([0.0], np.cumsum(y)))
    return (cumulative[ends] - cumulative[starts]) / np.maximum(ends - starts, 1), ends - starts


def _events(curve, centers, width):
    """Bracket each box with shoulders a full width away. Equal weight per event."""
    t, y = curve.time, curve.flux
    values, n = _boxes(t, y, centers, width)
    pre, a = _boxes(t, y, centers - 1.35 * width, width)
    post, b = _boxes(t, y, centers + 1.35 * width, width)
    minimum = max(1, int(0.55 * width / curve.cadence))
    valid = (n >= minimum) & (a >= minimum) & (b >= minimum)
    return 0.5 * (pre + post) - values, valid


def diagnostics(curve, period: float, epoch: float, duration: float, *, details=False):
    """Estimate red noise from matching off-event filters, bounded below by the white noise floor."""
    t, y = curve.time, curve.flux
    start, stop = int(np.ceil((t[0] - epoch) / period)), int(np.floor((t[-1] - epoch) / period))
    numbers = np.arange(start, stop + 1)
    centers = epoch + numbers * period
    d, ok = _events(curve, centers, duration)
    controls = np.arange(t[0], t[-1], 0.73 * duration)
    masked = np.abs(phase(controls, period, epoch)) > min(2.4 * duration, 0.33 * period)
    control, valid = _events(curve, controls[masked], duration)
    noise = max(scatter(y), float(np.median(curve.error))) * np.sqrt(1.5 / max(1, duration / curve.cadence))
    if valid.sum() > 15:
        noise = max(noise, scatter(control[valid]))
    if not np.isfinite(noise) or noise <= 0:
        raise ValueError("Undefined noise")
    depths = d[ok]
    n = len(depths)
    depth = float(depths.mean()) if n else 0
    err = float(noise / np.sqrt(max(n, 1)))
    positive = np.maximum(0, depths)
    parity = numbers[ok] % 2 == 0
    alternating = None
    if 0 < parity.sum() < n:
        diff = depths[parity].mean() - depths[~parity].mean()
        alternating = float(abs(diff) / (noise * np.sqrt(1 / parity.sum() + 1 / (~parity).sum())))
    secondary, good = _events(curve, centers + period * 0.5, duration)
    sec_snr = float(secondary[good].mean() * np.sqrt(good.sum()) / noise) if good.sum() else None
    stats = {
        "period": float(period),
        "epoch": float(epoch),
        "duration": float(duration),
        "n": n,
        "depth_ppm": depth * 1e6,
        "err_ppm": err * 1e6,
        "snr": depth / err,
        "odd_even_sigma": alternating,
        "secondary_snr": sec_snr,
        "duty": float(duration / period),
        "largest_share": float(positive.max() / positive.sum()) if positive.sum() else 1.0,
        "positive": int(np.sum(depths > 0)),
        "weakest_drop_snr": float((depths.sum() - depths.max()) / noise / np.sqrt(n - 1)) if n >= 2 else 0.0,
        "event_scatter": float(scatter(depths) / noise) if n > 2 else None,
    }
    if details:
        stats["events"] = [
            [float(center), float(depth * 1e6), float(noise * 1e6)]
            for center, depth in zip(centers[ok], depths, strict=True)
        ]
    return stats
