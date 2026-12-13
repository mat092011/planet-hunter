"""Prospective analysis choices in BEAM.md. A search for motion in the brightness outside eclipse."""

import argparse
import csv
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

from competition.planet.search import ground294, loss, photometry, precise, prospect, rv294

FIT = ground294.CONFIG["fit"]
CHECKS = ("alternating", "reversed", "circular", "compact")
LIGHT = 299792.458


def prediction(folder):
    meta = json.loads(ground294.fetch(folder, "beaming-meta.json", "https://zenodo.org/api/records/13049419", {}))[
        "files"
    ][0]
    data = ground294.fetch(folder, "beaming-v2.zip", meta["links"]["self"], {}, 200_000_000)
    if (
        meta["checksum"] != "md5:b3bca46640ecef0c38534291a4cc30bd"
        or hashlib.md5(data, usedforsecurity=False).hexdigest() != meta["checksum"][4:]
    ):
        raise ValueError("Check published table")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        table = next(n for n in z.namelist() if n.endswith("Alpha=-0.00_TESS.csv"))
        rows = csv.DictReader(io.StringIO(z.read(table).decode()))
        vals = []
        simple = {}
        for d in rows:
            teff, logg, met, ext, bf = [float(d[k]) for k in ["teff", "logg", "Z", "ebv", "BF_FIT"]]
            if 3200 <= teff <= 3600 and 4.5 <= logg <= 5 and abs(met) <= 0.5 and 0 <= ext <= 0.10:
                vals.append(bf)
            if teff in (2600, 3300, 3500) and logg == 5 and met == 0 and ext == 0:
                simple[int(teff)] = bf
    k = 13.88756
    ratio = 0.00339849
    q = 0.0847056 / 0.5139

    def boost(b):
        return 1e6 * k / LIGHT * (b - simple[2600] * ratio / q) / (1 + ratio)

    return {
        "model_rows": len(vals),
        "factor_range": [min(vals), max(vals)],
        "reference_factors": simple,
        "system_approx_ppm": boost(simple[3500]),
        "illustrative_ppm": [boost(min(vals)), boost(max(vals))],
        "published_sha256": hashlib.sha256(data).hexdigest(),
    }


def outer(root, sector, t):
    # Exclude central pixels. PCA uses a separate 4.5 to 7 pixel annulus.
    path = root / "exterior" / "cubes" / str(precise.TIC) / f"{sector}.npz"
    with np.load(path, allow_pickle=False) as z:
        yy, xx = np.indices((11, 11))
        cx, cy = z["target"]
        use = np.hypot(xx - cx, yy - cy) > 4.5
        finite_rows = np.flatnonzero(z["good"] & np.isfinite(z["time"]))
        row = finite_rows[np.searchsorted(z["time"][finite_rows], t)]
        if not np.all(z["time"][row] == t):
            raise ValueError("Time join failed")
        pixels = z["flux"][:, use][row].astype(float)
    finite = np.isfinite(pixels).all(axis=0)
    x = pixels[:, finite]
    x = x - np.median(x, axis=0)
    x = np.clip(x / np.maximum(np.median(np.abs(x), axis=0), 0.01), -12.0, 12.0)
    x = x - x.mean(axis=0)
    _, vec = np.linalg.eigh(x.T @ x)
    return x @ vec[:, -6:]


def trend(t, order):
    # Fit over intervals bounded by gaps >= half a day. Rapidly repeated
    # large gaps in a long visit must not consume entire segments.
    edges = np.where(np.diff(t) > 0.5)[0]
    knots = []
    start = t[0]
    for j in edges:
        if t[j] - start >= 5 and t[-1] - t[j + 1] >= 5:
            knots.append(t[j + 1])
            start = t[j + 1]
    result = []
    zones = np.searchsorted(knots, t, side="right")
    for group in np.unique(zones):
        active = zones == group
        u = (t - t[active].mean()) / np.ptp(t[active])
        result.extend([active * u**k for k in range(order + 1)])
    return np.column_stack(result)


def phase_model(t, case, factors):
    multiple, e, front, offset, _ = rv294.CASES[case]
    base = FIT["period"]
    phi = ((t[:, None] - FIT["epoch"]) / (base * factors[None, :]) - offset) / multiple
    # A lookup on a grid finer than one minute. Use the same fixed model
    # as the velocity comparisons. In flux the sign is reversed.
    grid = np.linspace(0, 1, 32769)
    template = -rv294.velocity(grid, 1.0, 0.0, e, front)
    s = np.interp(phi % 1.0, grid, template)
    return s, [np.cos(2 * np.pi * k * phi) for k in range(1, 5)]


def residual(x, q):
    return x - q @ (q.T @ x)


def solve(t, y, z, case, periods):
    q = np.linalg.qr(z, mode="reduced")[0]
    d = residual(y, q)
    s, even = phase_model(t, case, np.asarray(periods))
    w = residual(s, q)
    # Per-test Gram-Schmidt. The reflection and ellipsoidal terms of the
    # edge-on example are time symmetric around the specified conjunction.
    models = []
    for raw in even:
        h = residual(raw, q)
        for v in models:
            h -= v * np.sum(v * h, axis=0)
        h /= np.linalg.norm(h, axis=0)
        models.append(h)
        w -= h * np.sum(h * w, axis=0)
    den = np.sum(w**2, axis=0)
    if np.min(den) < 1e-8:
        raise ValueError("No independent Doppler information")
    return (d @ w) / den


def visit(root, series, control):
    sector, t, data, _ = series
    if np.ptp(t) < 2 * FIT["period"]:
        return None
    scale = loss.flux_scale(13.9396)
    y = data * 1.0e6 / scale
    off = np.abs(photometry.phase(t, FIT["period"], FIT["epoch"])) > 0.9 * FIT["duration"]
    t, y = t[off], y[off]
    comps = outer(root, sector, t)
    base = trend(t, 2)
    allz = np.column_stack([base, comps])
    q = np.linalg.qr(allz, mode="reduced")[0]
    d = residual(y[:, 0], q)
    keep = np.abs(d - np.median(d)) < 7 * photometry.scatter(d)
    if keep.sum() < len(t) * 0.5:
        raise ValueError("Check clipping")
    y, t, z = y[keep], t[keep], allz[keep]
    out = {}
    for case in CHECKS:
        factors = control if case == "alternating" else [1.0]
        scores = solve(t, y[:, 0], z, case, factors)
        out[case] = float(scores[0])
        if case == "alternating":
            out["control"] = scores[1:].tolist()
    signal = phase_model(t, "alternating", np.ones(1))[0][:, 0]
    tests = {
        "no_components": (y[:, 0], base[keep]),
        "linear": (y[:, 0], np.column_stack([trend(t, 1), comps[keep]])),
        "cubic": (y[:, 0], np.column_stack([trend(t, 3), comps[keep]])),
        "compact_psf": (y[:, 1], z),
        "broad_psf": (y[:, 2], z),
        "added": (y[:, 0] + 260.0 * signal, z),
    }
    for key, (a, b) in tests.items():
        out[key] = float(solve(t, a, b, "alternating", [1.0])[0])
    out.update({"sector": int(sector), "n": len(t), "clip": int((~keep).sum()), "scatter": photometry.scatter(d)})
    return out


def stats(x):
    a = np.asarray(x, float)
    rng = np.random.default_rng(45131)
    draws = np.median(rng.choice(a, (10000, len(a))), axis=1)
    delete = [np.median(np.delete(a, j)) for j in range(len(a))]
    return {
        "n": len(a),
        "median": float(np.median(a)),
        "mean": float(np.mean(a)),
        "positive": int(np.sum(a > 0)),
        "sem_mean": float(np.std(a, ddof=1) / np.sqrt(len(a))),
        "bootstrap_std": float(np.std(draws, ddof=1)),
        "bootstrap_range": np.quantile(draws, [0.025, 0.16, 0.84, 0.975]).tolist(),
        "jackknife_range": [float(min(delete)), float(max(delete))],
    }


def run(root):
    pred = prediction(root / "exterior" / "ground294")
    series, _, _, _ = precise.collect(root)
    control = np.r_[1.0, np.linspace(0.80, 0.98, 64), np.linspace(1.02, 1.20, 64)]
    rows = []
    for row in series:
        result = visit(root, row, control)
        if result is not None:
            rows.append(result)
    keys = (*CHECKS, "no_components", "linear", "cubic", "compact_psf", "broad_psf", "added")
    out = {k: stats([r[k] for r in rows]) for k in keys}
    nearby = np.median([r["control"] for r in rows], axis=0)
    scale = photometry.scatter(nearby)
    primary = out["alternating"]
    seasons = {
        str(lo): stats([r["alternating"] for r in rows if lo <= r["sector"] <= hi])
        for lo, hi in [(1, 13), (27, 39), (61, 69), (87, 98)]
    }
    return {
        "expectation": pred,
        "results": out,
        "season": seasons,
        "factors": control[1:].tolist(),
        "scale": scale,
        "noise": max(primary["bootstrap_std"], scale),
        "median_control": nearby.tolist(),
        "data": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    res = run(opt.root)
    (opt.root / "exterior" / "ground294" / "beam.json").write_bytes(prospect.encode(res))
    sys.stdout.write(f"{res['expectation']} scatter {res['noise']}\n")
    for name, r in res["results"].items():
        sys.stdout.write(
            f"{name} {r['positive']}/{r['n']} {r['median']:.2f} {r['bootstrap_std']:.2f} mean {r['mean']:.2f} +/- {r['sem_mean']:.2f}\n"
        )
