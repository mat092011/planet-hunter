"""Independent numeric tests for the long-span search and its data partition."""

import unittest
from unittest.mock import patch

import numpy as np

from competition.planet.search import deep, deep_sample, fold, visits
from competition.planet.search import photometry as ph


class Dwarf(unittest.TestCase):
    def test_partition(self):
        for n in range(5, 37):
            t = {"discovery": [98, 99], "held": list(range(1, n - 1))}
            left, right, unused = deep_sample.partition(t)
            self.assertTrue({98, 99}.issubset(left))
            self.assertLessEqual(len(left), 14)
            self.assertLessEqual(len(right), 8)
            self.assertEqual(len(set(left + right + unused)), n)
            self.assertEqual(sorted(left + right + unused), t["held"] + t["discovery"])
            if n >= 12:
                self.assertGreaterEqual(len(unused), 2)
        with self.assertRaises(ValueError):
            deep_sample.partition({"discovery": [19, 20], "held": [1, 2, 20]})

    def test_control_selection(self):
        t = [{"tic": i, "discovery": [2, 6, 9], "radius": 0.4, "held": [15]} for i in range(160)]
        tests, left = deep.samples(t)
        self.assertEqual(len(left), 16)
        self.assertFalse({x["tic"] for x in left} & {x["tic"] for x in tests})
        self.assertEqual([sum(x["add"]["size"] == r for x in tests) for r in [1, 1.5, 2]], [48] * 3)
        self.assertNotIn("held", deep.request(tests[1]))
        self.assertEqual(set(deep.request(left[0])), {"tic", "discovery", "radius"})

    def test_exact_grid_two_sided(self):
        rng = np.random.default_rng(128)
        t = np.sort(rng.random(2000) * 150.0)
        weight = rng.uniform(0.25, 7, len(t))
        y = rng.normal(size=len(t)) + (np.abs(ph.phase(t, 1.11, 0)) < 0.055)
        loss = weight * (y - np.average(y, weights=weight))
        periods = np.array([0.78, 1.11, 3.546])
        bins = np.array([38, 63, 92], dtype=np.int64)
        res = fold.score_grid(t, loss, weight, periods, bins)
        for j, (p, n) in enumerate(zip(periods, bins, strict=True)):
            z = np.floor((t / p % 1) * n)
            direct = []
            for w in [3, 5, 7]:
                if w > 0.15 * n:
                    continue
                for a in range(n):
                    inside = ((z - a) % n) < w
                    sigma = np.sqrt(1 / weight[inside].sum() + 1 / weight[~inside].sum())
                    depth = np.average(y[inside], weights=weight[inside]) - np.average(
                        y[~inside], weights=weight[~inside]
                    )
                    direct.append((depth / sigma, (a + w / 2) / n, w / n))
            best = max(direct)
            np.testing.assert_allclose(res[j, :], [best[0], -min(direct)[0], best[1], best[2]], rtol=1.0e-10)

    def test_grid_resolution(self):
        for radius in (0.105, 0.53, 1.2):
            t = 725
            p, b = fold.grid(t, radius)
            self.assertAlmostEqual(p[0], 0.45)
            self.assertAlmostEqual(p[-1], 16.0)
            self.assertGreaterEqual(np.min(b), 36)
            self.assertLess(
                float(np.max(t * np.diff(p) / p[:-1] ** (4 / 3) / max(0.029, 1.82 / 24 * radius ** (2 / 3)))), 0.63
            )

    def test_recover_period_and_inversion(self):
        rng = np.random.default_rng(1)
        curves = []
        for start in [1350, 1380]:
            t = np.arange(start, start + 21, 1 / 144)
            y = rng.normal(0, 0.001, len(t)) - 0.002 * (abs(ph.phase(t, 2.18423, 1350.06)) < 0.031)
            curves.append(ph.LightCurve(t, y, np.ones_like(t) * 0.001, 1 / 144))
        result = deep.detect(curves, 0.54)
        peak = result["peaks"][0]
        self.assertAlmostEqual(peak["period"], 2.18423, delta=0.001)
        self.assertGreater(peak["bls"], result["inverse"] + 3)
        self.assertGreater(peak["depth_ppm"], 1550)
        self.assertEqual(len(peak["vector"]), 40)
        flipped = [ph.LightCurve(c.time, -c.flux, c.error, c.cadence) for c in curves]
        best, summary = fold.seeds(flipped, 0.54)
        self.assertGreater(summary["inverse"], best[0]["grid_snr"] + 3)

    def test_independent_events(self):
        self.assertEqual(visits.summary([], "flux", {}), {"n": 0, "events": []})
        record = {"cycle": 1, "depth": 96.0, "floor": 7.0}
        with (
            patch.object(visits.future, "local_depths", return_value=[record]),
            self.assertRaisesRegex(ValueError, "Duplicate"),
        ):
            visits.summary([(50, {}), (51, {})], "flux", {})
