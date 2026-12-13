"""Collect every original and recheck light curve for selected signals. Enforce file identity."""

import argparse
import concurrent.futures
import hashlib
import json
import sys
import threading
from collections import Counter
from pathlib import Path

import requests

from competition.planet.search import photometry as ph
from competition.planet.search import profiles, qlp, survey, tess
from competition.planet.search.recurrence import merge


def campaigns(root):
    items = merge(root)
    with (root / "followup.jsonl").open() as f:
        reports = {item["tic"]: item for item in map(json.loads, f)}
    for row in items:
        if row["repeat"] == "unavailable":
            continue
        tests = [record["meta"] for record in reports[row["tic"]]["sectors"]]
        yield {**row, "verified": tests}


def collection(item, client, cache, *, offline=False):
    """Match the original detrending settings. Count only actually used exposures."""
    series = []
    for group, rows in [("search", item["observed"]), ("check", item["verified"])]:
        for record in rows:
            if record.get("product") == "SPOC cube":
                from competition.planet.search import replay_cube  # noqa: PLC0415

                if group != "search" or item["tic"] != record["tic"]:
                    raise ValueError("Invalid image record")
                raw = replay_cube.read(record, cache, offline=offline, client=client)
                if "basis_sha256" in record:
                    from competition.planet.search import comparison  # noqa: PLC0415

                    frame = [record[k] for k in ("sector", "camera", "ccd")]
                    raw_basis = (cache / "comparison" / comparison.sector_name(frame)).read_bytes()
                    if hashlib.sha256(raw_basis).hexdigest() != record["basis_sha256"]:
                        raise ValueError("Check replay basis")
                    raw = comparison.correct(record, raw, comparison.decode(raw_basis))
                    if len(raw["time"]) != record["corrected_n"]:
                        raise ValueError("Different corrected sample count")
                curve = ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.75)
                series.append((group, record, raw, curve))
                continue
            product = qlp if record.get("product") == "QLP" else tess
            if product is tess and group == "search" and survey.usable(record):
                continue
            name = record["name"]
            if offline and not (cache / name).is_file():
                raise FileNotFoundError(name)
            meta, raw = product.download(name, client, cache)
            if meta["sha256"] != record["sha256"] or meta["tic"] != item["tic"]:
                raise ValueError(f"Data have changed for {name}")
            window = 0.56 if product is qlp and group == "search" else 0.8
            curve = ph.flatten(raw["time"], raw["flux"], raw["err"], window=window)
            series.append((group, meta, raw, curve))
    return series


def measure(item, client, cache):
    series = collection(item, client, cache)
    discovery = ph.join([c for g, _, _, c in series if g == "search"])
    peak = item["signal"]
    recovered = ph.diagnostics(discovery, peak["period"], peak["epoch"], peak["duration"])
    if abs(recovered["depth_ppm"] - peak["depth_ppm"]) > 1e-4 or recovered["n"] != peak["n"]:
        raise ValueError(f"Could not reproduce dip in {item['tic']}")
    radius = item["meta"]["radius"]
    v = profiles.summary(discovery, peak, radius) if radius and radius > 0 else None
    return {"tic": item["tic"], "vector": v}


def gather(root, cache, *, workers=4, subset=(), all_stars=False):
    if not 1 <= workers <= 8:
        raise ValueError("Check worker count")
    selected = [
        r for r in campaigns(root) if r["tic"] in subset or (not subset and (all_stars or r["repeat"] != "absent"))
    ]
    cache.mkdir(exist_ok=True, parents=True)
    state = threading.local()

    def task(row):
        if not hasattr(state, "client"):
            state.client = tess.session()
        try:
            return measure(row, state.client, cache)
        except (requests.RequestException, FileNotFoundError, OSError) as exc:
            return {"tic": row["tic"], "error": str(exc)[:280]}

    dest = root / ("subset.json" if subset else "vectors.json")
    results = []
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for result in pool.map(task, selected):
            results.append(result)
            if len(results) % 25 == 0:
                sys.stdout.write(f"{len(results)} of {len(selected)}\n")
                sys.stdout.flush()
    dest.write_bytes(json.dumps(results, allow_nan=False).encode())
    counts = Counter("error" if "error" in r else "ok" if r["vector"] else "no radius" for r in results)
    sys.stdout.write(f"{counts}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--ids", nargs="*", type=int, default=())
    parser.add_argument("--include-absent", action="store_true")
    args = parser.parse_args()
    gather(args.folder, args.cache, workers=args.jobs, subset=args.ids, all_stars=args.include_absent)
