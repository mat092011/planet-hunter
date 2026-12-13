"""Event-level TESS difference photometry and approximate source localization."""

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.optimize import least_squares


@dataclass(frozen=True)
class Event:
    center: float
    n: int
    outside: np.ndarray
    drop: np.ndarray
    variance: np.ndarray


def measure_events(time, flux, error, period, epoch, duration, cadence):
    """Match the inner 80% of each dip to two flanks with at least half the expected coverage."""
    flimit = min(1.7 * duration, 0.4 * period)
    if not 0 < duration <= period * 0.25 or not np.isfinite(epoch) or not np.isfinite(period):
        raise ValueError("Require finite epoch, positive period and 0 < duration <= period / 4.")
    if not (np.all(np.isfinite(time)) and np.all(np.diff(time) > 0) and np.isfinite(cadence) and cadence > 0):
        raise ValueError("Provide good cadences only, in strictly increasing time order.")
    if not time.size:
        return [], 0
    first = int(np.ceil((time[0] - epoch) / period))
    last = int(np.floor((time[-1] - epoch) / period))
    events = []
    min_inner = max(3, 0.4 * duration / cadence)
    min_outer = max(3, 0.5 * (flimit - 0.7 * duration) / cadence)
    for cycle in range(first, last + 1):
        center = epoch + cycle * period
        windows = time.searchsorted(
            center + np.array([-flimit, -0.7 * duration, -0.4 * duration, 0.4 * duration, 0.7 * duration, flimit])
        )
        pre, during, post = (slice(a, b) for a, b in windows.reshape(3, 2))
        if time[during].size < min_inner or min(time[pre].size, time[post].size) < min_outer:
            continue
        # Interpolate to the mean observed transit time, allowing asymmetric gaps in the flanks.
        a = (time[during].mean() - time[pre].mean()) / (time[post].mean() - time[pre].mean())
        outside = (1 - a) * flux[pre].mean(0) + a * flux[post].mean(0)
        drop = outside - flux[during].mean(0)
        var = sum(
            (weight / time[window].size) ** 2 * (error[window] ** 2).sum(0)
            for weight, window in ((1 - a, pre), (a, post), (1, during))
        )
        events.append(Event(center, int(time[during].size), outside, drop, var))
    return events, max(0, last - first + 1)


def _depth(events, aperture):
    """Raw aperture depth and uncertainty, keeping the larger of empirical and white errors."""
    level = np.array([event.outside[aperture].sum() for event in events])
    if not np.all(np.isfinite(level) & (level > 0)):
        return {"depth_ppm": None, "depth_err_ppm": None, "snr": None, "n_pixels": int(aperture.sum())}, None
    depth = 1e6 * np.array([event.drop[aperture].sum() for event in events]) / level
    variance = np.array([event.variance[aperture].sum() for event in events]) / level**2
    white = 1e6 * np.sqrt(variance.sum()) / len(events)
    empirical = depth.std(ddof=1) / np.sqrt(len(events)) if len(events) > 1 else 0
    uncertainty = max(white, empirical, 1e-12)
    return {
        "depth_ppm": float(depth.mean()),
        "depth_err_ppm": float(uncertainty),
        "snr": float(depth.mean() / uncertainty),
        "n_pixels": int(aperture.sum()),
    }, depth


def _fit_source(image, error, valid):
    """Estimate the dominant positive difference peak with a Gaussian on a flat local sky."""
    row, col = np.indices(image.shape, dtype=float)
    y, x = row[valid], col[valid]
    diff, err = image[valid], error[valid]
    # A matched filter supplies the starting position without locking the fit to the target.
    centered = diff - np.median(diff)
    weights = np.zeros_like(image)
    weights[valid] = centered / err**2
    info = np.zeros_like(image)
    info[valid] = 1 / err**2
    score = gaussian_filter(weights, 0.85, mode="constant") / np.sqrt(
        np.maximum(gaussian_filter(info, 0.85 / np.sqrt(2), mode="constant"), 1e-30)
    )
    j, i = np.unravel_index(np.argmax(np.where(valid, score, -np.inf)), valid.shape)
    if np.max(centered) <= 0 or score[j, i] <= 0:
        return None

    def residual(params):
        px, py, amplitude, width, sky = params
        template = np.exp(-0.5 * ((x - px) ** 2 + (y - py) ** 2) / width**2)
        return (sky + amplitude * template - diff) / err

    fit = least_squares(
        residual,
        x0=[float(i), float(j), np.max(centered), 0.85, np.median(diff)],
        bounds=([-0.5, -0.5, 0.0, 0.45, -np.inf], [image.shape[1] - 0.5, image.shape[0] - 0.5, np.inf, 1.65, np.inf]),
        max_nfev=100,
    )
    if not fit.success or np.linalg.matrix_rank(fit.jac) < 5:
        return None
    covariance = np.linalg.pinv(fit.jac.T @ fit.jac)
    model_chi = 2 * fit.cost
    null_chi = np.sum(((diff - np.average(diff, weights=1 / err**2)) / err) ** 2)
    reduction = 1 - model_chi / max(null_chi, 1e-30)
    return fit.x[:2], covariance[:2, :2], float(fit.x[3]), float(reduction)


def _matrix(values, valid):
    return np.where(valid, values.round(5), None).tolist()


def localize(events, expected, target, optimal, valid):
    """Report source consistency and aperture sensitivities, with no planet interpretation."""
    report = {
        "status": "inconclusive",
        "flags": [],
        "n_events": len(events),
        "n_expected": expected,
        "depth_ppm": None,
        "depth_err_ppm": None,
        "offset_px": None,
        "offset_err_px": None,
        "target_px": list(map(float, target)),
        "source_px": None,
        "apertures": {},
        "events": [],
        "optimal_mask": optimal.astype(int).tolist(),
    }
    flags = report["flags"]
    if len(events) < 3:
        flags.append("few_events")
    if not events:
        return report
    if not np.all(valid[optimal]) or not np.any(optimal):
        flags.append("incomplete_aperture")
        return report
    y, x = np.indices(valid.shape)
    distance = np.hypot(x - target[0], y - target[1])
    apertures = report["apertures"]
    apertures["spoc"], depths = _depth(events, optimal)
    apertures["core"], core_depths = _depth(events, valid & (distance <= 1.35))
    apertures["wide"], _ = _depth(events, valid & (distance <= 2.8))
    if depths is None:
        flags.append("invalid_flux")
        return report
    report["depth_ppm"] = apertures["spoc"]["depth_ppm"]
    report["depth_err_ppm"] = apertures["spoc"]["depth_err_ppm"]
    if apertures["spoc"]["snr"] < 5:
        flags.append("weak_dip")
    if np.mean(depths > 0) < 0.7:
        flags.append("inconsistent_events")
    if core_depths is None or apertures["core"]["snr"] < 3:
        flags.append("weak_core")
    elif len(events) > 1:
        delta = depths - core_depths
        if delta.mean() > max(0.25 * depths.mean(), 3 * delta.std(ddof=1) / np.sqrt(len(events))):
            flags.append("shallower_core")
    report["events"] = [
        {"btjd": event.center, "n": event.n, "depth_ppm": float(depth)}
        for event, depth in zip(events, depths, strict=True)
    ]
    n = len(events)
    stack = np.stack([e.drop for e in events])
    image = stack.mean(0)
    outside = np.mean([e.outside for e in events], axis=0)
    variance = np.sum([e.variance for e in events], axis=0) / n**2
    if n > 1:
        variance = np.maximum(variance, stack.var(axis=0, ddof=1) / n)
    good = valid & np.isfinite(image) & np.isfinite(variance) & (variance > 0)
    report["difference"] = _matrix(image, good)
    report["out_of_transit"] = _matrix(outside, good)
    uncertainty = np.sqrt(variance)
    report["difference_err"] = _matrix(uncertainty, good)
    fit = _fit_source(image, uncertainty, good) if good.sum() >= 16 else None
    if fit is None:
        flags.append("no_fit")
        return report
    source, covariance, width, reduction = fit
    if n >= 3:
        # A single bad event or a switch to a different peak must widen the reported uncertainty.
        samples = [_fit_source((n * image - drop) / (n - 1), uncertainty, good) for drop in stack]
        if all(sample is not None for sample in samples):
            jack = np.stack([sample[0] for sample in samples])
            clustered = np.cov(jack.T, bias=True) * (n - 1)
            covariance = covariance + clustered
        else:
            flags.append("unstable_fit")
    offset = float(np.linalg.norm(source - target))
    # A screening floor covers some model mismatch. This is not a calibrated astrometric error.
    err_px = float(np.sqrt(max(np.linalg.eigvalsh(covariance)[-1], 0) + 0.15**2))
    report.update(
        source_px=source.tolist(), offset_px=offset, offset_err_px=err_px, width_px=width, fit_fraction=reduction
    )
    apertures["source"], _ = _depth(events, good & (np.hypot(x - source[0], y - source[1]) <= 1.35))
    if reduction < 0.25 or width < 0.47 or width > 1.6:
        flags.append("poor_shape")
    if min(*source, *(np.array(valid.shape[::-1]) - 1 - source)) < 0.8:
        flags.append("edge_peak")
    if np.min(np.hypot(x - source[0], y - source[1])[optimal]) > 2.2:
        flags.append("distant_peak")
    if err_px > 0.45:
        flags.append("uncertain_location")
    if not set(flags) - {"weak_core", "shallower_core"}:
        if offset > max(0.75, 3 * err_px):
            report["status"] = "offset"
        elif offset < 0.5 and err_px < 0.3 and not flags:
            report["status"] = "consistent"
        else:
            flags.append("ambiguous_location")
    return report
