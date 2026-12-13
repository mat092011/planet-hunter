"""Materialize header scales inside the new discovery-only requests."""

import json
import math

from competition.planet.search import deep, screen


def scan(job, client):
    tic = job["tic"]
    acquired, errors = deep.get(tic, job["discovery"], client)
    report = {
        "tic": tic,
        "observed": [m for m, _, _ in acquired],
        "errors": errors,
        "request": deep.digest(job),
        "peak": None,
    }
    if len(acquired) < 2:
        return {**report, "status": "insufficient"}
    meta = acquired[0][0]
    r, t = meta.get("radius"), meta.get("tessmag")
    if (
        not r
        or not t
        or not (0.1 <= r <= 0.75 and 7 <= t <= 15.2)
        or not all(math.isfinite(meta[k]) for k in ("ra_obj", "dec_obj"))
    ):
        return {**report, "status": "outside"}
    try:
        table = deep.detect([c for _, _, c in acquired], r)
        peaks = table.pop("peaks")
        index = screen.preferred(peaks, r)
        report.update(status="searched", **table, periods=[p["period"] for p in peaks], index=index)
        if index is not None:
            chosen = peaks[index]
            vector, channels = screen.features(acquired, table, chosen)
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
    return report
