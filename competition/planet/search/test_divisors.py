"""Known clocks, missing cycles and independent visit requirements."""

import unittest

import numpy as np

from competition.planet.search import divisors, photometry


class Aliases(unittest.TestCase):
    def curve(self, group, divisor, two_depths=False):
        a = 48.0 if group == "check" else 0
        t = np.arange(a, a + 33, 1 / 256)
        p = 3.0 / divisor
        z = (t - 1.5) / p
        event = np.rint(z)
        dip = np.abs((z - event) * p) < 0.042
        y = 1.0 - dip * (0.008 + 0.005 * (event % 2) * two_depths)
        return group, photometry.LightCurve(t, y, np.full_like(t, 0.001), 1 / 256)

    def flags(self, d, d2=None, two=False):
        curves = [self.curve("search", d, two), self.curve("check", d if d2 is None else d2, two)]
        result = divisors.analyze(curves, {"period": 3.0, "epoch": 1.5, "duration": 0.08})
        return {r["divisor"] for r in result if r["review"]}

    def test_isolated_transit_and_extra_dips(self):
        self.assertEqual(self.flags(1), set())
        self.assertEqual(self.flags(3), {3})
        self.assertEqual(self.flags(5), {5})
        self.assertEqual(self.flags(9), {3, 9})

    def test_alternating_binary_should_also_warn(self):
        self.assertEqual(self.flags(2, two=True), {2})

    def test_signal_must_exist_in_both_groups(self):
        self.assertEqual(self.flags(3, 1), set())
        self.assertIsNone(divisors.evaluate({"check": [], "search": []}))

    def test_time_coverage(self):
        self.assertEqual(divisors.grids(1, 0.16), [])
        with self.assertRaises(ValueError):
            divisors.grids(0.1, 0.2)
