"""Screen a proposed TESS signal against a dated, local catalog snapshot."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

SOURCES = frozenset({"TOI", "CTOI", "NEA-TOI", "NEA-PS", "Villanova", "SPOC", "TESS-SPOC"})
VARIABLES = frozenset({"VSX", "Gaia-DR3", "Gaia-DR4"})
CATALOG = "catalog.csv.gz"
FIELDS = ("source", "key", "tic", "ra", "dec", "period", "disposition")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _validate_position(ra: float, dec: float):
    if not (0 <= ra < 360 and -90 <= dec <= 90):
        raise ValueError(f"Expected RA and Dec in degrees, got {ra} and {dec}")


def validate_cone(tic: int, ra: float, dec: float, radius: float):
    """Reject malformed positions, nonpositive IDs and out-of-range cone radii."""
    _validate_position(ra, dec)
    if not (isinstance(tic, int) and not isinstance(tic, bool) and tic > 0 and 21 <= radius <= 3600):
        raise ValueError("Supply a positive TIC and a radius of 21–3600 arcsec")


def validate_query(tic: int, ra: float, dec: float, period: float, radius: float):
    """Validate a sky cone and the candidate period in days."""
    validate_cone(tic, ra, dec, radius)
    if period is None or not 0 < period < math.inf:
        raise ValueError("Supply a finite positive period in days")


def query_parser(description: str, *, period: bool = True):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("root", type=Path)
    parser.add_argument("tic", type=int)
    parser.add_argument("ra", type=float)
    parser.add_argument("dec", type=float)
    if period:
        parser.add_argument("period", type=float)
    parser.add_argument("--radius", type=float, default=120, help="Sky radius in arcsec")
    return parser


@dataclass(frozen=True, slots=True)
class Entry:
    source: str
    key: str
    tic: int | None
    ra: float
    dec: float
    period: float | None
    disposition: str

    def __post_init__(self):
        _validate_position(self.ra, self.dec)
        if self.tic is not None and self.tic <= 0:
            raise ValueError("TIC identifiers must be positive")
        if self.period is not None and not (0 < self.period < math.inf):
            raise ValueError("Catalog period must be positive and finite, or absent")
        if not (self.source in SOURCES or self.source in VARIABLES) or not self.key:
            raise ValueError(f"Unexpected catalog reference {self.source} {self.key}")


def separation_arcsec(ref_ra: float, ref_dec: float, ra: float, dec: float) -> float:
    half_ra = math.radians(ref_ra - ra) / 2
    half_dec = math.radians(ref_dec - dec) / 2
    scale = math.cos(math.radians(dec)) * math.cos(math.radians(ref_dec))
    hav = math.sin(half_dec) ** 2 + scale * math.sin(half_ra) ** 2
    return 7200 * math.degrees(math.asin(min(1.0, math.sqrt(hav))))


def _alias(period: float, reference: float | None) -> str | None:
    if reference is not None:
        for numerator, denominator in ((1, 1), (2, 1), (1, 2), (3, 1), (1, 3), (4, 1), (1, 4), (3, 2), (2, 3)):
            if abs(period * denominator / (reference * numerator) - 1) <= 0.01:
                return f"{numerator}:{denominator}"
    return None


class CatalogIndex:
    def __init__(self, rows: list[Entry], fingerprint: str):
        self.fingerprint = fingerprint
        self._sky = sorted(rows, key=lambda row: row.dec)
        self._dec = [row.dec for row in self._sky]
        self._targets = defaultdict(list)
        for row in rows:
            if row.tic is not None:
                self._targets[row.tic].append(row)
        self.excluded = frozenset(self._targets)

    def match(self, tic: int, ra: float, dec: float, period: float, radius_arcsec: float = 120) -> dict:
        """Return same-TIC records anywhere and all catalog sources in a sky cone, in degrees and days."""
        validate_query(tic, ra, dec, period, radius_arcsec)
        lo = bisect_left(self._dec, dec - radius_arcsec / 3600)
        hi = bisect_right(self._dec, dec + radius_arcsec / 3600)
        nearby = [
            row
            for row in self._sky[lo:hi]
            if row.tic != tic and separation_arcsec(row.ra, row.dec, ra, dec) <= radius_arcsec
        ]
        matches = []
        for row in [*self._targets.get(tic, ()), *nearby]:
            sep = separation_arcsec(row.ra, row.dec, ra, dec)
            alias = _alias(period, row.period)
            matches.append(
                {
                    **asdict(row),
                    "separation_arcsec": round(sep, 4),
                    "same_tic": row.tic == tic,
                    "period_ratio": alias,
                    "flag": row.tic == tic or sep <= 21 or alias is not None,
                }
            )
        matches.sort(key=lambda hit: (not hit["same_tic"], not hit["flag"], hit["separation_arcsec"]))
        status = "listed" if tic in self.excluded else "nearby" if nearby else "unmatched"
        return {
            "catalog_sha256": self.fingerprint,
            "tic": tic,
            "ra": ra,
            "dec": dec,
            "period": period,
            "radius_arcsec": radius_arcsec,
            "status": status,
            "blocked": any(hit["flag"] for hit in matches),
            "matches": matches,
        }


def load_catalog(root: Path) -> CatalogIndex:
    """Reject missing catalogs, stale indexes, altered records and partial builds."""
    manifest = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
    path = root / CATALOG
    if manifest["schema"] != 1 or manifest["sha256"] != digest(path):
        raise ValueError("Catalog version or checksum mismatch. Rebuild the snapshot.")
    rows = []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        if tuple(next(reader)) != FIELDS:
            raise ValueError("Unexpected catalog columns")
        for source, key, tic, ra, dec, period, disposition in reader:
            rows.append(
                Entry(
                    source,
                    key,
                    int(tic) if tic else None,
                    float(ra),
                    float(dec),
                    float(period) if period else None,
                    disposition,
                )
            )
    counts = Counter(row.source for row in rows)
    if set(counts) != SOURCES or dict(counts) != manifest["counts"]:
        raise ValueError("Incomplete catalogs. Rebuild the snapshot.")
    index = CatalogIndex(rows, manifest["sha256"])
    ids = (root / "excluded.txt").read_text(encoding="utf-8").splitlines()
    if len(index.excluded) != manifest["unique_tics"] or sorted(index.excluded) != list(map(int, ids)):
        raise ValueError("Bulk TIC exclusion list differs from the catalog")
    return index


if __name__ == "__main__":
    args = query_parser(__doc__).parse_args()
    report = load_catalog(args.root).match(args.tic, args.ra, args.dec, args.period, args.radius)
    json.dump(report, sys.stdout, indent=2, allow_nan=False)
    sys.stdout.write("\n")
