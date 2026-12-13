"""Reproduce the conditional fits and post-forecast checks on the 3.8446 d lead."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import hosts, physical, qlp, replay_cube, rotation, tess

DATA = Path(__file__).with_name("future.lock.json")


def observation(root):
    plan = json.loads(DATA.read_bytes())
    tic = plan["tic"]
    src = root / plan["source"]
    star = next((x for x in json.loads((src / "leads.json").read_bytes()) if x["tic"] == tic), None)
    hosts_db = json.loads((src / "hosts.json").read_bytes())
    if not star or not hosts_db.get(str(tic)):
        raise ValueError("Check TIC")
    host = hosts.values(hosts_db[str(tic)])
    folder = root / "leads" / str(tic)
    report = json.loads((folder / f"S{plan['sector']}.json").read_bytes())
    if report["input_sha256"] != hashlib.sha256(DATA.read_bytes()).hexdigest():
        # A Windows checkout may use CRLF for a plan written under Linux or vice versa.
        data = DATA.read_bytes().replace(b"\r\n", b"\n")
        if report["input_sha256"] != hashlib.sha256(data).hexdigest():
            raise ValueError("Check forecast hash")
    if report["meta"]["tic"] != tic or report["meta"]["sector"] != plan["sector"]:
        raise ValueError("Incorrect follow-up observation")
    series = {}
    with tess.session() as client:
        for sector in sorted(plan["prior_sectors"], reverse=True):
            name = qlp.pattern(sector).format(tic=tic)
            meta, raw = qlp.download(name, client, root / "photometry")
            series[sector] = (meta, raw)
        raw = replay_cube.read(report["meta"], root / "photometry", client=client)
    series[plan["sector"]] = (report["meta"], raw)
    return plan, host, series


def transit(series, fit, host, field="flux", span=2.2, limb=physical.LIMB):
    events = [
        e for sector, (_, raw) in series.items() for e in physical.windows(raw, sector, fit, field=field, span=span)
    ]
    return physical.Transit(events, fit, host, limb)


def variations(series, fit, host, root):
    output = {}
    for name, args in [
        ("reference", {}),
        ("raw", {"field": "sap"}),
        ("wider", {"span": 2.7}),
        ("smaller", {"field": "small"}),
        ("larger", {"field": "large"}),
        ("shallower_limb", {"limb": (0.31, 0.20)}),
        ("steeper_limb", {"limb": (0.47, 0.25)}),
    ]:
        model = transit(series, fit, host, **args)
        output[name] = model.fit()[0]
        if name == "reference":
            output["gaia_xp_sensitivity"] = model.fit(mass=0.9147, radius=0.8597)[0]
    with tess.session() as client:
        patterns = json.loads((root / "south" / "patterns.json").read_bytes())
        tic = next(iter(series.values()))[0]["tic"]
        change = series.copy()
        for sector in (6, 7):
            name = patterns[str(sector)].format(tic=tic)
            change[sector] = tess.download(name, client, root / "photometry")
    output["substitute_two_minute"] = transit(change, fit, host).fit(max_evaluations=350)[0]
    return output


def save(path, data):
    with path.open("xb") as file:
        file.write(json.dumps(data, allow_nan=False).encode())


def main(root, out, mode, seed, draws):
    plan, host, series = observation(root)
    if mode == "early":
        del series[plan["sector"]]
    fit = plan["fit"]
    if mode == "rotation":
        rows = [rotation.assess(w, fit, sec) for sec, (_, w) in series.items()]
        report = {"sectors": rows, "all": rotation.aggregate(rows), "earlier": rotation.aggregate(rows[:-1])}
    elif mode == "sensitivity":
        report = variations(series, fit, host, root)
    else:
        model = transit(series, fit, host)
        primary, results = model.resample(draws, seed)
        report = {"primary": primary, "seed": seed, "measurements": results}
        if results:
            percentiles = np.percentile([r["radius_earth"] for r in results], [16, 50, 84])
            sys.stdout.write(f"Conditional radius, 16/50/84 in Earth units {percentiles}\n")
    save(out, report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--mode", choices=("rotation", "early", "all", "sensitivity"), required=True)
    p.add_argument("--draws", type=int, default=0)
    p.add_argument("--seed", type=int, default=1514)
    opt = p.parse_args()
    main(opt.root, opt.out, opt.mode, opt.seed, opt.draws)
