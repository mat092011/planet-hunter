"""Sanity checks for older releases, the label boundary and ranking input."""

import io
import unittest

import numpy as np
from astropy.io import fits

from competition.planet.search import photometry as ph
from competition.planet.search import profiles, qlp
from competition.planet.search.scout_text import prompt


class ScoutTests(unittest.TestCase):
    def product(self, field):
        hdr = fits.PrimaryHDU()
        hdr.header.update(TICID=1234, SECTOR=28)
        cols = []
        for name, value in (
            ("TIME", np.arange(100, 104)),
            (field, [1, 2, 3, 4]),
            (field + "_ERR", [0.1, 0, 0.2, 0.3]),
            (field + "_SML", [5, 6, 7, 8]),
            ("QUALITY", [0, 0, 1, 0]),
        ):
            cols.append(fits.Column(name=name, format="D", array=value))
        lc = fits.BinTableHDU.from_columns(cols)
        lc.header.update(BJDREFI=2457000)
        data = io.BytesIO()
        fits.HDUList([hdr, lc]).writeto(data)
        return data.getvalue()

    def test_flux_versions(self):
        for field in ("KSPSAP_FLUX", "DET_FLUX"):
            with self.subTest(field=field):
                meta, raw = qlp.photometry(self.product(field), qlp.pattern(28).format(tic=1234))
                self.assertEqual(meta["n"], 2)
                np.testing.assert_array_equal(raw["flux"], [1, 4])
                np.testing.assert_array_equal(raw["small"], [5, 8])
                np.testing.assert_allclose(raw["err"], [0.1, 0.3])
                with self.assertRaises(ValueError):
                    qlp.photometry(self.product(field), qlp.pattern(28).format(tic=123))
        with self.assertRaises(ValueError):
            qlp.photometry(self.product("OTHER"), qlp.pattern(28).format(tic=1234))

    def test_dip(self):
        t = np.arange(0, 20, 0.002)
        y = np.where(np.abs(ph.phase(t, 2, 0.75)) < 0.035, -0.003, 0.0)
        obs = ph.LightCurve(t, y, np.full_like(t, 0.0001), 0.002)
        fit = ph.diagnostics(obs, 2, 0.75, 0.07)
        row = profiles.summary(obs, fit, 0.85)
        self.assertEqual(len(row), 40)
        self.assertEqual(row[3], 3000)
        self.assertEqual(row[8], 10)
        self.assertEqual(row[29], 100)
        self.assertNotIn("TIC", prompt(row))
        with self.assertRaises(ValueError):
            prompt(row + ["P"])
        with self.assertRaises(ValueError):
            profiles.summary(obs, fit, -1)
