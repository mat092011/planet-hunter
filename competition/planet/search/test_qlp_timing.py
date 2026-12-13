"""Offline clocks, shifted cadence failures and optional cached TESS controls."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from astropy.io import fits
from scipy.interpolate import CubicHermiteSpline
from scipy.optimize import minimize_scalar

from . import qlp
from . import qlp_timing as qt

DAY = qt.DAY


def _fixture(sector=102):
    h = fits.PrimaryHDU()
    h.header.update(
        ORIGIN="MIT/QLP",
        TELESCOP="TESS",
        EQUINOX=2000,
        RADESYS="ICRS",
        SECTOR=sector,
        CAMERA=2,
        CCD=3,
        RA_OBJ=90.0,
        DEC_OBJ=0.0,
        TICID=23,
    )
    orbit = np.array([209, 209, 210, 210]) if sector == 99 else np.full(4, 215)
    mid = 4071.495 + np.arange(4) * 200 / DAY
    xyz = np.column_stack((np.zeros(4), np.array([500, 500, 500, 499.98]), np.zeros(4))) * qt.LIGHT_KM_S
    apparent = np.array([500.01, 499.99, 500, 500]) if sector == 99 else np.full(4, 2.0)
    raw = mid + (apparent + 1.5) / DAY
    table = fits.BinTableHDU.from_columns(
        [
            fits.Column(name="TIME", format="D", array=raw),
            fits.Column(name="CADENCENO", format="J", array=np.arange(100, 104)),
            fits.Column(name="ORBITID", format="J", array=orbit),
            fits.Column(name="QUALITY", format="J", array=[0, 1, 0, 0]),
            fits.Column(name="DET_FLUX", format="E", array=[1, 2, 3, 4]),
            fits.Column(name="DET_FLUX_ERR", format="E", array=[0.1, 0.1, 0.1, 0]),
        ]
    )
    table.header.update(
        TIMEREF="SOLARSYSTEM",
        TIMESYS="TDB",
        BJDREFI=2457000,
        BJDREFR=0,
        TIMEUNIT="d",
        TIMEDEL=200 / DAY,
        RA_OBJ=90.0,
        DEC_OBJ=0.0,
        TICID=23,
    )
    return h, table, {sector: qt.SectorClock(100, orbit, mid, xyz)}


class TestTiming(unittest.TestCase):
    def test_projection_and_stagger(self):
        h, table, cal = _fixture()
        raw = table.data["TIME"].copy()
        t, audit = qt.corrected_times(h.header, table, cal)
        json.dumps(audit, allow_nan=False)
        self.assertEqual(audit["replaced"], 4)
        self.assertEqual(audit["camera_stagger_s"], 1.5)
        np.testing.assert_array_equal(raw, table.data["TIME"])
        np.testing.assert_allclose((t - cal[102].midpoint) * DAY, [501.5, 501.5, 501.5, 501.48], atol=1e-6, rtol=0)
        h.header["RA_OBJ"] = table.header["RA_OBJ"] = 270
        t, _ = qt.corrected_times(h.header, table, cal)
        self.assertAlmostEqual((t[0] - cal[102].midpoint[0]) * DAY, -498.5, places=5)

    def test_sector99_only_changes_second_orbit(self):
        h, table, cal = _fixture(99)
        t, audit = qt.corrected_times(h.header, table, cal)
        self.assertEqual(audit["replaced"], 2)
        np.testing.assert_array_equal(t[:2], table.data["TIME"][:2])
        self.assertAlmostEqual((t[-1] - table.data["TIME"][-1]) * DAY, -0.02, places=5)
        table.data["TIME"][2:] += 200 / DAY
        with self.assertRaises(ValueError):
            qt.corrected_times(h.header, table, cal)

    def test_quality_filter_and_product(self):
        h, table, cal = _fixture()
        buf = io.BytesIO()
        fits.HDUList([h, table]).writeto(buf)
        name = qlp.pattern(102).format(tic=23)
        meta, raw = qt.photometry(buf.getvalue(), name, cal)
        t, _ = qt.corrected_times(h.header, table, cal)
        self.assertEqual(meta["n"], 2)
        np.testing.assert_array_equal(raw["flux"], [1, 3])
        np.testing.assert_array_equal(raw["time"], t[[0, 2]])
        with self.assertRaises(ValueError):
            qt.photometry(buf.getvalue(), name.replace("v01", "v02"), cal)

    def test_reject_bad_cadence_time_or_orbit(self):
        for field, value in (
            ("TIME", np.nan),
            ("TIME", 4071.4975),
            ("CADENCENO", 100),
            ("CADENCENO", 105),
            ("ORBITID", 216),
        ):
            h, table, cal = _fixture()
            table.data[field][1] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                qt.corrected_times(h.header, table, cal)
        h, table, cal = _fixture()
        table.data["TIME"] += 200 / DAY
        with self.assertRaises(ValueError):
            qt.corrected_times(h.header, table, cal)
        table.data["TIME"] -= 200 / DAY
        cal[102].orbit[2] = -1
        with self.assertRaises(ValueError):
            qt.corrected_times(h.header, table, cal)

    def test_reject_bad_metadata(self):
        for key, value in (
            ("SECTOR", 105),
            ("CAMERA", 0),
            ("ORIGIN", "SPOC"),
            ("TIMESYS", "UTC"),
            ("BJDREFR", 0.5),
            ("TIMEDEL", 120 / DAY),
            ("TICID", 2),
            ("DEC_OBJ", 85),
        ):
            h, table, cal = _fixture()
            hdr = h.header if key in h.header else table.header
            hdr[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                qt.corrected_times(h.header, table, cal)

    def test_hermite_units_and_gaps(self):
        with patch.object(qt, "INTERVALS", {102: ((215, 100, 102, 104), (216, 107, 109, 111))}):
            rows = {}
            for c in (100, 102, 104, 107, 109, 111):
                camera = 1 if c != 104 else 4
                seconds = (c - 100) * 200 + qt.CAMERA_SECONDS[camera]
                rows[c] = {
                    "mid": 4100 + seconds / DAY,
                    "camera": camera,
                    "xyz": [seconds * 2, 0.0, 0.0],
                    "velocity": [2.0, 0.0, 0.0],
                }
            clock = qt._expand(rows)[102]
            np.testing.assert_allclose(clock.xyz[:5, 0], [0, 400, 800, 1200, 1600], atol=1e-5, rtol=0)
            self.assertTrue(np.all(np.isnan(clock.midpoint[5:7])))
            self.assertEqual(clock.orbit[6], -1)
            with self.assertRaises(ValueError):
                clock.xyz[0] = 0

    def test_untrusted_table(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "table.json"
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                qt.load_calibration(path)


# Development checks on cached files only. Times and periods are in days, duration in hours.
_CONTROLS = {
    99: (102691227, 4047.15, 1.20987, 3.09765),
    100: (102691227, 4074.98, 1.20986, 3.09793),
    101: (301956407, 4101.09, 1.83135, 2.42738),
    102: (350213888, 4127.03, 0.502569, 2.1974),
    103: (301956407, 4152.37, 1.83137, 2.43671),
    104: (49615683, 4179.43, 1.18161, 2.82717),
}


def _lag_seconds(times, phase, flux, xs, ys):
    def loss(offset):
        template = np.interp(times * DAY + offset, xs, ys)
        design = np.column_stack([np.ones(len(times)), phase, template])
        resid = np.linalg.lstsq(design, flux, rcond=None)[1]
        return resid[0] if len(resid) else np.inf

    return minimize_scalar(loss, bounds=(-600, 600), method="bounded").x


def _eclipses(spoc, qlp_data, t, sector):
    # The window mask is identical for both timing conventions.
    ok = (spoc.QUALITY == 0) & (spoc.SAP_FLUX > 0) & np.isfinite(spoc.SAP_FLUX) & np.isfinite(spoc.TIME)
    x = spoc.TIME[ok] * DAY
    y = spoc.SAP_FLUX[ok].astype(float) / np.median(spoc.SAP_FLUX[ok])
    covered = np.zeros(len(t), dtype=bool)
    for segment in np.split(x, np.flatnonzero(np.diff(x) > 150) + 1):
        if len(segment) > 1:
            covered |= (t * DAY > segment[0] + 820) & (t * DAY < segment[-1] - 820)
    flux = qlp_data.SAP_FLUX.astype(float)
    _, epoch, period, hours = _CONTROLS[sector]
    cycle = np.rint((t - epoch) / period).astype(int)
    phase = (t - (epoch + period * cycle)) * 24 / hours
    keep = covered & (qlp_data.QUALITY == 0) & (flux > 0) & np.isfinite(flux) & (np.abs(phase) < 0.95)
    for n in np.unique(cycle[keep]):
        m = keep & (cycle == n)
        if (
            m.sum() < hours * 3600 / 200 * 1.35
            or np.min(phase[m]) > -0.7
            or np.max(phase[m]) < 0.7
            or np.max(np.diff(t[m])) * DAY > 800
        ):
            continue
        yield [_lag_seconds(times[m], phase[m], flux[m], x, y) for times in (qlp_data.TIME, t)]


@unittest.skipUnless(os.environ.get("HALO_TIMING_CACHE"), "cached public development controls optional")
class TestTimingControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["HALO_TIMING_CACHE"])
        cls.cal = qt.load_calibration(cls.root / "calibration.json")

    def test_rebuild(self):
        self.assertEqual(qt._rows(self.root, None), (self.root / "calibration.json").read_bytes())

    def test_horizons(self):
        content = (self.root / "horizons-2025-07-01-2026-07-31.txt").read_text()
        body = content.split("$$SOE")[1].split("$$EOE")[0]
        ep = np.loadtxt(io.StringIO(body), delimiter=",", usecols=[0, 2, 3, 4, 5, 6, 7])
        ref = CubicHermiteSpline(ep[:, 0] - 2457000, ep[:, 1:4], ep[:, 4:] * DAY, extrapolate=False)
        for s, clock in self.cal.items():
            k = np.isfinite(clock.midpoint)
            distance = np.linalg.norm(clock.xyz[k] - ref(clock.midpoint[k]), axis=1)
            self.assertLess(distance.max() / qt.LIGHT_KM_S, 0.143)
            for _, a, b, c in qt.INTERVALS[s]:
                t0, tm, t1 = clock.midpoint[np.array([a, b, c]) - clock.first]
                self.assertLess(abs(tm - (t0 + (t1 - t0) * (b - a) / (c - a))) * DAY, 0.001)

    def test_cutout_clocks(self):
        count = 0
        for s, clock in self.cal.items():
            with fits.open(self.root / f"anchor-{s}.fits") as h:
                hdr, d = h[0].header, h[1].data
                t, report = qt.corrected_times(hdr, h[1], self.cal)
                if s <= 98:
                    np.testing.assert_array_equal(t, d.TIME)
                    self.assertLess(
                        max(abs(v) for row in report["orbits"] for v in row["estimate_minus_file_s"]), 0.081
                    )
                mid = clock.midpoint[d.CADENCENO - clock.first] + qt.CAMERA_SECONDS[hdr["CAMERA"]] / DAY
                with ZipFile(self.root / f"cut-{s}.zip") as z, fits.open(io.BytesIO(z.read(z.namelist()[0]))) as f:
                    for key in ("SECTOR", "CAMERA", "CCD"):
                        self.assertEqual(f[0].header[key], hdr[key])
                    cut = f[1].data
                    raw = cut.TIME - cut.TIMECORR
                    keep = (cut.QUALITY == 0) & np.isfinite(raw)
                    self.assertTrue(np.isfinite(raw[0]))
                    cad = f[0].header["FFIINDEX"] + np.rint((raw[keep] - raw[0]) * 432).astype(int)
                    _, i, j = np.intersect1d(cad, d.CADENCENO, return_indices=True)
                    self.assertEqual(len(i), len(cad))
                    self.assertLess(np.max(np.abs(mid[j] - raw[keep][i])) * DAY, 2)
                    rows, target_clock, audit = qt.match_cutout(hdr, h[1], f, self.cal)
                    self.assertEqual(audit["cutout"]["matched"], len(i))
                    np.testing.assert_array_equal(rows, np.flatnonzero(keep)[i])
                    np.testing.assert_array_equal(target_clock, t[j])
                    f[0].header["FFIINDEX"] += 1
                    with self.assertRaises(ValueError):
                        qt.match_cutout(hdr, h[1], f, self.cal)
                    count += len(i)
        self.assertEqual(count, 120302)

    def test_spoc_photometry(self):
        lags = []
        count = 0
        for s, (tic, *_) in _CONTROLS.items():
            clock = self.cal[s]
            path = self.root / qlp.pattern(s).format(tic=tic)
            spoc = next(self.root.glob(f"tess*-s{s:04d}-{tic:016d}-*lc.fits"))
            with fits.open(path) as h, fits.open(spoc) as f:
                self.assertEqual(h[0].header["TICID"], tic)
                self.assertEqual(f[0].header["TICID"], tic)
                q, d = h[1].data, f[1].data
                t, _ = qt.corrected_times(h[0].header, h[1], self.cal)
                mid = clock.midpoint[q.CADENCENO - clock.first] + qt.CAMERA_SECONDS[h[0].header["CAMERA"]] / DAY
                tc = d.TIME - d.TIMECORR
                use = np.isfinite(tc) & (d.QUALITY == 0)
                ref = tc[use]
                idx = np.searchsorted(ref, mid).clip(1, len(ref) - 1)
                ok = (mid >= ref[0]) & (mid <= ref[-1]) & ((ref[idx] - ref[idx - 1]) * DAY < 125)
                diff = ((t - mid)[ok] - np.interp(mid[ok], ref, d.TIMECORR[use])) * DAY
                self.assertLess(np.max(np.abs(diff)), 0.1)
                count += len(diff)
                lags.extend(_eclipses(d, q, t, s))
        self.assertEqual(count, 55301)
        self.assertEqual(len(lags), 99)
        absolute = np.abs(lags)
        np.testing.assert_allclose(np.median(absolute, axis=0), [154.59, 7.56], atol=0.02)
        self.assertLess(absolute[:, 1].max(), 30)
