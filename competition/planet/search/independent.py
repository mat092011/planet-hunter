"""Color and source comparisons in separate ground-based measurements.

The clocks are frozen. The 468406500 neighbor was chosen after seeing the ZTF
target measurement and the two Gaia series. The 400338615 comparisons were
recorded before opening their ZTF files, after Gaia. Treat both as follow-up.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from competition.planet.search import prospect, ztf_review

HERE = Path(__file__).parent
NEIGHBOR = {"tic": 468406514, "ra": 315.91166514237, "dec": 41.7670419810806}


def nightly(events, band=None):
    rows = {}
    for e in events:
        if band is None or e["band"] == band:
            rows.setdefault(int(np.floor(e["btjd"])), []).append(e["loss_ppt"])
    return {k: float(np.mean(v)) for k, v in sorted(rows.items())}


def stats(rows):
    x = np.array(list(rows.values()))
    if not len(x):
        return {"n": 0}
    return {
        "n": len(x),
        "positive": int(sum(x > 0)),
        "mean": float(np.mean(x)),
        "sem": float(np.std(x, ddof=1) / np.sqrt(len(x))) if len(x) > 1 else None,
        "median": float(np.median(x)),
    }


def pairs(first, other):
    """Match exact field visits independently of order. Never assume equal numbers imply paired data."""
    hits = []
    used = set()
    for a in first:
        matches = [
            (j, b) for j, b in enumerate(other) if a["band"] == b["band"] and abs(a["btjd"] - b["btjd"]) < 2 / 86400
        ]
        if len(matches) > 1:
            raise ValueError("Ambiguous observation")
        if not matches:
            continue
        j, b = matches[0]
        if j in used:
            raise ValueError("Repeated exposure")
        used.add(j)
        hits.append({**a, "loss_ppt": b["loss_ppt"] - a["loss_ppt"]})
    return hits


def summarize(series):
    return {"all": stats(nightly(series)), **{b: stats(nightly(series, b)) for b in ("g", "r", "i")}}


def compare(root, star, lock=HERE / "ztf2.lock.json"):
    tic = star["tic"]
    folder = root / "exterior/ztf"
    raw = folder / f"{tic}.parquet"
    result = json.loads((folder / f"{tic}.results.json").read_bytes())
    if result["input"] != prospect.digest(raw) or result["lock"] != prospect.digest(lock):
        raise ValueError("Check frozen input")
    sources = {"target": result["target"]}
    if tic == 468406500:
        rows = pq.ParquetFile(raw).read().to_pylist()
        sources["neighbor"] = ztf_review.evaluate(rows, star, NEIGHBOR["ra"], NEIGHBOR["dec"])
    if tic == 400338615:
        sources["neighbor"] = result["nearby"]["400338632"]
    reports = {}
    for k, data in sources.items():
        reports[k] = {}
        for phase in ("main", "opposite"):
            obs = data[phase].get("events", [])
            tab = summarize(obs)
            expected = data[phase]
            if tab["all"]["n"] != expected["nights"] or (obs and not np.isclose(tab["all"]["mean"], expected["mean"])):
                raise ValueError("Different night summary")
            reports[k][phase] = tab
    if "neighbor" in sources:
        reports["difference"] = {}
        for phase in ("main", "opposite"):
            a, b = (v[phase].get("events", []) for v in sources.values())
            rows = pairs(a, b)
            reports["difference"][phase] = {"paired_exposures": len(rows), **summarize(rows)}
    return {"tic": tic, "clock": star, "sources": sources, "summary": reports}


def main(root, lock):
    plan = json.loads(lock.read_bytes())
    for star in plan["targets"]:
        record = compare(root, star, lock)
        folder = root / "exterior/ztf"
        (folder / f"{star['tic']}.paired.json").write_bytes(prospect.encode(record))
        for key, data in record["summary"].items():
            sys.stdout.write(f"{star['tic']} {key} {data['main']['all']}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--third", action="store_true")
    args = p.parse_args()
    main(args.root, HERE / ("ztf3.lock.json" if args.third else "ztf2.lock.json"))
