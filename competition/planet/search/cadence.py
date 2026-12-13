"""SPOC two-minute discovery and fixed-clock test measurements."""

import json
import math
import statistics

from competition.planet.search import deep, residual, tess


def get(tic, sectors, patterns, client, cache=None):
    if not sectors or len(set(sectors)) != len(sectors):
        raise ValueError("Check sectors")
    data, errors = [], []
    for s in sorted(sectors):
        name = patterns[str(s)].format(tic=tic)
        try:
            meta, raw = tess.download(name, client, cache)
            if meta["tic"] != tic or meta["sector"] != s:
                raise ValueError("Identity mismatch")
            curve = deep.series(raw)
            if not 1.8 < curve.cadence * 1440 < 2.2:
                raise ValueError("Expected two-minute data")
            data.append(({**meta, "product": "SPOC2"}, raw, curve))
        except (ValueError, KeyError, OSError, FloatingPointError) as e:
            errors.append([s, str(e).split(" for url")[0][:140]])
    return data, errors


def scan(job, patterns, client, cache=None):
    if set(job) != {"tic", "discovery"}:
        raise ValueError("Unexpected discovery fields")
    i = job["tic"]
    data, errors = get(i, job["discovery"], patterns, client, cache)
    summary = {
        "tic": i,
        "request": deep.digest(job),
        "observed": [m for m, _, _ in data],
        "errors": errors,
        "peaks": [],
    }
    if len(data) < 2:
        return {**summary, "status": "insufficient"}
    sizes = [m["radius"] for m, _, _ in data if m["radius"] and m["radius"] > 0]
    if not sizes:
        return {**summary, "status": "missing_radius"}
    radius = statistics.median(sizes)
    summary["radius"] = radius
    if not 0.1 <= radius <= 1.65:
        return {**summary, "status": "radius"}
    try:
        table = deep.detect([c for _, _, c in data], radius)
        json.dumps(table, allow_nan=False)
    except (ValueError, RuntimeError, FloatingPointError) as err:
        return {**summary, "status": "failed", "reason": str(err)[:110]}
    return {**summary, "status": "searched", **table}


def reserve(job, patterns, client, cache=None):
    if set(job) != {"tic", "held", "timing"} or set(job["timing"]) != {"period", "epoch", "duration"}:
        raise ValueError("Unexpected test fields")
    p, e, w = (job["timing"][k] for k in ("period", "epoch", "duration"))
    if not (p > w > 0 and math.isfinite(p + e + w)):
        raise ValueError("Invalid prediction")
    i = job["tic"]
    data, errors = get(i, job["held"], patterns, client, cache)
    results = {}
    for band in ("flux", "sap"):
        valid = []
        for m, r, c in data:
            try:
                valid.append(c if band == "flux" else deep.series(r, band))
            except (ValueError, KeyError, FloatingPointError):
                errors.append([m["sector"], f"{band} unavailable"])
        if not valid:
            continue
        try:
            trial = residual.details(valid, p, e, w, full=band == "flux")
            json.dumps(trial, allow_nan=False)
        except (ValueError, FloatingPointError) as exc:
            errors.append([band, str(exc)[:110]])
            continue
        results[band] = trial
    return {
        "tic": i,
        "request": deep.digest(job),
        "observed": [m for m, _, _ in data],
        "errors": errors,
        "channels": results,
    }
