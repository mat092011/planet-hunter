"""Select independent follow-up visits for a search that spans several observing seasons."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import prospect

COHORTS = (
    "coolA",
    "coolB",
    "coolC",
    "coolD",
    "coolE",
    "coolF",
    "coolG",
    "coolH",
    "trainCoolA",
    "trainCoolB",
    "testCool",
)


def uniform(available, count):
    if count >= len(available):
        return list(available)
    idx = np.floor((np.arange(count) + 0.5) * len(available) / count).astype(int)
    return [available[k] for k in idx]


def partition(target):
    # All earlier search exposures remain outside the check and final reserve.
    seen = sorted(target["discovery"])
    left = sorted(target["held"])
    if set(seen) & set(left) or len(set(seen + left)) != len(seen + left):
        raise ValueError("Repeated exposure")
    n = len(seen) + len(left)
    if n < 5 or len(left) < 1:
        return None
    h = min(8, max(1, round(n * 0.30)), len(left))
    # For long records keep two untouched sectors for later checks. Space them in time.
    reserve = uniform(left, 2) if n >= 12 and len(left) >= h + 5 else []
    remaining = sorted(set(left) - set(reserve))
    check = uniform(remaining, h)
    more = sorted(set(remaining) - set(check))
    discovery = sorted(seen + uniform(more, 14 - len(seen)))
    if len(discovery) < 3:
        return None
    unused = sorted(set(left) - set(discovery) - set(check))
    return discovery, check, unused


def latitude(ra, dec):
    a, d, c = np.radians([ra - 192.85948, dec, 27.12825])
    return float(np.degrees(np.arcsin(np.sin(c) * np.sin(d) + np.cos(c) * np.cos(d) * np.cos(a))))


def make_record(target, meta):
    partitioned = partition(target)
    if not partitioned or not meta:
        return None
    search, check, extra = partitioned
    rad = meta["radius"]
    mag = meta["tessmag"]
    if not (rad and mag and 0.1 <= rad <= 0.65 and 7 <= mag <= 15.2):
        return None
    if meta["sector"] not in search or meta["tic"] != target["tic"]:
        raise ValueError("Discovery mismatch")
    ra, dec = meta["ra_obj"], meta["dec_obj"]
    lat = latitude(ra, dec)
    # Approximate flux- and radius-based transit sensitivity with a crowding penalty.
    sensitivity = (
        math.sqrt(len(search) * len(check) / (len(search) + len(check)))
        * 10 ** (-0.2 * (mag - 13.5))
        / max(0.2, rad) ** 1.68
    )
    score = sensitivity * min(1.0, 0.42 + abs(lat) / 30)
    return {
        "tic": target["tic"],
        "tmag": mag,
        "radius": rad,
        "ra": ra,
        "dec": dec,
        "b": round(lat, 5),
        "discovery": search,
        "held": check,
        "unused": extra,
        "priority": round(score, 6),
        "header_sha256": meta["sha256"],
        "initial": sorted(target["discovery"]),
    }


def sample(root):
    cat = root / "catalogs"
    excluded = set()
    for path in (cat / "excluded.txt", cat / "literature/excluded.txt", cat / "datacite/flagged.txt"):
        excluded.update(map(int, path.read_text().split()))
    for path in [root / group / "leads.json" for group in COHORTS] + [root / "scout2/roster.json"]:
        excluded.update(q["tic"] for q in json.loads(path.read_bytes()))
    folder = root / "cool"
    targets = prospect.unique(json.loads((folder / "targets.json").read_bytes()))
    out = []
    seen = set()
    for name in ("pilot", "cool1", "cool2", "cool3"):
        with (folder / (name + ".jsonl")).open() as file:
            for line in file:
                x = json.loads(line)
                i = x["tic"]
                if i in seen:
                    raise ValueError("Duplicate observation")
                seen.add(i)
                if i in excluded or not x["observed"]:
                    continue
                row = make_record(targets[i], x["observed"][0])
                if row:
                    out.append(row)
    if seen != set(targets):
        raise ValueError("Incomplete header set")
    return sorted(out, key=lambda r: (-r["priority"], r["tic"]))


def control(root):
    folder = root / "additional"
    ref = json.loads((folder / "reference.json").read_bytes())
    # No signal timing in the worker inputs. This test measures recovery using QLP only.
    records = json.loads((folder / "controls.json").read_bytes())
    return [{**r, "mask": []} for r in records if 0.45 <= ref[str(r["tic"])]["period"] <= 16]


def main(root):
    out = root / "deep"
    out.mkdir(exist_ok=True)
    table = sample(root)
    groups = {
        "faint": [r for r in table if r["tmag"] > 13.5],
        "bright": [r for r in table if r["tmag"] <= 13.5],
        "known": control(root),
    }
    hashes = {}
    for group, data in groups.items():
        raw = prospect.encode(data)
        name = group + ".json"
        prospect.write_once(out / name, raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()
        sys.stdout.write(
            f"{group} {len(data)} stars, {sum(len(r['discovery']) for r in data)} discovery and {sum(len(r['held']) for r in data)} check visits\n"
        )
    prospect.write_once(out / "deep.lock.json", (json.dumps(hashes, indent=2) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    main(args.root)
