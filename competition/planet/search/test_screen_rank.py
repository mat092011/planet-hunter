"""Protect the screen experiment from mixed tasks, leakage and incorrect score joins."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from competition.planet.search import deep, deep_follow, prospect, scout_text
from competition.planet.search import screen_rank as sr


def objects(i, category, p=2):
    simulation = {
        "type": category,
        "period": 2,
        "epoch": 1,
        "a": 9,
        "b": 0.55,
        "k": 0.03,
    }
    star = {"tic": i, "radius": 0.8, "discovery": [10, 11], "held": [1], "unused": [5]}
    if category != "sky":
        star["simulation"] = simulation
    job = sr.screen_sample.request(star)
    x = list(range(52))
    x[0] = p
    row = {
        "tic": i,
        "observed": [{"tic": i, "sector": 10}, {"tic": i, "sector": 11}],
        "errors": [],
        "request": deep.digest(job),
        "peak": {"period": p, "epoch": 1, "duration": 0.05, "vector": x[:40]},
        "vector": x,
        "status": "searched",
        "periods": [10, p],
        "index": 1,
        "code": sr.SIGNATURE,
        "channels": {},
        "inverse": 5,
        "brightening_period": 1.5,
        "trials": 108,
    }
    return star, job, row


class ScreenRankTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cases = [objects(30, "planet"), objects(51, "planet", 4), objects(24, "blend"), objects(9, "quiet")]

    def collect(self, items):
        records = {"train": [a for a, _, _ in items], "train.jobs": [b for _, b, _ in items]}
        path = self.root / f"train-0-{len(items)}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for _, _, row in items))
        with patch.object(sr, "load", side_effect=lambda _, key: records[key]):
            return sr.collect(self.root, "train", 0, len(items), "learn")

    def test_feature_visibility(self):
        basic = list(range(40))
        self.assertIn("21 bins", scout_text.prompt(basic))
        self.assertIn("R for", scout_text.prompt(basic, forecast=True))
        self.assertIn("P for", scout_text.prompt(list(range(52)), screen=True))
        with self.assertRaises(ValueError):
            scout_text.prompt(basic, screen=True)
        with self.assertRaises(ValueError):
            scout_text.prompt(list(range(52)), screen=True, forecast=True)
        with self.assertRaises(ValueError):
            scout_text.prompt(list(range(52)))

    def test_recovered_is_not_necessarily_positive(self):
        info, rows, leads = self.collect(self.cases)
        self.assertFalse(leads)
        self.assertEqual(info["controls"]["blend"]["matched"], 1)
        self.assertEqual(info["controls"]["planet"]["matched"], 1)
        self.assertEqual([x["tic"] for x in rows if x["label"] == "P"], [30])
        self.assertEqual(json.loads(sr.vectors(rows)), [x["vector"] for x in rows])
        self.assertNotIn(b"planet", sr.vectors(rows))
        pred = prospect.assign(rows, {sr.MODEL: [0, 0, 1, 0]})
        report = sr.quality(rows, pred)[sr.MODEL]
        self.assertEqual(report["auroc"], 1)
        self.assertEqual(report["4"], {"quiet": 1, "blend": 1, "planet_match": 1, "planet_miss": 1})
        self.assertEqual(deep_follow.model_rank(pred[0]), 1)
        with self.assertRaises(ValueError):
            sr.quality(rows, pred[:-1])

    def test_other_visits_and_malformed_rows(self):
        a, b, r = self.cases[0]
        for field, value in [
            ("code", "other"),
            ("request", "invalid"),
            ("observed", [{"tic": a["tic"], "sector": 1}]),
            ("index", 0),
            ("vector", list(range(51))),
            ("vector", [float("nan")] * 52),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.collect([(a, b, {**r, field: value})])
        with self.assertRaises(ValueError):
            self.collect([({**a, "held": [10]}, b, r)])
        with self.assertRaises(ValueError):
            self.collect([self.cases[0], self.cases[0]])

    def test_roundtrip(self):
        star, job, row = objects(71, "sky")
        (self.root / "survey-0-1.jsonl").write_text(json.dumps(row))
        model, config = "w", "c"
        inputs = {"survey": [star], "survey.jobs": [job], "train": [{"tic": 70}]}
        train = [{"tic": i, "vector": [i] * 52, "label": k} for i, k in enumerate("PPFFPPFF")]
        (self.root / "learn.json").write_bytes(prospect.encode(train))
        lock = {"hashes": {sr.WEIGHTS: model, sr.CONFIG: config}}
        (self.root / sr.MODEL).mkdir()
        (self.root / sr.WEIGHTS).write_bytes(b"weights")
        with (
            patch.object(sr, "load", side_effect=lambda _, key: inputs[key]),
            patch.object(sr, "locked", return_value=lock),
        ):
            sr.build(self.root, "sky99", 0, 1)
            payload = (self.root / "sky99.vectors.json").read_bytes()
            raw = {
                "task": "screen",
                "adapters": {sr.MODEL: {"w": model, "c": config}},
                "input_sha256": hashlib.sha256(payload).hexdigest(),
                "scores": {"base": [-1], sr.MODEL: [0.5]},
            }
            (self.root / "sky99.raw.json").write_bytes(prospect.encode(raw))
            sr.freeze(self.root, "sky99")
            check = sr.forecast.read(self.root / "sky99/checks.json")[0]
            self.assertEqual(set(check), {"tic", "held", "timing"})
            self.assertEqual(check["held"], [1])
            self.assertEqual(set(check["timing"]), {"period", "epoch", "duration"})
            (self.root / "sky99/repeats.jsonl").touch()
            with self.assertRaises(ValueError):
                sr.rank(self.root, "sky99")
