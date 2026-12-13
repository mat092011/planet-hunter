"""Run a fixed-time aperture test for a new survey shortlist, including measurements that fail."""

import argparse
import json
import sys
from pathlib import Path

from competition.planet.search import grazing, north

PLAN = (
    "After inspecting the first QLP recovery, source positions and register, test the saved "
    "trapezoid timing in all other visits from MAST. Use the same rule as the northern tests. "
    "Measure unweighted event loss in electrons per second from the 2.25 pixel aperture. "
    "Report the unavailable visits, parity, half phase and the previously used data separately. "
    "Any other reduction or changed timing is exploratory."
)


def run(root, tag, tics, step):
    group = "screen" if tag.startswith("sky") else "deep"
    record = {"test": PLAN, "targets": [north.prepare(root, tag, i, group=group) for i in tics]}
    path = Path(__file__).with_name(f"{tag}-{tics[0]}.lock.json")
    if step == "plan":
        with path.open("xb") as f:
            f.write((json.dumps(record, indent=2, allow_nan=False) + "\n").encode())
        return
    if json.loads(path.read_bytes()) != record:
        raise ValueError("Check timing and visits")
    for star in record["targets"]:
        report = grazing.measure(root, star)
        sys.stdout.write(f"TIC {star['tic']}\n")
        for group in ("added", "prior", "all"):
            values = report[group]["2.25"]
            for name, d in values.items():
                stat = f"{d['positive']}/{d['n']}  {d['mean']:.4f} +/- {d['error']:.4f}" if d else "no events"
                sys.stdout.write(f"{group} {name} {stat}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("step", choices=("plan", "check"))
    p.add_argument("tag")
    p.add_argument("tics", nargs="+", type=int)
    args = p.parse_args()
    run(args.root, args.tag, args.tics, args.step)
