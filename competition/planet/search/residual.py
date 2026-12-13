"""Search multiple TESS seasons after removing listed transits. No designations or class labels."""

import contextlib
import json
import math
import time

import numpy as np
from astropy.timeseries import BoxLeastSquares

from competition.planet.search import photometry as ph
from competition.planet.search import profiles, qlp, tess


def remove_events(t, masks, cadence):
    keep = np.ones(len(t), dtype=bool)
    for r in masks:
        p = r["period"]
        delta = t - r["epoch"]
        if p > 0:
            cycle = np.round(delta / p)
            delta -= p * cycle
            err = np.hypot(r["epoch_error"], np.abs(cycle * r["period_error"]))
            # Mask at least 1.8 durations. Cap ephemeris padding and record the lost fraction.
            half = min(0.25 * p, 0.9 * r["duration"] + 0.5 * cadence) + np.minimum(
                2 * err, min(0.75 * r["duration"], 0.05 * p)
            )
        else:
            half = r["duration"] + cadence
        keep &= np.abs(delta) > half
    return keep


def trimmed(raw, masks, field="flux"):
    t = raw["time"]
    dt = float(np.median(np.diff(t)))
    keep = remove_events(t, masks, dt)
    if keep.sum() < 250 or np.ptp(t) < 10:
        raise ValueError("Insufficient unmasked samples")
    # Interpolate for the trend only. Never count interpolated cadences as observations.
    y = np.array(raw[field], copy=True)
    data = keep & np.isfinite(y) & (y > 0)
    if data.sum() < 250:
        raise ValueError("No baseline")
    y[~data] = np.interp(t[~data], t[data], y[data])
    curve = ph.flatten(t, y, raw["err"], window=1.1)
    use = data[np.searchsorted(t, curve.time)]
    # Protect against deep single-instrument outliers. Saturating rather than dropping retains
    # repeat dips on bright systems. A second unbounded measurement checks candidate depths.
    keep_y = curve.flux[use]
    scatter = max(ph.scatter(keep_y), float(np.median(curve.error[use])))
    err = np.maximum(curve.error[use], 0.85 * scatter)
    return ph.LightCurve(curve.time[use], keep_y, err, dt), float(1 - np.mean(keep))


def acquire(job, client, cache=None):
    observed, curves, errors = [], [], []
    for sector, spoc, quick in job["files"]:
        for name, loader in ((spoc, tess), (quick, qlp)):
            try:
                meta, raw = loader.download(name, client, cache)
                if job["tic"] != meta["tic"] or sector != meta["sector"]:
                    raise ValueError("Identity mismatch")
                c, lost = trimmed(raw, job["mask"])
            except (ValueError, OSError, KeyError) as exc:
                errors.append([sector, "spoc" if loader is tess else "qlp", str(exc).split(" for url")[0][:85]])
                continue
            observed.append(dict(meta, masked=lost))
            curves.append(c)
            break
    return observed, curves, errors


def search_curve(curves):
    outputs = []
    for c in curves:
        scale = max(ph.scatter(c.flux), np.median(c.error))
        bounded = np.clip(c.flux, -max(0.0007, 9 * scale), 5 * scale)
        y = ph.LightCurve(c.time, bounded, c.error, c.cadence)
        outputs.append(ph.bin_curve(y, minutes=12))
    return ph.join(outputs)


def grid(span):
    # At most ~0.6 short widths of timing drift per period step, reducing the step at small P.
    for a, b, w in (
        (0.45, 1.3, [0.029, 0.047, 0.072, 0.101]),
        (1.3, 3.8, [0.039, 0.061, 0.093, 0.13]),
        (3.8, 8.0, [0.052, 0.082, 0.119, 0.17]),
        (8.0, 18.0, [0.067, 0.108, 0.154, 0.212]),
    ):
        steps = int(np.ceil(np.log(b / a) * span * 1.7 / w[0]))
        yield np.geomspace(a, b, steps + 1), np.asarray(w)


def measure_grid(c, sign=1):
    b = BoxLeastSquares(c.time, c.flux * sign, c.error)
    span = float(np.ptp(c.time))
    trials = 0
    selected = []
    for periods, widths in grid(span):
        trial = b.power(periods, widths, oversample=4)
        trials += len(periods)
        score = np.nan_to_num(trial.depth_snr, nan=0, posinf=0, neginf=0)
        # Repeated periodogram maxima can describe the same dip or its drift aliases.
        for _ in range(10):
            i = int(np.argmax(score))
            if score[i] <= 0:
                break
            p, w = float(periods[i]), float(trial.duration[i])
            selected.append({"period": p, "duration": w, "power": float(trial.power[i]), "bls": float(score[i])})
            score[np.abs(periods / p - 1) < max(0.002, 1.3 * w / span)] = 0
    return sorted(selected, key=lambda p: -p["bls"]), trials


def details(curves, p, epoch, width, full=False):
    """Measure boxes separately, with actual cadence and a noise scale per visit."""
    cells = []
    for c in curves:
        out = ph.diagnostics(c, p, epoch, width, details=True)
        if out["n"] > 0:
            cells.append(out)
    if not cells:
        raise ValueError("No well-sampled events")
    observed = [event for r in cells for event in r["events"]]
    mid, depth, err = np.asarray(observed).T
    cycle = np.round((mid - epoch) / p).astype(int)
    if len(set(cycle)) != len(cycle):
        raise ValueError("An event was used twice")
    weight = 1 / err**2
    loss = float(np.average(depth, weights=weight))
    sigma = 1 / np.sqrt(np.sum(weight))
    parity = cycle % 2 == 0
    odd = None
    if parity.any() and (~parity).any():
        gap = np.average(depth[parity], weights=weight[parity]) - np.average(depth[~parity], weights=weight[~parity])
        odd = abs(gap) / np.sqrt(1 / np.sum(weight[parity]) + 1 / np.sum(weight[~parity]))
    secondary = [r["secondary_snr"] for r in cells if r["secondary_snr"] is not None]
    sec = sum(secondary) / math.sqrt(len(secondary)) if secondary else None
    local = (depth - loss) / err
    shares = np.maximum(0, depth * weight)
    top = int(np.argmax(shares))
    removed = np.arange(len(depth)) != top
    worst = float(np.sum(depth[removed] * weight[removed]) / np.sqrt(np.sum(weight[removed]))) if removed.any() else 0
    result = {
        "period": float(p),
        "epoch": float(epoch),
        "duration": float(width),
        "duty": float(width / p),
        "n": len(depth),
        "positive": int(sum(depth > 0)),
        "depth_ppm": loss,
        "err_ppm": float(sigma),
        "snr": float(loss / sigma),
        "odd_even_sigma": float(odd) if odd is not None else None,
        "secondary_snr": float(sec) if sec is not None else None,
        "event_scatter": float(ph.scatter(local)),
        "largest_share": float(shares.max() / shares.sum()) if shares.sum() else 1.0,
        "weakest_drop_snr": worst,
        "sectors": len(cells),
        "positive_sectors": sum(r["snr"] > 0 for r in cells),
    }
    if full:
        result["events"] = observed
    return result


def near_masked(p, masks):
    aliases = (1 / 5, 1 / 4, 1 / 3, 1 / 2, 2 / 3, 3 / 4, 1, 4 / 3, 3 / 2, 2, 3, 4, 5)
    return any(abs(p / r["period"] / a - 1) < 0.0025 for r in masks if r["period"] > 0 for a in aliases)


def find(curves, radius, masks):
    binned = search_curve(curves)
    combined = ph.join(curves)
    seeds, trials = measure_grid(binned)
    inverse, _ = measure_grid(binned, -1)
    picked = []
    for seed in seeds:
        if any(abs(q["period"] / seed["period"] - 1) < 0.002 for q in picked):
            continue
        refined = ph.refine(combined, seed)
        p, w = refined["period"], refined["duration"]
        epoch = refined["transit_time"] + round((np.median(combined.time) - refined["transit_time"]) / p) * p
        try:
            fit = details(curves, p, epoch, w)
        except ValueError:
            continue
        vector = None
        if fit["depth_ppm"] > 0 and fit["n"] >= 3:
            with contextlib.suppress(ValueError):
                vector = profiles.summary(combined, fit, radius)
        picked.append(dict(fit, vector=vector, masked_alias=near_masked(p, masks), bls=seed["bls"]))
        if len(picked) >= 5:
            break
    return {"peaks": picked, "trials": trials, "inverted": inverse[:3]}


def run(job, client, cache=None):
    start = time.monotonic()
    obs, curves, errors = acquire(job, client, cache)
    summary = {"tic": job["tic"], "observed": obs, "errors": errors, "peaks": []}
    if len(curves) < 2:
        return dict(summary, status="insufficient")
    try:
        result = {**summary, "status": "searched", **find(curves, job["radius"], job["mask"])}
        result["seconds"] = round(time.monotonic() - start, 3)
        json.dumps(result, allow_nan=False)
        return result
    except (ValueError, FloatingPointError, RuntimeError) as exc:
        return dict(summary, status="failed", reason=str(exc)[:155])


def task(row, patterns, reserve=False):
    # Do not expose the reference or any unasked-for sectors to the detector.
    files = []
    source = row["held"] if reserve else row["discovery"]
    if set(row["held"]) & set(row["discovery"]):
        raise ValueError("Invalid split")
    for s in source:
        tic = row["tic"]
        files.append([s, patterns[str(s)].format(tic=tic), qlp.pattern(s).format(tic=tic)])
    return {"tic": tic, "radius": row["radius"], "files": files, "mask": row["mask"]}
