"""Fetch one TESS SPOC two-minute target pixel file and localize the missing light."""

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

from .pixels_gaia import neighbors
from .pixels_measure import localize, measure_events
from .tess import session

_BUCKET = "https://stpubdata.s3.amazonaws.com"


def _folder(tic, sector):
    digits = f"{tic:016d}"
    return f"tess/public/tid/s{sector:04d}/" + "".join(f"{digits[i : i + 4]}/" for i in range(0, 16, 4))


def _download(tic, sector, cache):
    name = rf"tess\d{{13}}-s{sector:04d}-{tic:016d}-\d{{4}}-[as]_tp\.fits"
    cache.mkdir(parents=True, exist_ok=True)
    matches = [f for f in cache.glob(f"*-s{sector:04d}-{tic:016d}-*_tp.fits") if re.fullmatch(name, f.name)]
    if not matches:
        folder = _folder(tic, sector)
        client = session()
        response = client.get(_BUCKET + "/", params={"list-type": 2, "prefix": folder}, timeout=30)
        response.raise_for_status()
        listing = ElementTree.fromstring(response.content)
        files = [
            item for item in listing.findall("{*}Contents") if re.fullmatch(folder + name, item.findtext("{*}Key", ""))
        ]
        if len(files) != 1 or listing.findtext("{*}IsTruncated") != "false":
            raise ValueError(f"TIC {tic} sector {sector} needs exactly one two-minute SPOC TPF, found {len(files)}.")
        key = files[0].findtext("{*}Key")
        size = int(files[0].findtext("{*}Size"))
        destination = cache / Path(key).name
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            partial = Path(tmp) / "data.fits"
            with client.get(f"{_BUCKET}/{key}", stream=True, timeout=90) as raw:
                raw.raise_for_status()
                with partial.open("wb") as stream:
                    for part in raw.iter_content(chunk_size=1024**2):
                        stream.write(part)
            if partial.stat().st_size != size:
                raise OSError("Truncated TPF download.")
            partial.replace(destination)
        return destination
    if len(matches) != 1:
        raise ValueError("Multiple cached TPF versions. Select one with tpf=.")
    return matches[0]


def _read(hdus, tic, sector, period, epoch, duration):
    header = hdus["PIXELS"].header
    if (header["TICID"], hdus[0].header["SECTOR"]) != (tic, sector):
        raise ValueError("The FITS file has a different TIC or sector.")
    if (
        header["BJDREFI"] != 2457000
        or header.get("BJDREFF", 0) != 0
        or header["TIMEUNIT"] != "d"
        or header["TIMESYS"] != "TDB"
        or abs(86400 * header["TIMEDEL"] - 120) > 2
    ):
        raise ValueError("Expected SPOC two-minute target pixels with TIME in BTJD days.")
    data = hdus["PIXELS"].data
    mask = hdus["APERTURE"].data
    wcs = WCS(hdus["APERTURE"].header).celestial
    target = np.array(wcs.world_to_pixel_values(header["RA_OBJ"], header["DEC_OBJ"]), dtype=float)
    if not np.all(np.isfinite(target) & (target >= -0.5) & (target <= np.array(mask.shape[::-1]) - 0.5)):
        raise ValueError("Target falls outside TPF stamp.")
    optimal = (mask & 2) != 0
    finite = np.isfinite(data["FLUX"]) & np.isfinite(data["FLUX_ERR"]) & (data["FLUX_ERR"] > 0)
    usable = (data["QUALITY"] == 0) & np.isfinite(data["TIME"]) & finite[:, optimal].all(axis=1)
    valid = ((mask & 1) != 0) & finite[usable].all(axis=0)
    time = data["TIME"][usable].astype(float)
    flux = data["FLUX"][usable].astype(float)
    error = data["FLUX_ERR"][usable].astype(float)
    events, expected = measure_events(time, flux, error, period, epoch, duration, header["TIMEDEL"])
    result = localize(events, expected, target, optimal, valid)
    result.update(
        n_cadences=len(data),
        n_good=len(time),
        crowdsap=header.get("CROWDSAP"),
        target_radec=[float(header["RA_OBJ"]), float(header["DEC_OBJ"])],
        tangent_arcsec_per_pixel=(wcs.pixel_scale_matrix * 3600).tolist(),
        camera=hdus[0].header["CAMERA"],
        ccd=hdus[0].header["CCD"],
        offset_arcsec=None,
    )
    if result["source_px"] is not None:
        aim = wcs.pixel_to_world(*target)
        found = wcs.pixel_to_world(*result["source_px"])
        east, north = aim.spherical_offsets_to(found)
        result.update(
            offset_arcsec=float(aim.separation(found).arcsec),
            east_arcsec=float(east.arcsec),
            north_arcsec=float(north.arcsec),
            source_radec=[float(found.ra.deg), float(found.dec.deg)],
        )
    return result, wcs, float(np.median(time)) if len(time) else None


def vet_pixels(tic, sector, period, epoch, duration, cache, *, tpf=None, gaia=False):
    """Return a JSON-ready spatial screen for a fixed ephemeris in BTJD days. Raise on input or archive errors."""
    if not (0 < tic < 10**16 and 0 < sector < 10000 and int(tic) == tic and int(sector) == sector):
        raise ValueError("Expected a positive TIC and a sector number.")
    tic, sector = int(tic), int(sector)
    period, epoch, duration = map(float, (period, epoch, duration))
    if not (0 < duration <= period / 4 and period >= 0.02 and abs(epoch) < 1e5 and np.isfinite(period)):
        raise ValueError("Supply finite period >= 0.02 day, BTJD epoch and positive duration <= P/4 (days).")
    path = Path(tpf) if tpf else _download(tic, sector, Path(cache))
    with fits.open(path) as hdus:
        result, wcs, midtime = _read(hdus, tic, sector, period, epoch, duration)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    result.update(
        tic=tic, sector=sector, period=period, epoch=epoch, duration=duration, file=path.name, sha256=digest, gaia=None
    )
    if tpf is None:
        result["url"] = f"{_BUCKET}/{_folder(tic, sector)}{path.name}"
    if gaia and midtime is not None:
        result["gaia"] = neighbors(wcs, midtime, result, Path(cache))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tic", type=int)
    parser.add_argument("sector", type=int)
    parser.add_argument("period", type=float, help="Days")
    parser.add_argument("epoch", type=float, help="BTJD, BJD(TDB) minus 2457000")
    parser.add_argument("duration", type=float, help="Full dip duration in days")
    parser.add_argument("--cache", required=True, type=Path, help="Cache directory outside the checkout")
    parser.add_argument("--tpf", type=Path, help="Use a local target pixel FITS instead of downloading")
    parser.add_argument("--gaia", action="store_true", help="Include a Gaia DR3 cone search at the target position")
    args = parser.parse_args()
    json.dump(vet_pixels(**vars(args)), sys.stdout, allow_nan=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
