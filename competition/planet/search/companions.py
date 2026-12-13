"""Mask the listed periods in selected TOI systems and reserve unseen sectors for validation."""

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from astropy.coordinates import SkyCoord


def number(row, field):
    return float(row.get(field) or 0)


def transit(r):
    return {
        "period": number(r, "Period (days)"),
        "epoch": number(r, "Epoch (BJD)") - 2457000,
        "duration": number(r, "Duration (hours)") / 24,
        "period_error": number(r, "Period (days) err"),
        "epoch_error": number(r, "Epoch (BJD) err"),
    }


def plan(rows, forbidden):
    stars = defaultdict(list)
    for r in rows:
        stars[int(r["TIC ID"])].append(r)
    for tic, entries in stars.items():
        if tic in forbidden or not any(r["TFOPWG Disposition"] in ("PC", "KP", "CP") for r in entries):
            continue
        row = entries[0]
        mag = number(row, "TESS Mag")
        radius = number(row, "Stellar Radius (R_Sun)")
        if not (0 < mag < 13.8 and 0 < radius < 1.6):
            continue
        periods = [transit(r) for r in entries]
        if not any(r["period"] > 0 for r in periods):
            continue
        if not all(
            0 <= r["period"] < 5000
            and 0 < r["duration"] < 2
            and 0 < r["epoch"] < 6000
            and all(math.isfinite(z) for z in r.values())
            for r in periods
        ):
            continue
        sectors = sorted({int(s) for r in entries for s in r["Sectors"].split(",") if s.strip() and 1 <= int(s) <= 98})
        if len(sectors) < 4:
            continue
        coords = SkyCoord(row["RA"], row["Dec"], unit=("hourangle", "deg"))
        n = min(3, max(1, int(round(len(sectors) / 4))))
        earlier = sectors[:-n]
        visits = [earlier[j] for j in np.round(np.linspace(0, len(earlier) - 1, min(len(earlier), 10))).astype(int)]
        # Exclude controls from the new search entirely. Never pass the expected period in the detector job.
        eligible = [
            j
            for j, (r, p) in enumerate(zip(entries, periods, strict=True))
            if r["TFOPWG Disposition"] in ("CP", "KP") and 0.45 <= p["period"] <= 18
        ]
        control = None
        if eligible and sum(p["period"] > 0 for p in periods) > 1:
            j = max(eligible, key=lambda j: number(entries[j], "Planet SNR"))
            control = periods.pop(j)
        job = {
            "tic": tic,
            "tmag": mag,
            "radius": radius,
            "ra": float(coords.ra.deg),
            "dec": float(coords.dec.deg),
            "discovery": visits,
            "held": sectors[-n:],
            "unused": sorted(set(earlier) - set(visits)),
            "mask": periods,
        }
        yield job, control


def prepare(catalog, roster, patterns, directory):
    omit = {r["tic"] for r in json.loads(roster.read_bytes())}
    with catalog.open(encoding="utf-8-sig", newline="") as file:
        chosen = list(plan(csv.DictReader(file), omit))
    chosen.sort(key=lambda t: hashlib.sha256(f"another-signal-{t[0]['tic']}".encode()).hexdigest())
    directory.mkdir(exist_ok=False, parents=True)
    metadata = {x.name: hashlib.sha256(x.read_bytes()).hexdigest() for x in (catalog, roster, patterns)}
    metadata["systems"] = len(chosen)
    for name, pool in [
        ("controls", [r for r, c in chosen if c]),
        ("reference", {r["tic"]: c for r, c in chosen if c}),
        ("residual", [r for r, c in chosen if c is None]),
    ]:
        raw = json.dumps(pool, allow_nan=False, separators=(",", ":")).encode()
        (directory / f"{name}.json").write_bytes(raw)
        metadata[name] = {"n": len(pool), "sha256": hashlib.sha256(raw).hexdigest()}
    (directory / "patterns.json").write_bytes(patterns.read_bytes())
    (directory / "manifest.json").write_bytes((json.dumps(metadata, indent=2) + "\n").encode())
    sys.stdout.write(f"{metadata}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--patterns", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.catalog, args.roster, args.patterns, args.out)
