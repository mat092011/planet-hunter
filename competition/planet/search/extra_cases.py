"""Create real search versus reserved photometry panels, preserving each initial detection clock."""

import argparse
import json
import sys
from pathlib import Path

from competition.planet.search import dashboard, deep_follow, prospect

CASES = [
    ["deep/deep4", 269849102],
    ["deep/deep2", 279573816],
    ["screen/sky2", 372911691],
    ["cadence/fast2", 147605393],
    ["deep/more1", 258875279],
    ["deep/more1", 275578357],
    ["deep/more5", 468406500],
    ["deep/more4", 427388960],
    ["deep/more7", 400338615],
    ["deep/more7", 395691612],
    ["deep/more5", 195726418],
    ["deep/more5", 459904865],
]
GROUND = {195726418, 427388960, 459904865, 468406500, 400338615, 395691612}


def case(root, part, tic):
    folder = root / part
    info = deep_follow.subset(folder)[tic]
    result = next(row for row in dashboard.read(folder / "results.json") if row["tic"] == tic)
    if not result["fixed"] or result["ranks"] != info["ranks"]:
        raise ValueError("Check rank")
    groups = deep_follow.series(root / "photometry", info)
    init, check = ([r[1:] for r in groups if r[0] == key] for key in ("search", "check"))
    path = folder / "pixels" / f"{tic}-fit.json"
    maps = dashboard.read(path)["sectors"] if path.exists() else None
    clock = info["signal"]
    item = dashboard.snapshot(tic, clock, init, check, clock, result["channels"]["flux"], maps)
    item.update(origin=part, ranks=result["ranks"])
    if tic in GROUND:
        ground = dashboard.read(root / f"exterior/ztf/{tic}.paired.json")
        item["ground"] = {
            "summary": ground["summary"],
            "observations": {
                source: {
                    phase: [
                        [e["btjd"], e["offset_h"], e["band"], e["loss_ppt"], e["error_ppt"]]
                        for e in data[phase].get("events", [])
                    ]
                    for phase in ("main", "opposite")
                }
                for source, data in ground["sources"].items()
            },
            "hours": ground["clock"]["hours"],
        }
    if tic in GROUND or tic in (258875279, 275578357, 269849102):
        cubes = root / "exterior" / "cubes" / str(tic)
        data = dashboard.read(cubes / ("grazing-fit.json" if tic == 269849102 else "north-fit.json"))
        events = data["events"]
        item.update(
            lossEvents=[[e["sector"], e["cycle"], round(e["loss_eps"], 4), round(e["err_eps"], 4)] for e in events],
            lossClock=data["clock"],
            lossFit=data["variants"]["nominal"]["fit"],
        )
        mult = cubes / "multiples.json"
        if mult.exists() and dashboard.read(mult).get("fit"):
            item["alias"] = dashboard.read(mult)
    return item


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    rows = []
    for group, i in CASES:
        record = case(opt.root, group, i)
        sys.stdout.write(f"{i} {record['period']:.7f} {record['cadences']}\n")
        sys.stdout.flush()
        rows.append(record)
    content = prospect.encode(rows)
    json.loads(content)
    (opt.root / "display/new-cases.json").write_bytes(content)
