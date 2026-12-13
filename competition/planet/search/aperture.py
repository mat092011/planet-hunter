"""Independent fixed-aperture measurement directly on the SPOC full-frame images."""

import hashlib
from pathlib import Path

import numpy as np

from competition.planet.search import cube, pixels_cube, replay_cube


def remeasure(metadata, client, cache):
    """Use three apertures on one 11x11 image sequence, without a catalog flux scale."""
    sector, cam, ccd = [int(metadata[k]) for k in ("sector", "camera", "ccd")]
    position = (metadata["ra_obj"], metadata["dec_obj"])
    cache = Path(cache)
    frame = cube.open_cube(sector, cam, ccd, session=client, cache=cache / "frames")
    x, y = frame.project(*position)
    stamp = pixels_cube.load(frame, x, y, client, cache)
    radii = (1.35, 2.1, 2.85)
    values = frame.photometry(stamp, x, y, radii=radii, target=position)
    keep = values["good"] & np.all(values["fluxes"] > 0, axis=0)
    if keep.sum() < 100 or values["saturated"]:
        raise ValueError(f"Unusable or saturated stamp S{sector}")
    small, main, large = values["fluxes"][:, keep]
    raw = {
        "time": values["time"][keep],
        "flux": main,
        "small": small,
        "large": large,
        "sap": main,
        "err": values["error"][keep],
        "x": values["centroid_x"][keep],
        "y": values["centroid_y"][keep],
        "bg": values["background"][keep],
    }
    sha = hashlib.sha256()
    for data in (stamp.flux, stamp.error):
        sha.update(np.asarray(data, dtype=">f4").tobytes())
    receipt = {
        "tic": metadata["tic"],
        "sector": sector,
        "camera": cam,
        "ccd": ccd,
        "ra_obj": position[0],
        "dec_obj": position[1],
        "name": f"s{sector:04d}-{cam}-{ccd}-x{stamp.x0}-y{stamp.y0}",
        "product": "SPOC cube",
        "n": int(keep.sum()),
        "total": len(keep),
        "sky_pixels": values["sky_pixels"],
        "radii_px": list(radii),
        "electrons_per_s": np.median(values["fluxes"][:, keep], axis=1).tolist(),
        "url": frame.url,
        "etag": frame.etag,
        "sha256": sha.hexdigest(),
        "array_sha256": replay_cube.fingerprint(raw),
    }
    return receipt, raw
