"""Evaluate the fixed TESS clocks in independent ZTF photometry without filtering on depth."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from astropy import units as u
from astropy.coordinates import SkyCoord, get_body_barycentric
from astropy.time import Time

from competition.planet.search import prospect

LOCK = Path(__file__).with_name("ztf.lock.json")
NEAR = {258875277: (288.474868325164, 71.5901928395767)}
BANDS = {1: "g", 2: "r", 3: "i"}


def btjd(times, ra, dec):
    # HMJD already includes the observer-to-Sun light travel correction.
    # Convert the time scale, then add Sun's barycentric displacement along the line of sight.
    t = Time(times, format="mjd", scale="utc").tdb
    direction = SkyCoord(ra, dec, unit="deg").cartesian.xyz.value
    sun = get_body_barycentric("sun", t).xyz.to_value(u.m)
    return t.mjd - 56999.5 + direction @ sun / 299792458.0 / 86400.0


def distance(row, ra, dec):
    return float(3600 * np.hypot((row["objra"] - ra) * np.cos(np.radians(dec)), row["objdec"] - dec))


def series(rows, clock, ra, dec):
    samples = []
    records = []
    for r in rows:
        dist = distance(r, ra, dec)
        if dist > 1.5:
            continue
        obs = r["lightcurve"]
        t, y, e, flags = (np.array(obs[key], float) for key in ("hmjd", "mag", "magerr", "catflags"))
        keep = (flags == 0) & np.isfinite(t + y + e) & (e > 0)
        if keep.sum() < 20:
            continue
        t = btjd(t[keep], ra, dec)
        y, e = y[keep], e[keep]
        q = (t - clock["epoch"]) / clock["period"]
        width = clock["hours"] / 24 / clock["period"]
        off = np.abs(q - np.rint(q)) > width / 2
        off &= np.abs(q - np.floor(q) - 0.5) > width / 2
        if off.sum() < 20:
            continue
        baseline = np.median(y[off])
        loss = 1000 * (1 - 10 ** (-0.4 * (y - baseline)))
        noise = 1.4826 * np.median(np.abs(loss[off]))
        err = 0.4 * np.log(10) * e * (1000 - loss)
        band = BANDS[r["filterid"]]
        records.append(
            {
                "oid": str(r["objectid"]),
                "distance": dist,
                "band": band,
                "filtered": len(flags) - len(t),
                "n": len(t),
                "baseline_mag": float(baseline),
                "noise_ppt": float(noise),
            }
        )
        for j in range(len(t)):
            samples.append((t[j], loss[j], err[j], noise, band, str(r["objectid"])))
    return sorted(samples), records


def check(samples, clock, offset=0.0, full=True):
    t, depth, err, noise = np.array([r[:4] for r in samples]).T
    cycle = (t - clock["epoch"]) / clock["period"] - offset
    delta = (cycle - np.rint(cycle)) * clock["period"] * 24
    sel = np.flatnonzero(abs(delta) < clock["hours"] / 2)
    if not len(sel):
        return {"n": 0, "nights": 0}
    nights = np.floor(t[sel]).astype(int)
    # BTJD 0.0 is approximately noon UTC. The Palomar night fits within a single bin.
    values = np.array([depth[sel[nights == k]].mean() for k in np.unique(nights)])
    out = {
        "n": len(sel),
        "nights": len(values),
        "mean": float(values.mean()),
        "positive": int(sum(values > 0)),
        "sem": float(values.std(ddof=1) / np.sqrt(len(values))) if len(values) > 1 else None,
    }
    if full:
        out["events"] = [
            {
                "btjd": t[j],
                "loss_ppt": depth[j],
                "error_ppt": err[j],
                "noise_ppt": noise[j],
                "band": samples[j][4],
                "oid": samples[j][5],
                "offset_h": delta[j],
                "cycle": int(np.rint(cycle[j])),
            }
            for j in sel
        ]
    return out


def evaluate(rows, clock, ra, dec):
    samples, rec = series(rows, clock, ra, dec)
    if not samples:
        return {"n": 0}
    main = check(samples, clock)
    out = {"n": len(samples), "records": rec, "main": main, "opposite": check(samples, clock, 0.5)}
    if main["n"]:
        shifts = []
        for shift in np.arange(1, 2048) / 2048.0:
            if min(shift, 1 - shift) * clock["period"] * 24 < 2 * clock["hours"]:
                continue
            val = check(samples, clock, shift, False)
            if val["nights"] >= main["nights"]:
                shifts.append(val["mean"])
        out.update(shifts=len(shifts), higher=sum(x >= main["mean"] for x in shifts))
    return out


def run(folder, lock=LOCK):
    plan = json.loads(lock.read_bytes())
    for star in plan["targets"]:
        tic = star["tic"]
        f = folder / f"{tic}.parquet"
        receipt = json.loads((folder / f"{tic}.receipt.json").read_bytes())
        if prospect.digest(f) != receipt["file_sha256"]:
            raise ValueError("Check file")
        rows = pq.ParquetFile(f).read().to_pylist()
        out = {
            "tic": tic,
            "lock": prospect.digest(lock),
            "input": prospect.digest(f),
            "target": evaluate(rows, star, star["ra"], star["dec"]),
        }
        if star.get("neighbor"):
            out["neighbor"] = evaluate(rows, star, *NEAR[star["neighbor"]])
        if star.get("sources"):
            out["nearby"] = {str(r["ID"]): evaluate(rows, star, r["ra"], r["dec"]) for r in star["sources"]}
        (folder / f"{tic}.results.json").write_bytes(prospect.encode(out))
        for key in ("target", "neighbor"):
            if key in out:
                data = out[key]
                sys.stdout.write(
                    f"{tic} {key} {data['n']} points, {str(data.get('main'))[:110]}, {data.get('higher')}/{data.get('shifts')} controls\n"
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--second", action="store_true")
    group.add_argument("--third", action="store_true")
    opt = p.parse_args()
    lock = LOCK.with_name("ztf3.lock.json") if opt.third else LOCK.with_name("ztf2.lock.json") if opt.second else LOCK
    run(opt.root / "exterior" / "ztf", lock)
