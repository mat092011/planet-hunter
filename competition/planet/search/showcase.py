"""Bundle the 294671640 candidate review. Nothing here changes the search or the scoring."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from astropy.coordinates import EarthLocation, SkyCoord
from astropy.time import Time
from astropy.utils import iers
from scipy.integrate import cumulative_trapezoid

from competition.planet.search import visibility

HERE = Path(__file__).parent
TIC = 294671640


def read(f):
    return json.loads(f.read_text(encoding="utf-8"))


def windows(lock, draws):
    """Approximate Earth-center UTC at each barycentric conjunction, including light time."""
    star = SkyCoord(lock["ra"], lock["dec"], unit="deg")
    obs = EarthLocation.from_geocentric(0, 0, 0, unit="m")
    epoch, period = lock["fit"]["epoch"], lock["fit"]["period"]
    cycles = np.arange(179, 225)
    predicted = epoch + cycles * period
    tt = Time(2457000 + predicted, scale="tdb", format="jd", location=obs)
    with iers.conf.set_temp("auto_download", False):
        corrected = tt
        for _ in range(2):
            corrected = tt - corrected.light_travel_time(star)
        utc = corrected.utc.isot
    sims = np.array([d["epoch"] + cycles * d["period"] for d in draws])
    bounds = np.quantile((sims - predicted) * 1440, [0.025, 0.975], axis=0)
    return [
        {"cycle": int(c), "btjd": round(float(t), 6), "utc": str(u)[:19] + "Z", "range": np.round(b, 2).tolist()}
        for c, t, u, b in zip(cycles, predicted, utc, bounds.T, strict=True)
    ]


def photometry(x, fit, first, phase):
    """An event's shoulders set its baseline. Match the private physical review independently."""
    h = (x["t"] - (fit["epoch"] - first["epoch"]) - (fit["period"] - first["period"]) * (x["cycle"] + phase)) * 24
    loss = x["direct"].copy()
    for j in np.unique(x["event"]):
        take = x["event"] == j
        outside = take & (abs(h) >= 1.37)
        if outside.sum() < 3:
            raise ValueError(f"Too few shoulders for {j}")
        line = np.polyfit(h[outside], loss[outside], 1)
        loss[take] -= np.polyval(line, h[take])
    return h, loss


def profile(x, h, loss, mask, n=32):
    weight = x["noise"] ** -2
    bins = []
    cuts = np.linspace(-1.6, 1.6, n + 1)
    for lo, hi in zip(cuts[:-1], cuts[1:], strict=True):
        keep = mask & (h >= lo) & (h < hi)
        sector = x["sector"][keep]
        den = np.bincount(sector, weight[keep])
        num = np.bincount(sector, (weight * loss)[keep])
        active = den > 0
        if active.sum() < 2:
            continue
        leave = (num.sum() - num[active]) / (den.sum() - den[active])
        err = np.sqrt(len(leave) - 1) * np.std(leave)
        bins.append(
            [
                round(float(np.average(h[keep], weights=weight[keep])), 6),
                round(float(num.sum() / den.sum()), 3),
                round(float(err), 3),
                int(active.sum()),
                int(keep.sum()),
            ]
        )
    return bins


def smoothed(t, loss, fractions, hours):
    """Integrate instantaneous curves over the observed 200, 600 and 1800 second cadences."""
    area = cumulative_trapezoid(loss, t, initial=0.0)
    value = np.zeros_like(hours)
    for seconds, w in fractions.items():
        d = float(seconds)
        u = 3600 * hours
        value += w * (np.interp(u + d / 2, t, area) - np.interp(u - d / 2, t, area)) / d
    return value


def review(path, fit, first, earlier):
    with np.load(path / "prfwin_free_0.npz") as f:
        x = dict(f)
    h, loss = photometry(x, fit, first, 0)
    prior = np.isin(x["sector"], earlier)
    odd = (x["cycle"] % 2) == 1
    groups = {"all": np.ones(len(h), bool), "early": prior, "extra": ~prior, "odd": odd, "even": ~odd}
    series = {k: profile(x, h, loss, m) for k, m in groups.items()}
    reference = np.loadtxt(path / "templates_plot.csv", delimiter=",", skiprows=1)
    np.testing.assert_allclose(series["all"], reference, atol=0.00051, rtol=0)
    with np.load(path / "prfwin_free_1.npz") as f:
        other = dict(f)
    hrs, sec_loss = photometry(other, fit, first, 0.5)
    series["back"] = profile(other, hrs, sec_loss, np.ones(len(hrs), bool), 16)
    templates = np.genfromtxt(path / "templates.csv", names=True, delimiter=",")
    fractions = read(path / "plot.json")["cadence_fractions"]
    hours = np.linspace(-1.6, 1.6, 321)
    curves = [hours]
    for col in ("dark_primary_ppm", "field_primary_ppm", "field_second_ppm"):
        curves.append(smoothed(templates["seconds"], templates[col], fractions, hours))
    with (path / "fixed_orientation.csv").open(encoding="utf-8") as f:
        comparison = [r for r in csv.DictReader(f) if float(r["s"]) == 0 and r["mode"] == "free"][0]
    return {
        "series": series,
        "templates": np.round(np.array(curves).T, 3).tolist(),
        "secondary": [round(float(comparison[k]), 1) for k in ("back_measured", "back_se", "back_wanted")],
    }


def view(path):
    contrast, reduced = [read(path / f"{name}.json") for name in ("contrast", "field")]
    grid = []
    for row in contrast["Ks"]["grid"]:
        other = next((r for r in reduced["Ks"]["grid"] if r["radius"] == row["radius"]), None)
        if other:
            grid.append([row["radius"], row["above"], other["above"]])
    if reduced["ratios"] != contrast["ratios"]:
        raise ValueError("Check injection grid")
    with np.load(path / "maps.npz") as m:
        data = np.clip(m["Ks_raw"][::-1], 0, 1)
        image = np.rint(255 * np.arcsinh(4000 * data) / np.arcsinh(4000)).astype(int)
    return {
        "image": image.tolist(),
        "bands": contrast["ratios"],
        "grid": grid,
        "B": contrast["Ks"]["neighbor"],
        "visits": contrast["Ks"]["visits"],
    }


def target(root):
    lock = read(HERE / "ground294.lock.json")
    earlier = next(x["used"] for x in read(HERE / "exterior.lock.json")["targets"] if x["tic"] == TIC)
    folder = root / "exterior/cubes" / str(TIC)
    r = read(folder / "precise.json")
    sample = read(folder / "clock-41204.json")
    ids = sorted(q["sector"] for q in r["info"])
    candidates = read(root / "deep/deep2/results.json")
    ranking = next(q["ranks"] for q in candidates if q["tic"] == TIC)
    d = {
        "showcase": True,
        "id": str(TIC),
        "source": "TESS",
        "name": f"TIC {TIC}",
        "sectors": [earlier, sorted(set(ids) - set(earlier))],
        "period": lock["fit"]["period"],
        "epoch": lock["fit"]["epoch"],
        "duration": lock["fit"]["duration"],
        "radius": r["circular"]["nominal"]["radius_earth"],
        "radiusRange": sample["quantiles"]["radius_earth"],
        "events": [[a["sector"], a["cycle"], round(a["loss_eps"], 4), round(a["err_eps"], 4)] for a in r["events"]],
        "exposures": sum(a["exposures"] for a in r["info"]),
        "checks": r["variants_eps"]["nominal"],
        "first": r["clock"],
        "nrank": len(candidates),
        "ranks": ranking,
        "windows": windows(lock, sample["draws"]),
        "sky": view(root / "exterior/ground294"),
    }
    d["planning"] = visibility.plan(root, lock, d["windows"])
    d.update(review(root / "lead-review/fpp294/results", lock["fit"], r["clock"], earlier))
    return d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    folder = args.root / "display"
    folder.mkdir(exist_ok=True)
    d = target(args.root)
    (folder / "extra.json").write_text(
        json.dumps([d], allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
