"""Independent, fixed-window checks in TESS images outside the catalog sector lists."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import requests

from competition.planet.search import cube, future, image_search, replay_cube, residual, tess
from competition.planet.search import photometry as ph
from competition.planet.search.prospect import digest, write_once

PLAN = Path(__file__).with_name("visits.lock.json")


def read(path):
    return json.loads(path.read_bytes())


def propose(src):
    rows = read(src / "results.json")
    jobs = {r["tic"]: r for r in read(src / "residual.json")}
    report = []
    for f in sorted((src / "visits").glob("*.json")):
        i = int(f.stem)
        record = next(r for r in rows if r["tic"] == i and (r["fixed"] or r["approximate"]))
        t = jobs[i]
        used = set(t["discovery"] + t["held"] + t["unused"])
        new = [
            [int(v[k]) for k in ("sector", "camera", "ccd")]
            for v in read(f)["results"]
            if int(v["sector"]) not in used
        ]
        fit = read(src / f"curve{i}.json")["fit"]
        clock = {k: fit[k] for k in ("period", "pivot_epoch", "duration", "ingress_fraction", "depth_ppm")}
        clock["epoch"] = clock.pop("pivot_epoch")
        report.append(
            {
                "tic": i,
                "prior": sorted(used),
                "extra": new,
                "ra": t["ra"],
                "dec": t["dec"],
                "mask": t["mask"],
                "index": record["index"],
                "rank": record["ranks"]["e3s3217"],
                "fit": clock,
                "visits_sha256": digest(f),
            }
        )
    return {
        "signals": sorted(report, key=lambda r: r["rank"]),
        "scope": "Seven exploratory leads. All available TESS full frame visits outside all listed sectors, including archival observations. Reject overlaps.",
        "method": "Fixed exposure-integrated template on background-subtracted 1.8-pixel radius photometry, after excluding the known signal. Robust linear local baseline. Show smaller and larger apertures. Mean over covered events with event scatter, white floor and shifted-phase diagnostics. No time, depth or duration optimization on new data.",
    }


def measure(info, detector, client, cache):
    meta, raw = image_search.photometry(detector, info["ra"], info["dec"], info["tic"], client)
    if meta["saturated"] or len(raw["time"]) < 250:
        raise ValueError("Saturated or too few quality samples")
    file = cache / f"curve-{info['tic']}-{meta['sha256']}.npz"
    if not file.exists():
        np.savez(file, hash=replay_cube.fingerprint(raw), stamp=meta["sha256"], **raw)
    if replay_cube.fingerprint(replay_cube.read(meta, cache, offline=True)) != replay_cube.fingerprint(raw):
        raise ValueError("Replay mismatch")
    dt = float(np.median(np.diff(raw["time"])))
    use = residual.remove_events(raw["time"], info["mask"], dt)
    if use.sum() < 200:
        raise ValueError("Too many masked observations")
    data = {k: v[use] for k, v in raw.items()}
    return meta, data


def summary(arrays, field, fit):
    events = []
    for sector, raw in arrays:
        for record in future.local_depths(raw, field, fit):
            events.append({**record, "sector": sector})
    if not events:
        return {"n": 0, "events": []}
    if len({r["cycle"] for r in events}) != len(events):
        raise ValueError("Duplicate event")
    values = np.asarray([r["depth"] for r in events])
    controls = []
    for phase in np.arange(1, 151) / 151:
        if min(phase, 1 - phase) * fit["period"] < 2.6 * fit["duration"]:
            continue
        control = [r["depth"] for _, raw in arrays for r in future.local_depths(raw, field, fit, phase)]
        if control and abs(len(control) - len(events)) <= max(1, len(events) // 5):
            controls.append([float(phase), float(np.mean(control)), len(control)])
    floor = float(np.linalg.norm([r["floor"] for r in events]) / len(events))
    err = float(np.std(values, ddof=1) / np.sqrt(len(events))) if len(events) > 1 else None
    shifted = float(ph.scatter(np.array([r[1] for r in controls]))) if len(controls) >= 20 else None
    noise = max(floor, err or 0, shifted or 0)
    depth = float(np.mean(values))
    return {
        "n": len(events),
        "positive": int(sum(values > 0)),
        "depth_ppm": depth,
        "floor_ppm": floor,
        "red_ppm": shifted,
        "error_sem_ppm": err,
        "err_ppm": noise,
        "controls": controls,
        "stronger": sum(v >= depth for _, v, _ in controls),
        "events": events,
        "without_deepest": float((values.sum() - values.max()) / (len(events) - 1)) if len(events) > 1 else None,
    }


def run(src):
    plan = read(PLAN)
    if propose(src) != plan or not plan["signals"]:
        raise ValueError("Check original timing and sectors")
    cache = src.parent / "photometry"
    with tess.session() as cli:
        for info in plan["signals"]:
            tic = info["tic"]
            dest = src / f"visits-{tic}.json"
            if dest.exists() or not info["extra"]:
                continue
            used = set(info["prior"])
            observations = []
            records = []
            errors = []
            for s, cam, ccd in info["extra"]:
                if s in used:
                    raise ValueError("Sector reuse")
                used.add(s)
                try:
                    detector = cube.open_cube(s, cam, ccd, session=cli, cache=cache / "frames")
                    meta, raw = measure(info, detector, cli, cache)
                    records.append(meta)
                    observations.append((s, raw))
                    sys.stdout.write(f"{tic} S{s} {len(raw['time'])} samples\n")
                except (ValueError, requests.RequestException, OSError) as exc:
                    errors.append([s, str(exc)[:155]])
                    sys.stdout.write(f"{tic} S{s} {str(exc)[:120]}\n")
                sys.stdout.flush()
            bands = {k: summary(observations, k, info["fit"]) for k in ("flux", "small", "large")}
            result = {"plan": digest(PLAN), "records": records, "errors": errors, "bands": bands}
            write_once(dest, (json.dumps(result, allow_nan=False, indent=2) + "\n").encode())
            v = bands["flux"]
            sys.stdout.write(f"{tic} {v['n']} events, depth {v.get('depth_ppm')} ± {v.get('err_ppm')} ppm\n")
            sys.stdout.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        write_once(PLAN, (json.dumps(propose(args.root), indent=2, allow_nan=False) + "\n").encode())
    else:
        run(args.root)
