"""Conditional local transit fits on quality-masked mission photometry.

All times are in days. An empirical shape and a circular geometry check can
prioritize follow-up. Neither distinguishes all blends and eclipsing binaries.
"""

from dataclasses import dataclass
from math import asin, pi, sqrt

import numpy as np
from scipy.optimize import least_squares

from competition.planet.physics import EARTH_RADIUS, SOLAR_GM, SOLAR_RADIUS
from competition.planet.search import photometry as ph


def trapezoid(dt, duration, ingress_fraction, exposure):
    """Average a unit-depth trapezoid over each centered rectangular exposure."""
    ramp = duration * ingress_fraction

    def area(x):
        u = np.clip(x + duration / 2, 0, duration)
        return (u**2 - np.maximum(0, u - ramp) ** 2 - np.maximum(0, u - duration + ramp) ** 2) / (2 * ramp)

    return (area(dt + exposure / 2) - area(dt - exposure / 2)) / exposure


@dataclass(frozen=True)
class _Event:
    group: str
    sector: int
    cycle: int
    exposure: float
    dt: np.ndarray
    deficit: np.ndarray
    error: np.ndarray


def _events(series, period, epoch, duration):
    events = []
    end = -np.inf
    if len({m["tic"] for _, m, _, _ in series if m.get("tic") is not None}) > 1:
        raise ValueError("Mixed targets")
    for group, meta, raw, curve in sorted(series, key=lambda row: row[3].time[0]):
        exposure = float(meta.get("exposure_days", curve.cadence))
        t, f, e = (np.asarray(raw[key], dtype=float) for key in ("time", "flux", "err"))
        keep = np.isfinite(t) & np.isfinite(f) & np.isfinite(e) & (f > 0) & (e > 0)
        t, f, e = t[keep], f[keep], e[keep]
        if len(t) < 6:
            continue
        if not (0 < exposure < period) or t[0] <= end or np.any(np.diff(t) <= 0):
            raise ValueError("Invalid exposure, overlapping or unordered observations")
        end = t[-1]
        noise = ph.scatter(np.diff(f)) / sqrt(2)
        cycles = np.rint((t - epoch) / period).astype(int)
        delta = (t - epoch) - cycles * period
        ix = np.flatnonzero(abs(delta) < min(3 * duration, 0.46 * period))
        for idx in np.split(ix, np.flatnonzero(np.diff(cycles[ix])) + 1):
            x = delta[idx]
            if (
                np.sum(x < -1.25 * duration) < 2
                or np.sum(x > 1.25 * duration) < 2
                or not np.any(abs(x) < 0.55 * duration)
            ):
                continue
            level = np.median(f[idx[abs(x) > 1.25 * duration]])
            deficit = (1 - f[idx] / level) * 1e6
            sigma = np.maximum(e[idx], noise) / level * 1e6
            events.append(_Event(group, int(meta["sector"]), int(cycles[idx[0]]), exposure, x, deficit, sigma))
    if len(events) < 3 or len({ev.cycle for ev in events}) != len(events):
        raise ValueError("Need at least three distinct events with baseline on both sides")
    return events


class _Profile:
    """Remove a separate offset and slope from every event by weighted projection."""

    def __init__(self, events):
        count = [len(e.dt) for e in events]
        self.event = np.repeat(np.arange(len(events)), count)
        self.cycles = np.array([e.cycle for e in events])
        self.sectors = np.unique([e.sector for e in events], return_inverse=True)[1]
        self.pivot = int(np.rint(self.cycles.mean()))
        self.span = int(np.ptp(self.cycles)) or 1
        self.phase = (self.cycles[self.event] - self.pivot) / self.span
        self.dt = np.concatenate([e.dt for e in events])
        self.exposure = np.repeat([e.exposure for e in events], count)
        self.sigma = np.concatenate([e.error for e in events])
        self.w = self.sigma**-2
        self.weight = self.sum(self.w)
        self.x = self.dt - (self.sum(self.w * self.dt) / self.weight)[self.event]
        self.spread = self.sum(self.w * self.x**2)
        self.y = self.project(np.concatenate([e.deficit for e in events]))

    def sum(self, v):
        return np.bincount(self.event, v)

    def project(self, v):
        intercept = self.sum(self.w * v) / self.weight
        slope = self.sum(self.w * v * self.x) / self.spread
        return (v - intercept[self.event] - self.x * slope[self.event]) / self.sigma

    def shape(self, params, duration):
        shift, width, ingress, _, *drift = params
        dt = self.dt - duration * (shift + (drift[0] * self.phase if drift else 0))
        return self.project(trapezoid(dt, width * duration, ingress, self.exposure))


def _soft(r):
    # Squared norm equals the soft-L1 objective with transition at 2.5 standard errors.
    return r * np.sqrt(2 / (1 + np.hypot(1, r / 2.5)))


def _limits(period, duration, drift):
    lower, upper = [-0.5, 0.45, 0.02, 0], [0.5, min(2.4, 0.36 * period / duration), 0.5, 1e6]
    if drift:
        lower.append(-1)
        upper.append(1)
    return lower, upper


def _solve(p, period, duration, *, drift):
    def residual(params):
        return _soft(p.y - params[3] * p.shape(params, duration))

    lower, upper = _limits(period, duration, drift)
    fits = []
    for width, ingress in [(1.15, 0.16), (1.7, 0.42)]:
        initial = [0, min(width, upper[1]), ingress, 0]
        if drift:
            initial.append(0)
        model = p.shape(initial, duration)
        initial[3] = np.clip((p.y @ model) / max(model @ model, 1e-20), 1, 1e6)
        fits.append(least_squares(residual, initial, bounds=(lower, upper), x_scale="jac", max_nfev=80))
    return min(fits, key=lambda fit: fit.cost)


def _parameters(result, p, period, epoch, duration, warnings):
    """Compare local curvature with event-cluster sandwich errors in physical units."""
    jac = result.jac
    scale = np.linalg.norm(jac, axis=0)
    scale[scale == 0] = 1
    jac = jac / scale
    _, singular, vectors = np.linalg.svd(jac, full_matrices=False)
    keep = singular > 1e-6 * singular[0]
    inv = (vectors[keep].T / singular[keep] ** 2) @ vectors[keep]
    scores = np.stack([p.sum(column * result.fun) for column in jac.T], axis=1)

    def clustered(groups):
        influence = groups @ inv
        n = len(groups)
        return (influence.T @ influence) * n / (n - 1)

    covariance = [max(1, ph.scatter(result.fun)) ** 2 * inv, clustered(scores)]
    if p.sectors.max() >= 3:
        by_sector = np.stack([np.bincount(p.sectors, v) for v in scores.T], axis=1)
        covariance.append(clustered(by_sector))
    if not np.all(keep):
        warnings.append("degenerate_fit")
    if not result.success:
        warnings.append("fit_incomplete")
    if len(scores) < 8:
        warnings.append("few_events")

    def error(gradient):
        g = np.array(gradient) / scale
        if not result.success or np.linalg.norm(vectors[~keep] @ g) > 1e-5 * np.linalg.norm(g):
            return None
        return sqrt(max(0, max(g @ cov @ g for cov in covariance)))

    dp = duration / p.span
    shift, width, ingress, depth, drift = result.x
    params = {
        "epoch": (epoch + shift * duration - p.pivot * drift * dp, [duration, 0, 0, 0, -p.pivot * dp]),
        "duration": (width * duration, [0, duration, 0, 0, 0]),
        "ingress_fraction": (ingress, [0, 0, 1, 0, 0]),
        "depth_ppm": (depth, [0, 0, 0, 1, 0]),
        "period": (period + drift * dp, [0, 0, 0, 0, dp]),
    }
    fit = {}
    lower, upper = _limits(period, duration, True)
    tolerance = np.array([0.001, 0.001, 0.001, 0.01, 0.001])
    near = np.minimum(result.x - lower, upper - result.x) <= tolerance
    for (name, (value, gradient)), bound in zip(params.items(), near, strict=True):
        if bound:
            warnings.append(name + "_at_bound")
        fit[name] = float(value)
        fit[name + "_err"] = error(gradient)
    fit["pivot_epoch"] = float(epoch + p.pivot * period + shift * duration)
    fit["pivot_epoch_err"] = error([duration, 0, 0, 0, 0])
    if fit["epoch_err"] is not None and fit["epoch_err"] > period / 2:
        warnings.append("epoch_cycle_uncertain")
    if fit["depth_ppm_err"] is None or depth < 3 * fit["depth_ppm_err"]:
        warnings.append("poorly_constrained_depth")
    if fit["duration_err"] is None or fit["duration"] < 3 * fit["duration_err"]:
        warnings.append("poorly_constrained_duration")
    if ingress * width * duration < np.median(p.exposure):
        warnings.append("ingress_shorter_than_cadence")
    return fit


def _recurrence(p, shape, events, warnings):
    power = p.sum(shape**2)
    good = power > 1e-14
    if not good.all():
        warnings.append("event_outside_fitted_profile")
    depths = p.sum(shape * p.y)[good] / power[good]
    variances = 1 / power[good]

    def summary(mask):
        d = depths[mask]
        n = len(d)
        if not n:
            return {"n": 0, "positive": 0, "depth_ppm": None, "err_ppm": None, "without_deepest_ppm": None}
        white = np.sqrt(np.sum(variances[mask])) / n
        empirical = np.std(d, ddof=1) / sqrt(n) if n > 1 else 0
        return {
            "n": n,
            "positive": int(np.sum(d > 0)),
            "depth_ppm": float(np.mean(d)),
            "err_ppm": float(max(white, empirical)),
            "without_deepest_ppm": float((d.sum() - d.max()) / (n - 1)) if n > 1 else None,
        }

    labels = [(e.group, e.sector) for e in events]
    sectors = [
        {"group": key[0], "sector": key[1], **summary(np.array([label == key for label in labels])[good])}
        for key in dict.fromkeys(labels)
    ]
    return summary(slice(None)), sectors


def _harmonics(p, period):
    terms = []
    for order in (1, 2):
        theta = 2 * pi * order * p.dt / period
        attenuation = np.sinc(order * p.exposure / period)
        terms.extend(p.project(attenuation * f(theta)) for f in (np.sin, np.cos))
    return np.column_stack(terms)


def _comparison(events, period, epoch, duration, warnings, *, requested_check):
    if requested_check:
        train = [e for e in events if e.group == "search"]
        test = [e for e in events if e.group == "check"]
        holdout = "check"
    else:
        train, test = events[::2], events[1::2]
        holdout = "alternating_events"
    missing = {"holdout": None, "gain_flat": None, "gain_harmonic": None, "trained": None}
    if len(train) < 3 or len(test) < 2:
        warnings.append("insufficient_holdout")
        return missing
    a, b = _Profile(train), _Profile(test)
    result = _solve(a, period, duration, drift=False)
    design = _harmonics(a, period)
    coeff, _, rank, _ = np.linalg.lstsq(design, a.y, rcond=1e-10)
    smooth = least_squares(lambda x: _soft(a.y - design @ x), coeff, x_scale="jac")
    if rank < 4 or not smooth.success or not result.success:
        warnings.append("holdout_fit_incomplete")
        return missing
    shift, width, ingress, depth = map(float, result.x)
    loss = b.sum(_soft(b.y - depth * b.shape(result.x, duration)) ** 2)
    flat = b.sum(_soft(b.y) ** 2)
    harmonic = b.sum(_soft(b.y - _harmonics(b, period) @ smooth.x) ** 2)

    def gain(other):
        return float(1 - loss.sum() / other.sum()) if other.sum() > 0 else None

    if loss.sum() >= flat.sum():
        warnings.append("flat_as_good_on_holdout")
    if loss.sum() >= harmonic.sum():
        warnings.append("smooth_as_good_on_holdout")
    return {
        "holdout": holdout,
        "n_train": len(train),
        "n_test": len(test),
        "trained": {
            "period": float(period),
            "epoch": float(epoch + shift * duration),
            "duration": float(width * duration),
            "ingress_fraction": ingress,
            "depth_ppm": depth,
        },
        "gain_flat": gain(flat),
        "gain_harmonic": gain(harmonic),
        "wins_flat": int(np.sum(loss < flat)),
        "wins_harmonic": int(np.sum(loss < harmonic)),
    }


def _geometry(fit, mass, radius, mass_error, radius_error, warnings):
    period = fit["period"]
    depth = fit["depth_ppm"]
    ratio = sqrt(depth / 1e6)
    result = {
        "radius_ratio": ratio,
        "radius_earth": None,
        "radius_bounds_earth": None,
        "a_over_r": None,
        "a_over_r_bounds": None,
        "central_hours": None,
        "central_bounds_hours": None,
        "shortest_full_hours": None,
        "shortest_full_bounds_hours": None,
    }

    def valid(value):
        return value is not None and np.isfinite(value) and value > 0

    def bounded(value, error):
        return error is not None and 0 <= error < value

    def separation(m, r):
        return float((SOLAR_GM * m * (period * 86400 / (2 * pi)) ** 2) ** (1 / 3) / (r * SOLAR_RADIUS))

    def central(k, a):
        return 24 * period / pi * asin((1 + k) / a)

    def shortest_full(k, a):
        # At second and third contact just touching, impact parameter b = 1 - k.
        return 24 * period / pi * asin(sqrt(4 * k / (a**2 - (1 - k) ** 2)))

    if not valid(radius):
        warnings.append("missing_host_radius")
        return result
    factor = SOLAR_RADIUS / EARTH_RADIUS
    result["radius_earth"] = float(radius * ratio * factor)
    err = fit["depth_ppm_err"]
    have_bounds = bounded(radius, radius_error) and err is not None
    if have_bounds:
        k_lo, k_hi = sqrt(max(depth - err, 0) / 1e6), sqrt((depth + err) / 1e6)
        r_lo, r_hi = float(radius - radius_error), float(radius + radius_error)
        result["radius_bounds_earth"] = [r_lo * k_lo * factor, r_hi * k_hi * factor]
    if not valid(mass):
        warnings.append("missing_host_mass")
        return result
    a = separation(mass, radius)
    result["a_over_r"] = a
    if a <= 1 + ratio:
        warnings.append("no_detached_circular_orbit")
        return result
    result["central_hours"] = central(ratio, a)
    result["shortest_full_hours"] = shortest_full(ratio, a)
    if not (have_bounds and bounded(mass, mass_error)):
        warnings.append("incomplete_geometry_errors")
        return result
    a_lo, a_hi = separation(mass - mass_error, r_hi), separation(mass + mass_error, r_lo)
    result["a_over_r_bounds"] = [a_lo, a_hi]
    if a_lo <= 1 + k_hi:
        warnings.append("envelope_includes_contact")
        return result
    bounds = [central(k_lo, a_hi), central(k_hi, a_lo)]
    result["central_bounds_hours"] = bounds
    if k_hi <= 1:
        result["shortest_full_bounds_hours"] = [shortest_full(k_lo, a_hi), shortest_full(k_hi, a_lo)]
    if fit["duration_err"] is not None:
        if (fit["duration"] - fit["duration_err"]) * 24 > bounds[1]:
            warnings.append("longer_than_circular_envelope")
        if k_hi <= 1 and (fit["duration"] + fit["duration_err"]) * 24 < result["shortest_full_bounds_hours"][0]:
            warnings.append("shorter_than_full_circular_envelope")
    return result


def assess(series, period, epoch, duration, mass, radius, *, mass_error=None, radius_error=None):
    """Fit one proposed ephemeris. Supply host measurements in solar units, or None.

    series follows rediscover.collection. Times, exposures and durations are in days.
    The shape comparison is conditional on the supplied period, epoch and duration.
    Errors are local diagnostics on one alias. See TRANSIT_FIT.md for assumptions.
    """
    if not np.all(np.isfinite([period, epoch, duration])) or not 0 < duration < 0.2 * period:
        raise ValueError("Need finite ephemeris with 0 < duration < one fifth of period")
    series = list(series)
    events = _events(series, period, epoch, duration)
    warnings = []
    profile = _Profile(events)
    result = _solve(profile, period, duration, drift=True)
    fit = _parameters(result, profile, period, epoch, duration, warnings)
    recurrence, sectors = _recurrence(profile, profile.shape(result.x, duration), events, warnings)
    geometry = _geometry(fit, mass, radius, mass_error, radius_error, warnings)
    comparison = _comparison(
        events, period, epoch, duration, warnings, requested_check=any(g == "check" for g, *_ in series)
    )
    return {
        "fit": fit,
        "geometry": geometry,
        "recurrence": recurrence,
        "comparison": comparison,
        "sectors": sectors,
        "warnings": warnings,
    }
