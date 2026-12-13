"""Preserve an independent, older-window test for the northern CVZ short list."""

import argparse
import json
import sys
from pathlib import Path

from competition.planet.search import grazing, prospect

HERE = Path(__file__).parent
PLAN = "Among the first extension batch, two relatively isolated folded peaks rank in Filter's first seven. One fits a short transit, one resembles a V with uncertain depth. Before examining full frames outside the prior QLP lists, test unweighted event loss in the 2.25-pixel aperture for every available outside visit at the saved clock. Compare parity and half-cycle losses. Also test the nominal off-event trained spatial extraction in precise.py as a second view of the same pixels. Keep unavailable visits in the record. Report post-fit measurements separately. In Gaia G at each TIC, compare fixed-clock in-event residuals to a robust baseline in the same band, preserving quality flags and phase of other dips. A repeat is not a classification."


def prepare(root, tag, tic, *, group="deep"):
    folder = root / group / tag
    f = folder / "follow" / f"{tic}.json"
    fit = json.loads(f.read_bytes())["trapezoid"]["fit"]
    path = root / "leads" / str(tic) / "visits.json"
    records = json.loads(path.read_bytes())["results"]
    lead = next(x for x in json.loads((folder / "leads.json").read_bytes()) if x["tic"] == tic)
    used = lead["discovery"] + lead["held"] + lead["unused"]
    sectors = [int(x["sector"]) for x in records]
    if len(used) != len(set(used)) or len(sectors) != len(set(sectors)) or not set(used) < set(sectors):
        raise ValueError("Check visit coverage")
    return {
        "tic": tic,
        "selected_from": tic,
        "visits_sha256": prospect.digest(path),
        "fit_sha256": prospect.digest(f),
        "used": sorted(used),
        "visits": [
            {"ra_obj": lead["ra"], "dec_obj": lead["dec"], **{k: int(r[k]) for k in ("sector", "camera", "ccd")}}
            for r in records
            if int(r["sector"]) not in used
        ],
        "timing": {k: fit[k] for k in ("period", "epoch", "duration", "ingress_fraction")},
    }


def run(root, tag, tics, step):
    lock = HERE / (tag + "north.lock.json")
    record = {"test": PLAN, "targets": [prepare(root, tag, tic) for tic in tics]}
    if step == "plan":
        with lock.open("xb") as f:
            f.write((json.dumps(record, indent=2, allow_nan=False) + "\n").encode())
    elif json.loads(lock.read_bytes()) != record:
        raise ValueError("Different plan")
    for star in record["targets"]:
        sys.stdout.write(f"TIC {star['tic']} has {len(star['used'])} initial and {len(star['visits'])} other visits\n")
        if step == "check":
            report = grazing.measure(root, star)
            for name in ("added", "prior", "all"):
                counts = report[name]["2.25"]
                sys.stdout.write(
                    name
                    + " "
                    + " ".join(
                        f"{key} {d['positive']}/{d['n']} {d['mean']:.3f}+/-{d['error']:.3f}"
                        for key, d in counts.items()
                        if d
                    )
                    + "\n"
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("step", choices=("plan", "check"))
    p.add_argument("tag")
    p.add_argument("tics", nargs="+", type=int)
    args = p.parse_args()
    run(args.root, args.tag, args.tics, args.step)
