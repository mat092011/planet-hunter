"""Invert transit depth and stellar RV semi-amplitude for a circular, edge-on orbit.

Assume a dark planet, a uniform stellar disk, no dilution and negligible planet mass.
Equations adapted from https://exoplanetarchive.ipac.caltech.edu/docs/poet_calculations.html
"""

import math

# IAU 2015 Resolution B3 nominal SI values, using Earth's equatorial radius.
# https://doi.org/10.3847/0004-6256/152/2/41
SOLAR_RADIUS = 6.957e8
EARTH_RADIUS = 6.3781e6
SOLAR_GM = 1.3271244e20
EARTH_GM = 3.986004e14
SIGMA_LIMIT = 3


def _measurement(value: float, error: float) -> tuple[float, float]:
    if not math.isfinite(value) or value <= 0 or not math.isfinite(error) or error < 0:
        raise ValueError("Supply a finite positive measurement and a finite nonnegative uncertainty.")
    return value, error / value


def _convert(observation, factors: dict[str, float]) -> tuple[float, float]:
    """Return the scaled value and fractional uncertainty."""
    value, error, unit = observation
    if unit not in factors:
        raise ValueError(f"Unknown unit {unit!r}. Expected one of {tuple(factors)}.")
    value, fractional_error = _measurement(value, error)
    return value * factors[unit], fractional_error


def _estimate(value: float, fractional_error: float, claim) -> dict:
    sigma = value * fractional_error
    flag = "unknown"
    if claim is not None:
        reported, error = claim
        _measurement(reported, error)
        limit = SIGMA_LIMIT * math.hypot(sigma, error)
        flag = "inconsistent" if abs(value - reported) > limit else "consistent"
    return {"value": value, "sigma": sigma, "flag": flag}


def solve(host, period, depth, rv, claims: dict) -> dict:
    """Return Earth-unit estimates and compare independent claims using first-order Gaussian errors.

    The host supplies solar mass and radius, each followed by its error. Other observations
    supply value, error and unit. None means unavailable. Claims pair a value with its error.
    """
    result = {key: {"value": None, "sigma": None, "flag": "unknown"} for key in ("radius", "mass")}
    if host is None:
        return result
    stellar_mass, mass_error, stellar_radius, radius_error = host
    if depth is not None:
        radius, radius_fraction = _measurement(stellar_radius, radius_error)
        drop, depth_fraction = _convert(depth, {"ppm": 1e-6, "%": 0.01, "fraction": 1})
        if drop >= 1:
            raise ValueError("Transit depth must be less than the entire stellar flux.")
        size = radius * SOLAR_RADIUS * math.sqrt(drop) / EARTH_RADIUS
        result["radius"] = _estimate(size, math.hypot(radius_fraction, depth_fraction / 2), claims.get("radius"))
    if period is not None and rv is not None:
        mass, mass_fraction = _measurement(stellar_mass, mass_error)
        seconds, period_fraction = _convert(period, {"d": 86400, "h": 3600})
        speed, speed_fraction = _convert(rv, {"m/s": 1, "km/s": 1000})
        # Working with GM avoids introducing a separate uncertainty in G.
        planet_gm = speed * math.cbrt(seconds * (mass * SOLAR_GM) ** 2 / math.tau)
        fraction = math.hypot(speed_fraction, period_fraction / 3, 2 * mass_fraction / 3)
        result["mass"] = _estimate(planet_gm / EARTH_GM, fraction, claims.get("mass"))
    return result
