"""Survey QLP light curves with a coherent multi-year detector and a separate reserve."""

import contextlib
import hashlib
import json
import math
import random
import time

import numpy as np

from competition.planet.search import fold, profiles, qlp, residual, transit_fit
from competition.planet.search import photometry as ph

SEED = 27061


def samples(faint):
    rng = random.Random(SEED)
    controls = []
    for j, item in enumerate(rng.sample(faint, 144)):
        p = math.exp(rng.uniform(math.log(0.6), math.log(10)))
        radius = (1.0, 1.5, 2.0)[j % 3]
        signal = {
            "period": p,
            "epoch": 1800.0 + p * rng.random(),
            "duration": 0.80 * 1.82 / 24 * p ** (1 / 3) * item["radius"] ** (2 / 3),
            "depth": (radius / (item["radius"] * 109.1)) ** 2,
            "size": radius,
        }
        controls.append({**item, "add": signal})
    omitted = {x["tic"] for x in controls}
    return controls, [r for r in faint if r["tic"] not in omitted]


def request(star):
    task = {k: star[k] for k in ("tic", "radius", "discovery")}
    if "add" in star:
        task["add"] = star["add"]
    return task


def digest(task):
    return hashlib.sha256(json.dumps(task, sort_keys=True, allow_nan=False).encode()).hexdigest()


def series(raw, key="flux", signal=None):
    f = raw[key]
    t = raw["time"]
    if len(t) < 320 or np.ptp(t) < 6.5:
        raise ValueError("Insufficient coverage")
    if signal is not None:
        dt = ph.phase(t, signal["period"], signal["epoch"])
        shape = transit_fit.trapezoid(dt, signal["duration"], 0.15, float(np.median(np.diff(t))))
        f = f * (1 - signal["depth"] * shape)
    scale = np.nanmedian(f) / np.nanmedian(raw["flux"])
    lc = ph.flatten(t, f, raw["err"] * scale, window=0.69)
    # Use empirical short-baseline scatter and cap the precision of any one exposure.
    noise = ph.scatter(lc.flux)
    if not np.isfinite(noise) or noise <= 1.0e-7:
        raise ValueError("Insufficient scatter")
    relative = lc.error / np.median(lc.error)
    error = noise * np.sqrt(np.maximum(1, relative))
    # Symmetric clipping applies only to initial seed ranking in fold.scores.
    return ph.LightCurve(lc.time, lc.flux, error, lc.cadence)


def get(tic, sectors, client, cache=None, inject=None):
    data = []
    errors = []
    for s in sorted(sectors):
        name = qlp.pattern(s).format(tic=tic)
        try:
            meta, raw = qlp.download(name, client, cache)
            if meta["tic"] != tic or meta["sector"] != s:
                raise ValueError("Identity mismatch")
            c = series(raw, signal=inject)
            data.append((meta, raw, c))
        except (OSError, ValueError, KeyError) as exc:
            errors.append([s, str(exc).split(" for url")[0][:140]])
    return data, errors


def detect(curves, radius):
    seeds, summary = fold.seeds(curves, radius)
    combined = ph.join(curves)
    # Limit the influence of isolated artifacts on the narrow, native-cadence refinement.
    trimmed = ph.LightCurve(
        combined.time,
        np.clip(combined.flux, -6 * combined.error, 6 * combined.error),
        combined.error,
        combined.cadence,
    )
    results = []
    for seed in seeds:
        try:
            refined = ph.refine(trimmed, seed)
            p = refined["period"]
            epoch = refined["transit_time"]
            epoch += p * round((np.median(combined.time) - epoch) / p)
            fit = residual.details(curves, p, epoch, refined["duration"])
        except (ValueError, FloatingPointError):
            continue
        vector = None
        if fit["depth_ppm"] > 0 and fit["n"] >= 3:
            with contextlib.suppress(ValueError):
                vector = profiles.summary(combined, fit, radius)
        fit.update(
            grid_snr=seed["grid_snr"], grid_inverted=seed["grid_inverted"], bls=refined["depth_snr"], vector=vector
        )
        results.append(fit)
    results.sort(key=lambda r: -r["bls"])
    return {**summary, "peaks": results}


def scan(job, client, cache=None):
    start = time.monotonic()
    t = job["tic"]
    data, errors = get(t, job["discovery"], client, cache, job.get("add"))
    summary = {"tic": t, "request": digest(job), "observed": [m for m, _, _ in data], "errors": errors, "peaks": []}
    if len(data) < 2:
        return {**summary, "status": "insufficient"}
    try:
        table = detect([c for _, _, c in data], job["radius"])
        result = {**summary, "status": "searched", **table}
        if "add" in job:
            result["null"] = detect([series(raw) for _, raw, _ in data], job["radius"])
        json.dumps(result, allow_nan=False)
    except (ValueError, RuntimeError, FloatingPointError) as exc:
        return {**summary, "status": "failed", "reason": str(exc)[:155]}
    result["seconds"] = round(time.monotonic() - start, 3)
    return result
