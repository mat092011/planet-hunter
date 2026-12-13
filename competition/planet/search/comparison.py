"""Identify common exposure anomalies using an independent set of comparison stars on each CCD."""

import argparse
import gzip
import hashlib
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from competition.planet.search import cube, image_search, tess
from competition.planet.search import photometry as ph


def reference_plan(catalog, testset, count=24):
    exclude = {r["tic"] for r in testset}
    needed = {tuple(v[:3]) for r in testset for v in r["frames"]}
    groups = defaultdict(list)
    for r in catalog:
        if r["tic"] in exclude:
            continue
        for obs in r["frames"]:
            key = tuple(obs[:3])
            if key in needed and 65 < obs[3] < 2040 and 65 < obs[4] < 1980:
                groups[key].append((r, obs))
    for key in sorted(needed):
        used = []
        for r, v in sorted(groups[key], key=lambda t: (t[0]["cool"], -t[0]["priority"], t[0]["tic"])):
            if any(np.hypot(u["x"] - v[3], u["y"] - v[4]) < 65 for u in used):
                continue
            used.append({"tic": r["tic"], "ra": r["ra"], "dec": r["dec"], "x": v[3], "y": v[4]})
            if len(used) == count:
                break
        if len(used) < count // 2:
            raise ValueError(f"Too few references for {key}")
        yield {"frame": list(key), "stars": used}


def sector_name(key):
    return "comparison-{}-{}-{}.npz".format(*key)


def norm(series):
    finite = np.isfinite(series)
    if finite.sum() < 100:
        raise ValueError("Reference too short")
    center = np.median(series[finite])
    spread = ph.scatter(series[finite])
    if not spread > 0:
        raise ValueError("Flat reference")
    return (series - center) / spread


def align(t, grid, precision=0.1):
    ids = np.searchsorted(grid, t)
    ids = np.clip(ids, 1, len(grid) - 1)
    ids -= (np.abs(t - grid[ids - 1]) < np.abs(t - grid[ids])).astype(int)
    if np.max(np.abs(grid[ids] - t)) * 86400 > precision or np.any(np.diff(ids) <= 0):
        raise ValueError("Inconsistent times with comparison set")
    return ids


def basis(magnitude, concentration):
    flux = np.asarray(magnitude)
    core = np.asarray(concentration)
    if len(flux) < 8 or flux.shape != core.shape:
        raise ValueError("Need at least eight independent references")
    usable = (np.isfinite(core) & np.isfinite(flux)).sum(axis=0) >= len(core) * 0.6
    cols = np.flatnonzero(usable)
    v = flux[:, cols]
    c = core[:, cols]
    # Dimmer cores and a falling small/large aperture ratio are useful signatures of image motion.
    common = np.nanmedian(v, axis=0)
    ratio = np.nanmedian(c, axis=0)
    bad = np.zeros(flux.shape[1], dtype=bool)
    bad[cols] = (np.abs(common) > 2.0) | (np.abs(ratio) > 2.3) | (np.mean(v < -2.25, axis=0) > 0.42)
    # Pad coherent outliers by two exposures in both directions. Never mask on target brightness.
    bad = np.convolve(bad.astype(np.int16), np.ones(5, dtype=np.int16), mode="same") > 0
    mask = usable & ~bad
    if mask.sum() < 0.7 * flux.shape[1]:
        raise ValueError("Too many exposures removed")
    m = np.nan_to_num(np.concatenate([flux[:, mask], core[:, mask]]), nan=0).clip(-4.5, 4.5)
    m -= m.mean(axis=1, keepdims=True)
    _, vec = np.linalg.eigh(m @ m.T)
    principal = vec[:, -4:].T @ m
    # Stable sign for replay. A possible eigenvalue tie does not change the spanned subspace.
    principal *= np.where(np.max(principal, axis=1) > -np.min(principal, axis=1), 1, -1)[:, None]
    design = np.zeros((len(mask), 6), dtype=np.int16)
    raw = [np.nanmedian(flux[:, mask], axis=0), np.nanmedian(core[:, mask], axis=0), *principal]
    design[mask] = np.rint(np.stack([norm(y) for y in raw]).T.clip(-30, 30) * 1000).astype(np.int16)
    return mask, design


def measurement(detector, star, session, clock):
    m, r = image_search.photometry(detector, star["ra"], star["dec"], star["tic"], session)
    if not image_search.usable(m) or m["n"] < 0.92 * len(clock):
        raise ValueError("Faint, saturated, or missing")
    timestamps = detector.time_at(star["ra"], star["dec"])[detector.good]
    if np.median(r["flux"]) < 1400:
        raise ValueError("Low counts")
    result = []
    for y in (r["flux"], r["small"] / r["large"]):
        # Keep high excursions for artifact detection, including those clipped by flatten.
        data = ph.flatten(r["time"], y, np.full(len(y), np.median(y) * 1e-4), window=0.6)
        ids = align(data.time, timestamps)
        z = np.full(len(clock), np.nan)
        z[ids] = norm(data.flux)
        result.append(z)
    return m, result


def estimate(plan):
    key = plan["frame"]
    with tess.session() as client:
        detector = cube.open_cube(*key, session=client)
        clock = detector.time[detector.good]
        references, failures, mag, con = [], [], [], []
        for star in plan["stars"]:
            try:
                meta, (m, r) = measurement(detector, star, client, clock)
            except (ValueError, OSError) as exc:
                failures.append([star["tic"], str(exc)[:155]])
                continue
            references.append([meta["tic"], meta["sha256"]])
            mag.append(m)
            con.append(r)
        mask, design = basis(mag, con)
        # Reconstruct each target's actual clock from the reference direction and Earth position.
        earth = detector.earth[detector.good]
        stream = io.BytesIO()
        np.savez_compressed(
            stream,
            mask=mask,
            design=design,
            time=clock,
            reference=detector.reference,
            earth=earth.astype("f4"),
            etag=detector.etag,
            frame=key,
            stars=np.array([r[0] for r in references], dtype=np.int64),
        )
        payload = stream.getvalue()
        setup = {
            "frame": key,
            "sources": references,
            "failures": failures,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "n": len(clock),
            "kept": int(mask.sum()),
            "filesize": len(payload),
        }
        return setup, payload


def decode(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def project(y, design):
    matrix = np.column_stack([np.ones(len(y)), design.astype(float) / 1000])
    weights = np.ones(len(y))
    for _ in range(5):
        solution = np.linalg.lstsq(matrix * weights[:, None], y * weights, rcond=None)[0]
        residual = y - matrix @ solution
        scale = ph.scatter(residual)
        weights = np.sqrt(np.minimum(1, 2.4 * max(scale, 1e-10) / np.maximum(1e-10, np.abs(residual))))
    return matrix[:, 1:] @ solution[1:]


def correct(meta, raw, data):
    if (
        str(data["etag"]) != meta["etag"]
        or meta["tic"] in data["stars"]
        or tuple(data["frame"]) != (meta["sector"], meta["camera"], meta["ccd"])
    ):
        raise ValueError("Data version, target or reference mismatch")
    delta = cube._unit(meta["ra_obj"], meta["dec_obj"]) - cube._unit(*data["reference"])
    clock = data["time"] + np.sum(data["earth"] * delta, axis=1)
    index = align(raw["time"], clock)
    select = data["mask"][index]
    out = {k: v[select] for k, v in raw.items()}
    y = out["flux"]
    flat = ph.flatten(out["time"], y, out["err"], window=0.75)
    samples = align(flat.time, out["time"])
    trends = data["design"][index[select]][samples]
    systematics = project(flat.flux, trends)
    fixed = y.copy()
    fixed[samples] -= systematics * np.median(y)
    if np.sum(fixed <= 0) > 0.01 * len(y):
        raise ValueError("Bad correction")
    # Keep the original fixed-aperture SAP, alternate apertures, centroids and sky for vetoes.
    out["flux"] = fixed
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog", type=Path, required=True)
    p.add_argument("--targets", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    options = p.parse_args()
    population = json.loads(gzip.decompress(options.catalog.read_bytes()))["targets"]
    sample = json.loads(options.targets.read_bytes())[5000:]
    plan = list(reference_plan(population, sample))
    options.out.mkdir(parents=True, exist_ok=False)
    (options.out / "plan.json").write_bytes(json.dumps(plan, separators=(",", ":")).encode())
    sys.stdout.write(f"{len(plan)} reference sets for {len(sample)} stars\n")
