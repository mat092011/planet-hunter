"""Numerical checks of Planet Hunter's fixed calculator."""

import math

import pytest

from competition.planet.physics import solve

pytestmark = pytest.mark.cpu

SUN = (1, 0.03, 1, 0.02)
YEAR = (365.25, 0.01, "d")
TRANSIT = (84.05, 0.9, "ppm")
WOBBLE = (0.08946, 0.001, "m/s")


def test_earth_analog():
    claims = {"radius": [1, 0.03], "mass": [2, 0.02]}
    result = solve(SUN, YEAR, TRANSIT, WOBBLE, claims)
    for key in ("mass", "radius"):
        assert result[key]["value"] == pytest.approx(1, rel=0.001)
    assert result["radius"]["flag"] == "consistent"
    assert result["mass"]["flag"] == "inconsistent"


def test_kepler_orbit_and_uncertainties():
    # Construct K from the orbital speed and barycentric mass ratio at a fixed separation.
    separation = 1.8e10
    star_gm = 0.65 * 1.3271244e20
    speed = math.sqrt(star_gm / separation)
    days = math.tau * separation / speed / 86400
    amplitude = speed * 7 * 3.986004e14 / star_gm
    host = [0.65, 0.0195, 0.5, 0.02]
    period = [days, days * 0.09, "d"]
    rv = [amplitude, amplitude * 0.01, "m/s"]
    result = solve(host, period, [0.25, 0.015, "%"], rv, {})
    assert result["mass"]["value"] == pytest.approx(7)
    assert result["mass"]["sigma"] == pytest.approx(7 * math.sqrt(0.0014))
    radius = 0.5 * 695700 * 0.05 / 6378.1
    assert result["radius"]["value"] == pytest.approx(radius)
    assert result["radius"]["sigma"] == pytest.approx(radius * 0.05)


@pytest.mark.parametrize("depth", [(100, 4, "ppm"), (0.01, 0.0004, "%")])
def test_equivalent_units(depth):
    a = solve(SUN, (4, 0.1, "d"), depth, (5, 0.3, "m/s"), {})
    b = solve(SUN, (96, 2.4, "h"), (0.0001, 4e-6, "fraction"), (0.005, 0.0003, "km/s"), {})
    for key in ("radius", "mass"):
        for field in ("value", "sigma"):
            assert a[key][field] == pytest.approx(b[key][field])


@pytest.mark.parametrize(
    ("host", "period", "depth", "rv", "missing"),
    [
        (None, YEAR, TRANSIT, WOBBLE, {"radius", "mass"}),
        (SUN, YEAR, None, WOBBLE, {"radius"}),
        (SUN, YEAR, TRANSIT, None, {"mass"}),
        (SUN, None, TRANSIT, WOBBLE, {"mass"}),
    ],
)
def test_missing_evidence(host, period, depth, rv, missing):
    result = solve(host, period, depth, rv, {"radius": [1, 0.1], "mass": [1, 0.1]})
    for key, row in result.items():
        if key in missing:
            assert row == {"value": None, "sigma": None, "flag": "unknown"}
        else:
            assert row["flag"] == "consistent"


def test_combined_uncertainty():
    radius = solve(SUN, None, TRANSIT, None, {})["radius"]
    for offset, expected in [(4, "consistent"), (4.5, "inconsistent")]:
        claim = [radius["value"] + offset * radius["sigma"], radius["sigma"]]
        assert solve(SUN, None, TRANSIT, None, {"radius": claim})["radius"]["flag"] == expected


def test_three_sigma_boundary_is_consistent():
    host = [1, 0, 1, 0]
    depth = [1, 0, "%"]
    radius = solve(host, None, depth, None, {})["radius"]["value"]
    claim = {"radius": [radius + 3, 1]}
    assert solve(host, None, depth, None, claim)["radius"]["flag"] == "consistent"


@pytest.mark.parametrize("depth", [(1, 0, "fraction"), (5, -1, "ppm"), (math.nan, 0, "%"), (1, 0, "ppt")])
def test_invalid_depth(depth):
    with pytest.raises(ValueError):
        solve(SUN, YEAR, depth, WOBBLE, {})
