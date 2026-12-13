"""The original Kepler predictions, ranks and decisions remain sealed across platforms."""

import copy
import math
import unittest

from competition.planet.search import replay, review


def example():
    return {
        "prediction_hash": "original",
        "rows": [
            {"id": target, "scores": dict.fromkeys(review.METHODS, 1.0), "radius": 4.0} for target in ("alpha", "beta")
        ],
    }


class KeplerReplayTests(unittest.TestCase):
    def setUp(self):
        self.raw = example()
        self.new = copy.deepcopy(self.raw)
        self.scores = self.new["rows"][0]["scores"]

    def test_rounding_at_final_place(self):
        self.assertEqual(replay.compare_kepler_ranks(self.new, self.raw), 0)
        self.scores["tuned"] = math.nextafter(1.0, 2.0)
        self.assertEqual(replay.compare_kepler_ranks(self.new, self.raw), 1)
        self.scores["tuned"] = math.nextafter(self.scores["tuned"], 2.0)
        with self.assertRaises(ValueError):
            replay.compare_kepler_ranks(self.new, self.raw)

    def test_rank_change_rejected_even_at_one_float(self):
        self.scores["tuned"] = math.nextafter(1.0, 0.0)
        with self.assertRaisesRegex(ValueError, "ranking"):
            replay.compare_kepler_ranks(self.new, self.raw)

    def test_exact_input_and_model_checks(self):
        self.new["prediction_hash"] = "modified"
        with self.assertRaises(ValueError):
            replay.compare_kepler_ranks(self.new, self.raw)
        self.new["prediction_hash"] = self.raw["prediction_hash"]
        self.new["rows"][0]["radius"] = math.nextafter(4.0, 5.0)
        with self.assertRaises(ValueError):
            replay.compare_kepler_ranks(self.new, self.raw)

    def test_signal_scores_are_inputs(self):
        self.scores["signal"] = math.nextafter(1.0, 2.0)
        with self.assertRaises(ValueError):
            replay.compare_kepler_ranks(self.new, self.raw)

    def test_nonfinite_and_absent(self):
        for value in (None, float("inf"), float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.scores["base"] = value
                replay.compare_kepler_ranks(self.new, self.raw)
