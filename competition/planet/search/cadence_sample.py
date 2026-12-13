"""Construct a separate SPOC two-minute target sample from sector-level pointing lists."""

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from competition.planet.search import deep_sample, forecast, prospect

SEED = 198103
FIELDS = ("warm/targets", "cool/targets", "south/targets", "fresh/targets", "additional/residual")
FIT = ("scout2/roster", "forecast/pool", "screen/train", "screen/validation")
EXCLUDE = ("catalogs/excluded.txt", "catalogs/literature/excluded.txt", "catalogs/datacite/flagged.txt")


def split(sectors):
    """Cover both ends in discovery, fill in intermediate visits independently, save the latest for long histories."""
    all_sectors = sorted(sectors)
    n = len(all_sectors)
    if n < 4 or len(set(all_sectors)) != n:
        raise ValueError("Need four distinct visits")
    buffer = 2 if n >= 12 else int(n >= 8)
    primary = all_sectors[: n - buffer]
    test = deep_sample.uniform(primary[1:-1], min(5, max(1, round(len(primary) * 0.32))))
    train = deep_sample.uniform(sorted(set(primary) - set(test)), 10)
    untouched = sorted(set(all_sectors) - set(train) - set(test))
    return train, test, untouched


def build(base):
    target = base / "cadence"
    target.mkdir(exist_ok=True)
    inputs = {}

    def track(path):
        inputs[path.relative_to(base).as_posix()] = prospect.digest(path)
        return path

    def load(name):
        return json.loads(track(base / (name + ".json")).read_bytes())

    used = {q["tic"] for name in FIELDS for q in load(name)}
    support = [q for name in FIT for q in load(name)]
    used.update(q["tic"] for q in support)
    exclude = {int(i) for name in EXCLUDE for i in track(base / name).read_text().split() if i.isdigit()}
    patterns = load("inputs/patterns")
    candidate = defaultdict(list)
    meta = {}
    sectors = set()
    for path in sorted((base / "catalogs" / "targets").glob("all_targets*.csv")):
        s = int(path.name.split("_S")[-1][:3])
        if s > 109:
            continue
        if s in sectors or str(s) not in patterns:
            raise ValueError("Duplicate or unknown sector")
        sectors.add(s)
        for line in track(path).read_text().splitlines():
            if not line or not line[0].isdigit():
                continue
            t, _, _, mag, ra, dec = line.split(",")[:6]
            i = int(t)
            if i in used or i in exclude:
                continue
            candidate[i].append(s)
            meta[i] = {"tic": i, "tmag": float(mag), "ra": float(ra), "dec": float(dec)}
    if sectors != set(range(1, 110)):
        raise ValueError("Missing sector list")
    sample = [meta[i] for i, v in candidate.items() if len(v) >= 4 and 7.5 < meta[i]["tmag"] < 13.5]
    near = forecast.nearby(support, sample)
    jobs = []
    for row in sample:
        i = row["tic"]
        if i in near:
            continue
        discovery, held, unused = split(candidate[i])
        jobs.append({**row, "discovery": discovery, "held": held, "unused": unused})
    jobs.sort(key=lambda t: t["tic"])
    random.Random(SEED).shuffle(jobs)
    subset = [{"tic": x["tic"], "discovery": x["discovery"]} for x in jobs]
    auth = {}
    for name, payload in (("stars", jobs), ("jobs", subset), ("patterns", patterns)):
        file = target / (name + ".json")
        prospect.write_once(file, prospect.encode(payload))
        auth[file.name] = prospect.digest(file)
    counts = {
        "prior": len(used),
        "catalog_ids": len(exclude),
        "eligible": len(sample),
        "near_model_samples": len(near),
        "retained": len(jobs),
    }
    visits = {k: dict(sorted(Counter(len(x[k]) for x in jobs).items())) for k in ("discovery", "held", "unused")}
    lock = {"seed": SEED, "hashes": auth, "inputs": inputs, "counts": counts, "visits": visits}
    prospect.write_once(target / "cadence.lock.json", (json.dumps(lock, indent=2) + "\n").encode())
    sys.stdout.write(f"{counts}\n{visits}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    build(p.parse_args().base)
