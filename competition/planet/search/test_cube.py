"""Network-free TESSCut byte layout, WCS, timing and aperture checks."""

import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

from competition.planet.search import cube


def _detector(nt=100):
    wcs = WCS(naxis=2)
    wcs.wcs.crval = [30, 0]
    wcs.wcs.crpix = [501, 701]
    wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    wcs.wcs.cdelt = [-0.006, 0.006]
    quality = np.zeros(nt, dtype=int)
    quality[-1] = 2048
    return cube.Cube(
        109,
        3,
        3,
        "url",
        "revision",
        (nt, 2078, 2136),
        wcs,
        np.arange(nt) / 432 + 4318,
        quality,
        quality == 0,
        (30, 0),
        np.tile([0.0058, 0, 0], (nt, 1)),
    )


def _stamp():
    data = np.full((100, 7, 7), 200.0)
    data += np.arange(100)[:, None, None] * 2
    star = np.full(100, 1000.0)
    star[40:45] *= 0.98
    data[:, 3, 3] += star
    data[:, 3, 4] += star * 0.25
    return cube.Stamp(data, np.full_like(data, 2.0), 497, 697, "revision")


def _mock_cube(quality):
    """Provide sparse FITS header and metadata regions without allocating the image."""
    nt = len(quality)
    primary = fits.PrimaryHDU()
    primary.header.update(SECTOR=109, CAMERA=3, CCD=3)
    image = fits.Header()
    image.update(XTENSION="IMAGE", BITPIX=-32, NAXIS=4, NAXIS1=2, NAXIS2=nt, NAXIS3=2136, NAXIS4=2078)
    raw = (primary.header.tostring() + image.tostring()).encode("ascii")
    offset = cube.HEADER + cube._block(nt * 2136 * 2078 * 8)
    columns = [
        fits.Column(name="DQUALITY", format="J", array=quality),
        fits.Column(name="TSTART", format="D", array=4318 + np.arange(nt) / 432),
        fits.Column(name="TSTOP", format="D", array=4318 + (np.arange(nt) + 1) / 432),
    ]
    for key, value in {
        "BARYCORR": 0.001,
        "BJDREFI": 2457000,
        "BJDREFF": 0.0,
        "TIMESYS": "TDB",
        "TIMEREF": "SOLARSYSTEM",
        "TIMEUNIT": "d",
        "BUNIT": "electrons/s",
        "BTC_PIX1": 1068,
        "BTC_PIX2": 1024,
        "RADESYS": "ICRS",
        "CTYPE1": "RA---TAN-SIP",
        "CTYPE2": "DEC--TAN-SIP",
        "CRVAL1": 51.0,
        "CRVAL2": -29.0,
        "CRPIX1": 1069,
        "CRPIX2": 1025,
        "CD1_1": -0.006,
        "CD2_2": 0.006,
        "CD1_2": 0.0,
        "CD2_1": 0.0,
        "A_ORDER": 2,
        "B_ORDER": 2,
        "A_2_0": 0.00001,
        "B_0_2": 0.00001,
        "A_3_0": np.nan,
        "B_3_0": np.nan,
        "WCSNAMEP": "CCD",
    }.items():
        fmt = "12A" if isinstance(value, str) else "J" if isinstance(value, int) else "D"
        columns.append(fits.Column(name=key, format=fmt, array=np.full(nt, value)))
    stream = io.BytesIO()
    fits.BinTableHDU.from_columns(columns).writeto(stream)
    metadata = stream.getvalue()[cube.BLOCK :]
    total = offset + len(metadata)

    def fake(client, url, start, size, **kwargs):
        if start == 0:
            return raw, total, "v"
        return metadata[start - offset : start - offset + size], total, "v"

    return fake


class TestCube(unittest.TestCase):
    def test_exact_ranges_and_cache(self):
        response = Mock(status_code=206, content=b"test")
        response.headers = {"Content-Length": "4", "Content-Range": "bytes 5-8/32", "ETag": "v1"}
        session = Mock()
        session.get.return_value = MagicMock()
        session.get.return_value.__enter__.return_value = response
        with tempfile.TemporaryDirectory() as cache:
            data = cube._range(session, "url", 5, 4, cache=cache, etag="v1")
            self.assertEqual(data, (b"test", 32, "v1"))
            self.assertEqual(session.get.call_args.kwargs["headers"]["If-Match"], "v1")
            self.assertEqual(session.get.call_args.kwargs["headers"]["Range"], "bytes=5-8")
            self.assertEqual(cube._range(None, "url", 5, 4, cache=cache), data)
            path = next(Path(cache).glob("*.range"))
            path.write_bytes(path.read_bytes()[:-1] + b"X")
            with self.assertRaises(ValueError):
                cube._range(None, "url", 5, 4, cache=cache)
        for field in ("version", "interval", "size", "status"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                response.status_code = 200 if field == "status" else 206
                response.content = b"abc" if field == "size" else b"test"
                cube._range(
                    session, "url", 6 if field == "interval" else 5, 4, etag="v2" if field == "version" else "v1"
                )

    def test_header_identity_science_dimensions_and_table_padding(self):
        primary = fits.PrimaryHDU()
        primary.header.update(SECTOR=109, CAMERA=3, CCD=3)
        image = fits.Header()
        image.update(XTENSION="IMAGE", BITPIX=-32, NAXIS=4, NAXIS1=2, NAXIS2=11270, NAXIS3=2136, NAXIS4=2078)
        raw = (primary.header.tostring() + image.tostring()).encode("ascii")
        self.assertEqual(cube._parse_image(raw, 109, 3, 3), ((11270, 2078, 2136), 400184904960))
        with self.assertRaises(ValueError):
            cube._parse_image(raw, 109, 3, 1)

    def test_pixel_order_and_row_offsets(self):
        detector = _detector(nt=5)

        def fake(session, url, start, size, *, etag):
            self.assertEqual((etag, size), ("revision", 120))
            y, x = divmod((start - cube.HEADER) // 40, 2136)
            self.assertEqual(x, 499)
            array = np.zeros((3, 5, 2), dtype=">f4")
            array[..., 0] = 1000 * (y - 699) + np.arange(3)[:, None] * 100 + np.arange(5)
            array[..., 1] = 13
            return array.tobytes(), 999999, etag

        with patch.object(cube, "_range", side_effect=fake):
            stamp = detector.cutout(500, 700, half=1)
        self.assertEqual((stamp.x0, stamp.y0), (499, 699))
        self.assertEqual(stamp.flux.shape, (5, 3, 3))
        self.assertEqual(stamp.flux[4, 2, 1], 2104)
        self.assertTrue(np.all(stamp.error == 13))

    def test_pointing_only_fallback_never_treats_flagged_frames_as_good(self):
        with patch.object(cube, "_range", side_effect=_mock_cube(np.full(1500, 2048))) as requests:
            pointing = cube.get_pointing(109, 3, 3)
            self.assertEqual(pointing.pointing_quality, 2048)
            self.assertEqual(requests.call_count, 4)
            with self.assertRaisesRegex(ValueError, "No quality-zero frame"):
                cube.open_cube(109, 3, 3)

    def test_bad_early_window_recovers_later_valid_sip_solution(self):
        quality = np.zeros(1500, dtype=int)
        quality[:850] = 18432
        with patch.object(cube, "_range", side_effect=_mock_cube(quality)):
            pointing = cube.get_pointing(109, 3, 3)
            self.assertEqual(pointing.pointing_quality, 0)
            np.testing.assert_allclose(pointing.project(51, -29), (1068, 1024), atol=1e-8)
            detector = cube.open_cube(109, 3, 3)
            np.testing.assert_equal(detector.good, quality == 0)
            self.assertTrue(np.all(np.isfinite(detector.time_at(51, -29)[detector.good])))

    def test_sky_projection_and_edges(self):
        detector = _detector()
        np.testing.assert_allclose(detector.project(*detector.center), (500, 700), atol=1e-8)
        xs = [46, 47, 2088, 2089, 500, 500, float("nan")]
        ys = [3, 3, 2044, 2044, 2, 2045, 700]
        np.testing.assert_equal(detector.inside(xs, ys), [False, True, True, False, False, False, False])
        with self.assertRaises(ValueError):
            detector.cutout(46, 10)

    def test_reference_time_and_sign(self):
        detector = _detector()
        np.testing.assert_array_equal(detector.time, detector.time_at(30, 0))
        expected = 0.0058 * (1 - np.cos(np.deg2rad(30)))
        np.testing.assert_allclose(detector.time_at(0, 0) - detector.time, expected, atol=1e-12)
        self.assertTrue(np.all(np.diff(detector.time_at(0, 0)) > 0))

    def test_transit_survives_sky_removal_and_recentering(self):
        detector, stamp = _detector(), _stamp()
        result = detector.photometry(stamp, 500, 700, recenter=True)
        self.assertAlmostEqual(result["x"], 500.2)
        self.assertAlmostEqual(result["y"], 700)
        self.assertAlmostEqual(result["coverage"], 0.99)
        self.assertFalse(result["good"][-1])
        np.testing.assert_allclose(result["background"], 200 + np.arange(100) * 2)
        np.testing.assert_allclose(result["fluxes"][:, 42] / result["fluxes"][:, 0], 0.98)
        self.assertTrue(np.all(result["error"] > 0))
        self.assertFalse(result["saturated"])

    def test_bad_pixels_motion_and_saturation(self):
        detector, stamp = _detector(), _stamp()
        stamp.flux[0, 3, 3] = np.nan
        stamp.flux[1, 3, 5] = 15000
        stamp.flux[2, 3, 4] = cube.BRIGHT_PIXEL + 10
        result = detector.photometry(stamp, 500, 700)
        self.assertFalse(np.any(result["good"][:3]))
        self.assertTrue(result["good"][3])
        self.assertFalse(result["saturated"])
        stamp.flux[:, 3, 4] = cube.BRIGHT_PIXEL
        result = detector.photometry(stamp, 500, 700)
        self.assertTrue(result["saturated"])
        self.assertEqual(result["coverage"], 0)
        with self.assertRaises(ValueError):
            detector.photometry(stamp, 497, 697)
        stamp.etag = "another detector"
        with self.assertRaises(ValueError):
            detector.photometry(stamp, 500, 700)
