"""Reproduce the exact image stamp in the discovery pass and cache compact light curves."""

import hashlib
from functools import lru_cache

import numpy as np

from competition.planet.search import cube, image_search, tess


@lru_cache(maxsize=6)
def frame(cache, sector, camera, ccd):
    with tess.session() as client:
        return cube.open_cube(sector, camera, ccd, session=client, cache=cache)


def fingerprint(raw):
    digest = hashlib.sha256()
    for key in sorted(raw):
        digest.update(key.encode())
        digest.update(np.asarray(raw[key], dtype="<f8").tobytes())
    return digest.hexdigest()


def read(meta, cache, *, offline=False, client=None):
    target = cache / f"curve-{meta['tic']}-{meta['sha256']}.npz"
    if target.exists():
        with np.load(target, allow_pickle=False) as data:
            sample = {k: data[k] for k in data if k not in ("hash", "stamp")}
            if str(data["hash"]) != fingerprint(sample) or str(data["stamp"]) != meta["sha256"]:
                raise ValueError(f"Cached stamp data changed for {meta['name']}")
            return sample
    if offline:
        raise FileNotFoundError(target)
    detector = frame(cache / "frames", meta["sector"], meta["camera"], meta["ccd"])
    observed, raw = image_search.photometry(detector, meta["ra_obj"], meta["dec_obj"], meta["tic"], client)
    if any(observed[k] != meta[k] for k in ("etag", "name", "sha256", "n")):
        raise ValueError(f"Image version or extraction changed for {meta['name']}")
    cache.mkdir(exist_ok=True, parents=True)
    np.savez(target, hash=fingerprint(raw), stamp=meta["sha256"], **raw)
    return raw
