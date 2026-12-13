"""Independent finite-exposure injections and null checks for targeted fits."""

import json
import unittest

import numpy as np

from competition.planet.search import photometry as ph
from competition.planet.search.transit_fit import assess, trapezoid

PERIOD, EPOCH, DURATION = 2.003, 5.2, 0.116


def _inject(dt, duration, ingress, exposure):
    offsets = (np.arange(201) - 100) / 201
    x = abs(dt[:, None] + exposure * offsets)
    return np.clip((duration / 2 - x) / (duration * ingress), 0, 1).mean(axis=1)


def _disk(dt, exposure):
    """Numerically integrate circular disk overlap independently of the fitted trapezoid."""
    separation, impact, ratio = 6.686, 0.41, 0.074
    phase = 2 * np.pi * (dt[:, None] + np.arange(-20, 21) * exposure / 41) / PERIOD
    z = np.sqrt(impact**2 + (separation**2 - impact**2) * np.sin(phase) ** 2)
    z[np.cos(phase) <= 0] = np.inf
    area = np.where(z <= 1 - ratio, ratio**2, 0.0)
    boundary = (z > 1 - ratio) & (z < 1 + ratio)
    s = z[boundary]
    x = (s**2 + 1 - ratio**2) / (2 * s)
    area[boundary] = (np.arccos(x) + ratio**2 * np.arccos((s - x) / ratio) - s * np.sqrt(1 - x**2)) / np.pi
    return area.mean(axis=1)


def _series(kind="transit"):
    rng = np.random.default_rng(9426)
    result = []
    for i, step in enumerate([0.02043, 0.007]):
        t = np.arange(60 * i, 60 * i + 21, step)
        x = ph.phase(t, PERIOD, EPOCH)
        y = 1 + 0.00005 * (t - t[0]) + rng.normal(0, 0.0002, size=len(x))
        if kind == "disk":
            y -= _disk(x, step)
        elif kind == "smooth":
            y -= 0.018 * np.cos(4 * np.pi * x / PERIOD)
        elif kind != "absent" or not i:
            depth = 0.006
            if kind == "scattered":
                depth += 0.003 * (-1.0) ** np.rint((t - EPOCH) / PERIOD)
            y -= depth * _inject(x, DURATION, 0.16, step)
        raw = {"time": t, "flux": y, "err": np.full_like(t, 0.0002)}
        meta = {"tic": 111, "sector": i + 1, "exposure_days": step}
        result.append(("check" if i else "search", meta, raw, ph.flatten(t, y, raw["err"])))
    return result


class TestTransitFit(unittest.TestCase):
    def test_uniform_disk(self):
        r = assess(_series("disk"), PERIOD, EPOCH, 0.088, 1, 1, mass_error=0.1, radius_error=0.1)
        self.assertAlmostEqual(r["geometry"]["radius_ratio"], 0.074, delta=0.001)
        self.assertAlmostEqual(r["fit"]["period"], PERIOD, delta=0.00006)
        self.assertAlmostEqual(r["fit"]["duration"], 0.095, delta=0.005)
        self.assertGreater(r["comparison"]["gain_harmonic"], 0)

    def test_integrated_profile(self):
        for ingress in [0.02, 0.25, 0.5]:
            with self.subTest(ingress=ingress):
                x = np.arange(-0.2, 0.2, 0.0001)
                model = trapezoid(x, DURATION, ingress, 0.02043)
                np.testing.assert_allclose(model, _inject(x, DURATION, ingress, 0.02043), atol=4e-5)
                self.assertAlmostEqual(np.sum(model) * 0.0001, (1 - ingress) * DURATION)

    def test_recover_period_and_duration(self):
        r = assess(_series()[::-1], PERIOD + 0.0003, EPOCH + 0.004, 0.10, 1, 1, mass_error=0.1, radius_error=0.1)
        json.dumps(r, allow_nan=False)
        fit = r["fit"]
        self.assertAlmostEqual(fit["duration"], DURATION, delta=0.003)
        self.assertAlmostEqual(fit["ingress_fraction"], 0.16, delta=0.02)
        self.assertAlmostEqual(fit["period"], PERIOD, delta=0.00005)
        self.assertAlmostEqual(fit["epoch"], EPOCH, delta=0.001)
        self.assertAlmostEqual(fit["depth_ppm"], 6000, delta=120)
        for key in ["period", "epoch", "duration", "depth_ppm", "ingress_fraction"]:
            self.assertGreater(fit[key + "_err"], 0)
        self.assertEqual(r["comparison"]["holdout"], "check")
        self.assertGreater(r["comparison"]["gain_flat"], 0)
        self.assertGreater(r["comparison"]["gain_harmonic"], 0)
        self.assertEqual(r["recurrence"]["n"], r["recurrence"]["positive"])
        self.assertGreaterEqual(r["recurrence"]["n"], 19)
        self.assertEqual(len(r["sectors"]), 2)
        g = r["geometry"]
        self.assertAlmostEqual(g["radius_earth"], 8.45, delta=0.15)
        self.assertAlmostEqual(g["a_over_r"], 6.7, delta=0.1)
        self.assertTrue(g["radius_bounds_earth"][0] < g["radius_earth"] < g["radius_bounds_earth"][1])
        self.assertTrue(g["central_bounds_hours"][0] < g["central_hours"] < g["central_bounds_hours"][1])

    def test_scatter_and_missing_host(self):
        clean = assess(_series(), PERIOD, EPOCH, DURATION, None, None)
        noisy = assess(_series("scattered"), PERIOD, EPOCH, DURATION, None, None)
        self.assertIsNone(noisy["geometry"]["radius_earth"])
        self.assertIsNone(noisy["geometry"]["central_hours"])
        self.assertGreater(noisy["recurrence"]["err_ppm"], 4 * clean["recurrence"]["err_ppm"])
        self.assertGreater(noisy["fit"]["depth_ppm_err"], 4 * clean["fit"]["depth_ppm_err"])

    def test_smooth_alternative_and_missing_repeat(self):
        smooth = assess(_series("smooth"), PERIOD, EPOCH, DURATION, None, None)
        self.assertLess(smooth["comparison"]["gain_harmonic"], 0)
        absent = assess(_series("absent"), PERIOD, EPOCH, DURATION, 1, 1)
        present = assess(_series(), PERIOD, EPOCH, DURATION, 1, 1)
        self.assertLess(absent["comparison"]["gain_flat"], 0)
        self.assertEqual(absent["comparison"]["trained"], present["comparison"]["trained"])

    def test_isolated_outlier_is_not_recurrent(self):
        rows = _series()
        for _, _, raw, _ in rows:
            raw["flux"][:] = 1
        raw = rows[0][2]
        raw["flux"][np.argmin(abs(raw["time"] - EPOCH))] = 0.96
        r = assess(rows, PERIOD, EPOCH, DURATION, 1, 1)
        self.assertLessEqual(r["recurrence"]["positive"], 1)
        self.assertAlmostEqual(r["recurrence"]["without_deepest_ppm"], 0)
        self.assertIsNone(r["comparison"]["gain_flat"])

    def test_single_sector_and_incompatible_geometry(self):
        result = assess(_series()[:1], PERIOD, EPOCH, DURATION, 1, 0.5, mass_error=0.02, radius_error=0.01)
        self.assertEqual(result["comparison"]["holdout"], "alternating_events")
        self.assertIn("longer_than_circular_envelope", result["warnings"])
        close = assess(_series(), PERIOD, EPOCH, DURATION, 1, 10)
        self.assertIn("no_detached_circular_orbit", close["warnings"])
        self.assertIsNone(close["geometry"]["central_hours"])

    def test_invalid_or_duplicate_data(self):
        rows = _series()
        with self.assertRaises(ValueError):
            assess(rows, PERIOD, EPOCH, 0, None, None)
        with self.assertRaises(ValueError):
            assess([rows[0], rows[0]], PERIOD, EPOCH, DURATION, 1, 1)
        with self.assertRaises(ValueError):
            assess([], PERIOD, EPOCH, DURATION, 1, 1)

    def test_external_epoch_and_grazing_envelope(self):
        epoch = EPOCH - 1500 * PERIOD
        fit = assess(_series(), PERIOD, epoch, DURATION, 1, 2.4, mass_error=0, radius_error=0)
        p, g = fit["fit"], fit["geometry"]
        self.assertGreater(p["epoch_err"], 10 * p["pivot_epoch_err"])
        self.assertLess(abs(ph.phase(p["pivot_epoch"], PERIOD, EPOCH)), 0.001)
        self.assertLess(g["shortest_full_hours"], g["central_hours"])
        self.assertLess(g["shortest_full_bounds_hours"][0], g["shortest_full_hours"])
        self.assertIn("shorter_than_full_circular_envelope", fit["warnings"])

    def test_missing_check_cannot_be_substituted(self):
        series = _series()
        raw = series[1][2]
        raw["err"][:] = np.nan
        r = assess(series, PERIOD, EPOCH, DURATION, 1, 1)
        self.assertIsNone(r["comparison"]["holdout"])
        self.assertIn("insufficient_holdout", r["warnings"])

    def test_mixed_targets(self):
        series = _series()
        series[1][1]["tic"] = 222
        with self.assertRaises(ValueError):
            assess(series, PERIOD, EPOCH, DURATION, 1, 1)
