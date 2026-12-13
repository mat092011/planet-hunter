"""Supplement a short list of TESS targets with Gaia and VSX cone searches."""

import csv
import hashlib
import io
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

from .catalogs import VARIABLES, CatalogIndex, Entry, query_parser, validate_query
from .catalogs_build import download_source

LIMIT = 500
VSX_FIELDS = ("OID", "Name", "Type", "RAJ2000", "DEJ2000", "Period")


def _queries(ra, dec, radius):
    vizier = "https://vizier.cfa.harvard.edu/viz-bin/votable"
    parameters = {
        "-source": "B/vsx/vsx",
        "-c": f"{ra:.9f} {dec:+.9f}",
        "-c.rs": radius,
        "-out.max": LIMIT,
        "-out": ",".join(VSX_FIELDS),
        "-oc.form": "dec",
    }
    yield "VSX", requests.Request("GET", vizier, params=parameters).prepare().url
    for version in (3, 4):
        table = f"gaiadr{version}"
        query = (
            f"SELECT TOP {LIMIT} d.source_id,d.ra,d.dec,b.frequency FROM {table}.gaia_source AS d "
            f"JOIN {table}.vari_eclipsing_binary AS b ON d.source_id=b.source_id "
            f"WHERE 1=CONTAINS(POINT('ICRS',d.ra,d.dec),CIRCLE('ICRS',{ra:.9f},{dec:.9f},{radius / 3600:.10f}))"
        )
        endpoint = "https://gea.esac.esa.int/tap-server/tap/sync"
        params = {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query, "MAXREC": LIMIT}
        yield f"Gaia-DR{version}", requests.Request("GET", endpoint, params=params).prepare().url


def _vsx(content: bytes):
    votable = ET.fromstring(content)
    for item in votable.findall(".//{*}INFO"):
        if item.get("name") == "Error" or (item.get("name") == "QUERY_STATUS" and item.get("value") != "OK"):
            raise ValueError(f"VizieR request failed: {item.get('value')}")
    table = votable.find(".//{*}TABLE[@name='B/vsx/vsx']")
    if table is None or tuple(node.get("name") for node in table.findall("{*}FIELD")) != VSX_FIELDS:
        raise ValueError("Unexpected VSX columns")
    rows = table.findall(".//{*}TR")
    if not rows and b"EMPTY result" not in content:
        raise ValueError("No recognizable VSX response")
    for row in rows:
        oid, name, kind, ra, dec, period = ((field.text or "").strip() for field in row.findall("{*}TD"))
        period = None if period in ("", "NaN", "0") else float(period) or None
        yield Entry("VSX", f"{oid} {name}", None, float(ra), float(dec), period, kind)


def _gaia(source: str, content: bytes):
    rows = csv.reader(io.StringIO(content.decode("utf-8-sig")), strict=True)
    if next(rows) != ["source_id", "ra", "dec", "frequency"]:
        raise ValueError(f"Unexpected {source} columns")
    for key, ra, dec, frequency in rows:
        yield Entry(source, key, None, float(ra), float(dec), 1 / float(frequency), "EB")


def variable_check(
    root: Path, tic: int, ra: float, dec: float, period: float, radius_arcsec: float = 120, *, offline: bool = False
):
    """Cache query-specific responses and return a cone report only if all three services succeeded."""
    validate_query(tic, ra, dec, period, radius_arcsec)
    cache = root / "variables"
    rows, provenance = [], {}
    for source, url in _queries(ra, dec, radius_arcsec):
        name = f"{source}-{hashlib.sha256(url.encode()).hexdigest()[:20]}.dat"
        provenance[source] = download_source(cache, (name, url), offline)
        content = (cache / name).read_bytes()
        found = list(_vsx(content) if source == "VSX" else _gaia(source, content))
        if len(found) >= LIMIT:
            raise ValueError(f"{source} reached its result limit. Inspect the crowded field separately.")
        rows.extend(found)
    if set(provenance) != VARIABLES:
        raise ValueError("Missing variable-star checks")
    signature = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
    result = CatalogIndex(rows, signature).match(tic, ra, dec, period, radius_arcsec)
    result["inputs"] = provenance
    return result


if __name__ == "__main__":
    parser = query_parser(__doc__)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    report = variable_check(args.root, args.tic, args.ra, args.dec, args.period, args.radius, offline=args.offline)
    json.dump(report, sys.stdout, indent=2, allow_nan=False)
    sys.stdout.write("\n")
