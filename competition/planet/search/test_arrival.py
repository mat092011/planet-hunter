"""Known timing shifts, baseline slopes, grid edges and visit-level uncertainty."""

import unittest

import numpy as np

from competition.planet.search import arrival, physical, precise


class TimingTests(unittest.TestCase):
    def test_known_peak(self):
        y = 5000 - (arrival.MINUTES - 5.13) ** 2
        got = arrival.best(np.sqrt(y), np.ones_like(y))
        self.assertAlmostEqual(got[0], 5.13, 6)

    def test_missing_and_truncated_peaks(self):
        grid = arrival.MINUTES
        curves = np.stack((grid, -grid, -np.ones_like(grid), grid * 0))
        self.assertTrue(np.all(np.isnan(arrival.best(curves, np.ones_like(curves)))))
        with self.assertRaises(ValueError):
            arrival.best(curves, -np.ones_like(curves))
        with self.assertRaises(ValueError):
            arrival.summarize(np.array([np.nan, 3.0, 4.0]))

    def test_one_weight_per_visit(self):
        sectors = np.array([3, 3, 7, 27, 28, 28, 29])
        w = arrival.series_weights(sectors, 120, np.random.default_rng(42))
        np.testing.assert_array_equal(w[0], np.ones(7))
        np.testing.assert_array_equal(w[:, 0], w[:, 1])
        np.testing.assert_array_equal(w[:, 4], w[:, 5])
        np.testing.assert_array_equal(w[:, 0] + w[:, 2], np.full(121, 2))
        np.testing.assert_array_equal(w[:, 3] + w[:, 4] + w[:, 6], np.full(121, 3))
        with self.assertRaises(ValueError):
            arrival.series_weights([700], 5, np.random.default_rng(42))

    def test_alternating_eclipses(self):
        epoch, period = 2010.325, 3.11
        clock = {"epoch": epoch, "period": period}
        shape = dict(clock, k=0.07, impact=0.2, a_over_r=15.0)
        events = []
        for cycle in range(-4, 4):
            time = epoch + cycle * period + np.arange(-50, 51) / 720
            events.append(
                {
                    "sector": 3 + (cycle + 4) // 2,
                    "cycle": cycle,
                    "t": time,
                    "exposure": 120 / 86400,
                    "loss": np.zeros_like(time),
                    "noise": 1200.0,
                }
            )
        engine = physical.Transit(events, clock, precise.HOST, precise.LIMB)
        for i, event in enumerate(events):
            shift = 6.0 if event["cycle"] % 2 else -3.0
            params = physical.parameters(epoch + shift / 1440, period, shape["k"], 0.2, 15.0, precise.LIMB)
            t = event["t"]
            event["loss"] = 0.67 * engine.loss(params)[engine.ids == i] + 110.0 * i + 1400 * (t - t.mean())
        result = arrival.measure(events, clock, shape, 128, 941)
        self.assertAlmostEqual(result["odd"]["minutes"], 6, delta=0.02)
        self.assertAlmostEqual(result["even"]["minutes"], -3, delta=0.02)
        self.assertAlmostEqual(result["odd_minus_even"]["minutes"], 9, delta=0.02)
        self.assertEqual(result["odd_minus_even"]["invalid_draws"], 0)

    def test_invalid_draws_counted(self):
        result = arrival.summarize(np.array([0.0, np.nan, -1.0, 1.0]))
        self.assertEqual(result["invalid_draws"], 1)
        self.assertEqual(result["percentiles"][1], 0)
