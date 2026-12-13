"""Network-free tests of independent survey joins, aliases and snapshot integrity."""

import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from competition.planet.search import catalogs_literature as lit


class TestLiterature(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)

    def test_exact_tic_and_coordinate_only_match(self):
        rows = [
            lit.LiteratureEntry("T16", "abc", 100, 160, -10, None, "single transit"),
            lit.LiteratureEntry("Gaia-DR4-transit", "4700000000000000001", None, 359.99, 0, 5.2, "transit"),
        ]
        index = lit.LiteratureIndex(rows, "x", {})
        self.assertEqual(index.excluded, {100})
        report = index.match(100, 0.01, 0, 2.6)
        self.assertTrue(report["blocked"])
        self.assertEqual(report["status"], "listed")
        same, nearby = report["matches"]
        self.assertTrue(same["same_tic"])
        self.assertIsNone(same["period_ratio"])
        self.assertEqual(nearby["key"], "4700000000000000001")
        self.assertEqual(nearby["period_ratio"], "1:2")
        self.assertAlmostEqual(nearby["separation_arcsec"], 72)
        self.assertFalse(index.match(200, 0.01, 0, 8.5)["blocked"])
        self.assertTrue(index.match(200, 359.99, 0, 8.5)["blocked"])

    def test_raw_peaks_only_flag_same_tic_at_related_period(self):
        index = lit.LiteratureIndex([], "x", {100: [("Planodia-peak", "1", 4.0), ("Eumemic-peak", "2", 7.0)]})
        self.assertEqual(index.excluded, set())
        report = index.match(100, 90, 8, 2.0)
        self.assertEqual(report["status"], "peak")
        self.assertEqual(report["same_tic_peak_count"], 2)
        self.assertTrue(report["blocked"])
        self.assertEqual(report["peak_aliases"][0]["period_ratio"], "1:2")
        self.assertEqual(len(report["peak_aliases"]), 1)
        self.assertFalse(index.match(100, 90, 8, 8.9)["blocked"])
        self.assertFalse(index.match(200, 90, 8, 2.0)["blocked"])
        with self.assertRaises(ValueError):
            index.match(200, 90, 8, float("nan"))

    def test_raven_nested_tables_keep_every_discovery_peak(self):
        fields = "ticid,candidate,ra,dec,bls_per\n"
        for part, n in zip(lit.RAVEN, (4, 3, 2, 1), strict=True):
            data = "".join(f"600,{i},11,60,{i * 2}\n" for i in range(1, n + 1))
            (self.root / f"{part}_table.csv").write_text(fields + data, encoding="utf-8")
        rows = list(lit._raven(self.root))
        self.assertEqual([r[1] for r in rows], ["600.1", "600.2", "600.3", "600.4"])
        self.assertEqual([r[-1] for r in rows], list(reversed(lit.RAVEN.values())))
        (self.root / "val_table.csv").write_text(fields + "600,9,11,60,8\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            list(lit._raven(self.root))

    def test_mast_positions_must_be_an_exact_one_to_one_join(self):
        path = self.root / "mock.json"

        def fake(name, url):
            self.assertTrue(name.startswith("mock_tic_"))
            self.assertIn("Mast.Catalogs.Filtered.Tic", url)
            return path

        for ids in ((1, 2), (1,), (1, 2, 2), (1, 3)):
            data = [{"ID": tic, "ra": tic * 30, "dec": 45} for tic in ids]
            path.write_text(json.dumps({"status": "COMPLETE", "data": data}), encoding="utf-8")
            if ids == (1, 2):
                self.assertEqual(lit._coordinates(fake, "mock", {1, 2}, 10), {1: (30, 45), 2: (60, 45)})
            else:
                with self.assertRaises(ValueError):
                    lit._coordinates(fake, "mock", {1, 2}, 10)

    def test_t16_preserves_the_gaia_id_and_resolves_single_transit_positions(self):
        header = "T16\n----------\n"
        line = f"{6483087867267625344:19} {126747090:10}".ljust(163) + " 4.5515"
        periodic = line.ljust(438) + f"{315.95859:20} {-46.94026:20}\n"
        single = f"{6564997944483271168:19} {144218534:10}  1 1 1 0.2004 1334.53414 0.0179\n"
        (self.root / "t16_1.txt").write_text(header + periodic, encoding="utf-8")
        (self.root / "t16_2.txt").write_text(header + single, encoding="utf-8")
        with patch.object(lit, "_coordinates", return_value={144218534: (90, 45)}) as sky:
            a, b = lit._t16(self.root, None)
            sky.assert_called_once_with(None, "t16", {144218534}, 120)
        self.assertEqual(a[1:6], ("6483087867267625344", 126747090, "315.95859", "-46.94026", "4.5515"))
        self.assertEqual(b[1:], ("6564997944483271168", 144218534, 90, 45, "", "single transit"))

    def test_build_rejects_missing_or_tampered_pinned_tables_offline(self):
        with self.assertRaises(FileNotFoundError):
            lit.build(self.root, offline=True)
        for name in lit._versioned():
            (self.root / name).write_bytes(b"partial")
        with self.assertRaisesRegex(ValueError, "versioned survey files"):
            lit.build(self.root, offline=True)
        with self.assertRaisesRegex(ValueError, "source receipts"):
            lit._audit(self.root, [])

    def test_snapshot_rejects_missing_sources_damaged_rows_and_stale_ids(self):
        path = self.root / lit.SNAPSHOT
        with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(lit.FIELDS)
            writer.writerow(("T16", "10", "20", "12", "-12", "", "single transit"))
        with self.assertRaises(ValueError):
            lit._read(path)
        ids = self.root / "excluded.txt"
        ids.write_text("20\n", encoding="ascii")
        manifest = {"schema": 1, "counts": {"T16": 1}, "unique_tics": 1, "sha256": lit.digest(path)}
        (self.root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        with patch.object(lit, "MINIMUM", {"T16": 1}):
            self.assertEqual(lit.load_literature(self.root).excluded, {20})
            ids.write_text("21\n", encoding="ascii")
            with self.assertRaises(ValueError):
                lit.load_literature(self.root)
            path.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                lit.load_literature(self.root)
