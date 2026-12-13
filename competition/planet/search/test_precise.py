"""Artificial images and basic invariants for the supplemental pixel fit."""

import unittest

import numpy as np

from competition.planet.search import clock294, precise


class PixelTests(unittest.TestCase):
    def test_sky_rejection_and_flux(self):
        y, x = np.indices((7, 7), dtype=float)
        x, y = x.ravel() - 2.77, y.ravel() - 3.43
        rng = np.random.default_rng(413)
        sky = rng.normal(size=(len(x), 6))
        cov = sky @ sky.T + np.diag(np.linspace(1.0, 9.0, len(x)))
        for _, sigma, _, shrink in precise.CONFIGS:
            w = precise.weights(x, y, sigma, cov, shrink)
            light = precise.normal_box(x, sigma) * precise.normal_box(y, sigma)
            frame = 109.63 * light + 300 + 0.38 * x - 13 * y
            self.assertAlmostEqual(float(w @ frame), 109.63, 8)
        with self.assertRaises(ValueError):
            precise.weights(x, y, 0.0, cov, 0.2)

    def test_masks_are_blind_to_both_conjunctions(self):
        rng = np.random.default_rng(999)
        t = np.arange(1000) / 100
        flux = rng.normal(size=(1000, 9))
        clock = {"duration": 0.082, "epoch": 1.3, "period": 2.5}
        a, off, n = precise.noise_model(t, flux, clock)
        self.assertTrue(n > 700)
        self.assertFalse(off[130] or off[255])
        flux[~off] += rng.normal(100.0, 40.0, flux[~off].shape)
        b, _, _ = precise.noise_model(t, flux, clock)
        np.testing.assert_array_equal(a, b)

    def test_one_count_per_visit(self):
        sectors = [1, 1, 1, 3, 7, 9, 13, 27, 61, 61, 87, 98]
        rng = np.random.default_rng(412)
        w = clock294.visit_weights(sectors, rng)
        self.assertEqual(len(w), len(sectors))
        self.assertEqual(len(set(w[:3])), 1)
        self.assertEqual(sum(w[2:7]), 5)
        self.assertEqual(tuple(w[7:10]), (1, 1, 1))
        self.assertEqual(sum(w[-2:]), 2)
        with self.assertRaises(ValueError):
            clock294.visit_weights([999], rng)

    def test_clock_origin(self):
        star = precise.target_info()
        self.assertEqual(star["tic"], 294671640)
        self.assertEqual(len(star["used"]), 22)
        self.assertFalse(set(star["used"]) & {r["sector"] for r in star["visits"]})
        self.assertAlmostEqual(star["timing"]["period"], 3.993046030166245, 11)
