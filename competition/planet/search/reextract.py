"""Reacquire TIC 294671640 from MAST and replay the sky-canceling pixel measurement."""

import argparse
import concurrent.futures
import json
import math
import sys
from pathlib import Path

from competition.planet.search import packets, precise, prospect, stamps


def read(path):
    return json.loads(path.read_bytes())


def check(fresh, expected):
    a = fresh["variants_eps"]["nominal"]
    b = expected["variants_eps"]["nominal"]
    for k in ("all", "exterior", "odd", "even", "opposite"):
        for key in ("positive", "n", "mean", "error", "visits", "positive_visits"):
            if not math.isclose(a[k][key], b[k][key], rel_tol=1e-5, abs_tol=1e-6):
                raise ValueError(f"{k} {key} changed")
    for key in ("tested", "stronger"):
        if fresh["phase"][key] != expected["phase"][key]:
            raise ValueError(f"{key} changed")
    for key, tol in (("epoch", 0.00005), ("period", 0.0000005), ("duration_h", 0.01), ("radius_earth", 0.02)):
        if not math.isclose(
            fresh["circular"]["nominal"][key], expected["circular"]["nominal"][key], rel_tol=0.0, abs_tol=tol
        ):
            raise ValueError(f"Different disk fit for {key}")
    if not fresh["circular"]["nominal"]["converged"]:
        raise ValueError("Check convergence")


def repeat(snapshot, work, jobs):
    if work.resolve().is_relative_to(snapshot.resolve()) or snapshot.resolve().is_relative_to(work.resolve()):
        raise ValueError("Use a separate working directory")
    obs = precise.target_info()
    tic = obs["tic"]
    records = read(snapshot / "exterior/cubes/log.json")
    saved = {v["sector"]: v for v in records if v["tic"] == tic}
    directory = work / "exterior/cubes"
    (directory / str(tic)).mkdir(parents=True, exist_ok=True)
    listing = Path("leads") / str(tic) / "visits.json"
    (work / listing).parent.mkdir(parents=True, exist_ok=True)
    data = (snapshot / listing).read_bytes()
    packets.validate("MAST observation list", data, obs["visits_sha256"])
    (work / listing).write_bytes(data)
    tasks = stamps.tasks(work, {"targets": [obs]})
    if {a[1] for a in tasks} != set(saved) or len(tasks) != len(saved):
        raise ValueError("Unexpected visit list")
    fresh = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(stamps.extract, work, entry): entry[1] for entry in tasks}
        for fut in concurrent.futures.as_completed(futures):
            sec = futures[fut]
            try:
                entry = fut.result()
            except ValueError as exc:
                if str(exc) != "Cutout touches non-science pixels":
                    raise
                entry = {"tic": tic, "sector": sec, "failure": str(exc)}
            if entry != saved[sec]:
                raise ValueError(f"S{sec} differs from the original receipt")
            fresh.append(entry)
            sys.stdout.write(f"{len(fresh)}/{len(tasks)} S{sec}  {entry.get('good', entry.get('failure'))}\n")
            sys.stdout.flush()
    (directory / "log.json").write_bytes(prospect.encode(sorted(fresh, key=lambda r: r["sector"])))
    path = Path("exterior/cubes") / str(tic) / "precise.json"
    expected = (snapshot / path).read_bytes()
    packets.validate("original results", expected, read(packets.HERE / "ground294.lock.json")["precise_sha256"])
    result = precise.analyze(work, 300, True)
    (work / path).write_bytes(prospect.encode(result))
    check(result, json.loads(expected))
    sys.stdout.write(json.dumps(result["variants_eps"]["nominal"]["all"]) + "\n")
    sys.stdout.write(
        f"Reproduced {len(result['events'])} events. Exact file match: {(work / path).read_bytes() == expected}\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True, help="Search dataset snapshot")
    p.add_argument(
        "--work", type=Path, required=True, help="Separate scratch directory. Reuse it to resume a download."
    )
    p.add_argument("--jobs", type=int, choices=range(1, 6), default=3)
    args = p.parse_args()
    repeat(args.root, args.work, args.jobs)
