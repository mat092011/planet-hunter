"""Detect first and prepare a deck for inference. This command never reads labels or catalog ephemerides."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import photometry as ph
from competition.planet.search import recovery, review


def product(raw):
    return ph.flatten(raw["time"], raw["flux"], raw["err"], 1.3)


def measure(primary, validation):
    first, second = product(primary), product(validation)
    peak = recovery.strongest(first)
    if peak is None:
        return {"issues": ["no detection"], "first": None}
    check = recovery.check_pair(first, second, peak, primary)
    check["start"] = float(first.time[0])
    check["end"] = float(first.time[-1])
    check["samples"] = [len(first.time), len(second.time)]
    check["light"] = [
        [round(float(t), 5), round(float(f) * 1e6, 1)] for t, f in zip(first.time, first.flux, strict=True)
    ]
    return check


def build_deck(data, out):
    out.mkdir(exist_ok=False, parents=True)
    records, deck = [], []
    stars = json.loads((data / "stellar.json").read_text())
    first = json.loads((data / "targets.json").read_text())
    followups = {r["id"]: r for r in json.loads((data / "validation/targets.json").read_text())}
    for target in first:
        token = target["id"]
        followup = followups[token]
        if target["quarter"] != 5 or followup["quarter"] != 12 or followup["kic"] != target["kic"]:
            raise ValueError(f"{token} unexpected data split")
        with np.load(data / target["file"]) as raw, np.load(data / "validation" / followup["file"]) as validation:
            record = measure(raw, validation)
        record["id"] = token
        record["group"] = target["group"]
        records.append(record)
        if record["first"] is None or not 0 < record["first"]["depth_ppm"] < 1e6:
            record["issues"].append("no usable depth")
            continue
        plan = {"context": "Q5", "revision": "Q12"}
        issues = record["issues"]
        if token == "demo1658":
            plan["decision"] = (
                "New spectroscopy attributes these eclipses to a pair of stars. "
                "Withdraw the planetary period and transit depth. Keep the host fit."
            )
            issues = ["published spectroscopic refutation"]
        hosts = [("DR24", stars[token]["dr24"]), ("DR25", stars[token]["dr25"])]
        deck.extend(review.cards(token, record["first"], hosts, issues, **plan))
    if len({r["id"] for r in records}) != len(followups) or sum(r["group"] == "blind" for r in records) != 80:
        raise ValueError("Incomplete cohort")
    for name, items in (("photometry", records), ("cards", deck)):
        (out / f"{name}.json").write_bytes(json.dumps(items, allow_nan=False, separators=(",", ":")).encode())
    save_prompts(deck, out)
    sys.stdout.write(f"{len(records)} stars, {len(deck)} usable logs\n")


def save_prompts(deck, out):
    """Remove all reference fields and measurement arrays before the accelerator job."""
    visible = [
        {"target": r["target"], "notes": [{k: n[k] for k in ("kind", "text", "id")} for n in r["notes"]]} for r in deck
    ]
    content = json.dumps(visible, separators=(",", ":")).encode()
    (out / "prompts.json").write_bytes(content)
    sys.stdout.write(f"Input digest {hashlib.sha256(content).hexdigest()}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build_deck(args.data, args.out)
