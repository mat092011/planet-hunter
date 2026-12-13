"""Prepare the two Kepler demonstrations and a balanced, blinded historical comparison."""

import argparse
import csv
import hashlib
import io
import json
import logging
import math
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

import numpy as np
import requests
from astropy.io import fits
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)
ARCHIVE = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
MAST = "https://archive.stsci.edu/pub/kepler/lightcurves"
DEMOS = {10874614: "demo6", 3861595: "demo1658"}
DATES = {5: "2010174085026", 12: "2012088054726"}
DEPTH_EDGES = (500, 1000, 2500, 7500, 30000)
PERIOD_CUT = 4.5
PER_STRATUM = 10
SELECTION_SHA256 = "d364d29f468689e1edf7cec90ae5ea337e30cdd7509e9abffef7ec3fc9b15aed"
PHOTOMETRY_SHA256 = {
    5: "a5a2b1df538bdc1464fe7e60289acfdf98bb739c7e04f4c9e1013d39285f1337",
    12: "ea1bc009d2fbbde6eadf317bfea2047f6507ad36d142bae32fee60aeb656d783",
}
STELLAR = (
    "select kepid,mass,mass_err1,mass_err2,radius,radius_err1,radius_err2,st_quarters,st_vet_date_str "
    "from q1_q17_{release}_ks where kepid in (select kepid from cumulative) order by kepid"
)
QUERIES = {
    "cumulative": (
        "select kepid,kepoi_name,kepler_name,koi_disposition,koi_pdisposition,koi_period,koi_time0bk,koi_depth,"
        "koi_duration,koi_srad,koi_srad_err1,koi_srad_err2,koi_smass,koi_smass_err1,koi_smass_err2,koi_sparprov,"
        "koi_kepmag,koi_fpflag_ss,koi_fpflag_nt,koi_fpflag_co,koi_fpflag_ec from cumulative order by kepoi_name"
    ),
    "ps": "select pl_name,pl_orbper from ps where default_flag=1 order by pl_name",
    "dr24": STELLAR.format(release="dr24"),
    "dr25": STELLAR.format(release="dr25"),
    "tce": (
        "select kepid,tce_plnt_num,tce_period,tce_time0bk,tce_duration,tce_dicco_msky,tce_dicco_msky_err,"
        "tce_dikco_msky,tce_dikco_msky_err from q1_q17_dr25_tce where kepid in (select kepid from cumulative) "
        "order by kepid,tce_plnt_num"
    ),
}


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _download(path, url):
    if path.exists():
        return path.read_bytes()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=retry))
        response = session.get(url, timeout=(15, 90))
        response.raise_for_status()
        data = response.content
    if not data.startswith((b"SIMPLE  =", b"kepid,", b"pl_name,")):
        raise ValueError(f"Unexpected response from {url}")
    partial = path.with_suffix(".partial")
    partial.write_bytes(data)
    partial.replace(path)
    return data


def _catalogs(root, manifest):
    catalogs = {}
    for key, query in QUERIES.items():
        url = ARCHIVE + "?" + urlencode({"query": query, "format": "csv"})
        file = root / f"{key}.csv"
        data = _download(file, url)
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        if not rows or None in rows[-1] or None in rows[-1].values():
            raise ValueError(f"Missing or truncated table {key}")
        catalogs[key] = rows
        manifest[file.name] = {"url": url, "sha256": hashlib.sha256(data).hexdigest(), "count": len(rows)}
    return catalogs


def _stellar(row):
    result = []
    for field in ("mass", "radius"):
        value, plus, minus = (float(row[field + suffix] or 0) for suffix in ("", "_err1", "_err2"))
        if not (value > 0 and plus > 0 and minus < 0 and math.isfinite(value + plus - minus)):
            return None
        result.extend((value, max(plus, -minus)))
    return result


def _draw(rows):
    by_bin = defaultdict(list)
    for row in rows:
        key = _digest("draw:" + row["kepid"])
        by_bin[row["koi_disposition"]].append((key, row))
    confirmed = sorted(by_bin["CONFIRMED"])[:PER_STRATUM]
    counts = Counter(float(r["koi_period"]) < PERIOD_CUT for _, r in confirmed)
    selected = [r for _, r in confirmed]
    for _, row in sorted(by_bin["FALSE POSITIVE"]):
        short = float(row["koi_period"]) < PERIOD_CUT
        if counts[short]:
            counts[short] -= 1
            selected.append(row)
    if len(selected) != 2 * PER_STRATUM:
        raise ValueError("Too few single-KOI stars in a matched period/depth stratum")
    return selected


def cohort(catalogs):
    """Select the sample before reading any light curves, TCE statistics or rankings."""
    kois = catalogs["cumulative"]
    counts = Counter(row["kepid"] for row in kois)
    names = {r["pl_name"] for r in catalogs["ps"]}
    stars = {release: {r["kepid"]: r for r in catalogs[release]} for release in ("dr24", "dr25")}
    demo = {}
    bins = [[] for _ in DEPTH_EDGES[1:]]
    hosts = {}
    for row in kois:
        key = row["kepid"]
        kic = int(key)
        if counts[key] != 1 or any(key not in table for table in stars.values()):
            continue
        if any(table[key]["st_quarters"][q - 1 : q] != "1" for table in stars.values() for q in DATES):
            continue
        host = {release: _stellar(table[key]) for release, table in stars.items()}
        if not all(host.values()):
            continue
        hosts[key] = host
        if kic in DEMOS:
            demo[kic] = row
            continue
        if host["dr24"][2] == host["dr25"][2] or not 0.8 <= float(row["koi_period"] or 0) <= 10:
            continue
        accepted = row["koi_disposition"] == "CONFIRMED" and row["kepler_name"] in names
        rejected = row["koi_disposition"] == "FALSE POSITIVE" and not row["kepler_name"]
        if accepted or rejected:
            depth = float(row["koi_depth"] or 0)
            for idx, (lo, hi) in enumerate(zip(DEPTH_EDGES[:-1], DEPTH_EDGES[1:], strict=True)):
                if lo <= depth < hi:
                    bins[idx].append(row)
                    break
    blind = [r for group in bins for r in _draw(group)]
    selected = [demo[kic] for kic in DEMOS] + sorted(blind, key=lambda row: _digest("id:" + row["kepid"]))
    sample = []
    for row in selected:
        kic = int(row["kepid"])
        code = DEMOS.get(kic, "h" + _digest("id:" + row["kepid"])[:8])
        sample.append((code, row, hosts[row["kepid"]]))
    if len({code for code, _, _ in sample}) != len(sample):
        raise ValueError("Ambiguous anonymized identifier")
    return sample


def _verify_checksums(raw, hdus):
    # DR25 writes CHECKSUM but omits DATASUM. Sum each complete padded HDU as stored.
    hdus.verify("exception")
    for hdu in hdus:
        info = hdu.fileinfo()
        start = info["hdrLoc"]
        stop = info["datLoc"] + info["datSpan"]
        if "CHECKSUM" not in hdu.header or stop > len(raw):
            raise ValueError("Missing Kepler checksum or truncated FITS data")
        words = np.frombuffer(raw, dtype=">u4", count=(stop - start) // 4, offset=start)
        total = int(words.sum(dtype=np.uint64))
        while total >> 32:
            total = (total & 0xFFFFFFFF) + (total >> 32)
        if total != 0xFFFFFFFF:
            raise ValueError(f"Corrupt Kepler FITS data for {hdu.name}")


def masked_flux(table):
    """Return good cadences in BKJD and electrons per second, preserving centroid gaps."""
    columns = {
        "time": "TIME",
        "flux": "PDCSAP_FLUX",
        "err": "PDCSAP_FLUX_ERR",
        "sap": "SAP_FLUX",
        "x": "MOM_CENTR1",
        "y": "MOM_CENTR2",
    }
    arr = {key: np.asarray(table[field], dtype=np.float64) for key, field in columns.items()}
    mask = table["SAP_QUALITY"] == 0
    for name in ("time", "flux", "err"):
        mask &= np.isfinite(arr[name])
    mask &= (arr["err"] > 0) & (arr["flux"] > 0)
    if not np.all(np.diff(arr["time"][mask]) > 0):
        raise ValueError("Non-monotone observation times")
    return {key: values[mask] for key, values in arr.items()}


def _curve(root, quarter, star):
    code, row, hosts = star
    kic = int(row["kepid"])
    key = f"{kic:09d}"
    file = f"kplr{key}-{DATES[quarter]}_llc.fits"
    url = f"{MAST}/{key[:4]}/{key}/{file}"
    raw = _download(root / file, url)
    with fits.open(io.BytesIO(raw), memmap=False) as hdus:
        _verify_checksums(raw, hdus)
        head = hdus[0].header
        if (head["QUARTER"], head["DATA_REL"], head["KEPLERID"]) != (quarter, 25, kic):
            raise ValueError(f"Wrong Kepler product in {file}")
        lc = hdus["LIGHTCURVE"]
        hdr = lc.header
        if (hdr["BJDREFI"] + hdr["BJDREFF"], hdr["TIMESYS"], hdr["TIMEUNIT"]) != (2454833.0, "TDB", "d"):
            raise ValueError(f"Unexpected time reference in {file}")
        data = masked_flux(lc.data)
        extracted = {"count": len(lc.data), "kept": len(data["time"]), "channel": int(head["CHANNEL"])}
    if extracted["kept"] == 0 or np.ptp(data["time"]) < 30:
        raise ValueError(f"Insufficient observing baseline in {file}")
    np.savez(root / f"{code}.npz", **data)
    target = {
        "id": code,
        "kic": kic,
        "group": "demo" if kic in DEMOS else "blind",
        "quarter": quarter,
        "file": f"{code}.npz",
        "host": hosts["dr25"],
        "source": url,
    }
    source = {"url": url, "sha256": hashlib.sha256(raw).hexdigest(), **extracted}
    return target, file, source


def _offset(row, key):
    value, error = (row["tce_" + key + "_msky" + suffix] for suffix in ("", "_err"))
    if value and error and float(value) >= 0 and float(error) > 0:
        return [float(value), float(error)]
    return None


def _events(rows, sample):
    stars = {row["kepid"]: code for code, row, _ in sample}
    result = {code: [] for code in stars.values()}
    for row in rows:
        if row["kepid"] in stars and all(row[k] for k in ("tce_period", "tce_time0bk", "tce_duration")):
            result[stars[row["kepid"]]].append(
                {
                    "period": float(row["tce_period"]),
                    "epoch": float(row["tce_time0bk"]),
                    "duration": float(row["tce_duration"]),
                    "event": int(row["tce_plnt_num"]),
                    "oot": _offset(row, "dicco"),
                    "kic": _offset(row, "dikco"),
                }
            )
    return result


def match_offsets(events, period, epoch):
    """Join Q5 detections in BKJD to a unique DR25 event by period and phase near mid-Q5."""
    if period is None or epoch is None or not (period > 0 and math.isfinite(period) and math.isfinite(epoch)):
        return None
    t0 = epoch + round((491 - epoch) / period) * period
    matches = []
    for event in events:
        trial = event["period"]
        if trial <= 0 or abs(period / trial - 1) > 0.01:
            continue
        allowance = min(0.1 * trial, max(1.5, event["duration"]) / 24)
        if abs(math.remainder(t0 - event["epoch"], trial)) <= allowance:
            matches.append(event)
    return matches[0] if len(matches) == 1 else None


def _label(row):
    label = "confirmed" if row["koi_disposition"] == "CONFIRMED" else "false_positive"
    if int(row["kepid"]) == 3861595:
        label = "false_positive"
    return {
        "label": label,
        "name": row["kepler_name"] or row["kepoi_name"],
        "koi": row["kepoi_name"],
        "period": float(row["koi_period"]),
        "epoch": float(row["koi_time0bk"]),
        "depth": float(row["koi_depth"]),
        "duration": float(row["koi_duration"]),
        "cumulative_disposition": row["koi_disposition"],
    }


def _encoded(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()


def _check_snapshot(expected, *records):
    if hashlib.sha256(b"".join(records)).hexdigest() != expected:
        raise ValueError("Kepler inputs changed. Restore the source snapshots or use --fresh in a new directory.")


def prepare(root, workers=4, fresh=False):
    """Download, validate and split the calibration, stellar and evaluation records."""
    root.mkdir(exist_ok=True, parents=True)
    if fresh and ((root / "targets.json").exists() or (root / "labels.json").exists()):
        raise FileExistsError("Use a separate directory for a fresh Kepler comparison")
    catalog_manifest = {}
    catalogs = _catalogs(root, catalog_manifest)
    stars = cohort(catalogs)
    labels = _encoded({code: _label(row) for code, row, _ in stars})
    stellar = _encoded({code: hosts for code, _, hosts in stars})
    offsets = _encoded(_events(catalogs["tce"], stars))
    if not fresh:
        _check_snapshot(SELECTION_SHA256, labels, stellar, offsets)
    (root / "catalogs.json").write_bytes(_encoded(catalog_manifest))
    (root / "stellar.json").write_bytes(stellar)
    (root / "dr25_offsets.json").write_bytes(offsets)
    for quarter in DATES:
        folder = root if quarter == 5 else root / "validation"
        folder.mkdir(exist_ok=True)
        targets, manifest = [], {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = [pool.submit(_curve, folder, quarter, star) for star in stars]
            for job in jobs:
                target, file, source = job.result()
                targets.append(target)
                manifest[file] = source
        if not fresh:
            _check_snapshot(PHOTOMETRY_SHA256[quarter], _encoded(manifest))
        (folder / "targets.json").write_bytes(_encoded(targets))
        (folder / "fits.json").write_bytes(_encoded(manifest))
        logger.info("Q%d ready with %d stars", quarter, len(targets))
    (root / "labels.json").write_bytes(labels)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 9))
    parser.add_argument("--fresh", action="store_true", help="Draw a separate comparison on later archive data")
    args = parser.parse_args()
    prepare(args.root, args.workers, args.fresh)
