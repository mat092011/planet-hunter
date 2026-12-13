"""Store the full sequence of calibrated detector pixels around each proposed position."""

import argparse
import concurrent.futures
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from astropy.coordinates import SkyCoord

from competition.planet.search import cube, pixels_cube, tess

HERE = Path(__file__).parent


def tasks(root, lock):
    out = []
    for star in lock["targets"]:
        i = star["tic"]
        field = i if (root / "leads" / str(i) / "visits.json").exists() else star["selected_from"]
        path = root / "leads" / str(field) / "visits.json"
        if hashlib.sha256(path.read_bytes()).hexdigest() != star["visits_sha256"]:
            raise ValueError("Check coverage")
        r = star["visits"][0]
        for x in json.loads(path.read_bytes())["results"]:
            out.append((i, int(x["sector"]), int(x["camera"]), int(x["ccd"]), r["ra_obj"], r["dec_obj"]))
    return sorted(out, key=lambda a: (a[1], a[0]))


def extract(root, item):
    i, s, cam, ccd, ra, dec = item
    base = root / "exterior" / "cubes" / str(i)
    base.mkdir(exist_ok=True, parents=True)
    file = base / f"{s}.npz"
    cache = root / "photometry"
    if not file.exists():
        with tess.session() as cli:
            frame = cube.open_cube(s, cam, ccd, session=cli, cache=cache / "frames")
            x, y = frame.project(ra, dec)
            stamp = pixels_cube.load(frame, x, y, cli, cache)
        target = np.array([x - stamp.x0, y - stamp.y0])
        coords = [frame.wcs.pixel_to_world(*(np.array([x, y]) + v)) for v in np.eye(2)]
        aim = SkyCoord(ra, dec, unit="deg")
        tangent = np.array([[a.arcsec for a in aim.spherical_offsets_to(c)] for c in coords]).T
        digest = hashlib.sha256()
        for field in (stamp.flux, stamp.error):
            digest.update(field.astype(">f4").tobytes())
        with tempfile.NamedTemporaryFile(dir=base, delete=False) as stream:
            np.savez_compressed(
                stream,
                flux=stamp.flux,
                err=stamp.error,
                target=target,
                tangent=tangent,
                time=frame.time_at(ra, dec),
                good=frame.good,
                tic=i,
                sector=s,
                camera=cam,
                ccd=ccd,
                radec=[ra, dec],
                url=frame.url,
                etag=frame.etag,
                sha256=digest.hexdigest(),
            )
        Path(stream.name).replace(file)
    with np.load(file, allow_pickle=False) as z:
        if [int(z[k]) for k in ("tic", "sector", "camera", "ccd")] != [i, s, cam, ccd] or z["radec"].tolist() != [
            ra,
            dec,
        ]:
            raise ValueError("Different stamp")
        return {"tic": i, "sector": s, "sha256": str(z["sha256"]), "url": str(z["url"]), "good": int(z["good"].sum())}


def collect(root, jobs):
    lock = json.loads((HERE / "exterior.lock.json").read_bytes())
    records = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        future = {pool.submit(extract, root, entry): entry for entry in tasks(root, lock)}
        for f in concurrent.futures.as_completed(future):
            i, s = future[f][:2]
            try:
                entry = f.result()
            except (OSError, ValueError, RuntimeError) as err:
                entry = {"tic": i, "sector": s, "failure": str(err).split(" for url")[0][:160]}
            records.append(entry)
            sys.stdout.write(f"{len(records)}/{len(future)} {i} S{s} {entry.get('failure', entry.get('good'))}\n")
            sys.stdout.flush()
    records.sort(key=lambda t: (t["tic"], t["sector"]))
    (root / "exterior" / "cubes" / "log.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=4)
    a = p.parse_args()
    collect(a.root, a.jobs)
