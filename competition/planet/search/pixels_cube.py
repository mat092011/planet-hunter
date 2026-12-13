"""Difference image of a prescribed event from public SPOC cube pixels."""

import hashlib
from pathlib import Path

import numpy as np
from astropy.coordinates import SkyCoord

from competition.planet.search import cube, pixels_ffi, pixels_gaia, pixels_measure


def load(frame, x, y, session, cache):
    path = Path(cache) / "stamps" / f"s{frame.sector}-{frame.camera}-{frame.ccd}-{round(x)}-{round(y)}-11.npz"
    if path.exists():
        with np.load(path, allow_pickle=False) as z:
            if str(z["etag"]) != frame.etag:
                raise ValueError("Check cube version")
            return cube.Stamp(z["flux"], z["error"], int(z["x0"]), int(z["y0"]), frame.etag)
    stamp = frame.cutout(x, y, half=5, session=session)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, flux=stamp.flux, error=stamp.error, x0=stamp.x0, y0=stamp.y0, etag=stamp.etag)
    return stamp


def evaluate(meta, fit, session, cache, *, gaia=False):
    sector, cam, ccd = [meta[k] for k in ("sector", "camera", "ccd")]
    radec = [meta["ra_obj"], meta["dec_obj"]]
    frame = cube.open_cube(sector, cam, ccd, session=session, cache=Path(cache) / "frames")
    if meta.get("etag", frame.etag) != frame.etag:
        raise ValueError("Different source release")
    x, y = frame.project(*radec)
    stamp = load(frame, x, y, session, cache)
    target = np.array([x - stamp.x0, y - stamp.y0])
    wcs = frame.wcs.slice((slice(stamp.y0, stamp.y0 + 11), slice(stamp.x0, stamp.x0 + 11)))
    aim = SkyCoord(*radec, unit="deg")
    if np.linalg.norm(np.array(wcs.world_to_pixel(aim)) - target) > 0.05:
        raise ValueError("Check projection")
    time = frame.time_at(*radec)
    yy, xx = np.indices((11, 11))
    radius = 2.25
    distance = np.hypot(xx - target[0], yy - target[1])
    aperture = distance <= radius
    finite = np.isfinite(stamp.flux) & np.isfinite(stamp.error) & (stamp.error > 0)
    usable = frame.good & finite[:, aperture].all(axis=1)
    if usable.sum() < 100:
        raise ValueError("Insufficient coverage")
    valid = finite[usable].all(axis=0)
    flux, err, sky = pixels_ffi._background(
        stamp.flux[usable].astype(float), stamp.error[usable].astype(float), valid, distance
    )
    t = time[usable]
    ephem = {k: fit[k] for k in ("period", "epoch", "duration")}
    events, expected = pixels_measure.measure_events(t, flux, err, **ephem, cadence=float(np.median(np.diff(t))))
    report = pixels_measure.localize(events, expected, target, aperture, valid)
    report["fixed_mask"] = report.pop("optimal_mask")
    if "spoc" in report["apertures"]:
        report["apertures"]["fixed"] = report["apertures"].pop("spoc")
    # Use a local tangent plane even if the global WCS contains a distorted projection.
    coords = [wcs.pixel_to_world(*(target + d)) for d in np.eye(2)]
    tangent = np.array([[a.arcsec for a in aim.spherical_offsets_to(c)] for c in coords]).T
    digest = hashlib.sha256()
    for field in (stamp.flux, stamp.error):
        digest.update(field.astype(">f4").tobytes())
    report.update(
        tic=meta["tic"],
        sector=sector,
        camera=cam,
        ccd=ccd,
        **ephem,
        n_cadences=len(time),
        n_good=len(t),
        sky_pixels=sky,
        aperture_radius_px=radius,
        target_radec=radec,
        tangent_arcsec_per_pixel=tangent.tolist(),
        url=frame.url,
        etag=frame.etag,
        sha256=digest.hexdigest(),
        product="SPOC cube",
        offset_arcsec=None,
        gaia=None,
    )
    if report["source_px"] is not None:
        source = wcs.pixel_to_world(*report["source_px"])
        east, north = aim.spherical_offsets_to(source)
        report.update(
            offset_arcsec=float(aim.separation(source).arcsec),
            east_arcsec=float(east.arcsec),
            north_arcsec=float(north.arcsec),
            source_radec=[float(source.ra.deg), float(source.dec.deg)],
        )
    if gaia:
        report["gaia"] = pixels_gaia.neighbors(wcs, float(np.median(t)), report, Path(cache))
    return report
