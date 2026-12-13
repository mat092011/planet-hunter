"""Separate acquisition, physical measurement and conditional selection for the Scout study."""

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import requests
from astropy.coordinates import SkyCoord

from competition.planet.search import photometry as ph
from competition.planet.search import profiles, qlp, survey

CONTROLS = (25155310, 279740441, 52368076, 316937670)


def split(tic):
    token = hashlib.sha256(f"survey-v1:{tic}".encode()).hexdigest()
    value = int(token, 16) % 100
    return "test" if value < 20 else ("dev" if value < 35 else "train")


def plan(catalog):
    with catalog.open(encoding="utf-8-sig", newline="") as file:
        entries = list(csv.DictReader(file))
    counts = Counter(r["TIC ID"] for r in entries)
    candidates = []
    for row in entries:
        tic = int(row["TIC ID"])
        code = row["TFOPWG Disposition"]
        p = float(row["Period (days)"] or 0)
        if tic in CONTROLS or counts[str(tic)] != 1 or code not in ("CP", "KP", "FP") or not 0.35 <= p <= 10:
            continue
        coords = SkyCoord(row["RA"], row["Dec"], unit=("hourangle", "deg"))
        if 275 <= coords.ra.deg <= 310 and 33 <= coords.dec.deg <= 56:
            continue
        visits = sorted({int(s) for s in row["Sectors"].split(",") if s.strip() and 1 <= int(s) <= 98}, reverse=True)
        if not visits:
            continue
        candidates.append(
            {
                "tic": tic,
                "code": code,
                "reference": p,
                "ra": float(coords.ra.deg),
                "dec": float(coords.dec.deg),
                "visits": visits,
                "split": split(tic),
            }
        )
    sky = SkyCoord([r["ra"] for r in candidates], [r["dec"] for r in candidates], unit="deg")
    _, dist, _ = sky.match_to_catalog_sky(sky, nthneighbor=2)
    return [r for r, sep in zip(candidates, dist.arcsec, strict=True) if sep > 120]


def evaluate(item, client):
    """Stop at the first adequate light curve. Never choose the sector by period recovery."""
    issues = []
    for name in item["files"]:
        try:
            meta, raw = qlp.download(name, client)
            if meta["tic"] != item["tic"]:
                raise ValueError("Wrong star")
            if meta["n"] < 600 or np.ptp(raw["time"]) < 12:
                issues.append([name, "short"])
                continue
            curve = ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.56)
        except (requests.RequestException, OSError, KeyError, ValueError) as exc:
            issues.append([name, str(exc)[:180]])
            continue
        record = {"tic": item["tic"], "meta": meta, "issues": issues}
        peaks = ph.peaks(curve, (0.35, 10.0), count=1, resolution=2.2)
        if not peaks:
            return {**record, "status": "no peak"}
        fit = survey.trial(curve, ph.refine(curve, peaks[0]))
        if fit["n"] < 3 or not 0 < fit["depth_ppm"] < 1e6 or not (meta["radius"] or 0) > 0:
            return {**record, "fit": fit, "status": "inadequate"}
        values = profiles.summary(curve, fit, meta["radius"])
        return {**record, "fit": fit, "vector": values, "status": "measured"}
    return {"tic": item["tic"], "issues": issues, "status": "no observation"}


def assemble(folder):
    reference = json.loads((folder / "roster.json").read_bytes())
    with (folder / "observed.jsonl").open() as file:
        measurements = [json.loads(line) for line in file]
    by_tic = {row["tic"]: row for row in measurements}
    if len(by_tic) != len(measurements) or set(by_tic) != {r["tic"] for r in reference}:
        raise ValueError("Missing or repeated targets")
    signatures = set()
    counts = Counter()
    for part in ("train", "dev", "test"):
        data = []
        for row in reference:
            if row["split"] != part:
                continue
            tic = row["tic"]
            result = by_tic[tic]
            status = result["status"]
            if status == "measured" and abs(result["fit"]["period"] / row["reference"] - 1) > 0.01:
                status = "mismatch"
            counts[status] += 1
            if status != "measured":
                continue
            vector = result["vector"]
            signature = tuple(vector)
            if signature in signatures:
                raise ValueError("Duplicate sample")
            signatures.add(signature)
            data.append({"tic": tic, "vector": vector, "label": "F" if row["code"] == "FP" else "P"})
        (folder / f"{part}.json").write_bytes(json.dumps(data, allow_nan=False).encode())
        sys.stdout.write(f"{part}: {len(data)} cases\n")
    sys.stdout.write(f"Coverage {counts}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--catalog", type=Path)
    args = parser.parse_args()
    if args.catalog:
        sample = plan(args.catalog)
        args.out.mkdir(exist_ok=False, parents=True)
        (args.out / "roster.json").write_bytes(json.dumps(sample, allow_nan=False).encode())
        jobs = [
            {"tic": r["tic"], "files": [qlp.pattern(s).format(tic=r["tic"]) for s in r["visits"][:8]]} for r in sample
        ]
        (args.out / "jobs.json").write_bytes(json.dumps(jobs).encode())
        sys.stdout.write(f"{len(sample)} target stars\n")
    else:
        assemble(args.out)
