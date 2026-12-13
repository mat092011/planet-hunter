"""Prioritize an independent check at fixed phase over a new search near the fitted period."""

import argparse
import json
import math
import sys
from pathlib import Path


def same_period(discovery, other):
    if not other or other["n"] < 3 or other["snr"] < 5:
        return False
    return abs(discovery["period"] / other["period"] - 1) < 0.01


def combine(lead, report):
    if lead["tic"] != report["tic"]:
        raise ValueError("Unexpected target")
    p = lead["signal"]
    if "fixed" not in report:
        return {**lead, "repeat": "unavailable", "rank": 0, "flags": ["no independent photometry"]}
    for row in report["sectors"]:
        if row["meta"]["tic"] != lead["tic"] or row["meta"]["sector"] not in lead["held"]:
            raise ValueError("Holdout mismatch")
    hits = [r for r in report["sectors"] if same_period(p, r["strongest"])]
    fixed, refit = report["fixed"], report["refit"]
    supporting = [r["strongest"] for r in hits]
    if fixed["n"] >= 3 and fixed["snr"] >= 4 and fixed["weakest_drop_snr"] >= 2.5:
        kind, support = "fixed", fixed
    elif hits:
        kind, support = "independent", max(supporting, key=lambda b: b["snr"])
    elif refit["n"] >= 3 and refit["snr"] >= 6 and refit["weakest_drop_snr"] >= 4:
        kind, support = "refit", refit
    else:
        kind, support = "absent", refit
    flags = []
    if (support["odd_even_sigma"] or 0) > 4.5:
        flags.append("alternating depths")
    if (support["secondary_snr"] or 0) > 5:
        flags.append("second dip")
    if (support["event_scatter"] or 0) > 3 or support["largest_share"] > 0.6:
        flags.append("variable events")
    ratio = support["depth_ppm"] / p["depth_ppm"]
    if not 0.35 <= ratio <= 2.5:
        flags.append("depth mismatch")
    if support["duty"] > 0.125 or not 0.4 <= support["duration"] / p["duration"] <= 2.5:
        flags.append("duration mismatch")
    if abs(support["secondary_snr"] or 0) > 6:
        flags.append("other variability")
    # This score orders work for human review. It has no probability interpretation.
    rank = (
        min(lead["score"], 14)
        + min(support["snr"], 12)
        + min(4, 2 * len(hits))
        + {"fixed": 3, "independent": 1, "refit": 0, "absent": -12}[kind]
        - 3 * len(flags)
    )
    return {
        **lead,
        "repeat": kind,
        "rank": rank,
        "flags": flags,
        "fixed": fixed,
        "refit": refit,
        "support": support,
        "repeat_sectors": [r["meta"]["sector"] for r in hits],
        "checked": [r["meta"]["sector"] for r in report["sectors"]],
        "missing": len(report["failures"]),
    }


def merge(source):
    queue = json.loads((source / "leads.json").read_bytes())
    reports = {}
    with (source / "followup.jsonl").open() as file:
        for line in file:
            item = json.loads(line)
            if item["tic"] in reports:
                raise ValueError("Duplicate follow-up")
            reports[item["tic"]] = item
    merged = [combine(q, reports.pop(q["tic"])) for q in queue]
    if reports or not all(math.isfinite(r["rank"]) for r in merged):
        raise ValueError("Extra or unrankable results")
    return sorted(merged, key=lambda r: (-r["rank"], r["tic"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    rows = merge(args.folder)
    (args.folder / "ranked.json").write_bytes(json.dumps(rows, allow_nan=False, separators=(",", ":")).encode())
    for name in ("fixed", "independent", "refit", "absent", "unavailable"):
        count = sum(row["repeat"] == name for row in rows)
        clean = sum(row["repeat"] == name and not row["flags"] for row in rows)
        sys.stdout.write(f"{name} {count} of which {clean} without extra flags\n")
