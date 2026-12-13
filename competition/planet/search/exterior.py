"""Audit fixed full-frame tests and keep measurements separate from later interpretations."""

import argparse
import json
import sys
from pathlib import Path

from competition.planet.search import bulk_position, pixels_stack, prospect

HERE = Path(__file__).parent
VERSION = "aaf57b1f1d2047fe1e0db038646333628d8d2299d37f67bb59aac04f71a02d1c"


def read(path):
    return json.loads(path.read_bytes())


def recipe(root, cohort):
    jobs = []
    if cohort not in {"wave104", "exterior"}:
        raise ValueError("Check cohort")
    for x in read(HERE / (cohort + ".lock.json"))["targets"]:
        visits = x["visits"]
        prior = set(x.get("used", x.get("old", [])) + x.get("discovery_not_in_fit", []))
        sectors = [m["sector"] for m in visits]
        if len(set(sectors)) != len(sectors) or prior.intersection(sectors) or not sectors:
            raise ValueError("Visit was already assigned")
        i = x["tic"]
        if any(m["tic"] != i for m in visits):
            raise ValueError("Wrong target")
        if cohort == "exterior":
            file = root / "deep" / "deep2" / "follow" / f"{x['selected_from']}.json"
            fit = read(file)["trapezoid"]["fit"]
            if prospect.digest(file) != x["fit_sha256"] or any(fit[k] != v for k, v in x["timing"].items()):
                raise ValueError("Discovery profile mismatch")
        else:
            file = root / "leads" / str(i) / "early.json"
            fit = read(file)["fit"]
            if prospect.digest(file) != x["fit"] or any(
                fit["pivot_epoch" if k == "epoch" else k] != v for k, v in x["prediction"].items()
            ):
                raise ValueError("Forecast mismatch")
        timing = x["timing"] if "timing" in x else x["prediction"]
        jobs.append(
            {"tic": i, "timing": {k: timing[k] for k in bulk_position.KEYS}, "refitted": True, "visits": visits}
        )
    return jobs


def assess(job, item):
    bulk_position.validate(item, job)
    results = item["sectors"]
    available = [r for r in results if "difference_err" in r and r["depth_ppm"] is not None]
    combined = pixels_stack.combine_pixels(results) if results else {"status": "unavailable"}
    if not available:
        return {"source": job["tic"], "combined": combined, "failures": item["failures"]}
    events = [e for r in available for e in r["events"]]
    if len(events) != combined["n_events"]:
        raise ValueError("Mismatch in event counts")
    counts = {
        "requested": len(job["visits"]),
        "cutouts": len(results),
        "usable": len(available),
        "positive_sectors": sum(r["depth_ppm"] > 0 for r in available),
        "positive_events": sum(e["depth_ppm"] > 0 for e in events),
        "total_events": len(events),
    }
    per_sector = [
        {k: r[k] for k in ("sector", "sha256", "n_events", "depth_ppm", "depth_err_ppm", "status")} for r in results
    ]
    return {
        "source": job["tic"],
        "combined": combined,
        "failures": item["failures"],
        "visits": per_sector,
        "counts": counts,
    }


def audit(root, cohort):
    folder = root / cohort / "spatial"
    tasks = recipe(root, cohort)
    saved = read(folder / "requests.json")
    if tasks != saved["jobs"]:
        raise ValueError("Unsealed request")
    receipts = prospect.unique([json.loads(line) for line in (folder / "coordinates.jsonl").read_text().splitlines()])
    if receipts.keys() != prospect.unique(tasks).keys() or any(v["code"] != VERSION for v in receipts.values()):
        raise ValueError("Inconsistent records")
    return [assess(task, receipts[task["tic"]]) for task in tasks]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    for cohort in ("exterior", "wave104"):
        out = audit(opt.root, cohort)
        prospect.write_once(opt.root / cohort / "primary.json", prospect.encode(out))
        for row in out:
            v = row["combined"]
            sys.stdout.write(
                f"{row['source']} {row.get('counts')} {v['status']} {v.get('depth_ppm')} {v.get('depth_err_ppm')}\n"
            )
