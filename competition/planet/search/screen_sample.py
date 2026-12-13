"""Select real targets and random injection parents without using any check flux."""

import argparse
import json
import math
import random
import sys
from pathlib import Path

from competition.planet.search import deep_sample, forecast, prospect

SEED = 122713
PREVIOUS = (
    "warmA",
    "warmB",
    "warmC",
    "warmD",
    "warmE",
    "warmF",
    "warmG",
    "warmH",
    "trainWarmA",
    "trainWarmB",
    "testWarm",
)


def select(root):
    cat = root / "catalogs"
    excluded = set()
    for path in (cat / "excluded.txt", cat / "literature/excluded.txt", cat / "datacite/flagged.txt"):
        excluded.update(map(int, path.read_text().split()))
    for key in PREVIOUS:
        excluded.update(x["tic"] for x in forecast.read(root / key / "leads.json"))
    previous = forecast.read(root / "scout2/roster.json") + forecast.read(root / "forecast/pool.json")
    excluded.update(q["tic"] for q in previous)
    src = root / "warm"
    stars = prospect.unique(forecast.read(src / "targets.json"))
    records = []
    seen = set()
    for part in ("warm1", "warm2", "warm3"):
        with (src / f"{part}.jsonl").open() as stream:
            for d in map(json.loads, stream):
                tic = d["tic"]
                if tic in seen:
                    raise ValueError("Duplicate candidate")
                seen.add(tic)
                if tic in excluded or not d["observed"]:
                    continue
                q = stars[tic]
                meta = d["observed"][0]
                r = meta["radius"]
                t = meta["tessmag"]
                n = len(q["discovery"]) + len(q["held"])
                if not (r and t and 0.38 <= r <= 1.4 and 7.5 <= t <= 13.5 and n >= 6):
                    continue
                parts = deep_sample.partition(q)
                if not parts:
                    continue
                a, b, c = parts
                if any(m["tic"] != tic or m["sector"] not in a for m in d["observed"]):
                    raise ValueError("Prior visit in reserve")
                ra, dec = meta["ra_obj"], meta["dec_obj"]
                lat = deep_sample.latitude(ra, dec)
                score = (
                    math.sqrt(len(a) * len(b) / (len(a) + len(b)))
                    * 10 ** (-0.2 * (t - 11))
                    * min(1.0, 0.42 + abs(lat) / 30)
                    / r**1.68
                )
                records.append(
                    {
                        "tic": tic,
                        "ra": ra,
                        "dec": dec,
                        "radius": r,
                        "tmag": t,
                        "b": round(lat, 5),
                        "discovery": a,
                        "held": b,
                        "unused": c,
                        "priority": round(score, 6),
                        "header_sha256": meta["sha256"],
                    }
                )
    if len(seen) != 120000:
        raise ValueError("Incomplete source")
    conflicts = forecast.nearby(previous, records)
    return [r for r in records if r["tic"] not in conflicts]


def draw(row, kind, rng):
    if kind == "quiet":
        return {"type": kind}
    p = math.exp(rng.uniform(math.log(0.8), math.log(14.5)))
    size = math.exp(rng.uniform(math.log(1.8), math.log(5)))
    radius = row["radius"]
    small_ratio = size / (109.1 * radius)
    offset = kind == "blend" and rng.random() < 0.75
    k = rng.uniform(0.13, 0.86) if kind == "blend" else small_ratio
    b = rng.uniform(0, 1.0 + 0.55 * k) if kind == "blend" else rng.uniform(0, 0.96)
    # Approximate stellar density. The effective value also spreads the duration at fixed radius.
    density = radius ** (-2.0) * math.exp(rng.gauss(0, 0.30))
    if kind == "blend":
        density *= math.exp(rng.uniform(-1.25, 1.35))
    # Relative component flux and effective aperture responses. Keep them imperfect on both labels.
    dilution = (small_ratio / k) ** 2 if kind == "blend" else rng.uniform(0.72, 1.0)
    response = rng.uniform(0.05, 0.9) if offset else rng.uniform(0.84, 1.12)
    responses = {
        "flux": 1.0,
        "sap": 1.0,
        "small": response,
        "large": rng.uniform(1, 2.4) if offset else rng.uniform(0.78, 1.12),
    }
    return {
        "type": kind,
        "period": p,
        "epoch": 1600 + p * rng.random(),
        "size": size,
        "dilution": dilution,
        "k": k,
        "b": b,
        "a": max(1.15 * (1 + k), 4.2083 * (density * p * p) ** (1 / 3)),
        "responses": responses,
        "secondary": k**2 * rng.uniform(0.015, 0.86) if kind == "blend" else 0,
        "u": [rng.uniform(0.22, 0.55), rng.uniform(0.09, 0.32)],
    }


def simulated(rows, rng):
    if len(rows) % 4:
        raise ValueError("Need equal blocks")
    labels = ["planet", "planet", "blend", "quiet"] * (len(rows) // 4)
    rng.shuffle(labels)
    return [dict(r, simulation=draw(r, k, rng)) for r, k in zip(rows, labels, strict=True)]


def partition(rows):
    rng = random.Random(SEED)
    deck = sorted(rows, key=lambda a: a["tic"])
    rng.shuffle(deck)
    first, rest = deck[:6000], deck[6000:]
    omit = forecast.nearby(first, rest)
    rest = [r for r in rest if r["tic"] not in omit]
    second, survey = rest[:2000], rest[2000:]
    omit = forecast.nearby(second, survey)
    targets = sorted([r for r in survey if r["tic"] not in omit], key=lambda r: (-r["priority"], r["tic"]))
    if len(first) != 6000 or len(second) != 2000 or not targets:
        raise ValueError("Sample too small")
    return {"train": simulated(first, rng), "validation": simulated(second, rng), "survey": targets}


def request(star):
    task = {k: star[k] for k in ("tic", "radius", "discovery")}
    if "simulation" in star:
        task["simulation"] = star["simulation"]
    return task


def prepare(root):
    dest = root / "screen"
    groups = partition(select(root))
    dest.mkdir(exist_ok=True)
    records = {}
    for key, data in groups.items():
        for name, rows in ((key, data), (key + ".jobs", list(map(request, data)))):
            file = dest / (name + ".json")
            prospect.write_once(file, prospect.encode(rows))
            records[file.name] = prospect.digest(file)
        sys.stdout.write(f"{key} {len(data)}, {sum(len(r['discovery']) for r in data)} visits\n")
    prospect.write_once(Path(__file__).with_name("screen.lock.json"), (json.dumps(records, indent=2) + "\n").encode())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    prepare(p.parse_args().root)
