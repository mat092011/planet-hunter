"""Independent Gaia epochs at saved TESS clocks. No model was fitted to the Gaia times."""

import argparse
import json
import sys
from pathlib import Path

import batman
import numpy as np

from competition.planet.search import physical, precise, prospect

HERE = Path(__file__).parent
NEAR = {
    269849102: ("4621954018218382464", "4621954018218381568"),
    294671640: ("4655020799648691328", "4655020795344997376"),
    195726418: ("1873329052219137792", "1873329052214023936", "1873329017854280832"),
    427388960: ("2212223962095253120", "2212223889076763904"),
    459904865: ("1151988160970001408", "1151988229689478656"),
    468406500: ("1969535013975850880", "1969535013975848576"),
    446156758: ("552808680939798912", "552808680937081600"),
    90288035: ("5321434006959436160", "5321434006955632768"),
    238730542: ("5515888135891598336", "5515888135882868224", "5515888101532269184"),
    468296051: ("564290296752794496", "564290292455693696"),
    395691612: ("546398631229733888", "546398596870001408"),
    416773716: ("2055491019093023744", "2055491019103379968", "2055491019093021568"),
    138538550: ("1971501696683799936", "1971501696687701376", "1971502452586832384"),
    400338615: ("2016173578501478912", "2016173582809942144", "2016173479730721152"),
}


def read(f):
    return json.loads(f.read_bytes())


def clocks(root, tic):
    folder = root / "exterior/cubes" / str(tic)
    if tic == 269849102:
        data = read(folder / "grazing-fit.json")
        model = data["variants"]["nominal"]["fit"]
        scaled = physical.separation(model["period"], 0.555803, 0.561865)
    elif tic in NEAR and tic != 294671640:
        data = read(folder / "north-fit.json")
        model = data["variants"]["nominal"]["fit"]
        scaled = physical.separation(model["period"], data["solar_mass"], data["solar_radius"])
    else:
        data = read(folder / "precise.json")
        model = data["circular"]["nominal"]
        scaled = model["a_over_r"]
    refined = {**model, "duration": model["duration_h"] / 24}
    return data["clock"], refined, scaled


def profile(fit, scaled):
    """Use the same reference shape in all three bands. No chromatic fit with three points."""
    p = physical.parameters(0.0, fit["period"], fit["k"], fit["impact"], scaled, precise.LIMB)
    grid = np.linspace(-fit["duration"], fit["duration"], 4001)
    curve = (1 - batman.TransitModel(p, grid).light_curve(p)) * 1000
    return grid, curve


def series(rows, band, strict):
    items = []
    for r in rows:
        t = r["btjd_tdb" if band == "g" else band + "_btjd"]
        f = r[band + "_flux"]
        e = r["renorm_flux_error" if band == "g" else band + "_sigma"]
        if not (t and f and e and e > 0 and f > 0 and r["strict" if strict else "usable"]):
            continue
        if band != "g":
            missed = 0xA if band == "bp" else 0x5
            # Invalid acquisition, calibration or satellite issues. Do not mask a dip just
            # because it was called an outlier in computing the source's mean magnitude.
            if r["transit_acq_flags"] & missed or r[band + "_xp_flags"] or r[band + "_flags"] & 0x217F or f / e < 5:
                continue
            if strict and r[band + "_flags"] & 0x5000:
                continue
        items.append([t, f, e])
    return np.asarray(items, dtype=float).reshape(-1, 3)


def compare(values, clock, template):
    if len(values) < 10:
        return {"n": len(values), "unavailable": True}
    t, y, error = values.T
    p = clock["period"]
    cycle = (t - clock["epoch"]) / p
    width = clock["duration"]
    delta = (cycle - np.rint(cycle)) * p
    away = abs(delta) > width
    away &= abs(delta) < p / 2 - width
    if away.sum() < 8:
        return {"n": len(values), "unavailable": True}
    level = float(np.median(y[away]))
    depth = 1000 * (1 - y / level)
    empirical = 1.4826 * np.median(abs(depth[away]))
    sigma = np.maximum(1000 * error / level, empirical)
    inside = abs(delta) < width / 2
    grid, curve = template
    shifts = np.arange(4096) / 4096.0
    shifted = cycle[None, :] - shifts[:, None]
    dt = (shifted - np.rint(shifted)) * p
    m = np.interp(dt / width * grid[-1], grid, curve)
    # Weighted regression with its own intercept at every phase, including the actual time.
    weight = sigma**-2
    q = m - np.average(m, weights=weight, axis=1)[:, None]
    h = np.sum(q**2 * weight, axis=1)
    s = q @ (depth * weight)
    valid = h > 1e-8
    score = np.divide(s, np.sqrt(h), out=np.zeros_like(s), where=valid)
    controls = valid & (np.minimum(shifts, 1 - shifts) > 2.5 * width / p)
    out = {
        "n": len(values),
        "baseline_eps": level,
        "noise_ppt": float(empirical),
        "n_in": int(inside.sum()),
        "events": [
            {
                "btjd": t[j],
                "cycle": int(np.rint(cycle[j])),
                "offset_hours": float(24 * delta[j]),
                "measured_ppt": depth[j],
                "noise_ppt": sigma[j],
                "formal_ppt": 1000 * error[j] / level,
                "expected_ppt": m[0, j],
            }
            for j in np.flatnonzero(inside)
        ],
    }
    if valid[0]:
        out.update(
            scale=float(s[0] / h[0]),
            scale_error=float(1 / np.sqrt(h[0])),
            gain_fixed=float(2 * s[0] - h[0]),
            signed_snr=float(score[0]),
            usable_shifts=int(controls.sum()),
            deeper_shifts=int(np.sum(controls & (score >= score[0]))),
        )
    return out


def evaluate(root, tic):
    old, new, scaled = clocks(root, tic)
    shape = profile(new, scaled)
    folder = root / f"lead-review/epochs{tic}"
    raw = read(folder / "color.json")
    out = {"tic": tic, "hash": prospect.digest(folder / "color.json"), "clocks": [old, new], "sources": {}}
    for sid in NEAR[tic]:
        methods = {}
        for band in ("g", "bp", "rp"):
            for strict in (False, True):
                data = series(raw["sources"][sid], band, strict)
                methods[band + ("_strict" if strict else "")] = {
                    name: compare(data, config, shape) for name, config in [("early", old), ("late", new)]
                }
        out["sources"][sid] = methods
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--north", action="store_true")
    opt = p.parse_args()
    for i in NEAR:
        if (i not in (269849102, 294671640)) != opt.north:
            continue
        report = evaluate(opt.root, i)
        (opt.root / f"lead-review/epochs{i}/comparison.json").write_bytes(prospect.encode(report))
        for who, maps in report["sources"].items():
            for kind, sample in maps.items():
                m = sample["late"]
                msg = [
                    round(m[k], 3) if k in m else None
                    for k in ("noise_ppt", "scale", "scale_error", "signed_snr", "usable_shifts", "deeper_shifts")
                ]
                sys.stdout.write(f"{who} {kind} {m['n']} {m.get('n_in')} {msg}\n")
