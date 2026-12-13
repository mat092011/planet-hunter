"""Arithmetic checks for the archival replay, source comparison and data release."""

import io
import tempfile
import unittest
import zipfile
from copy import deepcopy
from pathlib import Path

import numpy as np

from competition.planet.search import evidence, independent, packets, reextract


class GroundChecks(unittest.TestCase):
    def test_equal_weight_by_night_not_number_of_points(self):
        a = [
            {"btjd": t, "loss_ppt": v, "band": b} for t, v, b in [(100.1, 10, "g"), (100.2, 20, "r"), (101.6, -5, "g")]
        ]
        s = independent.summarize(a)
        self.assertEqual(s["all"]["positive"], 1)
        self.assertEqual(s["all"]["mean"], 5)
        self.assertAlmostEqual(s["all"]["sem"], 10)
        self.assertEqual(s["g"]["mean"], 2.5)
        self.assertIsNone(s["r"]["sem"])
        self.assertEqual(s["i"], {"n": 0})

    def test_match_time_and_filter_without_reuse(self):
        a = {"btjd": 151.6, "loss_ppt": 3, "band": "g"}
        b = {**a, "btjd": 151.60001, "loss_ppt": 16}
        self.assertEqual(independent.pairs([a], [b])[0]["loss_ppt"], 13)
        self.assertEqual(independent.pairs([a], [{**b, "band": "r"}, {**b, "btjd": 151.61}]), [])
        with self.assertRaises(ValueError):
            independent.pairs([a], [b, b])
        with self.assertRaises(ValueError):
            independent.pairs([a, a], [b])


class ArchiveChecks(unittest.TestCase):
    def test_reject_modified_hash_and_unknown_member(self):
        self.assertIn("screen/more1.raw.json", packets.inventory("more1"))
        self.assertIn("scout2/deep2.raw.json", packets.inventory("deep2"))
        self.assertIn("cadence/fast3/predictions.json", packets.inventory("fast3"))
        with self.assertRaises(ValueError):
            packets.validate("inputs", b"data", "0" * 64)
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "sample.zip"
            with zipfile.ZipFile(path, "w") as f:
                f.writestr("../escaped.json", b"{}")
            with self.assertRaises(ValueError):
                packets.replay(path, "deep2")
            with self.assertRaises(ValueError):
                evidence.spatial(path, Path(name), "observations.json")

    def test_portable_data_exclude_machine_paths_and_python_objects(self):
        with self.assertRaises(ValueError):
            evidence.check(Path("sample"), b"file:///" + b"local")
        data = io.BytesIO()
        np.savez(data, trial=np.array([{}], dtype=object))
        with self.assertRaises(ValueError):
            evidence.check(Path("case.npz"), data.getvalue())

    def test_raw_replay_must_recover_dimming_and_clock(self):
        groups = ("all", "exterior", "odd", "even", "opposite")
        row = {"positive": 12, "n": 16, "mean": 0.8, "error": 0.1, "visits": 2, "positive_visits": 2}
        disk = {"converged": True, "epoch": 3200, "period": 3.8, "duration_h": 2.5, "radius_earth": 3.2}
        reference = {
            "circular": {"nominal": disk},
            "phase": {"tested": 240, "stronger": 0},
            "variants_eps": {"nominal": {k: dict(row) for k in groups}},
        }
        fresh = deepcopy(reference)
        reextract.check(fresh, reference)
        fresh["variants_eps"]["nominal"]["odd"]["positive"] += 1
        with self.assertRaises(ValueError):
            reextract.check(fresh, reference)
        fresh = deepcopy(reference)
        fresh["circular"]["nominal"]["period"] = float("nan")
        with self.assertRaises(ValueError):
            reextract.check(fresh, reference)
