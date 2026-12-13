"""Recheck the 9.898-day signal with a separate extraction on the same TESS exposures."""

import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import aperture, future, physical, prospect, rediscover, tess, transit_fit
from competition.planet.search import photometry as ph

TIC = 178870190
# Nominal stellar inputs in solar units and fraction of the unresolved flux.
# Geometry experiments, not measurements or uncertainties inferred from the light curve.
SCENARIOS = {"A": (0.92, 0.86, 0.60), "B": (0.81, 0.79, 0.40)}
HERE = Path(__file__).parent
LOCK = HERE / "sector113.lock.json"


def rows(series, field, fit, phase=0):
    measurements = [
        {**event, "sector": m["sector"]} for m, raw in series for event in future.local_depths(raw, field, fit, phase)
    ]
    if len({r["cycle"] for r in measurements}) != len(measurements):
        raise ValueError("Combine one exposure series per event")
    return measurements


def average(events):
    if not events:
        return None
    d = np.array([r["depth"] for r in events], float)
    k = len(d)
    if not np.isfinite(d).all():
        raise ValueError("Invalid depth")
    white = float(np.linalg.norm([x["floor"] for x in events]) / k)
    sem = float(np.std(d, ddof=1) / math.sqrt(k)) if k > 1 else None
    return {
        "n": k,
        "positive": int(np.sum(d > 0)),
        "depth_ppm": float(np.mean(d)),
        "white": white,
        "scatter_sem": sem,
        "err_ppm": max(white, sem or 0),
        "without_deepest": float((np.sum(d) - d.max()) / (k - 1)) if k > 1 else None,
    }


def checks(series, fit, field="flux", *, shifts=0):
    events = rows(series, field, fit)
    if not events:
        return {"status": "no coverage"}
    result = {"events": events, "primary": average(events), "opposite": average(rows(series, field, fit, 0.5))}
    parity = [average([r for r in events if r["cycle"] % 2 == i]) for i in [0, 1]]
    result["even"], result["odd"] = parity
    if all(parity):
        even, odd = parity
        result["odd_minus_even_sigma"] = (odd["depth_ppm"] - even["depth_ppm"]) / math.hypot(
            even["err_ppm"], odd["err_ppm"]
        )
    sectors = sorted({e["sector"] for e in events})
    result["per_sector"] = {str(s): average([r for r in events if r["sector"] == s]) for s in sectors}
    result["omitting_sector"] = {str(s): average([r for r in events if r["sector"] != s]) for s in sectors}
    if shifts:
        values = []
        for phase in np.arange(1, shifts) / shifts:
            if min(phase, 1 - phase) * fit["period"] < 2.6 * fit["duration"]:
                continue
            control = rows(series, field, fit, phase)
            if control and abs(len(control) - len(events)) <= 1:
                values.append(average(control)["depth_ppm"])
        scale = float(ph.scatter(np.asarray(values))) if len(values) >= 20 else None
        main = result["primary"]
        main["err_ppm"] = max(main["err_ppm"], scale or 0)
        result["phase_diagnostic"] = {
            "steps": shifts,
            "usable": len(values),
            "as_deep": sum(v >= main["depth_ppm"] for v in values),
            "scale_ppm": scale,
            "max_ppm": max(values, default=None),
        }
    return result


def events_for_host(events, share):
    if not 0 < share <= 1:
        raise ValueError("Invalid flux fraction")
    return [{**e, "loss": e["loss"] / share, "noise": e["noise"] / share} for e in events]


def conditional(events, fit, theta, *, grid=True):
    mass, radius, share = theta

    def trial(m, r, f):
        tr = physical.Transit(events_for_host(events, f), fit, (m, 0, r, 0))
        sol, _ = tr.fit()
        return {
            **sol,
            "mass_solar": m,
            "radius_solar": r,
            "light_share": f,
            "observed_drop_ppm": f * sol["model_drop_ppm"],
        }

    main = trial(mass, radius, share)
    if not grid:
        return {"nominal": main}
    runs = [
        trial(mass + dm, radius + dr, share + df)
        for dm, dr, df in itertools.product((-0.10, 0.0, 0.10), (-0.08, 0.0, 0.08), (-0.05, 0.0, 0.05))
    ]
    accepted = [r for r in runs if r["converged"]]
    return {
        "nominal": main,
        "trials": runs,
        "converged": len(accepted),
        "radius_range_earth": [fn(r["radius_earth"] for r in accepted) for fn in (min, max)] if accepted else None,
    }


def source(root):
    folder = root / "warmG"
    item = next(x for x in rediscover.campaigns(folder) if x["tic"] == TIC)
    with (folder / "physical.jsonl").open() as stream:
        clock = next(x for x in map(json.loads, stream) if x["tic"] == TIC)["joint"]
    cache = root / "photometry"
    with tess.session() as cli:
        data = rediscover.collection(item, cli, cache)
        qlp = [(m, raw) for _, m, raw, _ in data]
        ffi = [aperture.remeasure(m, cli, cache) for m, _ in qlp]
        high = [
            tess.download(m["name"], cli, cache)
            for m in json.loads((root / "leads" / str(TIC) / "spoc.json").read_bytes())
        ]
    if sorted(m["sector"] for m, _ in qlp) != [8, 35, 62, 89] or [m["sector"] for m, _ in high] != [8]:
        raise ValueError("Different visits")
    if any(m["tic"] != TIC for m, _ in qlp + ffi + high):
        raise ValueError("Wrong star")
    trapezoid = transit_fit.assess(data, clock["period"], clock["epoch"], clock["duration"], None, None)
    return item, clock, trapezoid, qlp, ffi, high


def analyze(root):
    item, clock, a, qlp, ffi, high = source(root)
    f = a["fit"]
    fixes = {
        "discovery": item["signal"],
        "held_fixed": item["fixed"],
        "held_recovered": item["support"],
        "joint": clock,
    }
    report = {
        "tic": TIC,
        "timing": fixes,
        "qlp_shape": a,
        "receipts": {k: [m for m, _ in data] for k, data in (("QLP", qlp), ("SPOC", high), ("images", ffi))},
    }
    products = {
        "images": (ffi, ("flux", "small", "large")),
        "QLP": (qlp, ("flux", "sap", "small", "large")),
        "SPOC": (high, ("sap", "flux")),
    }
    report["depths"] = {
        name: {
            field: checks(values, f, field, shifts=401 if name == "images" and field == "flux" else 0)
            for field in fields
        }
        for name, (values, fields) in products.items()
    }
    reprocessed = [
        ("search" if m["sector"] == 89 else "check", m, r, ph.flatten(r["time"], r["flux"], r["err"], window=0.75))
        for m, r in ffi
    ]
    # Alternative reduction of previously used exposures. This is a local refit.
    report["image_shape"] = transit_fit.assess(reprocessed, f["period"], f["epoch"], f["duration"], None, None)
    events = [q for m, r in ffi for q in physical.windows(r, m["sector"], f)]
    report["hosts"] = {name: conditional(events, f, h) for name, h in SCENARIOS.items()}
    for name in SCENARIOS:
        sys.stdout.write(f"{name} {report['hosts'][name]['nominal']}\n")
    return report


def preview(report):
    """Freeze the QLP time solution and FFI amplitude scale before the planned January 2027 sector."""
    f = report["qlp_shape"]["fit"]
    amp = report["depths"]["images"]["flux"]["primary"]
    m = report["receipts"]["images"][0]
    return {
        "tic": TIC,
        "sector": 113,
        "camera": 1,
        "ccd": 3,
        "ra": m["ra_obj"],
        "dec": m["dec_obj"],
        "schedule": "https://tess.mit.edu/observations/sector-113/",
        "prior_sectors": [8, 35, 62, 89],
        "prior_sha256": {str(x["sector"]): x["sha256"] for x in report["receipts"]["images"]},
        "fit": {k: f[k] for k in ("period", "epoch", "duration", "ingress_fraction")},
        "blended_reference_ppm": amp["depth_ppm"],
        "cycle_btjd": {str(i): f["epoch"] + i * f["period"] for i in range(71, 74)},
        "extraction": "aperture.remeasure, 2.1-pixel radius, direct images",
        "rule": "At least two covered events, mean loss >= 3 times max(white, event SEM, phase scale), positive loss without deepest and mean between half and twice reference. No refit. Use 1.35 and 2.85 px as diagnostics only.",
    }


def decision(result, reference):
    depth = result.get("primary")
    if not depth or depth["n"] < 2:
        return "insufficient"
    if (
        depth["depth_ppm"] >= 3 * depth["err_ppm"]
        and depth["without_deepest"] > 0
        and 0.5 * reference <= depth["depth_ppm"] <= 2 * reference
    ):
        return "repeated"
    return "inconclusive"


def next_sector(root):
    plan = json.loads(LOCK.read_bytes())
    if plan["sector"] in plan["prior_sectors"] or plan["tic"] != TIC:
        raise ValueError("Check lock")
    meta = {
        "tic": TIC,
        "sector": plan["sector"],
        "camera": plan["camera"],
        "ccd": plan["ccd"],
        "ra_obj": plan["ra"],
        "dec_obj": plan["dec"],
    }
    with tess.session() as client:
        receipt, values = aperture.remeasure(meta, client, root / "photometry")
    result = {
        field: checks([(receipt, values)], plan["fit"], field, shifts=401 if field == "flux" else 0)
        for field in ("flux", "small", "large")
    }
    if any(str(e["cycle"]) not in plan["cycle_btjd"] for e in result["flux"].get("events", [])):
        raise ValueError("Visit outside planned test")
    verdict = decision(result["flux"], plan["blended_reference_ppm"])
    return {
        "decision": verdict,
        "measurements": result,
        "receipt": receipt,
        "prediction_sha256": prospect.digest(LOCK),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("step", choices=("analyze", "preview", "next-sector"))
    a = p.parse_args()
    base = a.root / "leads" / str(TIC)
    path = base / "pair.json"
    if a.step == "analyze":
        prospect.write_once(path, prospect.encode(analyze(a.root)))
    elif a.step == "preview":
        plan = preview(json.loads(path.read_bytes()))
        prospect.write_once(LOCK, (json.dumps(plan, indent=2, allow_nan=False) + "\n").encode())
    else:
        prospect.write_once(base / "sector113.json", prospect.encode(next_sector(a.root)))
