"""Audit of the additional pixel measurements."""

import unittest
from unittest.mock import patch

import numpy as np

from competition.planet.search import deep, exterior, loss, pixels_stack, transit_fit


class TestLoss(unittest.TestCase):
    def setUp(self):
        self.p = {"period": 2.2, "duration": 0.095, "epoch": 1.67, "ingress_fraction": 0.19}
        self.t = np.arange(0.0, 13.0, 1.0 / 144)
        dt = (self.t - 1.67 + 1.1) % 2.2 - 1.1
        self.transit = transit_fit.trapezoid(dt, 0.095, 0.19, 1.0 / 144)
        y = 31 + self.t * 0.52 - 2.65 * self.transit
        self.series = [(5, self.t, np.tile(y[:, None], (1, 4)), np.ones((len(y), 4)))]

    def test_constant_and_slope(self):
        events = loss.fit_events(self.series, self.p)
        self.assertEqual(len(events), 6)
        for k in range(4):
            q = loss.describe(events, k)
            self.assertAlmostEqual(q["mean"], 2.65)
            self.assertEqual(q["positive"], 6)
            self.assertIsNone(q["sector_jackknife"])
            self.assertGreater(q["error"], 0)
            self.assertAlmostEqual(loss.describe(loss.fit_events(self.series, self.p, 0.5), k)["mean"], 0.0)
        with self.assertRaises(ValueError):
            loss.fit_events(self.series * 2, self.p)

    def test_control_window(self):
        main = loss.describe(loss.fit_events(self.series, self.p), 0)
        q = loss.phase_curve(self.series, self.p, main, 0, 64)
        self.assertGreater(q["tested"], 30)
        self.assertEqual(q["stronger"], 0)
        self.assertLess(abs(q["largest"][1]), 1.0e-7)

    def test_visit_jackknife(self):
        rows = [(s, i, [v], [0.001]) for i, (s, v) in enumerate([(1, 1.0), (1, 1.0), (4, 4.0)])]
        q = loss.describe(rows, 0)
        self.assertEqual(q["mean"], 2.0)
        self.assertEqual(q["median"], 1.0)
        self.assertEqual(q["mean_of_visits"], 2.5)
        self.assertEqual(q["without_visit_range"], [1.0, 4.0])
        self.assertAlmostEqual(q["sector_jackknife"], 1.5)
        self.assertAlmostEqual(q["error"], 1.5)
        self.assertEqual(loss.flux_scale(10.0), 15000.0)
        self.assertAlmostEqual(loss.flux_scale(15.0), 150.0)

    def test_unavailable_kept(self):
        job = {"tic": 10, "visits": [{"sector": 16}], "timing": {}}
        r = {"tic": 10, "request": deep.digest(job), "failures": [[16, "edge"]], "sectors": []}
        with patch.object(pixels_stack, "combine_pixels") as meas:
            q = exterior.assess(job, r)
            self.assertEqual(q["combined"]["status"], "unavailable")
            self.assertEqual(q["failures"], r["failures"])
            meas.assert_not_called()
        with self.assertRaises(ValueError):
            exterior.assess(job, {**r, "failures": []})
