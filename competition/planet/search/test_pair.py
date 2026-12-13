"""Independent aperture events and use of the fixed future forecast."""

import json
import unittest

import numpy as np

from competition.planet.search import pair


def visit():
    times = np.arange(0.0, 23.0, 1 / 288)
    offsets = (times - 2 + 2.5) % 5 - 2.5
    noise = np.random.default_rng(1403).normal(0, 0.00015, len(times))
    flux = 1.0 - 0.0006 * (np.abs(offsets) < 0.06) + noise
    fit = {"period": 5.0, "duration": 0.12, "epoch": 2.0, "ingress_fraction": 0.05}
    return ({"sector": 11}, {"time": times, "flux": flux}), fit


class PairTests(unittest.TestCase):
    def test_depth_and_overlap(self):
        data, fit = visit()
        measured = pair.checks([data], fit, shifts=71)
        self.assertEqual(measured["primary"]["n"], 5)
        self.assertAlmostEqual(measured["primary"]["depth_ppm"], 600, delta=75)
        self.assertLess(abs(measured["opposite"]["depth_ppm"]), 60)
        self.assertEqual(pair.decision(measured, 590), "repeated")
        self.assertEqual(pair.decision(measured, 200), "inconclusive")
        with self.assertRaises(ValueError):
            pair.rows([data, data], "flux", fit)

    def test_coverage_and_dilution(self):
        self.assertEqual(pair.decision({}, 600), "insufficient")
        self.assertEqual(pair.decision({"primary": {"n": 1}}, 600), "insufficient")
        records = [{"loss": np.array([3.0, 14.0]), "noise": 8}]
        scaled = pair.events_for_host(records, 0.5)
        np.testing.assert_array_equal(scaled[0]["loss"], [6, 28])
        self.assertEqual(scaled[0]["noise"], 16)
        with self.assertRaises(ValueError):
            pair.events_for_host(records, 1.1)

    def test_forecast(self):
        plan = json.loads(pair.LOCK.read_bytes())
        self.assertEqual(plan["tic"], 178870190)
        self.assertEqual(plan["sector"], 113)
        self.assertNotIn(plan["sector"], plan["prior_sectors"])
        self.assertEqual(set(plan["cycle_btjd"]), {"71", "72", "73"})
        for cycle, mid in plan["cycle_btjd"].items():
            self.assertAlmostEqual(mid, plan["fit"]["epoch"] + int(cycle) * plan["fit"]["period"], places=10)

    def test_one_outlier(self):
        result = pair.average([{"depth": v, "floor": 1.0} for v in (0, -1, 1800)])
        self.assertEqual(pair.decision({"primary": result}, 600), "inconclusive")
        self.assertLess(result["without_deepest"], 0)
