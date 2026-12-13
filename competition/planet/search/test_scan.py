"""Sky-coordinate signs, observation units, source injection, and scan-group controls."""

import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

from competition.planet.search import astrometry, scan, scan_stress


class ScanProjection(unittest.TestCase):
    def setUp(self):
        plan = {"grid_mas": [125, 200, 300, 400], "angles_deg": list(range(0, 360, 15))}
        self.xy = scan.grid(plan)
        u = np.linspace(-9, 9, 181)
        self.psf = CubicSpline(u, np.exp(-(u**2) / 2) / np.sqrt(2 * np.pi), extrapolate=False)
        transit = np.repeat(np.arange(32), 4)
        angles = transit * 2 * np.pi / 32
        x = np.arange(18) - 8.5 + np.tile([-0.3, 0.1, 0.3, -0.1], 32)[:, None]
        y = 500 + 15 * x + 5e4 * scan.line(self.psf, x)
        self.data = (transit, angles, np.full(len(angles), 59.0), x, y)

    def test_positions_angles(self):
        np.testing.assert_allclose(self.xy[[0, 6, 12]], [[0, 125], [125, 0], [0, -125]], atol=1e-10)
        self.assertIsNone(scan.peak(np.full(len(self.xy), np.nan), self.xy))

    def test_nuisance_terms_cancel(self):
        x, y = self.data[-2:]
        y = y + 100 * scan.line(self.psf, x, 1)
        res, _, _, beta = scan.fit_primary(y, x, self.psf)
        self.assertLess(float(np.max(abs(res))), 1e-9)
        np.testing.assert_allclose(beta[0], [500, 15, 5e4, 100], atol=1e-7)

    def test_missing_and_truncated_scans(self):
        self.assertIsNone(scan.windows([]))
        self.assertIsNone(scan.windows([({"g_class": 2, "shape_af": [10] * 18}, {"source_id": 1})]))
        with self.assertRaises(ValueError):
            scan.scores(np.ones((7, 4)))
        test = np.ones((12, 4))
        test[:5, 0] = np.nan
        test[:4, 1] = np.nan
        test[0, 2:] = 1e6
        np.testing.assert_allclose(scan.scores(test), [np.nan, 1, 1, 1])

    def test_projected_and_count_space_injections(self):
        ids, s, _, response = scan.measurements(self.data, self.xy, self.psf, self.psf, inject=True)
        self.assertEqual(len(ids), 32)
        self.assertLess(float(np.nanmax(abs(s))), 1e-7)
        rate = scan.recover(self.xy, s, response, 0.1, 1)
        self.assertTrue(rate.all())
        self.assertFalse(scan.recover(self.xy, s, response, 0.1, 1e10).any())
        with self.assertRaises(ValueError):
            scan.recover(self.xy, s, response, -0.1, 1)
        truth = self.xy[53]
        packet = scan_stress.inject(
            self.data,
            np.full(len(self.data[0]), 5e4),
            np.zeros(len(self.data[0])),
            truth,
            0.08,
            self.psf,
            np.random.default_rng(42),
        )
        _, values, _, _ = scan.measurements(packet, self.xy, self.psf, self.psf)
        best = scan.peak(scan.scores(values), self.xy, truth)
        self.assertLessEqual(best["error_mas"], 60)

    def test_digests_are_checked_without_network(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            data = b"example"
            path = folder / "example.parquet"
            path.write_bytes(data)
            row = {"url": scan.BASE + path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            self.assertEqual(scan.archive(folder, row, False), path)
            for bad in [{"bytes": 9}, {"sha256": "abc"}, {"url": "not-a-public-file"}]:
                with self.assertRaises(ValueError):
                    scan.archive(folder, {**row, **bad}, False)


class AlongScan(unittest.TestCase):
    def test_circular_and_alternating_clocks(self):
        time = np.array([4.0, 6.0, 8.0, 10.0, 12.0])
        np.testing.assert_allclose(astrometry.displacement(time, 8, 4, 0), [0, 1, 0, -1, 0], atol=1e-12)
        eccentric = astrometry.displacement(time, 8, 4, 0.405)
        self.assertAlmostEqual(eccentric[1], -eccentric[3])
        self.assertLess(eccentric[1], 1)
        np.testing.assert_allclose(eccentric[::2], 0, atol=1e-12)
        with self.assertRaises(ValueError):
            astrometry.displacement(time, 0, 4, 0)

    def test_identifiable_motion(self):
        rng = np.random.default_rng(123)
        groups = np.repeat(np.arange(40), 4)
        angles = rng.uniform(-np.pi, np.pi, 40)[groups]
        t = rng.uniform(0, 2000, 40)[groups]
        x = np.stack([np.sin(angles), np.cos(angles)], axis=1)
        v = np.column_stack([x, x * t[:, None] / 365.25, rng.normal(size=40)[groups]])
        w = np.ones(len(groups))
        orbit = astrometry.displacement(t, astrometry.CLOCK["period"], astrometry.CLOCK["epoch"], 0)
        y = v @ np.arange(5) + orbit * (x @ [0.12, -0.05])
        fit = astrometry.trial((groups, t, v, y, w), "period", draws=100)
        self.assertAlmostEqual(fit["amplitude_mas"], 0.13)
        np.testing.assert_allclose(fit["east_north_mas"], [0.12, -0.05], atol=1e-10)
        self.assertGreater(fit["leave_scan_out_gain"], 0)
        with self.assertRaises(ValueError):
            astrometry.fit(np.ones((10, 2)), np.ones(10), np.ones(10))

    def test_major_mission_epochs_and_group_ids(self):
        # The Gaia clock counts nanoseconds after TCB J2010.0. Preserve 64-bit scan IDs.
        dr = {
            "transit_id": 91451114891250913,
            "used_by_agis_al": [False, True] + [False] * 8,
            "obs_time_tcb": [0] * 10,
            "obs_time_bary_corr": 0.0,
            "centroid_pos_error_al": [0.3] * 10,
            "agis_source_excess_noise": 0.4,
            "centroid_pos_al": [2.4] * 10,
            "scan_pos_angle": [90] * 10,
            "parallax_factor_al": -0.1,
        }
        groups, t, x, _, w = astrometry.observations([dr])
        self.assertEqual(int(groups[0]), dr["transit_id"])
        self.assertLess(abs(t[0] + 1802.5), 0.0005)
        np.testing.assert_allclose(x[0], [1, 0, -7.5, 0, -0.1], atol=1e-10)
        self.assertAlmostEqual(w[0], 4)
        with self.assertRaises(ValueError):
            astrometry.observations([])
