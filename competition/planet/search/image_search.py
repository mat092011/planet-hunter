"""Use direct recent image photometry to search for dips before looking at past light curves."""

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import requests

from competition.planet.search import cube, qlp, survey, tess
from competition.planet.search import photometry as ph


def prepare(path, output, completed, minimum=1, count=30000):
    info = json.loads(gzip.decompress(path.read_bytes()))
    omit = {r["tic"] for file in completed for r in json.loads(file.read_bytes())}
    eligible = []
    for raw in info["targets"]:
        if raw["tic"] in omit:
            continue
        cells = {frame[0]: frame for frame in raw["frames"] if frame[0] <= 110}
        if len(cells) < minimum:
            continue
        newest = max(cells)
        frames = [cells[newest]]
        while len(frames) < 3 and newest - len(frames) in cells:
            frames.append(cells[newest - len(frames)])
        if len(frames) < minimum:
            continue
        # Prefer multi-sector records. Reserve S111 and older QLP observations.
        weight = raw["priority"] * (1 + 0.75 * raw["cool"]) * len(frames) ** 0.65
        record = {k: raw[k] for k in ("tic", "ra", "dec", "cool", "priority")}
        record.update(
            discovery=[frame[0] for frame in frames],
            held=sorted(raw["past"]),
            frames=frames,
            extra=[f for f in raw["frames"] if f[0] not in {frame[0] for frame in frames}],
        )
        if set(record["discovery"]) & set(record["held"]):
            raise ValueError("Check old/new coverage")
        eligible.append((weight, record))
    targets = [e[1] for e in sorted(eligible, key=lambda a: (-a[0], a[1]["tic"]))[:count]]
    output.mkdir(exist_ok=False, parents=True)
    (output / "targets.json").write_bytes(json.dumps(targets, separators=(",", ":")).encode())
    (output / "patterns.json").write_bytes(json.dumps({s: qlp.pattern(s) for s in range(1, 99)}).encode())
    (output / "detectors.json").write_bytes(json.dumps(info["detectors"]).encode())
    sys.stdout.write(f"{len(targets)} new targets, {sum(len(x['frames']) for x in targets)} cutouts\n")


def photometry(detector, ra, dec, tic, client):
    x, y = detector.project(ra, dec)
    stamp = detector.cutout(x, y, half=3, session=client)
    arrays = detector.photometry(stamp, x, y, radii=(1.35, 1.8, 2.1), target=(ra, dec))
    sha = hashlib.sha256()
    for part in (stamp.flux, stamp.error):
        sha.update(np.asarray(part, dtype="<f4").tobytes())
    label = f"s{detector.sector:04d}-{detector.camera}-{detector.ccd}"
    keep = arrays["good"] & np.all(arrays["fluxes"] > 0, axis=0)
    # Use a fixed 1.8-pixel radius and the more conservative largest-aperture errors.
    small, mid, large = arrays["fluxes"][:, keep]
    meta = {
        "tic": tic,
        "sector": detector.sector,
        "camera": detector.camera,
        "ccd": detector.ccd,
        "product": "SPOC cube",
        "name": f"{label}-x{stamp.x0}-y{stamp.y0}",
        "x": x,
        "y": y,
        "etag": detector.etag,
        "url": detector.url,
        "ra_obj": ra,
        "dec_obj": dec,
        "n": int(keep.sum()),
        "total": len(keep),
        "saturated": bool(arrays["saturated"]),
        "sha256": sha.hexdigest(),
    }
    raw = {
        "time": arrays["time"][keep],
        "flux": mid,
        "err": arrays["error"][keep],
        "small": small,
        "large": large,
        "sap": mid,
        "bg": arrays["background"][keep],
        "x": arrays["centroid_x"][keep],
        "y": arrays["centroid_y"][keep],
    }
    return meta, raw


def usable(meta):
    return not meta["saturated"] and meta["n"] >= 2500


def discovery(data, client, detectors, basis=None):
    attempts = []
    curves = []
    records = []
    for sector, camera, ccd, _, _ in data["frames"]:
        key = (sector, camera, ccd)
        try:
            if key not in detectors:
                if len(detectors) >= 5:
                    detectors.pop(next(iter(detectors)))
                detectors[key] = cube.open_cube(*key, session=client)
            meta, raw = photometry(detectors[key], data["ra"], data["dec"], data["tic"], client)
            if not usable(meta):
                attempts.append([meta["name"], "saturated" if meta["saturated"] else "short"])
                continue
            if basis is not None:
                from competition.planet.search import comparison  # noqa: PLC0415

                payload, ident = basis(key)
                raw = comparison.correct(meta, raw, payload)
                meta.update(basis_sha256=ident, corrected_n=len(raw["time"]))
            c = ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.75)
            records.append(meta)
            curves.append(c)
        except (ValueError, requests.RequestException, OSError) as exc:
            attempts.append([list(key), str(exc)[:155]])
    if not curves:
        status = "few_points" if all(reason in ("saturated", "short") for _, reason in attempts) else "error"
        return {"status": status, "peaks": [], "observed": [], "failures": attempts}
    merged = ph.join(curves)
    best = survey.scan(merged)
    # Read a QLP header only AFTER the search. No earlier measurements enter its scoring.
    properties = {"radius": None, "teff": None, "tessmag": None}
    for sec in sorted(data["held"], reverse=True)[:2]:
        try:
            old, _ = qlp.download(qlp.pattern(sec).format(tic=data["tic"]), client)
            properties.update({k: old[k] for k in ("radius", "teff", "tessmag")})
            properties["header_source"] = old["name"]
            properties["header_sha256"] = old["sha256"]
            break
        except (ValueError, requests.RequestException, KeyError, OSError) as exc:
            attempts.append([sec, str(exc)[:140]])
    for meta in records:
        meta.update(properties)
    if basis is not None:
        from competition.planet.search import profiles  # noqa: PLC0415

        for peak in best:
            if (properties["radius"] or 0) > 0 and peak["n"] >= 3 and peak["depth_ppm"] > 0:
                peak["vector"] = profiles.summary(merged, peak, properties["radius"])
    return {"status": "searched", "observed": records, "peaks": best, "failures": attempts}


def batch(jobs, detectors, basis=None):
    out = []
    with tess.session() as client:
        for record in jobs:
            try:
                result = discovery(record, client, detectors, basis)
                json.dumps(result, allow_nan=False)
            except (ValueError, requests.RequestException, KeyError, OSError) as exc:
                result = {"status": "error", "error": str(exc)[:180], "peaks": []}
            out.append({"tic": record["tic"], **result})
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--footprints", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--count", type=int, default=30000)
    parser.add_argument("--min-visits", type=int, default=1)
    parser.add_argument("--other", nargs="*", type=Path, default=[])
    args = parser.parse_args()
    prepare(args.footprints, args.out, args.other, args.min_visits, args.count)
