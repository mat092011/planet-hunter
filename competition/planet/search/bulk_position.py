"""Revisit every fixed repeat using a common detector and summarize missing and displaced sources."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from competition.planet.search import deep, deep_follow, pixels_stack, prospect

KEYS = ("period", "epoch", "duration")


def recipe(dest, limit=8):
    if not 2 <= limit <= 24:
        raise ValueError("Check visit limit")
    signals = deep_follow.subset(dest)
    jobs = []
    for i, star in signals.items():
        fit = deep_follow.read(dest / f"follow/{i}.json")["trapezoid"].get("fit")
        schedule = fit or star["signal"]
        data = star["observed"] + star["repeat_meta"]
        visits = sorted(data, key=lambda d: (-d["n"], d["sector"]))[:limit]
        tasks = [
            {
                **{k: m[k] for k in ("tic", "sector", "ra_obj", "dec_obj")},
                "camera": int(m["camera"]),
                "ccd": int(m["ccd"]),
            }
            for m in visits
        ]
        if len({a["sector"] for a in tasks}) != len(tasks) or any(
            t["tic"] != i or t["sector"] in star["unused"] for t in tasks
        ):
            raise ValueError("Wrong visits")
        jobs.append({"tic": i, "timing": {k: schedule[k] for k in KEYS}, "refitted": bool(fit), "visits": tasks})
    return jobs


def plan(dest, limit):
    jobs = recipe(dest, limit)
    folder = dest / "spatial"
    folder.mkdir(exist_ok=True)
    data = {"limit": limit, "jobs": jobs}
    prospect.write_once(folder / "requests.json", prospect.encode(data))
    sys.stdout.write(
        f"{len(jobs)} stars. {sum(len(x['visits']) for x in jobs)} visits. {prospect.digest(folder / 'requests.json')}\n"
    )


def validate(item, job):
    sector_meta = {s["sector"]: s for s in job["visits"]}
    if item["request"] != deep.digest(job) or item["tic"] != job["tic"]:
        raise ValueError("Different task")
    checks = set()
    for r in item["sectors"]:
        s = r["sector"]
        if (
            s in checks
            or s not in sector_meta
            or r["tic"] != job["tic"]
            or any(r[k] != job["timing"][k] for k in KEYS)
        ):
            raise ValueError("Wrong sky position or timing")
        m = sector_meta[s]
        if r["target_radec"] != [m["ra_obj"], m["dec_obj"]] or any(m[k] != r[k] for k in ("camera", "ccd")):
            raise ValueError("Different detector")
        checks.add(s)
    for s, reason in item["failures"]:
        if s in checks or s not in sector_meta or not reason:
            raise ValueError("Invalid error")
        checks.add(s)
    if checks != sector_meta.keys():
        raise ValueError("Missing sector")


def report(dest):
    folder = dest / "spatial"
    payload = deep_follow.read(folder / "requests.json")
    jobs = recipe(dest, payload["limit"])
    if payload["jobs"] != jobs:
        raise ValueError("Recheck inputs")
    with (folder / "coordinates.jsonl").open() as stream:
        measured = prospect.unique(list(map(json.loads, stream)))
    if measured.keys() != prospect.unique(jobs).keys():
        raise ValueError("Missing source")
    statuses = Counter()
    failed = 0
    rows = []
    for job in jobs:
        i = job["tic"]
        item = measured[i]
        validate(item, job)
        sectors = item["sectors"]
        failed += len(item["failures"])
        summary = pixels_stack.combine_pixels(sectors) if sectors else {"tic": i, "status": "unavailable"}
        statuses[summary["status"]] += 1
        rows.append(summary)
    prospect.write_once(folder / "positions.json", prospect.encode(rows))
    sys.stdout.write(f"{dict(statuses)} {failed} unavailable visits.\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("step", choices=("plan", "report"))
    a = p.parse_args()
    if a.step == "plan":
        plan(a.root, a.limit)
    else:
        report(a.root)
