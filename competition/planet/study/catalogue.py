"""Numerical comparison with NASA Exoplanet Archive PS rows and separate fictional review packets."""

import argparse
import csv
import hashlib
import html
import io
import json
import math
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from random import Random
from statistics import median
from string import ascii_uppercase

from competition.planet.observations import KINDS, measurement
from competition.planet.physics import solve

TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
FIELDS = ("st_mass", "st_rad", "pl_orbper", "pl_trandep", "pl_rvamp", "pl_masse", "pl_rade")
IDENTIFIERS = ("pl_name", "hostname", "pl_refname", "st_refname", "rowupdate", "pl_pubdate", "releasedate")
FLAGS = (
    "default_flag",
    "tran_flag",
    "rv_flag",
    "pl_orbeccen",
    "pl_orbeccenlim",
    "pl_orbincl",
    "pl_orbincllim",
    "pl_bmassprov",
)
REVIEWS = ("filing", "checksum", "pointing", "amendment")
QUANTITIES = ("stellar fit", "orbital period", "transit depth", "RV semi-amplitude")
SEED = 9077


def query() -> str:
    """Select all matching default solutions in PS, never composite rows."""
    columns = [*IDENTIFIERS, *FLAGS, *(k + suffix for k in FIELDS for suffix in ("", "err1", "err2", "lim"))]
    conditions = [
        "default_flag=1",
        "tran_flag=1",
        "rv_flag=1",
        "pl_orbeccen BETWEEN 0 AND 0.05",
        "pl_orbincl BETWEEN 87 AND 93",
        "pl_bmassprov='Mass'",
        *(f"{k}>0 AND {k}lim=0 AND {k}err1>0 AND {k}err2<0" for k in FIELDS),
        "pl_orbeccenlim=0",
        "pl_orbincllim=0",
        "pl_trandep<=1",
    ]
    return f"SELECT {','.join(columns)} FROM ps WHERE {' AND '.join(conditions)} ORDER BY pl_name"


def _validate(row: dict):
    """Reject limits, incomplete reports and rows outside the predeclared cuts."""
    if row["pl_bmassprov"] != "Mass" or any(int(row[k]) != 1 for k in FLAGS[:3]):
        raise ValueError("Expected a default transiting RV solution with a mass measurement")
    if any(int(row[k + "lim"]) != 0 for k in (*FIELDS, "pl_orbeccen", "pl_orbincl")):
        raise ValueError("A bound cannot replace a measured value")
    if not (0 <= float(row["pl_orbeccen"]) <= 0.05 and 87 <= float(row["pl_orbincl"]) <= 93):
        raise ValueError("Orbit outside the recorded limits")
    if float(row["pl_trandep"]) > 1:
        raise ValueError("Depth exceeds one percent")
    for key in FIELDS:
        values = (float(row[key]), float(row[key + "err1"]), -float(row[key + "err2"]))
        if any(not math.isfinite(x) or x <= 0 for x in values):
            raise ValueError(f"{key} needs a positive value and finite two-sided errors")


def _reference(text: str) -> str:
    """Keep author, year and ADS identifier when available. Discard archive HTML."""
    label = html.unescape(re.sub(r"<[^>]*>", "", text)).strip()
    match = re.search(r"/abs/([^/\"' >]+)", text)
    return f"{label} [{urllib.parse.unquote(match[1])}]" if match else label


def _digest(row: dict) -> str:
    encoded = json.dumps(row, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def read_archive(raw: bytes) -> tuple[list[dict], dict]:
    """Retain every eligible row, freeze identities and hash the full source fields."""
    rows = sorted(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))), key=lambda r: r["pl_name"])
    if len(rows) < 2 or len({r["pl_name"] for r in rows}) != len(rows):
        raise ValueError("Expected unique default solutions for at least two planets")
    if not all(r["hostname"].strip() for r in rows) or len({r["hostname"] for r in rows}) < 2:
        raise ValueError("Mock distractors need at least two distinct named hosts")
    sources = []
    for r in rows:
        _validate(r)
        sources.append(
            {
                "planet": r["pl_name"],
                "host": r["hostname"],
                "planet_reference": _reference(r["pl_refname"]),
                "star_reference": _reference(r["st_refname"]),
                "rowupdate": r["rowupdate"],
                "sha256": _digest(r),
            }
        )
    return rows, {"table": "10.26133/NEA12", "query": query(), "sources": sources}


def inputs(row: dict) -> tuple[dict, dict]:
    """The larger absolute error on each side gives one symmetric error for our calculator."""
    units = {key: [float(row[key]), max(float(row[key + "err1"]), -float(row[key + "err2"]))] for key in FIELDS}
    data = {
        "host": units["st_mass"] + units["st_rad"],
        "period": [*units["pl_orbper"], "d"],
        "depth": [*units["pl_trandep"], "%"],
        "rv": [*units["pl_rvamp"], "m/s"],
    }
    return data, {"mass": units["pl_masse"], "radius": units["pl_rade"]}


def agreement(rows: list[dict]) -> dict:
    """Check numerical consistency using the reference inputs, independently of any model decisions."""
    differences = {"mass": [], "radius": []}
    for row in rows:
        data, published = inputs(row)
        estimates = solve(**data, claims={})
        for key in differences:
            reference = published[key][0]
            differences[key].append(abs(estimates[key]["value"] - reference) / reference)
    return {
        "planets": len(rows),
        "distinct_hosts": len({r["hostname"] for r in rows}),
        "median_absolute_fractional_difference": {key: median(values) for key, values in differences.items()},
        "max_absolute_fractional_difference": {key: max(values) for key, values in differences.items()},
    }


def _memo(scenario: str, target: str, letter: str, plate: str) -> tuple[str, str, str]:
    """The hypothetical reviews describe eligibility in a mock packet, never the source papers."""
    if scenario == "filing":
        return f"Filed for {target}.", "Included in the signed release.", "On hold pending verification."
    if scenario == "checksum":
        return (
            f"Filed for {target}. Release requires a matching digest.",
            f"The digest on entry {letter} matches. It has clearance.",
            f"The digest on entry {letter} differs. It lacks clearance.",
        )
    if scenario == "pointing":
        return (
            f"Signed for the source on image {plate}.",
            f"Image {plate} is securely identified as {target}.",
            f"Image {plate} has no secure identification.",
        )
    if scenario == "amendment":
        return (
            f"Originally adopted for {target}.",
            f"Amendment for {letter} confirms its adoption.",
            f"Amendment for {letter} suspends its adoption.",
        )
    raise ValueError(f"Unknown mock review {scenario}")


def packets(rows: list[dict]) -> list[dict]:
    """Keep measured values fixed while a fictional edit holds one record out of an anonymous export."""
    rng = Random(SEED)
    systems = rng.sample(rows, len(rows))
    codes = rng.sample(range(10000, 100000), len(rows))
    cases = []
    for i, row in enumerate(systems):
        target = f"Packet-{codes[i]}"
        # Two planets can orbit the same star. A different host supplies the alternate measurement.
        following = ((i + offset) % len(rows) for offset in range(1, len(rows)))
        neighbor = next(j for j in following if systems[j]["hostname"] != row["hostname"])
        data, claims = inputs(row)
        other, _ = inputs(systems[neighbor])
        focus = i % len(KINDS)
        scenario = REVIEWS[i // len(KINDS) % len(REVIEWS)]
        ids = rng.sample(ascii_uppercase, 5)
        order = rng.sample(range(5), 5)
        carrier = focus if scenario == "filing" else rng.choice([j for j in range(4) if j != focus])
        status, keep, hold = _memo(scenario, target, ids[focus], f"P{rng.randrange(100, 1000)}")
        for version, disposition in enumerate(rng.sample((keep, hold), 2)):
            answer = ids[:4]
            if disposition == hold:
                answer[focus] = "-"
            notes = []
            for j in order:
                index = focus if j == 4 else j
                kind = KINDS[index]
                values = (other if j == 4 else data)[kind]
                text = f"{QUANTITIES[index]} = {measurement(kind, values)}."
                if j == focus:
                    text += " " + status
                elif j == 4:
                    text += f" Accepted for another source, Packet-{codes[neighbor]}."
                else:
                    text += f" Release measurement for {target}."
                if j == carrier:
                    text += " " + disposition
                notes.append({"id": ids[j], "kind": kind, "data": values.copy(), "text": text})
            cases.append(
                {
                    "id": f"{target}-{version}",
                    "pair": target,
                    "scenario": scenario,
                    "target": target,
                    "notes": notes,
                    "answer": answer,
                    "claims": claims,
                }
            )
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--csv", type=Path, help="Local copy of the exact TAP response")
    parser.add_argument("--reference", type=Path, help="Require a matching source manifest")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    if args.csv:
        raw = args.csv.read_bytes()
    else:
        address = TAP + "?" + urllib.parse.urlencode({"query": query(), "format": "csv"})
        with urllib.request.urlopen(address, timeout=90) as response:
            raw = response.read()
    rows, reference = read_archive(raw)
    if args.reference and reference != json.loads(args.reference.read_text()):
        raise ValueError("The live archive differs from the recorded sources. A fresh draw is a separate check.")
    (args.out / "archive.csv").write_bytes(raw)
    summary = agreement(rows)
    for name, result in (("sources", reference), ("numerical", summary)):
        (args.out / f"{name}.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    sys.stdout.write(json.dumps(summary) + "\n")


if __name__ == "__main__":
    main()
