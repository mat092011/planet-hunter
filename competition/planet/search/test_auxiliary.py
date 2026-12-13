"""Exercise tie handling, flux sign, alias selection and release checks."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from competition.planet.search import bundle, color_check, multiples, replay, uncertainty


class ReviewTests(unittest.TestCase):
    def test_tied_scores_and_bootstrap_boundary(self):
        rows = [
            {
                "tic": i,
                "ranks": {"x": i + 1},
                "scores": {"x": float(40 - i // 3)},
                "repeat": ("fixed", "absent", "absent", "independent")[i % 4],
            }
            for i in range(120)
        ]
        rows.reverse()
        freq = np.random.default_rng(42).integers(0, 4, len(rows))
        order = np.argsort([r["tic"] for r in rows])
        duplicate = np.repeat(order, freq[order])
        y = np.array([rows[i]["repeat"] != "absent" for i in duplicate])
        fixed = np.array([rows[i]["repeat"] == "fixed" for i in duplicate])
        x = [rows[i]["scores"]["x"] for i in duplicate]
        got = uncertainty.scoring(rows, "x")(freq[None, :])[0]
        np.testing.assert_allclose(
            got,
            [y[:20].sum(), y[:100].sum(), fixed[:100].sum(), average_precision_score(y, x), roc_auc_score(y, x)],
            atol=1.0e-12,
        )
        rows[0]["ranks"]["x"] = 0
        with self.assertRaises(ValueError):
            uncertainty.scoring(rows, "x")

    def test_flux_scale(self):
        t = np.arange(80) / 10 + 0.02
        clock = {"epoch": 0.02, "period": 2.0, "duration": 0.08}
        y = np.where(np.arange(80) % 20 == 0, 985.0, 1000.0)
        x = np.column_stack((t, y, np.full_like(t, 0.2)))
        q = color_check.compare(x, clock, (np.linspace(-1, 1, 5), np.array([0, 0, 15, 0, 0])))
        self.assertAlmostEqual(q["baseline_eps"], 1000.0)
        self.assertAlmostEqual(q["scale"], 1.0)
        self.assertEqual(q["n_in"], 4)
        self.assertTrue(q["signed_snr"] > 0)
        self.assertTrue(color_check.compare(x[:4], clock, ())["unavailable"])

    def test_every_third(self):
        cycles = np.r_[np.arange(-30, 0), np.arange(9, 43)]
        y = np.where(cycles % 3 == 1, 7.0, 0.0)
        result = multiples.scan(cycles, y, np.ones_like(y))[0]
        self.assertEqual((result["multiple"], result["residue"]), (3, 1))
        self.assertTrue(result["repeated"])
        self.assertEqual(multiples.corrected({"epoch": 1.1, "period": 5.0}, 3, 1), {"epoch": 6.1, "period": 15.0})
        neg = multiples.scan(cycles, np.ones_like(y), np.ones_like(y))[0]
        self.assertTrue(neg["delta"] < 0)
        with self.assertRaises(ValueError):
            multiples.scan([0, 0], [1.0, 2.0], [1.0, 1.0])

    def test_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            bundle.write(out / "ok.txt", b"1234")
            bundle.finish(out)
            self.assertEqual(replay.verify_manifest(out), {"ok.txt"})
            (out / "ok.txt").write_bytes(b"0123")
            with self.assertRaises(ValueError):
                replay.verify_manifest(out)
            with self.assertRaises(ValueError):
                bundle.write(out / "bad.txt", b"file:///private.txt")
            with self.assertRaises(ValueError):
                replay.check({"n": [1.0, 2]}, {"n": [1.0, 3]})
