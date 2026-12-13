"""Spatial controls with injected transits and no archive access."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

from .pixels import vet_pixels
from .pixels_gaia import neighbors
from .pixels_measure import localize, measure_events
from .pixels_stack import combine_pixels

_CADENCE = 1 / 720
_Y, _X = np.indices((11, 11))
_APERTURE = np.hypot(_X - 5, _Y - 5) <= 2.1
_VALID = np.ones_like(_APERTURE, dtype=bool)
_TARGET = np.array([5.0, 5.0])


def _data(dx=0.0, dy=0.0, amplitude=50):
    time = np.arange(720 * 5) * _CADENCE
    stars = 100 + 1000 * np.exp(-((_X - 5) ** 2 + (_Y - 5) ** 2) / 1.2)
    source = amplitude * np.exp(-((_X - 5 - dx) ** 2 + (_Y - 5 - dy) ** 2) / 1.28)
    in_dip = np.abs(time % 1 - 0.5) < 0.05
    flux = stars + 10 * time[:, None, None] - in_dip[:, None, None] * source
    return time, flux, np.full_like(flux, 2.0)


def _one(sector, dx=0.0, dy=0.0, amplitude=50.0, rotation=0.0):
    events, expected = measure_events(*_data(dx, dy, amplitude), 1, 0.5, 0.1, _CADENCE)
    report = localize(events, expected, _TARGET, _APERTURE, _VALID)
    cosine, sine = np.cos(rotation), np.sin(rotation)
    report.update(
        tic=1234,
        sector=sector,
        period=1,
        epoch=0.5,
        duration=0.1,
        tangent_arcsec_per_pixel=[[20 * cosine, -20 * sine], [20 * sine, 20 * cosine]],
    )
    return report


def _wcs():
    w = WCS(naxis=2)
    w.wcs.crpix = [6.0, 6.0]
    w.wcs.crval = [125.0, 0.0]
    w.wcs.cdelt = [20 / 3600, 20 / 3600]
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    return w


def _fixture(path):
    time, flux, err = _data()
    quality = np.zeros(len(time), dtype=int)
    quality[np.abs(time - 0.5) < 0.08] = 1
    cols = [
        fits.Column(name="TIME", format="D", array=time),
        fits.Column(name="QUALITY", format="J", array=quality),
        fits.Column(name="FLUX", format="121E", dim="(11,11)", array=flux),
        fits.Column(name="FLUX_ERR", format="121E", dim="(11,11)", array=err),
    ]
    primary = fits.PrimaryHDU()
    primary.header.update(SECTOR=1, CAMERA=2, CCD=3)
    pixels = fits.BinTableHDU.from_columns(cols, name="PIXELS")
    pixels.header.update(
        TICID=1234, TIMESYS="TDB", BJDREFI=2457000, TIMEUNIT="d", TIMEDEL=_CADENCE, RA_OBJ=125, DEC_OBJ=0
    )
    aperture = fits.ImageHDU(data=(1 + 2 * _APERTURE).astype("i4"), header=_wcs().to_header(), name="APERTURE")
    fits.HDUList([primary, pixels, aperture]).writeto(path)


class PixelTest(unittest.TestCase):
    def test_quality_mask_and_wcs(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "target.fits"
            _fixture(target)
            r = vet_pixels(1234, 1, 1, 0.5, 0.1, folder, tpf=target)
            json.dumps(r, allow_nan=False)
            self.assertEqual((r["n_events"], r["n_expected"]), (4, 5))
            self.assertAlmostEqual(r["offset_px"], 0, places=4)
            self.assertEqual(r["status"], "consistent")
            with self.assertRaisesRegex(ValueError, "TIC or sector"):
                vet_pixels(1235, 1, 1, 0.5, 0.1, folder, tpf=target)
            with self.assertRaisesRegex(ValueError, "BTJD"):
                vet_pixels(1234, 1, 1, 2457000.5, 0.1, folder, tpf=target)

    def test_missing_flank(self):
        t, f, e = _data()
        select = t > 0.46
        events, n = measure_events(t[select], f[select], e[select], 1, 0.5, 0.1, _CADENCE)
        self.assertEqual((len(events), n), (4, 5))
        self.assertEqual(events[0].center, 1.5)
        self.assertAlmostEqual(events[0].drop[5, 5], 50)
        self.assertGreater(events[0].variance[5, 5], 0)

    def test_off_target(self):
        event = _one(1, dx=2.0, dy=-0.5)
        self.assertEqual(event["status"], "offset")
        self.assertIn("shallower_core", event["flags"])
        np.testing.assert_allclose(event["source_px"], [7.0, 4.5], atol=0.01)
        self.assertAlmostEqual(event["offset_px"], np.hypot(2.0, 0.5), places=3)

    def test_no_dimming(self):
        result = _one(1, amplitude=0.0)
        self.assertEqual(result["status"], "inconclusive")
        self.assertIn("weak_dip", result["flags"])
        self.assertEqual(localize([], 4, _TARGET, _APERTURE, _VALID)["status"], "inconclusive")

    def test_aperture_missing(self):
        events, n = measure_events(*_data(), 1, 0.5, 0.1, _CADENCE)
        mask = _VALID.copy()
        mask[5, 5] = False
        report = localize(events, n, _TARGET, _APERTURE, mask)
        self.assertIn("incomplete_aperture", report["flags"])
        self.assertIsNone(report["depth_ppm"])

    def test_combine_rotated_fits(self):
        # The same eastern source moves from a column to a row after the camera rotates.
        first = _one(1, dx=2.0)
        second = _one(2, dy=-2.0, rotation=np.pi / 2, amplitude=20.0)
        result = combine_pixels([first, second])
        self.assertEqual(result["status"], "offset")
        self.assertIn("heterogeneous_depths", result["flags"])
        self.assertEqual((result["east_arcsec"], result["north_arcsec"]), (40, 0))
        self.assertEqual(combine_pixels([_one(1), _one(2)])["status"], "consistent")
        self.assertEqual(combine_pixels([_one(1), first | {"sector": 2}])["status"], "inconclusive")

    def test_combination_requires_same_ephemeris(self):
        first = _one(1)
        self.assertEqual(combine_pixels([first])["status"], "inconclusive")
        with self.assertRaisesRegex(ValueError, "one result"):
            combine_pixels([first, first])
        with self.assertRaisesRegex(ValueError, "same epoch"):
            combine_pixels([first, first | {"sector": 2, "epoch": 0.55}])

    def test_gaia_neighbor_match(self):
        result = _one(1, dx=2)
        rows = [
            {"source_id": "A", "ra": "125", "dec": "0", "pmra": "0", "pmdec": "0", "phot_g_mean_mag": "10"},
            {
                "source_id": "B",
                "ra": str(125 + 40 / 3600),
                "dec": "0",
                "pmra": "",
                "pmdec": "",
                "phot_g_mean_mag": "14",
            },
        ]
        with patch(__package__ + ".pixels_gaia._cone", return_value=(rows, "fixture", "sha")):
            stars = neighbors(_wcs(), 1444, result, Path())
        self.assertEqual(stars["nearest_target_id"], "A")
        self.assertIn("neighbor_match", stars["flags"])
        self.assertEqual(stars["sources"][0]["id"], "B")
        self.assertFalse(stars["sources"][0]["motion_known"])


if __name__ == "__main__":
    unittest.main()
