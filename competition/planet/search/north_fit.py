"""Spatial re-extraction of the northern Filter leads and conditional dark-object fits."""

import argparse
import json
import sys
from pathlib import Path

from competition.planet.search import grazing_fit, loss, precise, prospect

HERE = Path(__file__).parent
STARS = {
    258875279: (0.579552, 0.589639, 14.8998),
    275578357: (0.633497, 0.658551, 14.9541),
    195726418: (0.323279, 0.340546, 14.8988),
    459904865: (0.613752, 0.632391, 14.5162),
    468406500: (0.543595, 0.548158, 14.0079),
    427388960: (0.530236, 0.533569, 14.2235),
    121546063: (0.561022, 0.56784, 14.2318),
    446156758: (0.638889, 0.665866, 14.4714),
    90288035: (0.598928, 0.613453, 14.6651),
    238730542: (0.448783, 0.452088, 14.9004),
    138538550: (0.581021, 0.591407, 14.2751),
    395691612: (0.593597, 0.606794, 14.5156),
    400338615: (0.602588, 0.61807, 14.2953),
    416773716: (0.573911, 0.582903, 14.0782),
    468296051: (0.650479, 0.68181, 14.6664),
}
PLANS = ("more1north", "more5-195726418", "more4-427388960", "more6-446156758", "more7-400338615")


def fit(root, star, steps):
    tic = star["tic"]
    mass, radius, mag = STARS[tic]
    folder = root / "exterior" / "cubes" / str(tic)
    records = json.loads((folder / "log.json").read_bytes())
    clock = star["timing"]
    outer = {r["sector"] for r in star["visits"]}
    if {r["sector"] for r in records} != outer | set(star["used"]) or len(records) != len(outer) + len(star["used"]):
        raise ValueError("Check coverage")
    # At 30-minute cadence the first pair above the 63.7-minute width is 90
    # minutes apart. Widen only the off-event covariance window for this case.
    training = {**clock, "duration": 1.025 * clock["duration"]} if tic == 468296051 else clock
    obs = [precise.extract(root, r, training, tic=tic) for r in records if "failure" not in r]
    series, info = zip(*obs, strict=True)
    rows = loss.fit_events(series, clock)
    half = loss.fit_events(series, clock, shift=0.5)
    scale = loss.flux_scale(mag)
    pools = {
        "all": rows,
        "added": [r for r in rows if r[0] in outer],
        "prior": [r for r in rows if r[0] not in outer],
        "odd": [r for r in rows if r[1] % 2],
        "even": [r for r in rows if not r[1] % 2],
        "opposite": half,
        "quadratic": loss.fit_events(series, clock, order=2),
    }
    result = {
        "tic": tic,
        "info": info,
        "clock": clock,
        "scale": scale,
        "solar_mass": mass,
        "solar_radius": radius,
        "variants": {},
        "events": [{"sector": s, "cycle": j, "loss_eps": float(y[0]), "err_eps": float(e[0])} for s, j, y, e in rows],
    }

    if training is not clock:
        result["covariance_window_days"] = training["duration"]

    def disk(times, ratio=None):
        return grazing_fit.fits(times, clock, fixed=ratio, mass=mass, radius=radius)

    for k, (name, *_) in enumerate(precise.CONFIGS):
        tab = {key: loss.describe(sub, k) for key, sub in pools.items()}
        result["variants"][name] = tab
        # Preserve deep core points in the later test, even when the off-event noise is small.
        times = list(precise.clips(series, clock, k, scale, keep_core=tic not in (258875279, 275578357)))
        tab["fit"] = disk(times)
        if k == 0:
            sys.stdout.write(f"TIC {tic} " + json.dumps(tab["fit"]) + "\n")
            sys.stdout.flush()
            result["grid"] = [
                disk(times, x) for x in (0.08, 0.10, 0.115, 0.12, 0.14, 0.16, 0.18, 0.20, 0.25, 0.30, 0.4, 0.50, 0.6)
            ]
            for label, sign in [("odd", 1), ("even", 0)]:
                result[label] = disk([x for x in times if x["cycle"] % 2 == sign])
            result["phase"] = loss.phase_curve(series, clock, tab["all"], k, steps)
    (folder / "north-fit.json").write_bytes(prospect.encode(result))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--steps", type=int, default=144)
    p.add_argument("--plan", choices=PLANS, default=PLANS[0])
    a = p.parse_args()
    for target in json.loads((HERE / f"{a.plan}.lock.json").read_bytes())["targets"]:
        report = fit(a.root, target, a.steps)
        for key in ("added", "prior", "all", "odd", "even", "opposite"):
            d = report["variants"]["nominal"][key]
            sys.stdout.write(f"{key} {d['positive']}/{d['n']} {d['mean']:.3f}+/-{d['error']:.3f}\n")
