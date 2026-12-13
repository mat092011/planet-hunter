"""Check blind sampling, storage checks, quality masks and event joins without network access."""

import io
import tempfile
import unittest
from pathlib import Path

import numpy as np
from astropy.io import fits

from competition.planet.search import kepler


def _catalogs():
    data = {"cumulative": [], "ps": [], "dr24": [], "dr25": []}

    def add(kic, confirmed=True, depth=1000, period=4):
        name = f"object {kic}" if confirmed else ""
        row = {
            "kepid": str(kic),
            "kepler_name": name,
            "kepoi_name": f"K{kic}",
            "koi_period": str(period),
            "koi_depth": str(depth),
            "koi_time0bk": "80",
            "koi_duration": "2",
            "koi_disposition": "CONFIRMED" if confirmed else "FALSE POSITIVE",
        }
        data["cumulative"].append(row)
        if confirmed and kic != 3861595:
            data["ps"].append({"pl_name": name})
        for release in ("dr24", "dr25"):
            data[release].append(
                {
                    "kepid": str(kic),
                    "st_quarters": "1" * 17,
                    "mass": "1.0",
                    "mass_err1": "0.12",
                    "mass_err2": "-0.13",
                    "radius": "1.2" if kic in kepler.DEMOS or release == "dr25" else "0.8",
                    "radius_err1": "0.20",
                    "radius_err2": "-0.15",
                }
            )

    for kic in kepler.DEMOS:
        add(kic)
    for i, depth in enumerate((500, 1000, 2500, 7500)):
        for j in range(10):
            add(1000 + 100 * i + j, True, depth, 0.8 if j < 5 else 10)
            add(2000 + 100 * i + j, False, depth, 1 if j < 5 else 4.5)
            add(3000 + 100 * i + j, False, depth, 1)
    return data


class TestKepler(unittest.TestCase):
    def test_selection_lock(self):
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            kepler._check_snapshot(kepler.SELECTION_SHA256, b"different cohort")
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "targets.json"
            path.write_bytes(b"do not replace")
            with self.assertRaises(FileExistsError):
                kepler.prepare(Path(root), fresh=True)
            self.assertEqual(path.read_bytes(), b"do not replace")

    def test_strata_and_reproducibility(self):
        tables = _catalogs()
        stars = kepler.cohort(tables)
        self.assertEqual(len(stars), 82)
        self.assertEqual([x[0] for x in stars[:2]], ["demo6", "demo1658"])
        self.assertEqual(kepler._label(stars[1][1])["label"], "false_positive")
        for code, row, hosts in stars[2:]:
            self.assertTrue(code.startswith("h"))
            self.assertNotEqual(row["kepid"], code)
            self.assertEqual(hosts["dr25"], [1, 0.13, 1.2, 0.20])
        for depth in ("500", "1000", "2500", "7500"):
            group = [r for _, r, _ in stars[2:] if r["koi_depth"] == depth]
            self.assertEqual(len(group), 20)
            for label in ("CONFIRMED", "FALSE POSITIVE"):
                subset = [r for r in group if r["koi_disposition"] == label]
                self.assertEqual(len(subset), 10)
                self.assertEqual(sum(float(r["koi_period"]) < 4.5 for r in subset), 5)
        for table in tables.values():
            table.reverse()
        self.assertEqual(kepler.cohort(tables), stars)

    def test_required_inputs_cannot_drop_out(self):
        def drop_name(data):
            data["ps"].pop()

        def duplicate_koi(data):
            data["cumulative"].append(data["cumulative"][2])

        def skip_quarter(data):
            data["dr25"][2]["st_quarters"] = "11111111111011111"

        def missing_radius_error(data):
            data["dr24"][2]["radius_err1"] = ""

        def unchanged_radius(data):
            data["dr25"][2]["radius"] = "0.8"

        for change in (drop_name, duplicate_koi, skip_quarter, missing_radius_error, unchanged_radius):
            with self.subTest(change=change.__name__):
                tables = _catalogs()
                change(tables)
                with self.assertRaisesRegex(ValueError, "Too few"):
                    kepler.cohort(tables)

    def test_filter(self):
        keys = ["SAP_FLUX", "PDCSAP_FLUX", "PDCSAP_FLUX_ERR", "MOM_CENTR1", "MOM_CENTR2"]
        table = {key: np.ones(7) for key in keys}
        table["TIME"] = np.arange(7, dtype=float)
        table["SAP_QUALITY"] = np.array([4, 0, 0, 0, 0, 0, 0])
        table["MOM_CENTR1"][1] = np.nan
        table["PDCSAP_FLUX"][2] = np.nan
        table["PDCSAP_FLUX"][3] = 0
        table["PDCSAP_FLUX_ERR"][4] = -1
        table["TIME"][5] = np.inf
        signal = kepler.masked_flux(table)
        self.assertEqual(set(signal), {"time", "flux", "sap", "err", "x", "y"})
        np.testing.assert_array_equal(signal["time"], [1, 6])
        self.assertTrue(np.isnan(signal["x"][0]))
        table["TIME"][6] = 1
        with self.assertRaisesRegex(ValueError, "Non-monotone"):
            kepler.masked_flux(table)

    def test_wrong_bytes(self):
        with io.BytesIO() as tmp:
            fits.PrimaryHDU(np.array([1, 2, 3], dtype=np.int16)).writeto(tmp, checksum=True)
            data = tmp.getvalue()
        with fits.open(io.BytesIO(data)) as hdus:
            kepler._verify_checksums(data, hdus)
            with self.assertRaisesRegex(ValueError, "Corrupt"):
                kepler._verify_checksums(data[:-1] + b"\x01", hdus)
            with self.assertRaisesRegex(ValueError, "truncated"):
                kepler._verify_checksums(data[:-1], hdus)

    def test_offset_join(self):
        primary = {"period": 2, "epoch": 125, "duration": 3, "oot": [0.09, 0.2]}
        secondary = {**primary, "epoch": 126}
        events = [primary, secondary]
        self.assertEqual(kepler.match_offsets(events, 2.001, 451), primary)
        self.assertEqual(kepler.match_offsets(events, 2, 452), secondary)
        for period, epoch in ((1, 451), (2.2, 451), (2, 451.5), (None, 451), (0, 451), (2, np.nan)):
            with self.subTest(period=period, epoch=epoch):
                self.assertIsNone(kepler.match_offsets(events, period, epoch))
        self.assertIsNone(kepler.match_offsets(events + [primary], 2, 451))
