"""TESS recurrence tests on previously reserved sectors without replacing the discovery fit."""

import json
import math
from pathlib import Path

import numpy as np
import requests
from astropy.timeseries import BoxLeastSquares

from competition.planet.search import photometry as ph
from competition.planet.search import tess
from competition.planet.search.recovery import original_ephemeris, strongest
from competition.planet.search.survey import trial


def shifted(curve, solution):
    """Refit in held-out data only. Vary phase freely and search within 0.6% of the reference period."""
    binned = ph.bin_curve(curve)
    p, w = solution["period"], solution["duration"]
    trials = min(3201, int(math.ceil(0.012 * np.ptp(curve.time) * 4 / w)) + 1)
    periods = p * np.linspace(0.994, 1.006, trials)
    res = BoxLeastSquares(binned.time, binned.flux, binned.error).power(
        periods, w * np.array([0.75, 1.0, 1.25]), oversample=8
    )
    i = np.argmax(res.power)
    best = {key: float(res[key][i]) for key in ("period", "transit_time", "duration", "depth_snr", "power")}
    return {**trial(curve, best), "trials": trials}


def select_holds(discovery, held, limit=5):
    """Keep the closest observations plus an early one. Reserve the rest for later use."""
    if set(discovery).intersection(held) or not discovery or not held:
        raise ValueError("Held observations must be disjoint")
    nearest = sorted(held, key=lambda s: (min(abs(s - d) for d in discovery), s))
    if len(held) <= limit:
        return nearest
    return nearest[: limit - 1] + [nearest[-1]]


def check(lead, client, cache=None, *, source=tess.download):
    solution = lead["signal"]
    used, stats, failures = [], [], []
    for name in lead["hold_names"]:
        try:
            meta, raw = source(name, client, cache)
            if meta["tic"] != lead["tic"] or meta["sector"] in lead["discovery"]:
                raise ValueError("Mismatched or reused verification sector")
            curve = ph.flatten(raw["time"], raw["flux"], raw["err"])
            fixed = original_ephemeris(curve, solution)
            best = strongest(curve, (0.35, 10.0))
            stats.append({"meta": meta, "fixed": fixed, "strongest": best})
            used.append(curve)
        except (ValueError, KeyError, OSError, requests.RequestException) as exc:
            failures.append([name, str(exc)[:180]])
    report = {"tic": lead["tic"], "sectors": stats, "failures": failures}
    if used:
        all_held = ph.join(used)
        fixed = original_ephemeris(all_held, solution)
        independent = shifted(all_held, solution)
        report.update(fixed=fixed, refit=independent)
    return report


def map_checks(jobs, *, source=tess.download):
    out = []
    with tess.session() as client:
        for lead in jobs:
            try:
                result = check(lead, client, source=source)
                json.dumps(result, allow_nan=False)
            except (ValueError, KeyError, OSError, requests.RequestException) as exc:
                result = {"tic": lead["tic"], "error": str(exc)[:220]}
            out.append(result)
    return out


def tasks(folder: Path, patterns: dict):
    leads = json.loads((folder / "leads.json").read_text())
    for item in leads:
        held = select_holds(item["discovery"], item["held"])
        files = [patterns[str(s)].format(tic=item["tic"]) for s in held]
        yield {key: item[key] for key in ("tic", "signal", "discovery")} | {"hold_names": files}
