"""Simulated dark transits and diluted stellar eclipses on real QLP observations."""

import contextlib
import json
import math
import time

import batman
import numpy as np

from competition.planet.search import deep, physical, residual, triage


def duration(injection):
    return physical.duration(injection["period"], injection["a"], injection["b"], injection["k"])


def transit(t, signal):
    """Use one orbit and the same projected separation for both events of a circular pair."""
    dt = float(np.median(np.diff(t)))
    if not dt > 0:
        raise ValueError("Check timestamps")
    cfg = physical.parameters(signal["epoch"], signal["period"], signal["k"], signal["b"], signal["a"], signal["u"])
    params = {"supersample_factor": 7, "exp_time": dt}
    primary = batman.TransitModel(cfg, t, **params).light_curve(cfg)
    additional = signal["secondary"]
    if additional > 0:
        cfg.fp = additional
        cfg.t_secondary = signal["epoch"] + signal["period"] / 2
        # The secondary calculation handles a partial eclipse of the fainter disk.
        second = batman.TransitModel(cfg, t, transittype="secondary", **params).light_curve(cfg)
        loss = (1 - primary + 1 + additional - second) / (1 + additional)
    else:
        loss = 1 - primary
    return signal["dilution"] * loss


def modified(raw, signal):
    if not signal or signal["type"] == "quiet":
        return raw
    loss = transit(raw["time"], signal)
    result = dict(raw)
    for key, ratio in signal["responses"].items():
        if key in raw:
            result[key] = raw[key] * (1.0 - loss * ratio)
    return result


def preferred(peaks, radius):
    options = []
    for i, peak in enumerate(peaks):
        if peak["vector"] is None or peak["positive_sectors"] < 2:
            continue
        score = triage.priority(peak, radius)
        if score is not None and math.isfinite(score):
            options.append((score, -i))
    return -max(options)[1] if options else None


def channel(data, field, peak):
    curves = []
    for _, raw, _ in data:
        with contextlib.suppress(ValueError, FloatingPointError, KeyError):
            curves.append(deep.series(raw, key=field))
    if not curves:
        return None
    try:
        fit = residual.details(curves, peak["period"], peak["epoch"], peak["duration"])
    except (ValueError, FloatingPointError):
        return None
    if not np.isfinite([fit[k] for k in ("snr", "depth_ppm", "err_ppm")]).all():
        return None
    return {k: fit[k] for k in ("snr", "depth_ppm", "err_ppm", "n")}


def features(data, summary, peak):
    channels = {key: channel(data, key, peak) for key in ("sap", "small", "large")}
    spread = max(0.01, summary["spread"])
    more = [
        peak["grid_snr"] - summary["inverse"],
        (peak["grid_snr"] - summary["median"]) / spread,
        peak["snr"] / max(0.01, peak["bls"]),
        peak["weakest_drop_snr"],
        peak["positive_sectors"] / peak["sectors"],
        peak["sectors"],
    ]
    for item in channels.values():
        more.extend([item["depth_ppm"] / peak["depth_ppm"], item["snr"]] if item else [-999, -999])
    vector = peak["vector"] + [round(float(v), 3) for v in more]
    if len(vector) != 52 or not np.isfinite(vector).all():
        raise ValueError("Invalid profile")
    return vector, channels


def scan(task, client, cache=None):
    start = time.monotonic()
    tic = task["tic"]
    acquired, errors = deep.get(tic, task["discovery"], client, cache)
    report = {
        "tic": tic,
        "observed": [m for m, _, _ in acquired],
        "errors": errors,
        "request": deep.digest(task),
        "peak": None,
    }
    if len(acquired) < 2:
        return {**report, "status": "insufficient"}
    try:
        signal = task.get("simulation")
        data = []
        for m, raw, c in acquired:
            r = modified(raw, signal)
            data.append((m, r, deep.series(r) if r is not raw else c))
        table = deep.detect([c for _, _, c in data], task["radius"])
        peaks = table.pop("peaks")
        index = preferred(peaks, task["radius"])
        report.update(status="searched", **table, periods=[p["period"] for p in peaks], index=index)
        if index is not None:
            chosen = peaks[index]
            vector, channels = features(data, table, chosen)
            report.update(peak=chosen, vector=vector, channels=channels)
        json.dumps(report, allow_nan=False)
    except (ValueError, RuntimeError, FloatingPointError) as exc:
        return {
            "tic": tic,
            "status": "failed",
            "peak": None,
            "observed": report["observed"],
            "errors": [*errors, str(exc)[:155]],
            "request": report["request"],
        }
    report["seconds"] = round(time.monotonic() - start, 3)
    return report


def match(peak, signal):
    if not peak or signal["type"] == "quiet":
        return False
    p = signal["period"]
    offset = abs((peak["epoch"] - signal["epoch"] + p / 2) % p - p / 2)
    return bool(abs(peak["period"] / p - 1) < 0.001 and offset <= duration(signal) / 2)
