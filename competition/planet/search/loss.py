"""Event-scale electron deficits and a search for second dips in complete image histories.

This refit is a post-selection diagnostic. These exposures include the original
detections as well as independent checks. Absolute losses are aperture dependent.
"""

import argparse
import hashlib
import math
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import exterior, photometry, pixels_ffi, prospect, rotation

# Specification only. Never assume that all these electrons land in the chosen aperture.
# https://heasarc.gsfc.nasa.gov/docs/tess/telescope_information.html
REFERENCE = 15000.0
RADII = (1.35, 1.9, 2.25, 2.8)


def flux_scale(tmag):
    return REFERENCE * 10 ** (-0.4 * (tmag - 10))


def source(root, record):
    path = root / "exterior" / "cubes" / str(record["tic"]) / f"{record['sector']}.npz"
    with np.load(path, allow_pickle=False) as z:
        if int(z["tic"]) != record["tic"] or int(z["sector"]) != record["sector"] or str(z["url"]) != record["url"]:
            raise ValueError("Check detector receipt")
        digest = hashlib.sha256()
        for key in ("flux", "err"):
            digest.update(z[key].astype(">f4").tobytes())
        if digest.hexdigest() != record["sha256"]:
            raise ValueError("Changed pixel data")
        f, e, g, t, xy = [z[k] for k in ("flux", "err", "good", "time", "target")]
    if len(t) != len(g) or f.shape != e.shape or f.shape != (len(t), 11, 11):
        raise ValueError("Wrong detector dimensions")
    y, x = np.indices((11, 11))
    radius = np.hypot(x - xy[0], y - xy[1])
    finite = np.isfinite(f) & np.isfinite(e) & (e > 0)
    keep = g & np.isfinite(t) & finite[:, radius <= max(RADII)].all(axis=1)
    if keep.sum() < 100 or not np.all(np.diff(t[keep]) > 0):
        raise ValueError("Too few valid measurements or unsorted time")
    a, b, _ = pixels_ffi._background(f[keep].astype(float), e[keep].astype(float), finite[keep].all(axis=0), radius)
    apertures = [radius <= r for r in RADII]
    data = np.stack([a[:, m].sum(axis=1) for m in apertures], axis=1)
    errors = np.stack([np.sqrt((b[:, m] ** 2).sum(axis=1)) for m in apertures], axis=1)
    return record["sector"], t[keep], data, errors


def fit_events(series, clock, shift=0.0, order=1):
    events = []
    seen = set()
    for s, t, y, e in series:
        for cycle, index, w in rotation.contrast(t, clock, phase_offset=shift, order=order):
            if cycle in seen:
                raise ValueError("Repeated event")
            seen.add(cycle)
            # Contrast removes an arbitrary constant and local slope separately in each event.
            loss = -w @ y[index]
            error = np.sqrt((w * w) @ (e[index] ** 2))
            events.append((s, cycle, loss, error))
    return events


def describe(rows, k):
    if not rows:
        return None
    d = np.array([v[2][k] for v in rows])
    e = np.array([v[3][k] for v in rows])
    sectors = np.asarray([v[0] for v in rows])
    n = len(d)
    if not (np.isfinite(d).all() and np.isfinite(e).all() and (e > 0).all()):
        raise ValueError("Invalid uncertainty")
    groups = np.unique(sectors)
    med = float(np.median(d))
    mean = float(np.mean(d))
    uncorrelated = float(np.linalg.norm(e) / n)
    sem = float(np.std(d, ddof=1) / math.sqrt(n)) if n > 1 else None
    by_group = [float(np.mean(d[sectors == s])) for s in groups]
    removed = [float(np.mean(d[sectors != s])) for s in groups] if len(groups) > 1 else []
    jack = float(np.std(removed) * math.sqrt(len(removed) - 1)) if removed else None
    return {
        "n": n,
        "positive": int((d > 0).sum()),
        "visits": len(groups),
        "positive_visits": sum(v > 0 for v in by_group),
        "mean": mean,
        "median": med,
        "mean_of_visits": float(np.mean(by_group)),
        "typical_pixel_error": float(np.median(e)),
        "propagated_error": uncorrelated,
        "event_sem": sem,
        "sector_jackknife": jack,
        "error": max(uncorrelated, sem or 0, jack or 0),
        "without_visit_range": [min(removed), max(removed)] if removed else None,
        "without_deepest": float((d.sum() - max(d)) / (n - 1)) if n > 1 else None,
    }


def phase_curve(series, clock, baseline, k, steps):
    offsets = np.arange(1, steps) / steps
    controls = []
    for p in offsets:
        if min(p, 1 - p) * clock["period"] < 2.6 * clock["duration"]:
            continue
        cells = fit_events(series, clock, float(p))
        if not cells or len(cells) < 0.70 * baseline["n"]:
            continue
        d = describe(cells, k)
        controls.append([float(p), d["mean"], d["error"], d["n"]])
    val = np.array([x[1] for x in controls])
    return {
        "controls": controls,
        "stronger": int((val >= baseline["mean"]).sum()),
        "tested": len(val),
        "robust_scale": float(photometry.scatter(val)) if len(val) > 10 else None,
        "largest": max(controls, key=lambda r: r[1], default=None),
    }


def analyze(root, star, steps):
    i = star["tic"]
    records = exterior.read(root / "exterior" / "cubes" / "log.json")
    series = [source(root, r) for r in records if r["tic"] == i and "failure" not in r]
    timing = star["timing"]
    tmag = next(
        r["Tmag"] for r in exterior.read(root / "neighbours" / f"{star['selected_from']}.json")["data"] if r["ID"] == i
    )
    sectors = {r["sector"] for r in star["visits"]}
    main = fit_events(series, timing)
    opp = fit_events(series, timing, 0.5)
    quad = fit_events(series, timing, order=2)
    sub = {
        "all": main,
        "even": [e for e in main if e[1] % 2 == 0],
        "odd": [e for e in main if e[1] % 2],
        "opposite": opp,
        "quadratic": quad,
        "initial": [e for e in main if e[0] not in sectors],
        "additional": [e for e in main if e[0] in sectors],
    }
    status = {str(r): {key: describe(rows, k) for key, rows in sub.items()} for k, r in enumerate(RADII)}
    k = RADII.index(2.25)
    phases = phase_curve(series, timing, status["2.25"]["all"], k, steps)
    return {
        "tic": i,
        "tmag": tmag,
        "nominal_electrons_per_second": flux_scale(tmag),
        "timing": timing,
        "aperture_radius_px": status,
        "phase_at_2_25": phases,
        "event_units": "electrons per second",
        "events": [{"sector": s, "cycle": c, "loss": d.tolist(), "error": e.tolist()} for s, c, d, e in main],
        "radius_order": list(RADII),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--steps", type=int, default=144)
    a = p.parse_args()
    for star in exterior.read(exterior.HERE / "exterior.lock.json")["targets"]:
        res = analyze(a.root, star, a.steps)
        folder = a.root / "exterior" / "cubes" / str(star["tic"])
        (folder / f"loss-{a.steps}.json").write_bytes(prospect.encode(res))
        info = res["aperture_radius_px"]["2.25"]
        sys.stdout.write(f"{star['tic']} {info['all']} Additional {info['additional']} Half {info['opposite']}\n")
        sys.stdout.flush()
