"""Cross-check TPF source positions against Gaia DR3, keeping unresolved neighbors explicit."""

import csv
import hashlib
import io
import math
from pathlib import Path

import numpy as np
import requests
from astropy.coordinates import SkyCoord
from astropy.time import Time
from astropy.wcs.utils import proj_plane_pixel_scales

_SERVER = "https://dc.g-vo.org/tap/sync"
_LIMIT = 4000


def _cone(aim, radius, cache):
    query = (
        f"SELECT TOP {_LIMIT} source_id,ra,dec,pmra,pmdec,phot_g_mean_mag FROM gaia.dr3lite "
        f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{aim.ra.deg:.8f},{aim.dec.deg:.8f},{radius:.8f}))"
    )
    cache.mkdir(parents=True, exist_ok=True)
    tag = hashlib.sha256(query.encode()).hexdigest()[:20]
    path = cache / f"gaia-dr3-{tag}.csv"
    if path.exists():
        raw = path.read_bytes()
    else:
        response = requests.get(
            _SERVER,
            params={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query, "MAXREC": _LIMIT},
            timeout=35,
        )
        response.raise_for_status()
        raw = response.content
    reader = csv.DictReader(io.StringIO(raw.decode("utf8")))
    if reader.fieldnames != ["source_id", "ra", "dec", "pmra", "pmdec", "phot_g_mean_mag"]:
        raise ValueError("Unexpected Gaia DR3 response, check the TAP query.")
    rows = list(reader)
    if not path.exists():
        path.write_bytes(raw)
    return rows, query, hashlib.sha256(raw).hexdigest()


def _float(text):
    return float(text) if text and math.isfinite(float(text)) else None


def neighbors(wcs, midtime, result, cache: Path):
    """Suggest possible contaminating stars. No identification is certain from this match."""
    target = np.array(result["target_px"])
    aim = wcs.pixel_to_world(*target)
    radius = max(120 / 3600, float(max(proj_plane_pixel_scales(wcs))) * 6)
    rows, query, digest = _cone(aim, radius, cache)
    year = float(Time(midtime + 2457000, format="jd", scale="tdb").jyear)
    stars = []
    flags = []
    if len(rows) >= _LIMIT:
        flags.append("crowded_cone")
    if rows:
        positions = SkyCoord([float(r["ra"]) for r in rows], [float(r["dec"]) for r in rows], unit="deg")
        # Gaia's pmra includes cos(dec). A tangent plane shift is sufficient at this image scale.
        shifts = [
            np.array([_float(r[field]) or 0 for r in rows]) * (year - 2016) / 3.6e6 for field in ("pmra", "pmdec")
        ]
        adjusted = positions.spherical_offsets_by(shifts[0] * positions.ra.unit, shifts[1] * positions.dec.unit)
        points = np.column_stack(wcs.world_to_pixel(adjusted))
        for row, point in zip(rows, points, strict=True):
            stars.append(
                {
                    "id": row["source_id"],
                    "g": _float(row["phot_g_mean_mag"]),
                    "motion_known": all(_float(row[key]) is not None for key in ("pmra", "pmdec")),
                    "xy": point.tolist(),
                    "from_target_px": float(np.linalg.norm(point - target)),
                    "from_source_px": None
                    if result["source_px"] is None
                    else float(np.linalg.norm(point - result["source_px"])),
                }
            )
    stars.sort(key=lambda s: s["from_target_px"])
    target_id = None
    if not stars or stars[0]["from_target_px"] > 0.25:
        flags.append("no_target_match")
    else:
        target_id = stars[0]["id"]
        if len(stars) > 1 and stars[1]["from_target_px"] < 0.25:
            flags.append("ambiguous_target")
    nearby = [s for s in stars if s["from_target_px"] < 1 and s["id"] != target_id]
    if nearby:
        flags.append("neighbor_within_pixel")
    if result["source_px"] is not None:
        stars.sort(key=lambda s: s["from_source_px"])
        limit = max(0.5, 3 * result["offset_err_px"])
        matches = [s for s in stars if s["from_source_px"] < limit]
        if not matches:
            flags.append("no_source_match")
        elif len(matches) > 1:
            flags.append("unresolved_sources")
        elif target_id is not None and matches[0]["id"] != target_id:
            flags.append("neighbor_match")
    retained = stars[:10]
    if target_id is not None and not any(s["id"] == target_id for s in retained):
        retained.append(next(s for s in stars if s["id"] == target_id))
    return {
        "endpoint": _SERVER,
        "query": query,
        "sha256": digest,
        "year": year,
        "flags": flags,
        "nearest_target_id": target_id,
        "count": len(stars),
        "neighbors_within_pixel": len(nearby),
        "sources": retained,
    }
