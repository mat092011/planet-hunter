"""Look up a TIC and nearby sources, their aliases and SIMBAD bibliography."""

import csv
import hashlib
import io
import json
import sys
from itertools import batched
from pathlib import Path

import requests

from .catalogs import query_parser, separation_arcsec, validate_cone
from .catalogs_build import download_source

TAP = "https://simbad.cfa.harvard.edu/simbad/sim-tap/sync"
LIMIT = 5000
BASIC = "b.oid,b.main_id,b.ra,b.dec,b.otype,b.sp_type,b.nbref"


def _read(cache, inputs, offline, columns, table):
    query = f"SELECT TOP {LIMIT} {columns} FROM {table}"
    params = {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query, "MAXREC": LIMIT}
    url = requests.Request("GET", TAP, params=params).prepare().url
    name = hashlib.sha256(url.encode()).hexdigest()[:20] + ".csv"
    inputs.append(download_source(cache, (name, url), offline))
    data = (cache / name).read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(data), strict=True)
    if reader.fieldnames != [field.split(".")[-1] for field in columns.split(",")]:
        raise ValueError("Unexpected SIMBAD columns")
    rows = list(reader)
    if len(rows) >= LIMIT or any(None in row or None in row.values() for row in rows):
        raise ValueError("Incomplete SIMBAD response. Check the cone radius and reference count.")
    return rows


def bibliography(root: Path, tic: int, ra: float, dec: float, radius_arcsec: float = 120, *, offline: bool = False):
    """Return all SIMBAD objects, including TIC aliases outside the cone, and their listed papers."""
    validate_cone(tic, ra, dec, radius_arcsec)
    cache = root / "simbad"
    inputs, objects = [], {}
    criteria = {
        "tic": f"JOIN ident AS i ON i.oidref=b.oid WHERE i.id='TIC {tic}'",
        "sky": f"WHERE 1=CONTAINS(POINT('ICRS',b.ra,b.dec),CIRCLE('ICRS',{ra:.9f},{dec:.9f},{radius_arcsec / 3600:.10f}))",
    }
    for mode, condition in criteria.items():
        for row in _read(cache, inputs, offline, BASIC, f"basic AS b {condition}"):
            oid = int(row["oid"])
            if oid in objects:
                continue
            x, y = float(row["ra"]), float(row["dec"])
            objects[oid] = {
                **row,
                "oid": oid,
                "ra": x,
                "dec": y,
                "nbref": int(row["nbref"]),
                "separation_arcsec": round(separation_arcsec(x, y, ra, dec), 4),
                "same_tic": mode == "tic",
                "aliases": [],
                "types": [],
                "papers": [],
            }
    for batch in batched(sorted(objects), 32):
        identifiers = ",".join(map(str, batch))
        for key, table, column in (("aliases", "ident", "id"), ("types", "otypes", "otype")):
            clause = f"{table} AS s WHERE s.oidref IN ({identifiers})"
            for row in _read(cache, inputs, offline, f"s.oidref,s.{column}", clause):
                objects[int(row["oidref"])][key].append(row[column])
        clause = f"has_ref AS h JOIN ref AS r ON r.oidbib=h.oidbibref WHERE h.oidref IN ({identifiers})"
        for row in _read(cache, inputs, offline, "h.oidref,r.bibcode,r.doi,r.title,r.nbobject", clause):
            oid = int(row.pop("oidref"))
            objects[oid]["papers"].append(row)
    for item in objects.values():
        item["papers"].sort(key=lambda paper: paper["bibcode"], reverse=True)
        item["aliases"].sort()
        item["types"].sort()
        item["reference_count_agrees"] = len(item["papers"]) == item["nbref"]
    return {
        "tic": tic,
        "ra": ra,
        "dec": dec,
        "radius_arcsec": radius_arcsec,
        "tic_found": any(item["same_tic"] for item in objects.values()),
        "objects": sorted(objects.values(), key=lambda item: (item["separation_arcsec"], item["oid"])),
        "inputs": inputs,
    }


if __name__ == "__main__":
    parser = query_parser(__doc__, period=False)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    report = bibliography(args.root, args.tic, args.ra, args.dec, args.radius, offline=args.offline)
    json.dump(report, sys.stdout, indent=2, allow_nan=False)
    sys.stdout.write("\n")
