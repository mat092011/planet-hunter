"""Cross-check image provenance, including silent dropouts in concurrent runs."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from competition.planet.search import bulk_position as bp


class PositionBatch(unittest.TestCase):
    def setUp(self):
        self.timing = {"period": 2.0, "epoch": 1796.4, "duration": 0.1}
        self.visits = [
            {"tic": 7, "camera": 2, "ccd": 1, "ra_obj": 35.1, "dec_obj": -67.2, "sector": s} for s in (11, 13, 35)
        ]
        self.job = {"tic": 7, "visits": self.visits, "timing": self.timing, "refitted": False}
        self.item = {
            "tic": 7,
            "request": bp.deep.digest(self.job),
            "sectors": [{**v, "target_radec": [35.1, -67.2], **self.timing} for v in self.visits[:2]],
            "failures": [[35, "unavailable"]],
        }

    def test_out_of_order(self):
        self.item["sectors"].reverse()
        bp.validate(self.item, self.job)

    def test_incomplete_or_duplicate(self):
        for errors in ([], [[11, "unavailable"]], [[35, ""]], [[21, "missing"]], 2 * self.item["failures"]):
            with self.assertRaises(ValueError):
                bp.validate({**self.item, "failures": errors}, self.job)
        with self.assertRaises(ValueError):
            bp.validate({**self.item, "request": "old"}, self.job)

    def test_other_detector_or_ephemeris(self):
        for key, bad in (("tic", 9), ("epoch", 0.0), ("target_radec", [35.2, -67.2]), ("camera", 3), ("sector", 12)):
            wrong = deepcopy(self.item)
            wrong["sectors"][0][key] = bad
            with self.assertRaises(ValueError):
                bp.validate(wrong, self.job)

    def test_visit_choice(self):
        data = [dict(**v, n=n) for v, n in zip(self.visits, [13, 15, 15], strict=True)]
        x = {"signal": self.timing, "observed": data[:2], "repeat_meta": data[2:], "unused": [50]}
        with (
            patch.object(bp.deep_follow, "subset", return_value={7: x}),
            patch.object(bp.deep_follow, "read", return_value={"trapezoid": {}}),
        ):
            jobs = bp.recipe(bp.Path("."), 2)
            self.assertEqual(jobs, [dict(self.job, visits=self.visits[1:])])
            x["unused"].append(35)
            with self.assertRaises(ValueError):
                bp.recipe(bp.Path("."), 2)
            with self.assertRaises(ValueError):
                bp.recipe(bp.Path("."), 1)
