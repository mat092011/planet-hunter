"""The worked example and a user's own search must respect the discovery/hold boundary."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from competition.planet.search import deep, hunt, packets


def signal():
    return {"period": 2.25, "epoch": 2345.67, "duration": 0.1, "depth_ppm": 2365.0, "vector": [3.0] * 40}


def detection(task, client, cache):
    return {
        "tic": task["tic"],
        "request": deep.digest(task),
        "status": "searched",
        "peaks": [signal()],
        "observed": [{"tic": task["tic"], "sector": s} for s in task["discovery"]],
    }


def held(task, client, cache):
    fit = {**task["timing"], "depth_ppm": 2150.0, "n": 6, "snr": 5.1, "weakest_drop_snr": 3.1}
    return {
        "tic": task["tic"],
        "request": deep.digest(task),
        "channels": {"flux": fit, "sap": fit},
        "observed": [{"tic": task["tic"], "sector": s} for s in task["held"]],
    }


def scores(vectors):
    weights = hunt.read(packets.HERE / "results/forecast-replay.json")["adapters"]["e3s3217"]
    return {
        "task": "forecast",
        "cases": 2,
        "input_sha256": hashlib.sha256(vectors).hexdigest(),
        "adapters": {"models": weights},
        "scores": {"models": [-1.0, 0.5], "base": [0.5, -1.0]},
    }


class SearchTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.out = Path(work.name) / "result"
        self.targets = [{**hunt.EXAMPLE, "tic": i, "discovery": [36, 37], "held": [55, 58]} for i in [51, 33]]
        owner = patch.object(hunt.deep_rank, "preferred", return_value=0)
        owner.start()
        self.addCleanup(owner.stop)

    def prepare(self):
        with patch.object(deep, "scan", side_effect=detection) as scan:
            proposals = hunt.detect(self.out, self.targets, None, None)
        self.assertEqual([r["tic"] for r in proposals], [33, 51])
        self.assertEqual(scan.call_count, 2)
        for args, _ in scan.call_args_list:
            self.assertNotIn("held", args[0])
            self.assertNotIn("period", args[0])
            self.assertEqual(args[0]["discovery"], [36, 37])
        vectors = (self.out / "vectors.json").read_bytes()
        hunt.save(self.out, "scores.json", scores(vectors))

    def test_roundtrip(self):
        self.prepare()
        digest = hunt.seal(self.out)
        with patch.object(hunt.deep_reserve, "observe", side_effect=held) as observation:
            results = hunt.verify(self.out, digest, None, None)
        self.assertEqual([x["tic"] for x in results], [51, 33])
        self.assertEqual(results[0]["base_rank"], 2)
        self.assertEqual(results[0]["forecast_rank"], 1)
        self.assertEqual(results[0]["planet_radius"], "withheld")
        self.assertTrue(all(x["supported"] for x in results))
        self.assertEqual(observation.call_count, 2)
        for args, _ in observation.call_args_list:
            self.assertEqual(args[0]["held"], [55, 58])
            self.assertEqual(args[0]["timing"]["period"], 2.25)
        self.assertEqual(len((self.out / "review.csv").read_text().splitlines()), 3)
        with self.assertRaises(FileExistsError):
            hunt.verify(self.out, digest, None, None)

    def test_rejects_bad_splits(self):
        for changed in (
            {"held": [36]},
            {"held": []},
            {"discovery": [36]},
            {"held": [57, 57]},
            {"radius": 0},
            {"radius": float("nan")},
            {"tic": True},
            {"held": [99]},
            {"period": 1.2},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                hunt.validate([{**self.targets[0], **changed}])
        with self.assertRaises(ValueError):
            hunt.validate([hunt.EXAMPLE, hunt.EXAMPLE])

    def test_clock_modified_before_and_after_ranking(self):
        self.prepare()
        path = self.out / "proposals.json"
        original = path.read_bytes()
        rows = json.loads(original)
        rows[0]["signal"]["period"] = 0.7
        path.write_text(json.dumps(rows))
        with self.assertRaisesRegex(ValueError, "Selected signal"):
            hunt.seal(self.out)
        path.write_bytes(original)
        digest = hunt.seal(self.out)
        with patch.object(hunt.deep_reserve, "observe") as observer:
            with self.assertRaisesRegex(ValueError, "Changed ranking"):
                hunt.verify(self.out, "0" * 64, None, None)
            path.write_text(json.dumps(rows))
            with self.assertRaisesRegex(ValueError, "Changed evidence"):
                hunt.verify(self.out, digest, None, None)
            observer.assert_not_called()

    def test_wrong_score_payload(self):
        self.prepare()
        proposals = hunt.read(self.out / "proposals.json")
        vectors = (self.out / "vectors.json").read_bytes()
        for change in (
            {"cases": 1},
            {"task": "screen"},
            {"adapters": {"models": {}}},
            {"input_sha256": "0" * 64},
            {"scores": {"models": [1, 2], "base": [1, float("inf")]}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                hunt.ordered(proposals, vectors, {**scores(vectors), **change})

    def test_refit_in_reserve_is_an_error(self):
        self.prepare()
        digest = hunt.seal(self.out)

        def shifted(task, client, cache):
            data = held(task, client, cache)
            data["channels"]["flux"]["epoch"] += 0.1
            return data

        with (
            patch.object(hunt.deep_reserve, "observe", side_effect=shifted),
            self.assertRaisesRegex(ValueError, "fixed"),
        ):
            hunt.verify(self.out, digest, None, None)

    def test_unavailable_stays_unknown(self):
        self.prepare()
        digest = hunt.seal(self.out)

        def missing(task, client, cache):
            return {**held(task, client, cache), "channels": {}, "observed": []}

        with patch.object(hunt.deep_reserve, "observe", side_effect=missing):
            results = hunt.verify(self.out, digest, None, None)
        self.assertEqual(len(results), 2)
        self.assertTrue(all(not r["available"] and not r["fixed"] and r["held_ppm"] is None for r in results))
