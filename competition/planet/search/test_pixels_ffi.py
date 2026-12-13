"""Exercise TESScut source recovery and clock checks without network access."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from astropy import units as u
from astropy.constants import c
from astropy.coordinates import get_body_barycentric
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS

from . import pixels_ffi, qlp

_TIC = 1234
_CADENCE = 200 / 86400
_clock = {"BJDREFI": 2457000, "TIMESYS": "TDB", "TIMEREF": "SOLARSYSTEM", "TIMEUNIT": "d", "TIMEDEL": _CADENCE}


def _fixture(folder, sector=96, shift=0.0, bad_sector=False, inject_radius=0.0):
    raw = 3900 + _CADENCE * np.arange(5 * 432)
    earth = get_body_barycentric("earth", Time(raw[::60] + 2457000, format="jd", scale="tdb"), ephemeris="builtin")
    # Direction (RA,Dec)=(0,0) sees only the x coordinate.
    target_time = raw + np.interp(raw, raw[::60], (earth.x / c).to_value(u.day))
    q = fits.PrimaryHDU()
    q.header.update(TICID=_TIC, SECTOR=sector, CAMERA=2, CCD=3, RA_OBJ=0.0, DEC_OBJ=0.0, PMRA=0.0, PMDEC=0.0)
    table = fits.BinTableHDU.from_columns([fits.Column(name="TIME", format="D", array=target_time + shift / 86400)])
    table.header.update(**_clock)
    fits.HDUList([q, table]).writeto(folder / qlp.pattern(sector).format(tic=_TIC))
    # Simulate the CCD clock being 45 seconds earlier than the target clock.
    time = target_time - 45 / 86400
    y, x = np.indices((11, 11))
    light = np.exp(-((x - 5 - inject_radius) ** 2 + (y - 5) ** 2) / 1.28)
    star = np.exp(-((x - 5) ** 2 + (y - 5) ** 2) / 1.28)
    sky = 100 + 40 * np.sin((raw - 3900) * 8)
    dip = np.abs(target_time % 1 - 0.5) < 0.05
    flux = sky[:, None, None] + 1000 * star + (150 - 50 * dip[:, None, None]) * light
    quality = (np.abs(target_time - 3900.5) < 0.07).astype(int)
    primary = fits.PrimaryHDU()
    primary.header.update(
        TELESCOP="TESS", SECTOR=sector + int(bad_sector), CAMERA=2, CCD=3, FFI_TYPE="SPOC", RA_OBJ=0.0, DEC_OBJ=0.0
    )
    pixels = fits.BinTableHDU.from_columns(
        [
            fits.Column(name="TIME", format="D", array=time),
            fits.Column(name="TIMECORR", format="D", array=time - raw),
            fits.Column(name="QUALITY", format="J", array=quality),
            fits.Column(name="FLUX", format="121E", dim="(11,11)", array=flux),
            fits.Column(name="FLUX_ERR", format="121E", dim="(11,11)", array=np.full_like(flux, 2.0)),
        ],
        name="PIXELS",
    )
    pixels.header.update(**_clock, TIMEPIXR=0.5)
    w = WCS(naxis=2)
    w.wcs.crval = [0.0, 0.0]
    w.wcs.crpix = [6.0, 6.0]
    w.wcs.cdelt = [20 / 3600, 20 / 3600]
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    stamp = fits.ImageHDU(data=np.ones((11, 11), dtype="i4"), header=w.to_header(), name="APERTURE")
    buf = io.BytesIO()
    fits.HDUList([primary, pixels, stamp]).writeto(buf)
    with ZipFile(folder / f"ffi-{_TIC}-{sector}.zip", "w") as archive:
        archive.writestr("stamp_astrocut.fits", buf.getvalue())


class FfiTest(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.folder = Path(cache.name)
        guard = patch(__package__ + ".tess.session", side_effect=AssertionError("unexpected network"))
        guard.start()
        self.addCleanup(guard.stop)

    def test_quality_and_target_clock(self):
        _fixture(self.folder)
        result = pixels_ffi.vet_ffi(_TIC, 96, 1.0, 3900.5, 0.1, self.folder)
        json.dumps(result, allow_nan=False)
        self.assertAlmostEqual(result["time_check"]["max_ffi_shift_s"], 45.0, places=3)
        self.assertLess(result["time_check"]["max_residual_s"], 1.0)
        self.assertEqual((result["n_events"], result["n_expected"]), (4, 5))
        self.assertIn("fixed", result["apertures"])
        self.assertNotIn("spoc", result["apertures"])
        self.assertAlmostEqual(result["depth_ppm"], 1e6 * 50 / 1150, delta=15.0)
        self.assertGreater(result["depth_err_ppm"], 0.0)
        self.assertEqual(result["status"], "consistent")

    def test_two_sectors_offset(self):
        _fixture(self.folder, 95, inject_radius=2.0)
        _fixture(self.folder, 96, inject_radius=2.0)
        result = pixels_ffi.vet_ffi_sectors(_TIC, [95, 96], 1.0, 3900.5, 0.1, self.folder)
        result = result["combined"]
        self.assertEqual(result["status"], "offset")
        self.assertEqual(result["east_arcsec"], 40)
        self.assertGreater(result["sector_checks"][0]["fixed_snr"], 5)

    def test_misaligned_exposures(self):
        _fixture(self.folder, shift=30.0)
        with self.assertRaisesRegex(ValueError, "exposure matches"):
            pixels_ffi.vet_ffi(_TIC, 96, 1.0, 3900.5, 0.1, self.folder)

    def test_wrong_sector_or_coordinates(self):
        _fixture(self.folder, bad_sector=True)
        with self.assertRaisesRegex(ValueError, "QLP detector"):
            pixels_ffi.vet_ffi(_TIC, 96, 1.0, 3900.5, 0.1, self.folder)
        with self.assertRaisesRegex(ValueError, "coordinates differ"):
            pixels_ffi.vet_ffi(_TIC, 96, 1.0, 3900.5, 0.1, self.folder, ra=0.0, dec=5.0)

    def test_inputs(self):
        with self.assertRaisesRegex(ValueError, "BTJD"):
            pixels_ffi.vet_ffi(_TIC, 96, 1.0, 2460900.5, 0.1, self.folder)
        with self.assertRaisesRegex(ValueError, "distinct"):
            pixels_ffi.vet_ffi_sectors(_TIC, [96, 96], 1.0, 3900.5, 0.1, self.folder)


if __name__ == "__main__":
    unittest.main()
