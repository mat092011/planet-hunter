"""Sky, ephemeris, integrity and online response checks with no network calls."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from competition.planet.search import catalogs_build as build
from competition.planet.search import catalogs_simbad as simbad
from competition.planet.search import catalogs_variables as variables
from competition.planet.search.catalogs import CATALOG, CatalogIndex, Entry, load_catalog


class TestCatalogs(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)

    def test_alias_across_ra_boundary(self):
        row = Entry("SPOC", "s0012/01", 100, 359.99, 0, 4, "TCE")
        for days, ratio in ((2, "1:2"), (8.04, "2:1"), (6, "3:2"), (2.1, None)):
            with self.subTest(days=days):
                report = CatalogIndex([row], "x").match(200, 0.01, 0, days)
                self.assertEqual(report["status"], "nearby")
                self.assertEqual(report["blocked"], ratio is not None)
                self.assertAlmostEqual(report["matches"][0]["separation_arcsec"], 72)
                self.assertEqual(report["matches"][0]["period_ratio"], ratio)

    def test_tic_retained_outside_cone_and_unidentified_source_at_pole(self):
        rows = [
            Entry("CTOI", "x", 100, 180, 0, None, "PC"),
            Entry("NEA-PS", "y", None, 180, 89.999, None, "PSCompPars"),
        ]
        index = CatalogIndex(rows, "x")
        direct, adjacent = index.match(100, 0, 89.999, 1)["matches"]
        assert direct["flag"] and direct["same_tic"]
        assert adjacent["flag"] and not adjacent["same_tic"]
        self.assertAlmostEqual(adjacent["separation_arcsec"], 7.2)
        assert index.excluded == {100}
        assert index.match(200, 0, 80, 1)["status"] == "unmatched"

    def test_invalid_search_is_not_a_miss(self):
        for values in ((1, 0, 0, 0), (0, 0, 0, 1), (1, float("nan"), 1, 2), (1, 5, 95, 1), (1, 0, 0, 1, 8)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                CatalogIndex([], "x").match(*values)

    def test_simbad_identity_bibliography_and_truncation(self):
        basic = "oid,main_id,ra,dec,otype,sp_type,nbref\n"
        host = "34,Pair,50.0005,0,**,K,2\n"
        responses = iter(
            [
                basic + host,
                basic + "9,Companion,50.0,0,*,K,0\n" + host,
                "oidref,id\n34,TIC 1\n9,Gaia DR3 12345\n",
                "oidref,otype\n34,**\n9,ROT\n",
                'oidref,bibcode,doi,title,nbobject\n34,2015A,,"A title, with comma",1\n',
            ]
        )

        def fake_download(cache, item, offline):
            name, _ = item
            cache.mkdir(exist_ok=True)
            (cache / name).write_text(next(responses), encoding="utf-8")
            return {"name": name}

        with patch.object(simbad, "download_source", side_effect=fake_download):
            result = simbad.bibliography(self.root, 1, 50, 0)
        companion, pair = result["objects"]
        self.assertTrue(result["tic_found"])
        self.assertEqual(companion["types"], ["ROT"])
        self.assertFalse(companion["same_tic"])
        self.assertEqual(pair["aliases"], ["TIC 1"])
        self.assertEqual(pair["separation_arcsec"], 1.8)
        self.assertEqual(pair["papers"][0]["title"], "A title, with comma")
        self.assertFalse(pair["reference_count_agrees"])
        with patch.object(simbad, "LIMIT", 1), patch.object(simbad, "download_source", side_effect=fake_download):
            responses = iter([basic + host])
            with self.assertRaisesRegex(ValueError, "Incomplete SIMBAD"):
                simbad.bibliography(self.root, 1, 50, 0)

    def test_service_errors_never_count_as_empty_cones(self):
        with self.assertRaisesRegex(ValueError, "Unexpected .* columns"):
            list(variables._gaia("Gaia-DR4", b"<ERROR/>"))
        with self.assertRaisesRegex(ValueError, "Unexpected VSX"):
            list(variables._vsx(b"<VOTABLE/>"))
        with self.assertRaisesRegex(ValueError, "missing sectors"):
            for name in ("tce.csv", "targets.html", "tess_spoc.csv"):
                (self.root / name).write_text("<html/>", encoding="utf-8")
            build._products(self.root)

    def test_snapshot_integrity_and_input_formats(self):
        tmp_path = self.root
        files = {
            "toi.csv": "TIC ID,TOI,RA,Dec,TFOPWG Disposition,Period (days)\n1,56.01,10:30:00,-00:12:00,FP,0\n",
            "ctoi.csv": "TIC ID,CTOI,RA,Dec,TFOPWG Disposition,Period (days)\n2,2.01,40,-20,PC,4\n",
            "nea_toi.csv": "tid,toi,ra,dec,pl_orbper,tfopwg_disp\n1,56.01,157.5,-0.2,,FP\n",
            "planets.csv": "tic_id,pl_name,ra,dec,pl_orbper\nTIC 3,Star b,30,40,4\n",
            "eb_full.csv": "in_catalog,tic__tess_id,tic__ra,tic__dec,period<br>True,0004,45,45,1.9,<br></html>",
            "tce.csv": "#",
            "test-s0001-s0001_dvr-tcestats.csv": "tceid,ticid,number,sectors,lastUpdate,tce_period,other\na,5,1,s0001,t,12,x\n",
            "tess_spoc.csv": "# list\nTICID,Camera,CCD,Tmag,RA,Dec\n5,1,1,13,135,-54\n",
            "targets.html": "#",
            "ffi.txt": "hlsp_tess-spoc_tess_phot_00000006-s0036-s0036_tess_v1_dvr.pdf",
            "ffi.csv": "#TIC_ID,RA,DEC\n6,210,-28\n",
        }
        for path, data in files.items():
            (tmp_path / path).write_text(data, encoding="utf-8")
        products = {
            "tce": {"test-s0001-s0001_dvr-tcestats.csv": "test1"},
            "targets": {"tess_spoc.csv": "test2"},
            "ffi": {"ffi.txt": "test3"},
            "positions": {"ffi.csv": "test4"},
        }
        self.enterContext(patch.object(build, "_products", return_value=products))
        first = build.build_snapshot(tmp_path, offline=True)
        assert build.build_snapshot(tmp_path, offline=True)["sha256"] == first["sha256"]
        index = load_catalog(tmp_path)
        assert index.excluded == {1, 2, 3, 4, 5, 6}
        hits = index.match(7, 157.5, -0.2, 9)["matches"]
        assert {hit["source"] for hit in hits} == {"NEA-TOI", "TOI"}
        assert all(hit["disposition"] == "FP" and hit["period"] is None for hit in hits)
        assert index.match(7, 135, -54, 6)["matches"][0]["period_ratio"] == "1:2"
        assert index.match(7, 210, -28, 3)["matches"][0]["period"] is None
        (tmp_path / "ffi.csv").write_text("#TIC_ID,RA,DEC\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "checksums changed"):
            build.build_snapshot(tmp_path, offline=True)
        (tmp_path / "excluded.txt").write_text("1\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "exclusion"):
            load_catalog(tmp_path)
        (tmp_path / CATALOG).write_bytes(b"partial")
        with self.assertRaisesRegex(ValueError, "checksum"):
            load_catalog(tmp_path)

    def test_online_responses_and_failures(self):
        tmp_path = self.root
        target = (99, 45, 54, 2)
        with self.assertRaises(FileNotFoundError):
            variables.variable_check(tmp_path, *target, offline=True)
        cache = tmp_path / "variables"
        cache.mkdir()
        files = {}
        for source, url in variables._queries(45, 54, 120):
            files[source] = cache / f"{source}-{hashlib.sha256(url.encode()).hexdigest()[:20]}.dat"
            files[source].write_text("source_id,ra,dec,frequency\n998,45,54,0.5\n", encoding="utf-8")
        fields = "".join(f'<FIELD name="{field}"/>' for field in variables.VSX_FIELDS)
        data = "".join(f"<TD>{v}</TD>" for v in ("1", "Star A", "EA", 45, 54, 4))
        files["VSX"].write_text(
            f'<VOTABLE><TABLE name="B/vsx/vsx">{fields}<TR>{data}</TR></TABLE></VOTABLE>', encoding="utf-8"
        )
        result = variables.variable_check(tmp_path, *target, offline=True)
        assert {row["period_ratio"] for row in result["matches"]} == {"1:1", "1:2"}
        assert len(result["matches"]) == 3 and result["blocked"]
        json.dumps(result, allow_nan=False)
        files["VSX"].write_text('<VOTABLE><INFO name="QUERY_STATUS" value="ERROR"/></VOTABLE>', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "VizieR"):
            variables.variable_check(tmp_path, *target, offline=True)
