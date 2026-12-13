"""Follow the additional clock on WISE infrared and ASAS-SN optical fluxes."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from astropy.coordinates import EarthLocation, SkyCoord
from astropy.table import Table
from astropy.time import Time
from astropy.utils import iers

from competition.planet.search import ground294 as ground
from competition.planet.search import photometry as ph
from competition.planet.search import prospect, transit_fit

FIT = ground.CONFIG["fit"]
TARGET = SkyCoord(ground.RA, ground.DEC, unit="deg")
GEO = EarthLocation.from_geocentric(0, 0, 0, unit="m")


def tdb(mjd, target=TARGET):
    with iers.conf.set_temp("auto_download", False), iers.conf.set_temp("auto_max_age", None):
        t = Time(mjd, format="mjd", scale="utc", location=GEO)
        return (t.tdb + t.light_travel_time(target)).jd - 2457000


def check(folder, name):
    f = folder / name
    if hashlib.sha256(f.read_bytes()).hexdigest() != json.loads((folder / (name + ".json")).read_bytes())["sha256"]:
        raise ValueError(f"{name} checksum")
    return f


def wise(folder, target=TARGET):
    tab = Table.read(check(folder, "neo.tbl"), format="ascii.ipac")
    keys = set(zip(tab["scan_id"], tab["frame_num"], strict=True))
    if len(keys) != len(tab):
        raise ValueError("Check repeated exposures")
    mjd = np.asarray(tab["mjd"], float)
    # https://irsa.ipac.caltech.edu/data/WISE/docs/release/NEOWISE/expsup/sec2_1a.html
    t = tdb(mjd - np.where(mjd < 57196.47882488, 1.57, 0.57) / 86400, target)
    frame = (tab["qual_frame"] > 0) & (tab["saa_sep"] > 0) & (tab["moon_masked"] == "00")
    out = {}
    for b in (1, 2):
        m = np.asarray(np.ma.filled(tab[f"w{b}mpro"], np.nan))
        e = np.asarray(np.ma.filled(tab[f"w{b}sigmpro"], np.nan))
        sn = np.asarray(np.ma.filled(tab[f"w{b}snr"], np.nan))
        ok = frame & np.array([s[b - 1] == "0" for s in tab["cc_flags"]])
        valid = np.asarray(ok & np.isfinite(m) & np.isfinite(e) & (e > 0) & (sn >= 10))
        y = 10 ** (-0.4 * (m[valid] - np.median(m[valid])))
        dates = t[valid]
        seq = np.argsort(dates)
        season = np.cumsum(np.r_[0, np.diff(dates[seq]) > 5])
        out[f"W{b}"] = (dates[seq], y[seq], season, len(tab))
    return out


def asas(folder, filename="asas-92209262.parquet"):
    # Flux measurements include non-detections. Magnitude upper limits are not samples.
    tab = pq.read_table(check(folder, filename)).to_pydict()
    out = {}
    for band in ("g", "V"):
        t, y, e = [np.asarray(tab[k], float) for k in ("bjd", "flux", "flux_err")]
        match = np.asarray(tab["band"]) == band
        ok = match & (np.asarray(tab["quality"]) == 0) & np.isfinite(t) & np.isfinite(y) & np.isfinite(e) & (e > 0)
        if ok.sum() < 10 or np.median(y[ok]) <= 0:
            continue
        if not (np.median(t[ok]) > 2400000):
            raise ValueError("Unexpected time origin")
        # A separate intercept for each camera-field combination.
        cam = np.asarray([f"{c}/{f}" for c, f in zip(tab["camera"], tab["field"], strict=True)])
        levels = np.unique(cam[ok], return_inverse=True)[1]
        out[band] = (t[ok] - 2457000, y[ok] / np.median(y[ok]), levels, int(match.sum()))
    return out


def center(x, labels):
    return x - (np.bincount(labels, weights=x) / np.maximum(1, np.bincount(labels)))[labels]


def solve(y, x, levels, cycles):
    xx = center(x, levels)
    yy = center(y, levels)
    den = xx @ xx
    if den <= 1e-8:
        return None
    depth = -xx @ yy / den
    influence = -xx * (yy + depth * xx) / den

    def sem(labels):
        lab = np.unique(labels, return_inverse=True)[1]
        q = np.bincount(lab, weights=influence)
        return np.linalg.norm(q) * math.sqrt(len(q) / max(1, len(q) - 1))

    return float(depth), float(sem(levels)), float(sem(cycles)), float(np.std(yy + depth * xx) / np.sqrt(den))


def template(t, delta=0.0, fit=FIT):
    p = fit["period"]
    offset = fit["epoch"] + delta * p
    dt = ph.phase(t, p, offset)
    w = fit["duration"]
    return transit_fit.trapezoid(dt, w, fit["ingress_fraction"], 7.7 / 86400), np.rint((t - offset) / p).astype(int)


def run(t, y, levels, n, draws):
    x, cycles = template(t)
    covered = np.unique(cycles[x > 0])
    summary = {
        "frames": n,
        "valid": len(t),
        "in_window": int((x > 0).sum()),
        "events": len(covered),
        "groups": len(np.unique(levels)),
        "scatter_ppm": ph.scatter(center(y, levels)) * 1e6,
    }
    main = solve(y, x, levels, cycles)
    if main is None:
        return summary
    dep, se, ce, white = main
    variants = []
    for labels, parts in [(levels, np.unique(levels)), (cycles, covered)]:
        omit = []
        for group in parts:
            keep = labels != group
            other = solve(y[keep], x[keep], levels[keep], cycles[keep])
            if other:
                omit.append(other[0])
        variants.append(omit)
    controls = []
    for delta in np.arange(1, 300) / 300:
        if min(delta, 1 - delta) * FIT["period"] < 2.6 * FIT["duration"]:
            continue
        xt, ct = template(t, float(delta))
        fit = solve(y, xt, levels, ct)
        if fit is not None:
            controls.append(fit[0])
    phase = ph.scatter(np.asarray(controls))
    rms = float(np.std(controls, ddof=1))
    error = max(se, ce, white, phase, rms)
    positive = bool(variants[1]) and min(variants[1]) > 0
    passed = len(covered) >= 5 and positive and dep > 3 * error and 0.00075 <= dep <= 0.009
    timing = []
    for sim in draws:
        trial = {**FIT, "epoch": sim["epoch"], "period": sim["period"], "duration": sim["duration_h"] / 24}
        xt, ct = template(t, fit=trial)
        m = solve(y, xt, levels, ct)
        if m is not None:
            timing.append(m[0] * 1e6)
    return {
        **summary,
        "depth_ppm": float(dep * 1e6),
        "error_ppm": float(error * 1e6),
        "group_sem_ppm": se * 1e6,
        "cycle_sem_ppm": ce * 1e6,
        "white_ppm": white * 1e6,
        "phase_mad_ppm": phase * 1e6,
        "phase_std_ppm": rms * 1e6,
        "counts": [sum(v >= dep for v in controls), len(controls)],
        "omit_group_ppm": [1e6 * min(variants[0]), 1e6 * max(variants[0])] if variants[0] else None,
        "omit_window_ppm": [1e6 * min(variants[1]), 1e6 * max(variants[1])] if variants[1] else None,
        "timing_depth_ppm": np.quantile(timing, [0.025, 0.16, 0.50, 0.84, 0.975]).tolist() if timing else None,
        "passes_rule": bool(passed),
    }


def analyze(root):
    folder = root / "exterior" / "ground294"
    draws = json.loads((root / "exterior" / "cubes" / "294671640" / "clock-41204.json").read_bytes())["draws"]
    data = {**wise(folder), **asas(folder)}
    return {k: run(*values, draws) for k, values in data.items()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    res = analyze(opt.root)
    (opt.root / "exterior" / "ground294" / "diagnostic.json").write_bytes(prospect.encode(res))
    for k, out in res.items():
        sys.stdout.write(f"{k} {out}\n")
