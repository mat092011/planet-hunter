"""Independent arithmetic checks for the local data viewer, velocities and combined ranking."""

import unittest
from copy import deepcopy

import numpy as np

from competition.planet.search import beam294, extend_rank, prospect, rv294, showcase


class PhysicalExamples(unittest.TestCase):
    def test_velocity_zero_at_eclipse(self):
        phase = np.arange(8) / 4
        expected = -np.sin(2 * np.pi * phase)
        for e in [0.0, 0.4, 0.72]:
            v = rv294.velocity(phase, 1, 0, e, True)
            np.testing.assert_allclose(v[::2], 0, atol=1e-12)
            np.testing.assert_allclose(rv294.velocity(phase, 1, 0, e, False), -v)
            np.testing.assert_allclose(v[:4], v[4:])
            if not e:
                np.testing.assert_allclose(v, expected, atol=1e-12)
        with self.assertRaises(ValueError):
            rv294.velocity(phase, 1, 0, 1.0, True)

    def test_photometric_amplitude_sign_after_removing_trends_and_reflection(self):
        rng = np.random.default_rng(1284)
        offsets = np.sort(rng.uniform(-35, 0, 300))
        t = beam294.FIT["epoch"] + offsets
        for case in rv294.CASES:
            multiple, e, front, offset, _ = rv294.CASES[case]
            p = beam294.FIT["period"]
            phi = (offsets / p - offset) / multiple
            v = rv294.velocity(phi, 1, 0, e, front)
            y = -312.0 * v + 617 * np.cos(4 * np.pi * phi) + 77 * np.cos(2 * np.pi * phi) - 13 + 19 * offsets
            z = np.column_stack([np.ones(len(t)), offsets])
            a = beam294.solve(t, y, z, case, [1.0, 1.05])
            self.assertAlmostEqual(a[0], 312, 4)


class DisplayTests(unittest.TestCase):
    def test_baseline_and_secondary_clock(self):
        # Keep test samples clear of bin edges when subtracting the two near-equal epochs.
        h = np.arange(-3, 4, 0.25) + 0.03125
        cycle = np.repeat([-3, 2], len(h))
        grid = np.tile(h, 2)
        first = {"epoch": 0.0, "period": 3.0}
        fit = {"epoch": 0.001, "period": 3.0001}
        shift = 0.001 + 0.0001 * (cycle + 0.5)
        signal = np.where(abs(grid) < 0.6, 375.0, 0.0)
        data = {
            "t": grid / 24 + shift,
            "cycle": cycle,
            "event": cycle + 3,
            "direct": signal + (cycle + 1) * 1.32 + grid * cycle,
            "sector": cycle + 5,
            "noise": np.ones(len(grid)),
        }
        hrs, found = showcase.photometry(data, fit, first, 0.5)
        np.testing.assert_allclose(found, signal, atol=1.0e-9)
        np.testing.assert_allclose(hrs, grid, atol=1.0e-9)
        points = showcase.profile(data, hrs, found, cycle != 0, n=4)
        self.assertTrue(all(b[3] == 2 and b[2] < 1e-6 for b in points))

    def test_integrate_exposures(self):
        seconds = np.arange(-3600.0, 3601.0)
        triangle = np.maximum(0, 100 - abs(seconds))
        smoothed = showcase.smoothed(seconds, triangle, {"200": 0.7, "100": 0.3}, np.array([0.0, 0.5]))
        np.testing.assert_allclose(smoothed, [0.7 * 50 + 0.3 * 75, 0.0])

    def test_prediction_includes_light_time(self):
        lock = showcase.read(showcase.HERE / "ground294.lock.json")
        events = showcase.windows(lock, [lock["fit"]])
        self.assertEqual(events[0]["utc"][:16], "2026-12-16T08:56")
        self.assertEqual(events[0]["range"], [0.0, 0.0])
        self.assertEqual(events[1]["cycle"] - events[0]["cycle"], 1)


class Fusion(unittest.TestCase):
    def test_keyed_product_and_controls(self):
        sample = [{"tic": i, "survey": "example"} for i in [3, 2, 1]]
        controls = {"base": [1, 2, 3], "snr": [1, 2, 1], "trees": [1, 2, 3]}
        a = prospect.assign(sample, dict(controls, e3s3217=[3, 2, 1]))
        b = prospect.assign(sample, dict(controls, e3s3217=[1, 2, 3]))
        out = extend_rank.fused(a, b)
        self.assertEqual([r["tic"] for r in out], [1, 3, 2])
        self.assertEqual([r["scores"]["joint"] for r in out], [-3, -3, -4])
        self.assertEqual([r["ranks"]["joint_base"] for r in out], [1, 3, 2])
        for bad in (b[:-1], b + b[:1]):
            with self.assertRaises(ValueError):
                extend_rank.fused(a, bad)
        bad = deepcopy(b)
        bad[0]["ranks"]["snr"] = 77
        with self.assertRaises(ValueError):
            extend_rank.fused(a, bad)


if __name__ == "__main__":
    unittest.main()
