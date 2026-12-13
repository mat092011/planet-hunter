"""Independent exposure assignments and equal-weight dimming estimates."""

import json
import unittest

import numpy as np

from competition.planet.search import small, transit_fit


class AdditionalPointings(unittest.TestCase):
    def setUp(self):
        self.target = {
            "tic": 1,
            "ra": 123.0,
            "dec": 45.0,
            "used": [1, 7],
            "new": [2],
            "detectors": [[1, 3, 4], [2, 1, 2]],
        }

    def test_returned_detector_can_be_missing(self):
        rows = small.tasks(self.target)
        self.assertEqual(rows, [(1, 1, 3, 4, 123.0, 45.0), (1, 2, 1, 2, 123.0, 45.0)])

    def test_repeated_or_mislabeled_visits(self):
        for args in ({"new": [1, 2]}, {"new": []}, {"used": [1, 1]}, {"new": [2, 2]}, {"detectors": [[2, 1, 1]] * 2}):
            with self.assertRaises(ValueError):
                small.tasks({**self.target, **args})

    def test_complete_plan(self):
        plan = json.loads(small.PLAN.read_bytes())["targets"]
        self.assertEqual(len(plan), 11)
        self.assertEqual(len({t["tic"] for t in plan}), len(plan))
        self.assertEqual(sum(len(small.tasks(t)) for t in plan), 335)
        self.assertEqual(sum(len(t["new"]) for t in plan), 18)
        self.assertEqual(sum(bool(t["new"]) for t in plan), 7)

    def test_no_previous_events_in_new_pool(self):
        clock = {"period": 3.0, "epoch": 21.0, "duration": 0.1, "ingress_fraction": 0.12}
        x = np.arange(-70, 71) / 288
        shape = transit_fit.trapezoid(x, 0.1, 0.12, 1 / 288)
        data = []
        for j, depth in enumerate([4.0, -3.0, 5.0]):
            time = 21 + 3 * j + x
            flux = 1000 + 5 * x - depth * shape
            data.append((j + 1, time, flux[:, None], np.ones((len(x), 1))))
        result = small.compare(data, clock, [2], ["test"])["test"]
        self.assertAlmostEqual(result["new"]["mean"], -3.0)
        self.assertAlmostEqual(result["prior"]["mean"], 4.5)
        self.assertAlmostEqual(result["all"]["mean"], 2.0)
        self.assertEqual(result["all"]["n"], 3)
        self.assertIsNone(result["opposite"])
