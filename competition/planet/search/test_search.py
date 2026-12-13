"""Controls for the signal detector, menu scoring and holdout split."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from competition.planet.search import benchmark, photometry, recovery, repeat, review, survey, tess


def observation(period=3.24, seed=240, alternate=False, start=0):
    t = np.arange(start, start + 53, 1 / 144)
    t = t[(t < start + 21) | (t > start + 23)]
    epoch = 0.7
    depth = np.full(t.shape, 0.003)
    if alternate:
        depth[np.rint((t - epoch) / period).astype(int) % 2 == 0] *= 0.6
    y = 1.0 + 0.001 * np.sin(2 * np.pi * t / 12) + np.random.default_rng(seed).normal(scale=0.0007, size=len(t))
    y[np.abs(photometry.phase(t, period, epoch)) < 0.05] -= depth[np.abs(photometry.phase(t, period, epoch)) < 0.05]
    return photometry.flatten(t, y, np.full_like(t, 0.0007))


class SearchTests(unittest.TestCase):
    def test_injected_period_and_recovery(self):
        first = recovery.strongest(observation())
        self.assertAlmostEqual(first["period"], 3.24, delta=0.002)
        self.assertAlmostEqual(first["depth_ppm"], 3000, delta=390)
        other = observation(seed=941, start=59)
        control = recovery.original_ephemeris(other, first)
        self.assertGreater(control["snr"], 18)
        self.assertGreater(control["n"], 10)
        fit = repeat.shifted(other, first)
        self.assertAlmostEqual(fit["period"], 3.24, delta=0.003)
        shifted = dict(first, epoch=first["epoch"] + 0.67)
        self.assertLess(recovery.original_ephemeris(other, shifted)["snr"], 4)

    def test_alternating_eclipses(self):
        check = photometry.diagnostics(observation(alternate=True), 3.24, 0.7, 0.1)
        self.assertGreater(check["odd_even_sigma"], 5)
        self.assertIn("alternating depths", recovery.flags(check))

    def test_no_overlap_or_inverted_time(self):
        series = observation()
        with self.assertRaises(ValueError):
            photometry.join([series, series])
        with self.assertRaises(ValueError):
            photometry.flatten(series.time[::-1], series.flux + 1, series.error)
        with self.assertRaises(ValueError):
            repeat.select_holds([1, 2], [2, 3])
        self.assertEqual(survey.season([1, 2, 3, 5, 6]), ([5, 6], [1, 2, 3]))
        self.assertEqual(survey.season([1, 2, 3]), ([2, 3], [1]))

    def test_archive_keys(self):
        name = "tess2026277215959-s0109-0000000000595279-0311-s_lc.fits"
        self.assertIn("s0109/0000/0000/0059/5279/", tess.location(name))
        with self.assertRaises(ValueError):
            tess.location("../" + name)
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "script_109.txt").write_text(f"no execution {name}")
            self.assertEqual(tess.product_pattern(109, path)[1].format(tic=595279), name)

    def test_keeps_missed_targets(self):
        rows = [{"id": x, "scores": {"a": v}} for x, v in [("a", 10), ("b", None), ("c", 9)]]
        report = benchmark.ranking(rows, "a", {"a", "b"})
        self.assertEqual(report["top10"], 1)
        self.assertEqual(report["precision10"], 0.1)
        self.assertEqual(report["average_precision"], 0.5)
        self.assertEqual(benchmark.period_check(1, 2), "half")
        self.assertEqual(benchmark.period_check(2, 1), "double")

    def test_missing_rv_and_withdrawal(self):
        peak = recovery.strongest(observation())
        hosts = [("dr24", [1.0, 0.1, 1.1, 0.1]), ("dr25", [1.0, 0.05, 1.0, 0.08])]
        before, after = review.cards("control", peak, hosts, ["no repeat"])
        for card in [before, after]:
            outputs = review.read_card(card, {"base": card["answer"], "tuned": card["answer"]})
            self.assertIsNone(outputs["base"]["result"]["mass"]["value"])
            self.assertEqual(review.score(peak, outputs["tuned"]) is None, card is after)
        self.assertNotEqual(before["answer"][0], after["answer"][0])
        self.assertEqual(after["answer"][1:], ["-"] * 3)
