"""Spatial checks for TESS QLP detections using independent photometry of TESScut full-frame pixels."""

import argparse
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from astropy import units as u
from astropy.constants import c
from astropy.coordinates import SkyCoord, get_body_barycentric
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS

from . import qlp, tess
from .pixels_gaia import neighbors
from .pixels_measure import localize, measure_events
from .pixels_stack import combine_pixels

_API = "https://mast.stsci.edu/tesscut/api/v0.1/astrocut"
_SIZE = 11
_RADIUS = 2.25


def _check_clock(header):
    if (
        header["BJDREFI"] != 2457000
        or header.get("BJDREFF", 0) != 0
        or header["TIMESYS"] != "TDB"
        or header["TIMEUNIT"] != "d"
        or header["TIMEREF"] != "SOLARSYSTEM"
    ):
        raise ValueError("Both time series must use barycentric TDB days from JD 2457000.")


def _qlp_clock(tic, sector, cache, ra, dec):
    name = qlp.pattern(sector).format(tic=tic)
    path = cache / name
    url = qlp.location(name)
    if not path.exists():
        with tess.session() as client:
            response = client.get(url, timeout=45)
            response.raise_for_status()
            path.write_bytes(response.content)
    with fits.open(path) as hdus:
        h = hdus[0].header
        _check_clock(hdus[1].header)
        if int(h["TICID"]) != tic or int(h["SECTOR"]) != sector:
            raise ValueError("QLP TIC or sector mismatch.")
        time = hdus[1].data["TIME"].astype(float)
        time = time[np.isfinite(time)]
        if len(time) < 2 or np.any(np.diff(time) <= 0):
            raise ValueError("Invalid QLP cadence times.")
        j2000 = SkyCoord(h["RA_OBJ"], h["DEC_OBJ"], unit="deg")
        year = Time(np.median(time) + 2457000, format="jd", scale="tdb").jyear
        pm = np.array([h.get(axis) for axis in ("PMRA", "PMDEC")], dtype=float)
        motion_known = bool(np.all(np.isfinite(pm)))
        east, north = np.where(np.isfinite(pm), pm, 0) * (year - 2000)
        aim = j2000.spherical_offsets_by(east * u.mas, north * u.mas)
        if ra is not None or dec is not None:
            if ra is None or dec is None or not np.isfinite([ra, dec]).all():
                raise ValueError("Supply both coordinates in degrees.")
            check = SkyCoord(ra, dec, unit="deg")
            if min(check.separation(obj).arcsec for obj in (j2000, aim)) > 2:
                raise ValueError("Input coordinates differ from the QLP target by over two arcseconds.")
        meta = {
            "name": name,
            "url": url,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "camera": int(h["CAMERA"]),
            "ccd": int(h["CCD"]),
            "cadence": float(hdus[1].header["TIMEDEL"]),
            "motion_known": motion_known,
        }
    return aim, time, meta


def _read_archive(path):
    with ZipFile(path) as archive:
        files = [item for item in archive.infolist() if item.filename.endswith("_astrocut.fits")]
        if len(files) != 1 or files[0].file_size > 128 * 1024**2:
            raise ValueError("Expected one TESScut stamp under 128 MiB. Check the sector and pointing.")
        return archive.read(files[0]), files[0].filename


def _download(path, sector, aim):
    if path.exists():
        return _read_archive(path)
    params = {
        "ra": f"{aim.ra.deg:.8f}",
        "dec": f"{aim.dec.deg:.8f}",
        "sector": sector,
        "x": _SIZE,
        "y": _SIZE,
        "units": "px",
    }
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        partial = Path(tmp) / "ffi.zip"
        with tess.session() as client, client.get(_API, params=params, timeout=(15, 120), stream=True) as response:
            response.raise_for_status()
            with partial.open("wb") as stream:
                for chunk in response.iter_content(chunk_size=1024**2):
                    stream.write(chunk)
        data = _read_archive(partial)
        partial.replace(path)
        return data


def _alignment(time, correction, qlp_time, aim):
    """Match QLP exposure times to an approximate target-specific barycentric clock."""
    # The archived FFI correction points to the CCD center. Earth's center approximates the spacecraft.
    raw = time - correction
    if not len(raw) or np.any(np.diff(raw) <= 0) or not np.isfinite(raw).all() or np.ptp(raw) > 100:
        raise ValueError("No ordered FFI exposures with valid timestamps.")
    grid = np.arange(raw[0] - 0.2, raw[-1] + 0.4, 0.2)
    earth = get_body_barycentric("earth", Time(grid + 2457000, format="jd", scale="tdb"), ephemeris="builtin")
    delay = (np.einsum("i,ij->j", aim.cartesian.xyz, earth.xyz) / c).to_value(u.day)
    approx = raw + np.interp(raw, grid, delay)
    index = np.searchsorted((qlp_time[1:] + qlp_time[:-1]) / 2, approx)
    delta = 86400 * (approx - qlp_time[index])
    matched = np.abs(delta) < 10
    if matched.mean() < 0.95 or np.any(np.diff(index[matched]) <= 0):
        raise ValueError("Insufficient unique QLP exposure matches within ten seconds of the Earth approximation.")
    btjd = qlp_time[index[matched]]
    return (
        matched,
        btjd,
        {
            "matched": len(btjd),
            "off_clock": int((~matched).sum()),
            "max_residual_s": float(np.abs(delta[matched]).max()),
            "max_ffi_shift_s": float(np.abs(btjd - time[matched]).max() * 86400),
        },
    )


def _background(flux, error, valid, distance):
    """Select a fixed set of faint exterior pixels and remove a common sky at each exposure."""
    annulus = np.where(valid & (distance >= 3.5))
    sky = flux[:, annulus[0], annulus[1]]
    which = np.argsort(np.median(sky, axis=0))[: int(sky.shape[1] * 0.6)]
    if len(which) < 16:
        raise ValueError("Too few exterior pixels to estimate local sky.")
    sky_level = np.median(sky[:, which], axis=1)
    sky_err = np.median(error[:, annulus[0][which], annulus[1][which]], axis=1)
    # Sky noise is common to the aperture. Use a conservative area for the shared variance.
    correlated = np.pi / 2 * np.count_nonzero(distance <= 2.8) * sky_err**2 / len(which)
    return flux - sky_level[:, None, None], np.sqrt(error**2 + correlated[:, None, None]), len(which)


def _measure(hdus, sector, aim, clock, meta, period, epoch, duration):
    primary = hdus[0].header
    header = hdus["PIXELS"].header
    _check_clock(header)
    if (
        primary["TELESCOP"] != "TESS"
        or primary["SECTOR"] != sector
        or primary["CAMERA"] != meta["camera"]
        or primary["CCD"] != meta["ccd"]
        or primary.get("FFI_TYPE") != "SPOC"
        or primary.get("SIMDATA", False)
    ):
        raise ValueError("Expected real SPOC full-frame images on the QLP detector and sector.")
    if (
        not 0 < meta["cadence"] <= 0.021
        or abs(header["TIMEDEL"] - meta["cadence"]) * 86400 > 1
        or header["TIMEPIXR"] != 0.5
    ):
        raise ValueError("Check QLP cadence and TESScut midpoint convention.")
    stamp = hdus["APERTURE"]
    wcs = WCS(stamp.header).celestial
    target = np.array(wcs.world_to_pixel(aim), dtype=float)
    if stamp.data.shape != (_SIZE, _SIZE) or not np.all(np.abs(target - (_SIZE - 1) / 2) <= 1.5):
        raise ValueError("Cutout center does not match the propagated QLP position.")
    data = hdus["PIXELS"].data
    keep = np.flatnonzero((data["QUALITY"] == 0) & np.isfinite(data["TIME"]) & np.isfinite(data["TIMECORR"]))
    matched, time, timing = _alignment(data["TIME"][keep], data["TIMECORR"][keep], clock, aim)
    flux = data["FLUX"][keep[matched]].astype(float)
    err = data["FLUX_ERR"][keep[matched]].astype(float)
    y, x = np.indices(stamp.data.shape)
    distance = np.hypot(x - target[0], y - target[1])
    aperture = distance <= _RADIUS
    finite = np.isfinite(flux) & np.isfinite(err) & (err > 0)
    usable = finite[:, aperture].all(axis=1)
    if usable.sum() < 100:
        raise ValueError("Fewer than 100 usable FFI cadences.")
    valid = (stamp.data != 0) & finite[usable].all(axis=0)
    time = time[usable]
    flux, err, sky_count = _background(flux[usable], err[usable], valid, distance)
    events, expected = measure_events(time, flux, err, period, epoch, duration, meta["cadence"])
    report = localize(events, expected, target, aperture, valid)
    report["fixed_mask"] = report.pop("optimal_mask")
    if "spoc" in report["apertures"]:
        report["apertures"]["fixed"] = report["apertures"].pop("spoc")
    report.update(
        n_cadences=len(data),
        n_good=len(time),
        sky_pixels=sky_count,
        time_check=timing,
        aperture_radius_px=_RADIUS,
        target_radec=[aim.ra.deg, aim.dec.deg],
        tangent_arcsec_per_pixel=(wcs.pixel_scale_matrix * 3600).tolist(),
        center_radec=[primary["RA_OBJ"], primary["DEC_OBJ"]],
        data_release=primary.get("DATA_REL"),
        camera=primary["CAMERA"],
        ccd=primary["CCD"],
        offset_arcsec=None,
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
    return report, wcs, float(np.median(time))


def vet_ffi(tic, sector, period, epoch, duration, cache, *, ra=None, dec=None, gaia=False):
    """Localize a QLP signal in calibrated FFIs at fixed BTJD ephemerides. Optional coordinates verify identity."""
    if not (0 < tic < 10**16 and 0 < sector < 10000 and int(tic) == tic and int(sector) == sector):
        raise ValueError("Expected a positive TIC and a sector number.")
    tic, sector = int(tic), int(sector)
    period, epoch, duration = map(float, (period, epoch, duration))
    if not (0 < duration <= period / 4 and period >= 0.02 and abs(epoch) < 1e5 and np.isfinite(period)):
        raise ValueError("Expected finite period, BTJD epoch and positive duration <= P/4 (days).")
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    aim, clock, meta = _qlp_clock(tic, sector, cache, ra, dec)
    content, name = _download(cache / f"ffi-{tic}-{sector}.zip", sector, aim)
    with fits.open(io.BytesIO(content)) as hdus:
        report, wcs, midtime = _measure(hdus, sector, aim, clock, meta, period, epoch, duration)
    center_ra, center_dec = report["center_radec"]
    url = f"{_API}?ra={center_ra:.8f}&dec={center_dec:.8f}&sector={sector}&x={_SIZE}&y={_SIZE}&units=px"
    report.update(
        tic=tic,
        sector=sector,
        period=period,
        epoch=epoch,
        duration=duration,
        url=url,
        file=name,
        sha256=hashlib.sha256(content).hexdigest(),
        product="TESScut",
        qlp_clock=meta,
        gaia=None,
    )
    if gaia:
        report["gaia"] = neighbors(wcs, midtime, report, cache)
    return report


def vet_ffi_sectors(tic, sectors, period, epoch, duration, cache, *, ra=None, dec=None, gaia=False):
    """Localize one ephemeris in multiple FFI sectors with distinct observing windows."""
    if not sectors or len(set(sectors)) != len(sectors):
        raise ValueError("Supply distinct sector numbers.")
    reports = [vet_ffi(tic, s, period, epoch, duration, cache, ra=ra, dec=dec, gaia=gaia) for s in sorted(sectors)]
    combined = combine_pixels(reports)
    for check in combined.get("sector_checks", []):
        check["fixed_snr"] = check.pop("spoc_snr")
    return {"sectors": reports, "combined": combined}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tic", type=int)
    parser.add_argument("period", type=float, help="Days")
    parser.add_argument("epoch", type=float, help="BTJD")
    parser.add_argument("duration", type=float, help="Days")
    parser.add_argument("--sectors", type=int, nargs="+", required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--ra", type=float)
    parser.add_argument("--dec", type=float)
    parser.add_argument("--gaia", action="store_true")
    json.dump(vet_ffi_sectors(**vars(parser.parse_args())), sys.stdout, allow_nan=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
