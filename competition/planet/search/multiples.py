"""Audit missing cycles without retraining a ranker or changing any locked outcomes.

The one-deep-residue model and the equal-depth model use the same event list and
quoted errors. Delta score ignores any correlated noise and selection. Require
both parity halves to support the same residue before following an alias.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import grazing_fit, loss, north_fit, precise, prospect

HERE = Path(__file__).parent


def scan(cycles, losses, errors, limit=8):
    n = np.asarray(cycles)
    y = np.asarray(losses, dtype=float)
    e = np.asarray(errors, dtype=float)
    if (
        n.shape != y.shape
        or n.shape != e.shape
        or y.ndim != 1
        or len(np.unique(n)) != len(n)
        or not np.isfinite(y).all()
        or not np.isfinite(e).all()
        or (e <= 0).any()
    ):
        raise ValueError("Check cycles, losses and errors")
    if len(n) < 6:
        return []
    order = np.argsort(n)
    wt = 1.0 / e**2

    def score(ids):
        if not len(ids):
            return 0.0
        return float(max(0.0, (y[ids] * wt[ids]).sum()) ** 2 / wt[ids].sum())

    out = []
    for mult in range(2, limit + 1):
        for j in range(mult):
            signal = order[n[order] % mult == j]
            other = order[n[order] % mult != j]
            if min(len(signal), len(other)) < 3:
                continue
            delta = score(signal) - score(order)
            halves = []
            for o in np.array_split(order, 2):
                subgroup = o[n[o] % mult == j]
                halves.append(score(subgroup) - score(o) if len(subgroup) >= 2 else None)
            out.append(
                {
                    "multiple": mult,
                    "residue": j,
                    "n": len(signal),
                    "mean": float(y[signal].mean()),
                    "other": float(y[other].mean()),
                    "n_other": len(other),
                    "delta": delta,
                    "halves": halves,
                    "repeated": all(x is not None and x > 0 for x in halves),
                }
            )
    return sorted(out, key=lambda a: -a["delta"])


def qlp(signal):
    t, d, e = np.array(signal["events"]).T
    cycle = np.rint((t - signal["epoch"]) / signal["period"]).astype(int)
    return scan(cycle, d, e)


def survey(folder):
    results = []
    for file in sorted((folder / "follow").glob("[0-9]*.json")):
        entry = json.loads(file.read_bytes())
        s = entry["original"]
        opts = qlp(s)
        if opts:
            row = opts[0]
            results.append({"tic": entry["tic"], "period": s["period"], "epoch": s["epoch"], **row})
    return sorted(results, key=lambda a: -a["delta"])


def corrected(clock, multiple, residue):
    if multiple < 2 or residue not in range(multiple):
        raise ValueError("Invalid multiple")
    return {**clock, "period": multiple * clock["period"], "epoch": clock["epoch"] + residue * clock["period"]}


def north(root, star, part="more1"):
    tic = star["tic"]
    dest = root / "exterior" / "cubes" / str(tic)
    prior = json.loads((dest / "north-fit.json").read_bytes())
    original = json.loads((root / "deep" / part / "follow" / f"{tic}.json").read_bytes())["original"]
    rows = prior["events"]
    ranking = scan([r["cycle"] for r in rows], [r["loss_eps"] for r in rows], [r["err_eps"] for r in rows])
    report = {"tic": tic, "initial": qlp(original)[:5], "best": ranking[:5]}
    top = ranking[0]
    if top["delta"] > 25 and top["repeated"]:
        m, j = top["multiple"], top["residue"]
        clock = corrected(star["timing"], m, j)
        # Reuse the nominal extraction from the short clock. All possible dips were
        # excluded from its covariance estimate, including the selected residue.
        series = [
            precise.extract(root, r, star["timing"], tic=tic)[0]
            for r in json.loads((dest / "log.json").read_bytes())
            if "failure" not in r
        ]
        # The shallow-event cut can trim individual samples during an eclipse.
        # This broader extraction is for the follow-up profile only.
        wider = {**clock, "duration": clock["duration"] * 1.7}
        times = list(precise.clips(series, wider, 0, prior["scale"], keep_core=True))
        mass, radius, _ = north_fit.STARS[tic]

        def model(group, ratio=None):
            return grazing_fit.fits(group, clock, mass=mass, radius=radius, fixed=ratio, steps=400, start_k=0.32)

        all_events = loss.fit_events(series, clock)
        if {c * m + j for _, c, *_ in all_events} != {r["cycle"] for r in rows if r["cycle"] % m == j}:
            raise ValueError("New events after period correction")
        groups = {
            "all": all_events,
            "opposite": loss.fit_events(series, clock, shift=0.5),
            "even": [r for r in all_events if not r[1] % 2],
            "odd": [r for r in all_events if r[1] % 2],
            "added": [r for r in all_events if r[0] not in star["used"]],
        }
        report.update(
            clock=clock,
            fit=model(times),
            events={k: loss.describe(group, 0) for k, group in groups.items()},
            grid=[model(times, k) for k in (0.18, 0.2, 0.225, 0.25, 0.3, 0.4, 0.5, 0.6)],
            halves=[model([t for t in times if t["cycle"] % 2 == r]) for r in (0, 1)],
        )
    (dest / "multiples.json").write_bytes(prospect.encode(report))
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--north", action="store_true")
    p.add_argument("--seventh", action="store_true")
    p.add_argument("folders", nargs="*")
    a = p.parse_args()
    if a.north:
        for record in json.loads((HERE / "more1north.lock.json").read_bytes())["targets"]:
            report = north(a.root, record)
            sys.stdout.write(str([record["tic"], report["best"][0], report.get("fit")]) + "\n")
    if a.seventh:
        for record in json.loads((HERE / "more7-400338615.lock.json").read_bytes())["targets"]:
            if record["tic"] == 395691612:
                report = north(a.root, record, "more7")
                sys.stdout.write(str([record["tic"], report["best"][0], report.get("fit")]) + "\n")
    for folder in a.folders:
        path = a.root / folder
        rows = survey(path)
        (path / "multiples.json").write_bytes(prospect.encode(rows))
        strong = [r for r in rows if r["delta"] > 25 and r["repeated"]]
        sys.stdout.write(
            f"{folder} {len(strong)} of {len(rows)} with a preferred multiple and a gain in both halves\n"
        )
