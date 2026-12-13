"""Guards for recurrence prediction and the held sample."""

import json
import tempfile
import unittest
from pathlib import Path

from competition.planet.search import forecast as fore
from competition.planet.search import prospect, scout_text


def example(tic, ra, kind, dec=0):
    return {"tic": tic, "ra": ra, "dec": dec, "vector": [tic] * 40, "repeat": kind, "survey": "test"}


class Forecast(unittest.TestCase):
    def test_sky_veto(self):
        ref = [example(1, 0, "absent"), example(2, 31, "fixed", 89.8)]
        test = [example(3, 359.98, "absent"), example(4, 33, "fixed", 89.8), example(5, 359.96, "independent")]
        self.assertEqual(fore.nearby(ref, test), {3, 4})
        self.assertEqual([fore.region(k) for k in (0, 59, 60, 269, 270, 300)], [True, True, False, False, True, False])

    def test_resampling(self):
        ex = [
            example(1, 0, "refit"),
            example(2, 359.98, "independent"),
            example(3, 157, "fixed"),
            example(4, 124, "unavailable"),
            example(5, 62, "refit"),
            example(6, 5, "unavailable"),
        ]
        ex.extend(example(i, i + 62, "absent") for i in range(7, 20))
        train, val, near = fore.sample(ex)
        self.assertEqual(near, [2])
        self.assertEqual([x["tic"] for x in val], [1, 6])
        self.assertEqual([x["tic"] for x in train if x["label"] == "R"], [3])
        self.assertEqual(len(train), 4)
        self.assertGreaterEqual(min(x["tic"] for x in train if x["label"] == "U"), 7)
        self.assertEqual(fore.sample(ex)[0], train)

    def test_seal_and_evaluate(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            (path / "followup.jsonl").touch()
            with self.assertRaisesRegex(ValueError, "opened"):
                fore.collect([path], [], False)
            lead = {"tic": 5, "discovery": [19, 20], "held": [10, 19]}
            (path / "leads.json").write_bytes(prospect.encode([lead]))
            with self.assertRaisesRegex(ValueError, "overlap"):
                fore.collect([path], [5], True)
            (path / "followup.jsonl").unlink()
            (path / "early.jsonl").write_text(json.dumps({"tic": 5, "vector": [123] * 40}))
            with self.assertRaisesRegex(ValueError, "leakage"):
                fore.collect([path], [], False)

    def test_nonrecoveries_count_even_with_unavailable(self):
        r = [example(i, 90, k) for i, k in enumerate(("refit", "unavailable", "fixed", "independent"))]
        ranks = prospect.assign(r, {fore.MODEL: [1, 1, 1, 1]})
        for row in ranks:
            row["repeat"] = r[row["tic"]]["repeat"]
        stats = fore.metrics(ranks)
        self.assertEqual(stats["methods"][fore.MODEL]["top20"], {"n": 4, "fixed": 1, "recovered": 2})
        self.assertEqual(stats["methods"][fore.MODEL]["ap"], 0.5)

    def test_prompt(self):
        plain = scout_text.prompt(list(range(40)))
        alt = scout_text.prompt(list(range(40)), forecast=True)
        self.assertIn("planet P or false positive F", plain)
        self.assertIn("U for no recovery", alt)
        self.assertEqual(plain.split("Missing", 1)[1], alt.split("Missing", 1)[1])
        with self.assertRaises(ValueError):
            scout_text.prompt([1] * 41, forecast=True)
