"""Physics and redaction checks for the high-contrast field study."""

import random
import unittest

import numpy as np

from competition.planet.search import screen, screen_sample


class Injections(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(9217)
        self.row = {"radius": 0.92, "discovery": [4, 17], "tic": 11, "held": [50]}
        self.times = np.arange(0, 5, 0.005)

    def test_transit(self):
        s = screen_sample.draw(self.row, "planet", self.rng)
        s.update(epoch=1, period=2, k=0.06, b=0, a=10, dilution=0.72, u=[0, 0])
        t = self.times
        f = screen.transit(t, s)
        self.assertAlmostEqual(f[200], 0.06**2 * 0.72, places=9)
        self.assertEqual(f[400], 0)
        self.assertTrue(screen.match({"epoch": 5.002, "period": 2.00005}, s))
        self.assertFalse(screen.match({"epoch": 5.091, "period": 2.00005}, s))
        self.assertFalse(screen.match({"epoch": 5, "period": 2.005}, s))
        s.update(secondary=0.00018)
        g = screen.transit(t, s)
        self.assertAlmostEqual(g[400], 0.00018 * 0.72 / (1 + 0.00018), places=9)
        self.assertAlmostEqual(g[200], 0.06**2 * 0.72 / (1 + 0.00018), places=9)
        self.assertEqual(g[500], 0)

    def test_channels(self):
        s = screen_sample.draw(self.row, "blend", self.rng)
        s.update(epoch=1, period=2)
        raw = {"time": self.times, **{k: np.ones_like(self.times) for k in ("flux", "sap", "small", "large")}}
        self.assertIs(screen.modified(raw, None), raw)
        self.assertIs(screen.modified(raw, {"type": "quiet"}), raw)
        r = screen.modified(raw, s)
        self.assertTrue(np.all(raw["flux"] == 1))
        self.assertLess(r["flux"][200], 1)
        for k, rho in s["responses"].items():
            self.assertAlmostEqual(1 - r[k][200], (1 - r["flux"][200]) * rho, places=12)

    def test_roles(self):
        data = screen_sample.simulated([self.row] * 80, self.rng)
        labels = [r["simulation"]["type"] for r in data]
        self.assertEqual([labels.count(k) for k in ("planet", "blend", "quiet")], [40, 20, 20])
        for r in data:
            self.assertNotIn("held", screen_sample.request(r))
            s = r["simulation"]
            if s["type"] != "quiet":
                self.assertGreater(screen.duration(s), 0)
                self.assertLess(screen.duration(s), s["period"] / 2)
        self.assertNotIn("simulation", screen_sample.request(self.row))
