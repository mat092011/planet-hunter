"""Cross-check an out-of-sample event near HD 82992. The predicted timing remains frozen."""

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from astropy.timeseries import LombScargle

from competition.planet.search import deep, deep_follow, pair, physical, prospect, qlp, rotation
from competition.planet.search import photometry as ph

TIC = 147605393
ROTATION = 3.314820  # Fetherolf et al., J/ApJS/268/4/table1, sector 20
HERE = Path(__file__).parent


def inputs(root):
    folder = root / "leads" / str(TIC)
    auth = deep_follow.read(HERE / "extra147.lock.json")
    request = auth["forecasts"][0]
    part = root / "cadence" / auth["part"]
    if (
        request["tic"] != TIC
        or prospect.digest(part / "results.json") != auth["report"]
        or prospect.digest(part / "follow" / f"{TIC}.json") != request["fit_sha256"]
    ):
        raise ValueError("Check prior")
    star = deep_follow.subset(part)[TIC]
    obs = deep_follow.series(root / "photometry", star)
    prime = [(m, r) for _, m, r, _ in obs]
    test = deep_follow.read(folder / "QLPcheck.json")
    if test["request"] != deep.digest(request):
        raise ValueError("Unexpected clock")
    check = []
    for m in test["observed"]:
        metadata, raw = qlp.download(m["name"], None, root / "photometry")
        if metadata != m:
            raise ValueError("QLP release changed")
        check.append((metadata, raw))
    sectors = [m["sector"] for m, _ in prime + check]
    if (
        len(sectors) != len(set(sectors))
        or sorted(sectors[: len(prime)]) != request["prior"]
        or sorted(sectors[len(prime) :]) != request["extra"]
        or any(m["tic"] != TIC for m, _ in prime + check)
    ):
        raise ValueError("Wrong visits")
    return prime, check, request["timing"]


def decompose(t, y, fit):
    """Fit sinusoidal variation outside the event windows, separately for each visit."""
    off = np.abs(ph.phase(t, fit["period"], fit["epoch"])) > 0.78 * fit["duration"]
    keep = off & (np.abs(y - np.median(y[off])) < 7 * max(1.0, ph.scatter(y[off])))
    f = np.linspace(0.05, 24, 15001)
    ls = LombScargle(t[keep], y[keep])
    power = ls.power(f)
    best = float(1 / f[np.argmax(power)])
    waves = rotation.waves
    base = np.column_stack([np.ones(len(t)), t - t.mean()])
    variants = {"published": waves(t, ROTATION, 3), "mode": waves(t, best, 1), "harmonics": waves(t, best, 3)}
    baseline = {}
    for name, modes in variants.items():
        design = np.column_stack([base, modes])
        beta = np.linalg.lstsq(design[keep], y[keep], rcond=None)[0]
        baseline[name] = design @ beta
    return {"period": best, "power": float(max(power)), "published_power": float(ls.power(1 / ROTATION))}, baseline


def stats(d):
    return {
        "depth_ppm": float(np.mean(d)),
        "event_sem": float(np.std(d, ddof=1) / math.sqrt(len(d))) if len(d) > 1 else None,
        "positive": int(np.sum(np.asarray(d) > 0)),
        "events": len(d),
    }


def harmonic(series, fit, key):
    by_sector = {}
    depths = {}
    for m, raw in series:
        t, y = rotation.values(raw, key)
        model, baselines = decompose(t, y, fit)
        index = rotation.contrast(t, fit)
        a = {variant: rotation.depths(y - z, index) for variant, z in {"unadjusted": 0, **baselines}.items()}
        a["quadratic"] = rotation.depths(y, rotation.contrast(t, fit, order=2))
        for mode, values in a.items():
            depths.setdefault(mode, []).extend(values)
        by_sector[str(m["sector"])] = {**model, "depths": {k: v.tolist() for k, v in a.items()}}
    return {"summary": {k: stats(d) for k, d in depths.items()}, "per_visit": by_sector}


class WideTransit(physical.Transit):
    """Rescale the solver coordinate to include a large occultor on a faint secondary."""

    def params_at(self, x, mass, radius):
        return super().params_at(np.asarray(x) * [1.0, 1.0, 4.0, 1.0], mass, radius)


def model(inputs, clock, m, r, share, limb, wide=False):
    tr = WideTransit if wide else physical.Transit
    obs = pair.events_for_host(inputs, share)
    solution, _ = tr(obs, clock, (m, 0.0, r, 0.0), limb=limb).fit()
    return {
        **solution,
        "stellar_mass_solar": m,
        "stellar_radius_solar": r,
        "light_share": share,
        "limb": list(limb),
        "drop_on_sky_ppm": solution["model_drop_ppm"] * share,
    }


def clips(series, clock, field="flux", span=2.2):
    return [e for m, r in series for e in physical.windows(r, m["sector"], clock, field=field, span=span)]


def solve(series, clock):
    """Both stellar cases are conditional. Unknown light fractions preclude a planet size measurement."""
    # TESS Input Catalog 8.2 T magnitudes, equal aperture throughput.
    light = 1 / (1 + 10 ** (-0.4 * (12.2586 - 7.7384)))
    events = clips(series, clock)
    a = [1.37, 1.56288, light, (0.27, 0.28)]
    b = [0.68, 0.65, 1 - light, (0.5, 0.20)]
    out = {"bright": model(events, clock, *a), "companion": model(events, clock, *b, wide=True)}
    out["radius_sensitivity"] = [
        model(events, clock, 1.37 + 0.217055 * d, 1.56288 + 0.0686985 * d, light, (0.27, 0.28)) for d in (-1, 1)
    ]
    out["faint_sensitivity"] = [
        model(events, clock, 0.68, 0.65, 1 - 1 / (1 + 10 ** (-0.4 * (12.2586 - 7.7384 + d))), (0.5, 0.2), wide=True)
        for d in (-0.6, 0.6)
    ]
    out["limb_sensitivity"] = model(events, clock, *a[:3], physical.LIMB)
    out["gaia"] = model(events, clock, 1.1861, 1.5405, light, (0.27, 0.28))
    out["aperture"] = model(clips(series, clock, "sap"), clock, *a)
    out["wide_window"] = model(clips(series, clock, span=3), clock, *a)
    out["early"] = model(clips(series[:-2], clock), clock, *a)
    return out


def analyse(root):
    original, extra, fit = inputs(root)
    total = original + extra
    return {
        "tic": TIC,
        "timing": fit,
        "original": pair.checks(original, fit),
        "check": pair.checks(extra, fit),
        "all": pair.checks(total, fit, shifts=301),
        "sap": pair.checks(total, fit, "sap", shifts=301),
        "sinusoids": {k: harmonic(total, fit, k) for k in ["flux", "sap"]},
        "circular": solve(total, fit),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    report = analyse(opt.root)
    (opt.root / "leads" / str(TIC) / "bright.json").write_bytes(prospect.encode(report))
    sys.stdout.write(json.dumps({k: report[k]["primary"] for k in ("original", "check", "all", "sap")}) + "\n")
    for key, fit in report["circular"].items():
        if isinstance(fit, dict):
            sys.stdout.write(
                f"{key} {fit['n_events']} events {fit['period']:.7f} d {fit['radius_earth']:.3f} R_earth {fit['duration_h']:.3f} h {fit['chi2_improvement']:.1f} improvement\n"
            )
