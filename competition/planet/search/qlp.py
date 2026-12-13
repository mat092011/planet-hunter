"""Independent survey in MIT Quick-Look Pipeline photometry of cool CTL stars."""

import argparse
import gzip
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import numpy as np
import requests
from astropy.io import fits

from competition.planet.search import photometry as ph
from competition.planet.search import survey, tess

ROOT = "https://stpubdata.s3.amazonaws.com/mast/hlsp/qlp"
PATTERN = re.compile(r"hlsp_qlp_tess_ffi_s(\d{4})-(\d{16})_tess_v0([12])_llc\.fits")


def pattern(sector):
    version = 2 if 74 <= sector <= 79 else 1
    return f"hlsp_qlp_tess_ffi_s{sector:04d}-{{tic:016d}}_tess_v0{version}_llc.fits"


def location(name):
    match = PATTERN.fullmatch(name)
    if not match or name != pattern(int(match[1])).format(tic=int(match[2])):
        raise ValueError(f"Unexpected QLP filename or version {name}")
    star = "/".join(match[2][i : i + 4] for i in range(0, 16, 4))
    return f"{ROOT}/s{match[1]}/{star}/{name}"


def photometry(content, name):
    match = PATTERN.fullmatch(name)
    with fits.open(io.BytesIO(content), memmap=False) as hdus:
        h = hdus[0].header
        ext = hdus[1]
        if h["TICID"] != int(match[2]) or h["SECTOR"] != int(match[1]) or ext.header["BJDREFI"] != 2457000:
            raise ValueError("Unexpected QLP target or dates")
        meta = {
            "tic": int(h["TICID"]),
            "sector": int(h["SECTOR"]),
            "name": name,
            "sha256": hashlib.sha256(content).hexdigest(),
            "product": "QLP",
        }
        for k in ("RA_OBJ", "DEC_OBJ", "RADIUS", "LOGG", "TESSMAG", "TEFF", "CAMERA", "CCD"):
            value = h.get(k)
            meta[k.lower()] = float(value) if isinstance(value, (int, float)) and np.isfinite(value) else None
        cols = ext.data
        # Older public releases (e.g. sectors 2, 28, 44 and 55) use KSPSAP.
        # Use the product's own detrended flux and its matching uncertainties.
        column = "DET_FLUX" if "DET_FLUX" in cols.names else "KSPSAP_FLUX"
        if column not in cols.names:
            raise ValueError("No supported QLP flux columns")
        if column != "DET_FLUX":
            meta["flux_column"] = column
        keep = cols["QUALITY"] == 0
        for key in ("TIME", column, column + "_ERR"):
            keep &= np.isfinite(cols[key]) & (cols[key] > 0)
        names = {
            "time": "TIME",
            "flux": column,
            "err": column + "_ERR",
            "sap": "SAP_FLUX",
            "small": column + "_SML",
            "large": column + "_LAG",
            "x": "SAP_X",
            "y": "SAP_Y",
            "bg": "SAP_BKG",
        }
        raw = {key: cols[col][keep].astype(float) for key, col in names.items() if col in cols.names}
        meta.update(n=int(keep.sum()), total=len(keep))
    return meta, raw


def download(name, client, cache=None):
    url = location(name)
    if cache is not None and (cache / name).is_file():
        return photometry((cache / name).read_bytes(), name)
    response = client.get(url, timeout=(6, 25))
    response.raise_for_status()
    result = photometry(response.content, name)
    if cache is not None:
        cache.mkdir(exist_ok=True, parents=True)
        (cache / name).write_bytes(response.content)
    return result


def discover(names, client, cache=None):
    records, curves, failures = [], [], []
    for name in reversed(names):
        try:
            meta, raw = download(name, client, cache)
            if meta["n"] < 1000:
                failures.append([name, "short"])
                continue
            if (meta["radius"] or 0) > 1.3 or (meta["teff"] or 0) > 6300:
                return {"observed": [meta], "status": "large_or_hot", "peaks": [], "failures": failures}
            curve = ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.56)
        except (requests.RequestException, OSError, KeyError, ValueError) as exc:
            failures.append([name, str(exc)[:220]])
            continue
        records.append(meta)
        curves.append(curve)
    if not curves:
        status = "few_points" if failures and all(msg == "short" for _, msg in failures) else "error"
        return {"observed": [], "status": status, "failures": failures, "peaks": []}
    combined = ph.join(curves)
    return {"observed": records, "status": "searched", "peaks": survey.scan(combined), "failures": failures}


def run_batch(jobs):
    output = []
    with tess.session() as client:
        for tic, names in jobs:
            try:
                result = discover(names, client)
                if any(obs["tic"] != tic for obs in result["observed"]):
                    raise ValueError("Unexpected target")
                json.dumps(result, allow_nan=False)
            except (OSError, ValueError, KeyError) as exc:
                result = {"status": "error", "error": str(exc)[:200], "peaks": []}
            output.append(dict(tic=tic, **result))
    return output


def choose(coverage, excluded, count, cool):
    rows = []
    for key, (priority, is_cool, visits) in coverage.items():
        tic = int(key)
        if tic in excluded or bool(is_cool) != cool or priority <= 0:
            continue
        if not (80 <= visits[0] <= 98 and len(visits) > 1):
            continue
        discovery, held = survey.season(visits)
        # Prefer repeat coverage and recent releases. Keep the final dates independent.
        score = priority * np.sqrt(len(discovery)) * (1.7 if visits[0] >= 87 else 1)
        if not any(s >= 27 for s in held):
            score *= 0.4
        rows.append((score, tic, priority, discovery, held))
    best = sorted(rows, key=lambda a: (-a[0], a[1]))[:count]
    return [
        {"tic": tic, "priority": priority, "discovery": found, "held": held} for _, tic, priority, found, held in best
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage", type=Path, required=True)
    parser.add_argument("--exclude", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--count", type=int, default=120000)
    parser.add_argument("--warmer", action="store_true")
    args = parser.parse_args()
    sources = json.loads(gzip.decompress(args.coverage.read_bytes()))
    skip = set(map(int, args.exclude.read_text().splitlines())) | {
        r["tic"] for r in json.loads(args.previous.read_bytes())
    }
    targets = choose(sources["targets"], skip, args.count, not args.warmer)
    args.dest.mkdir(exist_ok=False, parents=True)
    (args.dest / "targets.json").write_text(json.dumps(targets, separators=(",", ":")))
    (args.dest / "patterns.json").write_text(json.dumps({s: pattern(s) for s in range(1, 99)}, indent=2))
    (args.dest / "sources.json").write_text(json.dumps(sources["sources"], indent=2))
    sys.stdout.write(f"{len(targets)} targets, {sum(len(r['discovery']) for r in targets)} discovery files\n")
