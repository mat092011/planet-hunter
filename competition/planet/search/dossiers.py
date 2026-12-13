"""Supplemental source checks for a locally stored candidate queue."""

import argparse
import json
import sys
import time
from pathlib import Path

import requests

from competition.planet.search.catalogs_simbad import bibliography
from competition.planet.search.catalogs_variables import variable_check


def inspect(row, cache, out, *, offline=False):
    tic, meta = row["tic"], row["meta"]
    report = {"tic": tic, "period": row["signal"]["period"], "catalog": row["catalog"]}
    args = (cache, tic, meta["ra_obj"], meta["dec_obj"])
    for key, op, extra in (("variables", variable_check, (report["period"],)), ("simbad", bibliography, ())):
        try:
            report[key] = op(*args, *extra, offline=offline)
        except (OSError, ValueError, RuntimeError, requests.RequestException) as exc:
            report[key + "_error"] = str(exc)[:360]
    record = (json.dumps(report, indent=2, allow_nan=False) + "\n").encode()
    out.mkdir(exist_ok=True, parents=True)
    (out / f"{tic}.json").write_bytes(record)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--ids", type=int, nargs="+", required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    targets = {r["tic"]: r for r in json.loads(args.queue.read_bytes())}
    for target in args.ids:
        item = inspect(targets[target], args.cache, args.dest, offline=args.offline)
        hits = item.get("variables", {}).get("matches", [])
        nearby = item.get("simbad", {}).get("objects", [])
        flags = [(x["key"], x["disposition"], x["period"], x["separation_arcsec"]) for x in hits if x["flag"]]
        names = [(x["main_id"], x["otype"]) for x in nearby if x["same_tic"] or x["separation_arcsec"] < 5]
        errors = [key for key in item if key.endswith("_error")]
        sys.stdout.write(f"TIC {target} {flags} {names} {errors}\n")
        sys.stdout.flush()
        if not args.offline:
            time.sleep(1)
