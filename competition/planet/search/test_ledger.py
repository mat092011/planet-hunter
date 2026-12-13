"""Audit exports preserve all methods and both contradictory period flags."""

import tempfile
import unittest
from pathlib import Path

from competition.planet.search import dashboard, ledger, prospect


class LedgerTest(unittest.TestCase):
    def test_exact_paired_resampling(self):
        same = ledger.resample([1, 2, 1], [1, 2, 1])
        self.assertEqual(same["range"], [0, 0])
        self.assertEqual(ledger.resample([2, 3, 5], [1, 2, 4])["range"], [3, 3])
        with self.assertRaises(ValueError):
            ledger.resample([1], [2])

    def test_keep_overlapping_flags(self):
        x = {"tic": 7, "ranks": {"forecast": 2}, "period": 2, "depth": 33, "supported": True}
        f = {"original": {"secondary_snr": 4.5}, "trapezoid": {"warnings": ["longer_than_circular_envelope"]}}
        short = {"tests": [{"divisor": 3, "review": True}]}
        long = {"multiple": 2, "delta": 31, "repeated": True}
        r = ledger.record(x, f, [[1, 0], [0, 1]], {"status": "inconclusive"}, short, long)
        self.assertEqual(r["flags"], ["catalog", "shorter", "longer", "alternating", "duration"])
        self.assertIsNone(r["offset_arcsec"])
        self.assertEqual(ledger.audit([r])["warnings"]["any"], 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for batch in ["one", "two"]:
                (root / batch).mkdir()
                (root / batch / "signals.json").write_bytes(prospect.encode([r]))
            summary = root / "summary.json"
            summary.write_bytes(prospect.encode({"followup": {"one": {"n": 1}}}))
            self.assertEqual(dashboard.audit(root)["rows"][0][0], "7")
            summary.write_bytes(prospect.encode({"followup": {"one": {"n": 1}, "two": {"n": 1}}}))
            with self.assertRaises(ValueError):
                dashboard.audit(root)

    def test_ranked_and_available_differ(self):
        val = {"available": 3, "fixed": 2, "supported": 1}
        counts = {"forecast": {"20": val, "100": val, "150": val}}
        a = ledger.group_metrics({"deep1": counts, "deep2": counts})["deep"]
        self.assertEqual(a["ranked"], 300)
        self.assertEqual(a["counts"]["forecast"]["all"], {"available": 6, "fixed": 4, "supported": 2})
        with self.assertRaises(ValueError):
            ledger.by_tic([{"tic": 11}, {"tic": 11}])
