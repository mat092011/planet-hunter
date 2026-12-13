"""Measure the preregistered clock on reserved visits in four QLP apertures."""

import math

from competition.planet.search import deep, residual


def observe(task, client, cache=None):
    if set(task) != {"tic", "held", "timing"} or set(task["timing"]) != {"period", "epoch", "duration"}:
        raise ValueError("Unexpected fields")
    if len(set(task["held"])) != len(task["held"]) or not task["held"]:
        raise ValueError("Duplicate or missing sectors")
    p, e, w = (task["timing"][k] for k in ("period", "epoch", "duration"))
    if not (p > w > 0 and math.isfinite(p + e + w)):
        raise ValueError("Invalid clock")
    data, errors = deep.get(task["tic"], task["held"], client, cache)
    results = {}
    for key in ("flux", "sap", "small", "large"):
        curves = []
        for m, raw, curve in data:
            try:
                curves.append(curve if key == "flux" else deep.series(raw, key))
            except (ValueError, KeyError, FloatingPointError):
                errors.append([m["sector"], f"{key} unavailable"])
        if not curves:
            continue
        try:
            fit = residual.details(curves, p, e, w, full=(key == "flux"))
        except (ValueError, FloatingPointError) as exc:
            errors.append([key, str(exc)[:100]])
            continue
        if not all(v is None or k == "events" or math.isfinite(v) for k, v in fit.items()):
            errors.append([key, "Invalid statistics"])
            continue
        results[key] = fit
    return {
        "tic": task["tic"],
        "request": deep.digest(task),
        "channels": results,
        "observed": [m for m, _, _ in data],
        "errors": errors,
    }
