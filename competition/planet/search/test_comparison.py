"""Known common motion, transit attenuation and independent season permutations."""

import itertools
import unittest

import numpy as np

from competition.planet.search import coherence, comparison
from competition.planet.search import photometry as ph


class TestComparison(unittest.TestCase):
    def test_artifacts(self):
        rng = np.random.default_rng(4332)
        mag = rng.normal(size=(20, 4000))
        shapes = rng.normal(size=mag.shape)
        mag[:, 501] -= 4
        shapes[:, 901] -= 8
        mask, b = comparison.basis(mag, shapes)
        self.assertFalse(mask[499:504].any())
        self.assertFalse(mask[899:904].any())
        self.assertGreater(mask.mean(), 0.98)
        self.assertEqual(b.shape, (4000, 6))

    def test_preserve_individual_transit(self):
        rng = np.random.default_rng(4530)
        t = np.arange(10000) / 432 + 4300
        source = np.sin(np.arange(len(t)) / 6) * 0.00094
        inj = np.abs(ph.phase(t, 2.7, 4302)) < 0.04
        y = 1 + source + rng.normal(0, 0.00036, len(t)) - inj * 0.0019
        raw = {"time": t, "flux": y, "sap": y, "err": np.full(len(t), 0.00036)}
        meta = {"tic": 123, "sector": 109, "camera": 3, "ccd": 3, "etag": "v", "ra_obj": 100, "dec_obj": -36}
        basis = {
            "time": t,
            "earth": np.zeros((len(t), 3)),
            "reference": (100, -36),
            "frame": np.array([109, 3, 3]),
            "mask": np.ones(len(t), bool),
            "design": np.column_stack([source * 1e6]),
            "etag": "v",
            "stars": [10, 20],
        }
        out = comparison.correct(meta, raw, basis)
        self.assertTrue(np.allclose(out["sap"], raw["flux"]))
        self.assertLess(np.std(out["flux"][~inj]), 0.0005)
        self.assertAlmostEqual(np.mean(out["flux"][~inj]) - np.mean(out["flux"][inj]), 0.0019, delta=0.00015)
        with self.assertRaises(ValueError):
            comparison.correct(dict(meta, tic=20), raw, basis)
        with self.assertRaises(ValueError):
            comparison.correct(dict(meta, etag="new"), raw, basis)
        with self.assertRaises(ValueError):
            comparison.align(t + 0.001, t)

    def test_enumeration(self):
        rng = np.random.default_rng(53)
        tensor = rng.normal(size=(3, 2, 7, 9))
        orders = np.array(list(itertools.product(range(9), repeat=3)))
        offsets = np.arange(-2, 3)
        table, results = coherence.maxima(tensor, orders, offsets)
        direct = []
        for row in orders:
            total = sum(
                np.take(block, (offsets + phase) % 9, axis=-1) for block, phase in zip(tensor, row, strict=True)
            )
            direct.append(np.max(total) / np.sqrt(3))
        np.testing.assert_allclose(results, direct)
        self.assertEqual(table.max(), results[0])

    def test_coherent_presence(self):
        rng = np.random.default_rng(553)
        t = np.arange(0, 20, 0.008)
        p, w = 2.93, 0.073
        y = rng.normal(size=len(t)) - 3 * (np.abs(ph.phase(t, p, 0)) < w / 2)
        table = coherence.phase_grid([(t, y, 1.0)], [p], 0, 512, [w])
        self.assertGreater(table[0, 0, 0], 7)
        phase = int(np.argmax(table))
        self.assertLess(min(phase, 512 - phase), 4)
