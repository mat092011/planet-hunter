"""Resolve TESS host estimates using TESS Input Catalog 8.2 by exact TIC, retaining missing fields."""

import hashlib
import json
from itertools import batched
from pathlib import Path

from competition.planet.search.tess import session

ENDPOINT = "https://mast.stsci.edu/api/v0/invoke"
FIELDS = (
    "ID",
    "version",
    "ra",
    "dec",
    "rad",
    "e_rad",
    "mass",
    "e_mass",
    "Tmag",
    "Teff",
    "GAIA",
    "pmRA",
    "pmDEC",
    "objType",
    "disposition",
    "contratio",
    "plx",
    "KIC",
    "objID",
    "d",
    "wdflag",
    "logg",
    "lum",
    "e_lum",
    "e_Teff",
    "e_plx",
)


def properties(stars, cache: Path, *, offline=False):
    """Query in small batches to avoid thousands of network requests."""
    unique = sorted(set(stars))
    results = {}
    cache.mkdir(parents=True, exist_ok=True)
    with session() as client:
        for batch in batched(unique, 150):
            key = hashlib.sha256(json.dumps(batch).encode()).hexdigest()
            path = cache / f"tic-{key}.json"
            query = {
                "service": "Mast.Catalogs.Filtered.Tic",
                "params": {
                    "columns": ",".join(FIELDS),
                    "filters": [{"paramName": "ID", "values": list(map(str, batch))}],
                },
                "format": "json",
                "pagesize": 500,
                "page": 1,
            }
            if not path.exists():
                if offline:
                    raise FileNotFoundError(path)
                response = client.post(ENDPOINT, data={"request": json.dumps(query)}, timeout=(15, 75))
                response.raise_for_status()
                result = response.json()
                if result.get("status") != "COMPLETE" or result["paging"]["rowsTotal"] != len(result["data"]):
                    raise ValueError(f"Incomplete TIC query {key}")
                path.write_bytes(response.content)
            else:
                result = json.loads(path.read_bytes())
            for row in result["data"]:
                tic = row["ID"]
                if tic not in batch or tic in results:
                    raise ValueError("Unexpected or duplicate TIC entry")
                results[tic] = {field: row.get(field) for field in FIELDS}
    return results


def values(row):
    if not row or row.get("disposition") in ("DUPLICATE", "ARTIFACT"):
        return None
    fit = [row.get(k) for k in ("mass", "e_mass", "rad", "e_rad")]
    if all(isinstance(v, (float, int)) and 0 < v < 100 for v in fit):
        return fit
    return None
