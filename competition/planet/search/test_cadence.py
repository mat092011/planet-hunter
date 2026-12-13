"""Two-minute product isolation and no-refit controls."""

import unittest
from unittest.mock import patch

from competition.planet.search import cadence, cadence_sample, deep_rank


class CadenceTest(unittest.TestCase):
    def test_split(self):
        for n in range(4, 110):
            observed = list(range(1, n + 1))
            search, check, spare = cadence_sample.split(observed[::-1])
            self.assertEqual(observed, sorted(search + check + spare))
            self.assertGreaterEqual(len(search), 3)
            self.assertGreaterEqual(len(check), 1)
            self.assertLessEqual(len(search), 10)
            self.assertLessEqual(len(check), 5)
            if n >= 8:
                self.assertIn(n, spare)
            if n >= 12:
                self.assertIn(n - 1, spare)
        for sectors in ([1, 1, 2, 3], [1, 2, 3]):
            with self.assertRaises(ValueError):
                cadence_sample.split(sectors)

    def test_access(self):
        with self.assertRaises(ValueError):
            cadence.scan({"tic": 1, "discovery": [4, 6], "held": [5]}, {}, None)
        with self.assertRaises(ValueError):
            cadence.reserve({"tic": 1, "held": [4, 4], "timing": {"epoch": 1, "period": 2, "duration": 0.1}}, {}, None)
        with self.assertRaises(ValueError):
            cadence.reserve({"tic": 1, "held": [5], "timing": {"epoch": 1, "period": 0.1, "duration": 0.1}}, {}, None)

    def test_fits_identity_and_sampling(self):
        class LC:
            cadence = 2 / 1440

        with (
            patch.object(cadence.tess, "download", return_value=({"sector": 1, "tic": 11}, {})),
            patch.object(cadence.deep, "series", return_value=LC()),
        ):
            jobs = {"1": "a", "2": "b"}
            data, errors = cadence.get(11, [1, 2], jobs, None)
            self.assertEqual(data[0][0]["product"], "SPOC2")
            self.assertEqual(errors, [[2, "Identity mismatch"]])
            LC.cadence = 30 / 1440
            self.assertFalse(cadence.get(11, [1], jobs, None)[0])

    def test_radius(self):
        with (
            patch.object(cadence, "get") as get,
            patch.object(cadence.deep, "detect", return_value={"peaks": []}) as detect,
        ):
            for sizes, expect in (
                ([0.7], "insufficient"),
                ([0, None], "missing_radius"),
                ([1.66, 2], "radius"),
                ([0.6, 1.4, None], "searched"),
            ):
                get.return_value = ([({"radius": v}, None, "curve") for v in sizes], [])
                r = cadence.scan({"tic": 2, "discovery": list(range(len(sizes)))}, {}, None)
                self.assertEqual(r["status"], expect)
            detect.assert_called_once_with(["curve", "curve", "curve"], 1.0)

    def test_locked_test(self):
        timing = {"epoch": 570.0, "period": 2.0, "duration": 0.1}
        task = {"tic": 5, "held": [1], "timing": timing}
        with (
            patch.object(cadence, "get", return_value=([({"sector": 1}, {"sap": []}, 1)], [])),
            patch.object(cadence.deep, "series", return_value=2),
            patch.object(cadence.residual, "details", return_value=timing) as measured,
        ):
            r = cadence.reserve(task, {}, None)
            self.assertEqual(r["channels"], {"flux": timing, "sap": timing})
            self.assertEqual(measured.call_count, 2)
            for x in measured.call_args_list:
                self.assertEqual(x.args[1:], (2, 570, 0.1))
        self.assertTrue(deep_rank.SPOC_SIGNATURE)
