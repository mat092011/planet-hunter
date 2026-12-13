"""Check alias rejection, raw variability and paired uncertainty on controlled examples."""

import unittest

import numpy as np

from competition.planet.search import modulation, scout_eval, triage, vetting
from competition.planet.search import photometry as ph


def fake(p, epoch, n, roll, noise=0.0006):
    t = np.arange(roll, roll + n, 1 / 144)
    flux = np.ones_like(t)
    flux[np.abs(ph.phase(t, p, epoch)) < 0.035] -= 0.006
    flux += np.random.default_rng(59 + roll).normal(0, noise, len(t))
    return t, flux, np.full_like(t, noise)


class ScreenTests(unittest.TestCase):
    def test_subcycles(self):
        curve = ph.flatten(*fake(0.8, 0.3, 44, 0))
        single = ph.diagnostics(curve, 0.8, 0.3, 0.07)
        triple = ph.diagnostics(curve, 2.4, 0.3, 0.07)
        self.assertLess(abs(triple["secondary_snr"]), 4)
        checks = vetting.folded_search(curve, triple)
        self.assertGreater(checks["dip"], 7)
        self.assertEqual(checks["denominator"], 3)
        self.assertLess(vetting.folded_search(curve, single)["dip"], 4.5)

    def test_long_baseline(self):
        c = ph.join([ph.flatten(*fake(2.84, 0.5, 26, n)) for n in (1, 411)])
        fixed = ph.diagnostics(c, 2.842, 0.5, 0.07)
        joint = vetting.narrow(c, fixed)
        self.assertAlmostEqual(joint["period"], 2.84, delta=0.0001)
        self.assertLess(abs(joint["shift_widths"]), 0.3)
        self.assertGreater(joint["snr"], fixed["snr"])

    def test_wave(self):
        sample = []
        for i in [3, 67, 178]:
            t, y, e = fake(3, 0.6, 25, i)
            y += 0.024 * np.cos(t * 2 * np.pi / 3)
            sample.append(("search", {"sector": i}, {"time": t, "flux": y, "sap": y}, ph.flatten(t, y, e)))
        peak = {"period": 3, "epoch": 0.6, "duration": 0.07, "depth_ppm": 6000}
        raw = modulation.coherent(sample, peak)
        self.assertTrue(raw["flux"]["flag"])
        self.assertGreater(raw["flux"]["coherence"], 0.9)

    def test_radius_sentinel(self):
        c = ph.flatten(*fake(2, 0.5, 28, 2))
        peak = ph.diagnostics(c, 2, 0.5, 0.07)
        self.assertIsNotNone(triage.priority(peak, None))
        self.assertEqual(triage.priority(peak, None), triage.priority(peak, -1))

    def test_paired_auc(self):
        y = np.array([True, False, True, True, False])
        m = {"same": np.ones(5), "mirror": 1.0 - y.astype(float), "perfect": y.astype(float)}
        sims = scout_eval.bootstrap(y, m, draws=23)
        for k, r in zip(m, [0.5, 0, 1], strict=True):
            np.testing.assert_array_equal(sims[k], r)
