"""Independent sky-cancelling pixel photometry for the 3.993-day lead.

Train a linear pixel combination on out-of-event difference images from each
visit. No field catalog enters the weights. This estimates timing and tests
robustness. The Gaussian image response is only approximate, so the amplitude
is sensitive to calibration and the location of the actual light loss.
"""

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np
from scipy.special import ndtr

from competition.planet.search import exterior, loss, photometry, physical, prospect, rotation

TIC = 294671640
HOST = (0.450591, 0.02045, 0.453786, 0.01371)
ALTERNATE = (0.5139, 0.0, 0.506, 0.0)
LIMB = (0.35, 0.25)
# All choices below are sensitivity reductions of one set of TESS images.
CONFIGS = (
    ("nominal", 0.75, (0.0, 0.0), 0.1),
    ("compact", 0.6, (0.0, 0.0), 0.1),
    ("broad", 0.9, (0.0, 0.0), 0.1),
    ("shift", 0.75, (-2.69, -0.37), 0.1),
    ("diagonal", 0.75, (0.0, 0.0), 1.0),
)


def target_info():
    plan = exterior.read(exterior.HERE / "exterior.lock.json")
    return next(row for row in plan["targets"] if row["tic"] == TIC)


def normal_box(x, sigma):
    return ndtr((x + 0.5) / sigma) - ndtr((x - 0.5) / sigma)


def weights(x, y, sigma, cov, shrink):
    """Minimum-variance response to a unit Gaussian with exact plane rejection."""
    if sigma <= 0 or not 0 < shrink <= 1:
        raise ValueError("Check scale and covariance regularization")
    response = normal_box(x, sigma) * normal_box(y, sigma)
    design = np.column_stack([response, np.ones(len(x)), x, y])
    mat = (1 - shrink) * cov + shrink * np.diag(np.diag(cov))
    norm = np.linalg.solve(mat, design)
    w = norm @ np.linalg.solve(design.T @ norm, np.array([1.0, 0.0, 0.0, 0.0]))
    if not np.allclose(w @ design, [1.0, 0.0, 0.0, 0.0], atol=1.0e-7):
        raise ValueError("Unstable filter")
    return w


def noise_model(t, f, clock):
    """Use pairs about one event width apart and exclude both conjunction windows."""
    width = clock["duration"]
    delta = photometry.phase(t, clock["period"] / 2, clock["epoch"])
    off = np.abs(delta) > 0.9 * width
    i = np.where(off & (t + width < t[-1]))[0]
    j = np.searchsorted(t, t[i] + width)
    ok = off[j] & (t[j] - t[i] < 1.4 * width)
    d = f[j[ok]] - f[i[ok]]
    if len(d) < 2 * f.shape[1]:
        raise ValueError("Too few off-event pairs")
    center = np.median(d, axis=0)
    scale = np.maximum(1e-8, 1.4826 * np.median(np.abs(d - center), axis=0))
    good = np.max(np.abs(d - center) / scale, axis=1) < 7.0
    if good.sum() < 2 * f.shape[1]:
        raise ValueError("Too few well behaved pairs")
    return np.cov(d[good], rowvar=False) / 2, off, int(good.sum())


def extract(root, record, clock, *, tic=TIC, configs=CONFIGS):
    path = root / "exterior" / "cubes" / str(tic) / f"{record['sector']}.npz"
    with np.load(path, allow_pickle=False) as z:
        if int(z["tic"]) != tic or int(z["sector"]) != record["sector"] or str(z["url"]) != record["url"]:
            raise ValueError("Wrong detector")
        flux, err, good, t, xy, tangent = [z[k] for k in ("flux", "err", "good", "time", "target", "tangent")]
        digest = hashlib.sha256()
        for v in [flux, err]:
            digest.update(v.astype(">f4").tobytes())
        if digest.hexdigest() != record["sha256"]:
            raise ValueError("Pixel digest mismatch")
    y, x = np.indices((11, 11))
    x, y = x - xy[0], y - xy[1]
    core = np.hypot(x, y) <= 3.9
    x, y = x[core], y[core]
    f = flux[:, core].astype(float)
    e = err[:, core].astype(float)
    keep = good & np.isfinite(t) & np.all(np.isfinite(f) & np.isfinite(e) & (e > 0), axis=1)
    t, f, e = t[keep], f[keep], e[keep]
    if len(t) < 100 or not np.all(np.diff(t) > 0):
        raise ValueError("Check time ordering")
    cov, off, n = noise_model(t, f, clock)
    filters = []
    for _, sigma, arcsec, shrink in configs:
        dx, dy = np.linalg.solve(tangent, np.asarray(arcsec))
        filters.append(weights(x - dx, y - dy, sigma, cov, shrink))
    w = np.stack(filters, axis=1)
    curves = f @ w
    curves -= np.median(curves[off], axis=0)
    error = np.sqrt((e**2) @ (w**2))
    info = {
        "sector": record["sector"],
        "train_pairs": n,
        "exposures": len(t),
        "first": min(t),
        "last": max(t),
        "pixel_count": len(x),
        "noise": [photometry.scatter(np.diff(q)) / np.sqrt(2) for q in curves.T],
    }
    return (record["sector"], t, curves, error), info


def collect(root):
    star = target_info()
    records = exterior.read(root / "exterior" / "cubes" / "log.json")
    obs = [extract(root, r, star["timing"]) for r in records if r["tic"] == TIC and "failure" not in r]
    series, info = zip(*obs, strict=True)
    observed = {s for s, *_ in series}
    extra = {r["sector"] for r in star["visits"]}
    if len(observed) != len(series) or not observed <= set(star["used"]) | extra:
        raise ValueError("Coverage mismatch")
    return list(series), list(info), star["timing"], extra


def clips(series, clock, k, scale, span=2.2, *, keep_core=False):
    """Keep local lines additive. For large eclipses retain every point in the core."""
    for sector, t, curves, _ in series:
        y = -curves[:, k] * 1e6 / scale
        exposure = float(np.median(np.diff(t)))
        width = clock["duration"]
        for cycle, index, _ in rotation.contrast(t, clock, span=span):
            mid = clock["epoch"] + cycle * clock["period"]
            dt = t[index] - mid
            off = np.abs(dt) > 0.7 * width
            f = y[index]
            # Estimate scatter outside the signal. Fit a straight line to each event.
            line = np.polyfit(dt[off], f[off], 1)
            resid = f - np.polyval(line, dt)
            noise = max(1.0, photometry.scatter(resid[off]), photometry.scatter(np.diff(resid)) / np.sqrt(2))
            ok = np.abs(resid) < 8 * noise
            if keep_core:
                ok |= ~off
            if (ok & ~off).sum() < 2 or (ok & off).sum() < 4:
                continue
            yield {
                "sector": int(sector),
                "cycle": cycle,
                "mid": mid,
                "exposure": exposure,
                "t": t[index][ok],
                "loss": f[ok],
                "noise": float(noise),
            }


def group_fit(series, clock, scale, extra):
    def fit(events, host=HOST, limb=LIMB):
        sol, _ = physical.Transit(events, clock, host, limb).fit()
        return sol

    events = list(clips(series, clock, 0, scale))
    result = {name: fit(list(clips(series, clock, k, scale))) for k, (name, *_) in enumerate(CONFIGS)}
    result["alternative_star"] = fit(events, ALTERNATE)
    result["shorter"] = fit(list(clips(series, clock, 0, scale, 1.7)))
    result["longer"] = fit(list(clips(series, clock, 0, scale, 3.0)))
    result["uniform"] = fit(events, limb=(0.0, 0.0))
    result["strong_limb"] = fit(events, limb=(0.6, 0.15))
    result["initial"] = fit([e for e in events if e["sector"] not in extra])
    result["exterior"] = fit([e for e in events if e["sector"] in extra])
    result["even"] = fit([e for e in events if not e["cycle"] % 2])
    result["odd"] = fit([e for e in events if e["cycle"] % 2])
    return result


def analyze(root, steps=144, full=True):
    series, info, clock, extra = collect(root)
    scale = loss.flux_scale(13.9396)
    events = loss.fit_events(series, clock)
    pools = {
        "all": events,
        "initial": [e for e in events if e[0] not in extra],
        "exterior": [e for e in events if e[0] in extra],
        "quadratic": loss.fit_events(series, clock, order=2),
        "odd": [e for e in events if e[1] % 2],
        "even": [e for e in events if not e[1] % 2],
        "opposite": loss.fit_events(series, clock, shift=0.5),
    }
    variants = {
        name: {key: loss.describe(rows, k) for key, rows in pools.items()} for k, (name, *_) in enumerate(CONFIGS)
    }
    output = {
        "tic": TIC,
        "info": info,
        "clock": clock,
        "nominal_flux_eps": scale,
        "variants_eps": variants,
        "events": [
            {"sector": s, "cycle": c, "loss_eps": float(d[0]), "err_eps": float(e[0])} for s, c, d, e in events
        ],
    }
    if steps:
        output["phase"] = loss.phase_curve(series, clock, variants["nominal"]["all"], 0, steps)
    if full:
        output["circular"] = group_fit(series, clock, scale, extra)
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--steps", type=int, default=144)
    p.add_argument("--quick", action="store_true")
    args = p.parse_args()
    res = analyze(args.root, args.steps, not args.quick)
    filename = "precise-quick.json" if args.quick else "precise.json"
    (args.root / "exterior" / "cubes" / str(TIC) / filename).write_bytes(prospect.encode(res))
    for k, data in res["variants_eps"].items():
        sys.stdout.write(
            f"{k} "
            + " ".join(f"{key} {d['positive']}/{d['n']} {d['mean']:.3f}+/-{d['error']:.3f}" for key, d in data.items())
            + "\n"
        )
    for mode, d in res.get("circular", {}).items():
        sys.stdout.write(
            f"{mode} {d['epoch']:.7f} {d['period']:.9f} {d['impact']:.3f} {d['duration_h']:.3f}h {d['model_drop_ppm']:.0f}ppm {d['radius_earth']:.3f}Re {d['chi2_improvement']:.1f}\n"
        )
