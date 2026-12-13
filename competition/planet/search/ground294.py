"""Independent public archive coverage near TIC 294671640. No credentials."""

import argparse
import csv
import hashlib
import io
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import requests
from astropy.table import Table

CONFIG = json.loads(Path(__file__).with_suffix(".lock.json").read_bytes())
RA, DEC = CONFIG["ra"], CONFIG["dec"]
IRSA = "https://irsa.ipac.caltech.edu/cgi-bin/Gator/nph-query"
ASAS = "https://asassn-v3.ifa.hawaii.edu"
SKY = "https://api.skymapper.nci.org.au/public/tap/sync"
MAST = "https://mast.stsci.edu/api/v0/invoke"
ESO = "https://archive.eso.org/tap_obs/sync"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fetch(folder, name, url, params, limit=15_000_000):
    folder.mkdir(exist_ok=True, parents=True)
    file = folder / name
    receipt = folder / (name + ".json")
    if file.exists() and receipt.exists():
        r = json.loads(receipt.read_bytes())
        if digest(file.read_bytes()) != r["sha256"]:
            raise ValueError(f"{name} checksum")
        if requests.Request("GET", url, params=params).prepare().url != r["url"]:
            raise ValueError(f"{name} URL mismatch")
        return file.read_bytes()
    with requests.get(url, params=params, timeout=(8, 90), stream=True) as reply:
        reply.raise_for_status()
        out = bytearray()
        for chunk in reply.iter_content(65536):
            out.extend(chunk)
            if len(out) > limit:
                raise ValueError(f"{name} > {limit}")
        meta = {
            "url": reply.request.url,
            "retrieved": datetime.now(UTC).isoformat(),
            "sha256": digest(out),
            "size": len(out),
        }
        if not out or bytes(out[:350]).lower().find(b"<html") >= 0:
            raise ValueError("Check content")
        file.write_bytes(out)
        receipt.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return bytes(out)


def separation(ra, dec, target=(RA, DEC)):
    ra0, dec0 = target
    return math.hypot((float(ra) - ra0) * math.cos(math.radians(dec0)), float(dec) - dec0) * 3600


def tap(q):
    return {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": q, "MAXREC": 2500}


def irsa(catalog, ra, dec, radius, cols):
    return {
        "catalog": catalog,
        "spatial": "Cone",
        "radius": radius,
        "radunits": "arcsec",
        "outfmt": 1,
        "selcols": cols,
        "objstr": f"{ra} {dec}",
    }


def metadata(folder, target=(RA, DEC)):
    ra0, dec0 = target
    point = f"POINT('ICRS',{ra0},{dec0})"
    req = {
        "service": "Mast.Caom.Filtered.Position",
        "format": "json",
        "pagesize": 2500,
        "page": 1,
        "params": {
            "columns": "obs_collection,obs_id,instrument_name,filters,target_name,s_ra,s_dec,t_min,t_max,dataproduct_type,calib_level,dataRights",
            "position": f"{ra0}, {dec0}, {1 / 3600}",
            "filters": [
                {"paramName": "obs_collection", "values": ["HST", "HLA", "JWST", "HAP", "HLSP", "HSTSL", "GALEX"]}
            ],
        },
    }
    queries = [
        (
            "wise.tbl",
            IRSA,
            irsa(
                "allwise_p3as_psd",
                ra0,
                dec0,
                35,
                "designation,ra,dec,w1mpro,w1sigmpro,w2mpro,w2sigmpro,w3mpro,w4mpro,cc_flags,ext_flg",
            ),
        ),
        ("asas.json", ASAS + "/v3/stars/cone", {"ra": ra0, "dec": dec0, "r": 35}),
        (
            "smss.csv",
            SKY,
            tap(
                f"SELECT TOP 500 object_id,raj2000,dej2000,g_psf,r_psf,i_psf,z_psf FROM dr4.master WHERE 1=CONTAINS(POINT('ICRS',raj2000,dej2000),CIRCLE('ICRS',{ra0},{dec0},0.01))"
            ),
        ),
        ("mast.json", MAST, {"request": json.dumps(req, separators=(",", ":"))}),
        (
            "eso.csv",
            ESO,
            tap(
                f"SELECT TOP 2500 obs_collection,instrument_name,obs_id,t_min,t_exptime,s_resolution,access_url FROM ivoa.ObsCore WHERE 1=CONTAINS({point},s_region) AND dataproduct_type='image'"
            ),
        ),
    ]

    def handle(q):
        try:
            data = fetch(folder, *q)
            return (q[0], len(data), data[:88])
        except (ValueError, requests.RequestException) as exc:
            return (q[0], str(exc)[:152])

    with ThreadPoolExecutor(5) as pool:
        for record in pool.map(handle, queries):
            sys.stdout.write(f"{record}\n")


def vmc_table(folder):
    with (folder / "eso.csv").open(newline="", encoding="utf-8-sig") as src:
        rows = sorted(
            (r for r in csv.DictReader(src) if r["obs_collection"] == "VMC"), key=lambda r: float(r["s_resolution"])
        )
    # One top-resolution exposure from each observation block.
    seen = set()
    chosen = []
    for r in rows:
        if r["obs_id"] in seen:
            continue
        seen.add(r["obs_id"])
        key = r["access_url"].split("ID=")[-1]
        name = key.split("?")[-1].replace(":", "-") + ".fits"
        chosen.append((name, key, r))
    return chosen


def vmc(folder):
    def one(spec):
        name, key, _ = spec
        try:
            data = fetch(
                folder / "vmc",
                name,
                "https://dataportal.eso.org/dataPortal/soda/sync",
                {"ID": key, "CIRCLE": f"{RA} {DEC} {60 / 3600.0}"},
                2_000_000,
            )
            return (name, len(data), data[:6])
        except (ValueError, requests.RequestException) as exc:
            return (name, str(exc)[:152])

    with ThreadPoolExecutor(2) as pool:
        for result in pool.map(one, vmc_table(folder)):
            sys.stdout.write(f"{result}\n")
            sys.stdout.flush()


def neowise(folder, target=(RA, DEC)):
    wise = Table.read(folder / "wise.tbl", format="ascii.ipac")
    r = min(wise, key=lambda v: separation(v["ra"], v["dec"], target))
    if separation(r["ra"], r["dec"], target) > 2.5:
        raise ValueError("No matching AllWISE source")
    cols = "ra,dec,mjd,scan_id,frame_num,w1mpro,w1sigmpro,w1snr,w2mpro,w2sigmpro,w2snr,w1rchi2,w2rchi2,cc_flags,ph_qual,qual_frame,saa_sep,moon_masked,nb,na,w1sat,w2sat"
    data = fetch(folder, "neo.tbl", IRSA, irsa("neowiser_p1bs_psd", r["ra"], r["dec"], 2.5, cols), 40_000_000)
    sys.stdout.write(f"{r['designation']} {len(data)} bytes\n")


def optical(folder, target=(RA, DEC)):
    if (folder / "smss.csv").exists():
        sm = list(csv.DictReader(io.StringIO((folder / "smss.csv").read_text(encoding="utf-8-sig"))))
        ids = [r["object_id"] for r in sm if separation(r["raj2000"], r["dej2000"], target) < 9]
        if ids:
            query = f"SELECT * FROM dr4.photometry WHERE object_id IN ({','.join(ids)})"
            fetch(folder, "smss-phot.csv", SKY, tap(query))
    catalog = json.loads((folder / "asas.json").read_bytes())
    for star in catalog["rows"]:
        if separation(star["ra"], star["dec"], target) < 9:
            i = star["star_id"]
            url = ASAS + f"/v3/r/{catalog['serve_id']}/stars/{i}/lc"
            data = fetch(
                folder,
                f"asas-{i}.parquet",
                url,
                {"format": "parquet", "cols": "full", "rows": "all", "exclude_quality": 0, "aperture": "default"},
            )
            sys.stdout.write(f"{i} {len(data)} bytes\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("step", choices=["metadata", "neowise", "optical", "vmc"])
    a = p.parse_args()
    action = {"metadata": metadata, "neowise": neowise, "optical": optical, "vmc": vmc}[a.step]
    action(a.root / "exterior" / "ground294")
