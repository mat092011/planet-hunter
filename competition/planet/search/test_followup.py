"""Synthetic tests for the substantive follow-up checks."""

import math
import unittest

import numpy as np

from competition.planet.search import photometry as ph
from competition.planet.search import physical, prospect, residual, retrospect, rotation, transit_fit


def synthetic(period=3.31):
    t = np.arange(102, 131, 1 / 144)
    width = 0.1
    shape = transit_fit.trapezoid(ph.phase(t, period, 104.0), width, 0.2, 1 / 144)
    # A sloping continuum and a uniform depth test the linear filter independently of clipping.
    loss = 1000 * shape + 20 * (t - 102)
    fit = {"period": period, "epoch": 104.0, "duration": width, "ingress_fraction": 0.2}
    return t, fit, loss


class TestFollowup(unittest.TestCase):
    def test_linear_response(self):
        t, f, y = synthetic()
        ev = rotation.contrast(t, f)
        self.assertGreater(len(ev), 6)
        np.testing.assert_allclose(rotation.depths(y, ev), 1000, rtol=1e-8)
        phase = rotation.contrast(t, f, 0.5)
        np.testing.assert_allclose(rotation.depths(y, phase), 0, atol=1e-8)

    def test_leakage_bounds(self):
        t, f, _ = synthetic()
        ev = rotation.contrast(t, f)
        w = 2 * np.pi * t / 9.12
        limit = rotation.projected(t, ev, [9.12])[0]
        self.assertGreater(limit, 0)
        self.assertLess(limit, 0.01)
        values = [np.mean(rotation.depths(np.cos(w + x), ev)) for x in np.linspace(0, 2 * np.pi, 80)]
        self.assertLessEqual(max(values), limit + 1e-12)
        self.assertGreater(max(values), limit * 0.99)

    def test_rotation(self):
        t, f, y = synthetic()
        loss = y + 13000 * np.sin(t * 2 * np.pi / 9.125)
        r = rotation.assess({"time": t, "sap": 1 - loss * 1e-6}, f, 42)
        self.assertAlmostEqual(r["rotation"]["rotation_days"], 9.125, delta=0.2)
        self.assertAlmostEqual(r["after_rotation_ppm"], 1000, delta=15)
        with self.assertRaises(ValueError):
            rotation.aggregate([r, r])

    def test_physical_recovery(self):
        t, f, _ = synthetic()
        star = [1.0, 0.05, 1.0, 0.05]
        pars = physical.parameters(104.0, 3.31, 0.016, 0.44, physical.separation(3.31, 1, 1))
        flux = physical.batman.TransitModel(pars, t, supersample_factor=5, exp_time=1 / 144).light_curve(pars)
        rng = np.random.default_rng(609)
        events = list(physical.windows({"time": t, "flux": flux + rng.normal(0, 65e-6, len(t))}, 12, f))
        fit = physical.Transit(events, f, star)
        result, _ = fit.fit()
        self.assertAlmostEqual(result["period"], 3.31, delta=0.002)
        self.assertAlmostEqual(result["k"], 0.016, delta=0.0015)
        self.assertTrue(result["converged"])
        self.assertGreater(result["chi2_improvement"], 50)
        with self.assertRaises(ValueError):
            physical.Transit(events + events, f, star)

    def test_masks_and_recovery(self):
        t, fit, y = synthetic(2.093)
        hidden = {"period": 1.47, "epoch": 101.94, "duration": 0.073, "epoch_error": 0, "period_error": 0}
        keep = residual.remove_events(t, [hidden], 1 / 144)
        self.assertFalse(keep.all())
        rng = np.random.default_rng(13)
        raw = {
            "time": t,
            "flux": 1 - y * 1e-6 - (~keep) * 0.01 + rng.normal(0, 0.00025, len(t)),
            "err": np.full(len(t), 0.00025),
        }
        c, lost = residual.trimmed(raw, [hidden])
        self.assertTrue(0 < lost < 0.25)
        self.assertTrue(np.all(keep[np.searchsorted(t, c.time)]))
        result = residual.find([c], 1, [hidden])
        peak = result["peaks"][0]
        self.assertAlmostEqual(peak["period"], fit["period"], delta=0.006)
        self.assertGreater(peak["snr"], 5)
        self.assertEqual(len(peak["vector"]), 40)
        self.assertFalse(peak["masked_alias"])
        self.assertTrue(residual.near_masked(2 * hidden["period"], [hidden]))

    def test_reserved_scope(self):
        with self.assertRaises(ValueError):
            residual.task({"held": [1, 2], "discovery": [2, 3]}, {})

    def test_rank_stability(self):
        rows = [{"tic": i, "survey": "a"} for i in [3, 2, 7]]
        ranks = prospect.assign(rows, {"e3s3217": [1.25, 1.25, 1.875], "base": [4, 3, 2]})
        self.assertEqual([r["tic"] for r in ranks], [7, 2, 3])
        self.assertEqual(ranks[0]["ranks"]["base"], 3)
        with self.assertRaises(ValueError):
            prospect.unique(rows + rows)
        with self.assertRaises(ValueError):
            prospect.assign(rows, {"e3s3217": [1]})

    def test_no_double_count(self):
        events = [{"depth": a, "floor": 1, "cycle": j} for j, a in enumerate((5, 7, 9))]
        r = {"bands": {k: {"events": events} for k in ("flux", "small", "large")}}
        stats = retrospect.combine([r])
        self.assertAlmostEqual(stats["flux"]["depth"], 7)
        self.assertAlmostEqual(stats["flux"]["error"], 2 / math.sqrt(3))
        with self.assertRaises(ValueError):
            retrospect.combine([r, r])
