"""Adversarial unit cases for the blind multi-visit assessment."""

import unittest
from unittest.mock import patch

import numpy as np

from competition.planet.search import deep, deep_controls, deep_rank, deep_reserve, prospect


class Locked(unittest.TestCase):
    def test_receipt(self):
        j = {"tic": 15, "radius": 0.55, "discovery": [12, 20]}
        row = {
            "tic": 15,
            "code": deep_controls.THREADED,
            "request": deep.digest(j),
            "observed": [{"tic": 15, "sector": 20}],
        }
        deep_controls.check(row, j)
        for k, v in (
            ("tic", 21),
            ("request", "stale"),
            ("code", "stale"),
            ("observed", [{"tic": 15, "sector": 21}]),
            ("observed", row["observed"] * 2),
        ):
            with self.assertRaises(ValueError):
                deep_controls.check({**row, k: v}, j)

    def test_coincidences(self):
        t = {"period": 1.0, "epoch": 1.0, "duration": 0.02}
        peaks = [{"period": 0.5, "epoch": 1.0}]
        self.assertTrue(deep_controls.match(peaks, t)["harmonic_only"])
        peaks.append({"period": 1.00001, "epoch": 1.02})
        a = deep_controls.match(peaks, t)
        self.assertTrue(a["strict"])
        self.assertFalse(a["first"] or a["phase"])
        peaks.append({"period": 1.00001, "epoch": 22.001})
        self.assertTrue(deep_controls.match(peaks, t)["phase"])

    def test_order(self):
        v = [{"tic": i, "survey": "q"} for i in [3, 1, 2]]
        a = {"base": [1, 2, 3], "snr": [1, 2, 3], "trees": [1, 1, 1]}
        first = prospect.assign(v, {**a, deep_rank.NAME: [3, 2, 1]})
        second = prospect.assign(v, {**a, deep_rank.NAME: [1, 2, 3]})
        out = deep_rank.combine(v, first, second)
        self.assertEqual([x["tic"] for x in out], [1, 2, 3])
        self.assertEqual(out[2]["ranks"]["scout"], 1)
        self.assertEqual(out[2]["ranks"]["forecast"], 3)
        with self.assertRaises(ValueError):
            deep_rank.combine(v, first, second[:-1])

    def test_peak(self):
        peak = {"vector": [1] * 40, "positive_sectors": 2, "q": 4}
        with patch.object(deep_rank.triage, "priority", side_effect=lambda p, _r: p["q"]):
            self.assertEqual(deep_rank.preferred([peak, {**peak, "q": 5}, {**peak, "q": 5}], 1), 1)
            self.assertIsNone(deep_rank.preferred([{**peak, "positive_sectors": 1}], 1))

    def test_support(self):
        x = {"depth_ppm": 700}
        y = {"n": 3, "depth_ppm": 273, "snr": 4.0, "weakest_drop_snr": 2.5}
        self.assertTrue(deep_rank.mark(x, y, y)["supported"])
        self.assertFalse(deep_rank.mark(x, y, None)["supported"])
        self.assertFalse(deep_rank.mark(x, {**y, "weakest_drop_snr": 2.49}, y)["fixed"])
        self.assertFalse(deep_rank.mark(x, None, y)["available"])

    def test_apertures(self):
        t = np.arange(2000, 2020, 1 / 144)
        flux = 1 - 0.007 * (np.abs((t + 1) % 2 - 1) < 0.04) + np.random.default_rng(42).normal(0, 0.001, len(t))
        raw = {"time": t, "flux": flux, "err": np.ones_like(t) * 0.001, "sap": flux}
        task = {"tic": 1, "held": [48], "timing": {"epoch": 2000, "period": 2, "duration": 0.08}}
        with patch.object(deep_reserve.deep, "get", return_value=([({"sector": 48}, raw, deep.series(raw))], [])):
            res = deep_reserve.observe(task, None)
            self.assertEqual(set(res["channels"]), {"flux", "sap"})
            self.assertGreater(res["channels"]["flux"]["snr"], 8)
            self.assertIn("events", res["channels"]["flux"])
            self.assertNotIn("events", res["channels"]["sap"])
            with self.assertRaises(ValueError):
                deep_reserve.observe({**task, "target_label": 1}, None)
