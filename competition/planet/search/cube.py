"""Read exact byte ranges from public SPOC TESSCut cubes and measure small apertures."""

import hashlib
import io
import json
import re
import tempfile
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import requests
from astropy.constants import c
from astropy.coordinates import get_body_barycentric
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS

ROOT = "https://stpubdata.s3.amazonaws.com/tess/public/mast"
BLOCK = 2880
HEADER = 2 * BLOCK
POSITION = 32 * BLOCK
MAX_RANGE = 32 * 1024**2
BRIGHT_PIXEL = 70_000.0


def _session(session):
    return requests.Session() if session is None else nullcontext(session)


def _range(session, url, start, size, *, cache=None, etag=None):
    """Reject ignored ranges, truncation and mixed versions before interpreting pixels."""
    if start < 0 or not 0 < size <= MAX_RANGE:
        raise ValueError("Invalid cube byte range")
    key = f"{url}#{start}+{size}"
    if cache is not None:
        path = Path(cache) / (hashlib.sha256(key.encode()).hexdigest() + ".range")
        if path.exists():
            with path.open("rb") as stream:
                meta = json.loads(stream.readline())
                data = stream.read()
            if (
                meta["key"] != key
                or len(data) != size
                or meta["sha256"] != hashlib.sha256(data).hexdigest()
                or (etag and meta["etag"] != etag)
            ):
                raise ValueError("Stale or corrupt cube cache")
            return data, meta["total"], meta["etag"]
    end = start + size - 1
    headers = {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
    if etag:
        headers["If-Match"] = etag
    with session.get(url, headers=headers, stream=True, timeout=(10, 60)) as response:
        response.raise_for_status()
        interval = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
        version = response.headers.get("ETag")
        if (
            response.status_code != 206
            or not interval
            or (int(interval[1]), int(interval[2])) != (start, end)
            or int(interval[3]) <= end
            or int(response.headers.get("Content-Length", 0)) != size
            or not version
            or (etag and version != etag)
        ):
            raise ValueError("Incorrect cube range or object version")
        data = response.content
        if len(data) != size:
            raise ValueError("Truncated cube response")
        total = int(interval[3])
    if cache is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = {"key": key, "total": total, "etag": version, "sha256": hashlib.sha256(data).hexdigest()}
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            stream.write(json.dumps(meta).encode() + b"\n" + data)
        Path(stream.name).replace(path)
    return data, total, version


def _block(size):
    return ((size + BLOCK - 1) // BLOCK) * BLOCK


def _parse_image(raw, sector, camera, ccd):
    stream = io.BytesIO(raw)
    primary = fits.Header.fromfile(stream)
    image = fits.Header.fromfile(stream)
    actual = primary["SECTOR"], primary["CAMERA"], primary["CCD"]
    shape = image["NAXIS2"], image["NAXIS4"], image["NAXIS3"]
    if (
        actual != (sector, camera, ccd)
        or primary["NAXIS"] != 0
        or image["XTENSION"] != "IMAGE"
        or (image["NAXIS"], image["NAXIS1"], image["BITPIX"]) != (4, 2, -32)
        or shape[1:] != (2078, 2136)
        or shape[0] <= 0
        or stream.tell() != HEADER
    ):
        raise ValueError("Unexpected SPOC cube identity or dimensions")
    return shape, HEADER + _block(8 * shape[0] * shape[1] * shape[2])


def _table(raw, nt, *, partial):
    stream = io.BytesIO(raw)
    header = fits.Header.fromfile(stream)
    size = header["NAXIS1"]
    if header["XTENSION"] != "BINTABLE" or header["NAXIS2"] != nt or size <= 0:
        raise ValueError("Unexpected SPOC cadence metadata")
    if partial:
        count = min(nt, (len(raw) - stream.tell()) // size)
        header["NAXIS2"] = count
        raw = header.tostring().encode("ascii") + stream.read(count * size)
    elif len(raw) != stream.tell() + _block(nt * size):
        raise ValueError("Unexpected SPOC table size")
    return fits.BinTableHDU.fromstring(raw).data


def _wcs(table, index):
    header = fits.Header()
    for key in table.names[table.names.index("RADESYS") : table.names.index("WCSNAMEP")]:
        # A table can span different SIP orders. Ignore only terms above the active order.
        term = re.fullmatch(r"(AP?|BP?)_(\d+)_(\d+)", key)
        if term and int(term[2]) + int(term[3]) > table[term[1] + "_ORDER"][index]:
            continue
        header[key] = table[key][index]
    wcs = WCS(header, naxis=2)
    if not wcs.is_celestial or wcs.sip is None:
        raise ValueError("Missing celestial SIP solution")
    return wcs


def _unit(ra, dec):
    a, d = np.deg2rad(ra), np.deg2rad(dec)
    return np.array([np.cos(a) * np.cos(d), np.sin(a) * np.cos(d), np.sin(d)])


def _earth_days(spacecraft_time):
    """Sample the built-in Earth ephemeris every six hours, then interpolate in light days."""
    lo, hi = np.nanmin(spacecraft_time), np.nanmax(spacecraft_time)
    grid = np.linspace(lo, hi, max(2, 1 + int(np.ceil((hi - lo) * 4))))
    times = Time(2457000, grid, format="jd", scale="tdb")
    earth = get_body_barycentric("earth", times, ephemeris="builtin")
    xyz = earth.xyz.to_value("km") / (c.to_value("km/s") * 86400)
    return np.column_stack([np.interp(spacecraft_time, grid, coord) for coord in xyz])


@dataclass
class Pointing:
    sector: int
    camera: int
    ccd: int
    url: str
    etag: str
    shape: tuple[int, int, int]
    wcs: WCS
    pointing_quality: int = field(default=0, kw_only=True)

    @property
    def center(self):
        return tuple(self.wcs.wcs.crval)

    def project(self, ra, dec):
        """Return zero-based x and y in the full calibrated detector, including collateral pixels."""
        x, y = self.wcs.all_world2pix(ra, dec, 0, quiet=True)
        return (float(x), float(y)) if np.ndim(x) == 0 else (x, y)

    def inside(self, x, y, half=3):
        """Require the full square stamp to lie in the 2048 by 2048 science area."""
        if not isinstance(half, int) or half < 0:
            raise ValueError("Use a nonnegative integer stamp margin")
        x, y = np.rint(x), np.rint(y)
        return (x >= 44 + half) & (x < 2092 - half) & (y >= half) & (y < 2048 - half)


@dataclass
class Stamp:
    flux: np.ndarray
    error: np.ndarray
    x0: int
    y0: int
    etag: str


def _measure(stamp, x, y, good, radii, recenter):
    """Keep aperture geometry fixed across cadences and record potential motion and sky signals."""
    data, sigma = stamp.flux, stamp.error
    radii = np.asarray(radii, dtype="f8")
    if data.shape != sigma.shape or data.ndim != 3 or len(data) != len(good):
        raise ValueError("Inconsistent cube stamp dimensions")
    if radii.ndim != 1 or not radii.size or not np.all(np.isfinite(radii) & (radii > 0)):
        raise ValueError("Use finite, positive aperture radii")
    nt, height, width = data.shape
    yy, xx = np.mgrid[stamp.y0 : stamp.y0 + height, stamp.x0 : stamp.x0 + width]
    distance = np.hypot(xx - x, yy - y)
    sample = np.flatnonzero(good)
    if not len(sample):
        raise ValueError("No usable cadences")
    image = np.median(data[sample[:: max(1, len(sample) // 101)]], axis=0)
    if recenter:
        # A single bounded adjustment avoids chasing a neighboring peak frame by frame.
        core = np.where(distance <= 1.8, np.maximum(image - np.median(image), 0), 0)
        if core.sum() > 0:
            dx = np.sum(core * (xx - x)) / core.sum()
            dy = np.sum(core * (yy - y)) / core.sum()
            if np.hypot(dx, dy) <= 0.5:
                x, y = x + dx, y + dy
                distance = np.hypot(xx - x, yy - y)
    margin = min(x - stamp.x0, y - stamp.y0, stamp.x0 + width - 1 - x, stamp.y0 + height - 1 - y)
    if not np.isfinite(margin) or margin + 0.5 < np.max(radii):
        raise ValueError("Aperture does not fit in the requested cutout")
    weights = np.clip(radii[:, None, None] + 0.5 - distance, 0, 1)
    aperture = weights.max(axis=0) > 0
    sky = ~aperture & np.isfinite(image)
    if sky.sum() < 4:
        raise ValueError("Insufficient background pixels. Use a larger cutout.")
    # Exclude persistent bright neighbors from the fixed background mask.
    level = np.median(image[sky])
    mad = np.median(np.abs(image[sky] - level))
    clean = sky & (image <= level + 5 * mad)
    if clean.sum() >= 4:
        sky = clean
    background = np.median(data[:, sky], axis=1)
    variance = (np.pi / 2) * np.median(sigma[:, sky] ** 2, axis=1) / sky.sum()
    pixels = data[:, aperture] - background[:, None]
    errors = sigma[:, aperture]
    w = weights[:, aperture]
    fluxes = np.einsum("ri,ti->rt", w, pixels)
    total_var = np.einsum("ri,ti->rt", w**2, errors**2) + w.sum(axis=1)[:, None] ** 2 * variance
    positive = np.maximum(pixels, 0) * w[-1]
    norm = positive.sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        cx = np.einsum("ti,i->t", positive, xx[aperture]) / norm
        cy = np.einsum("ti,i->t", positive, yy[aperture]) / norm
    saturated = bool(np.any(image >= BRIGHT_PIXEL))
    valid = (
        good
        & np.all(np.isfinite(fluxes) & np.isfinite(total_var) & (total_var > 0), axis=0)
        & np.all(errors > 0, axis=1)
        & np.isfinite(cx + cy)
        & ~np.any(data >= BRIGHT_PIXEL, axis=(1, 2))
    )
    motion = np.full(nt, np.nan)
    if np.any(valid):
        motion = np.hypot(cx - np.median(cx[valid]), cy - np.median(cy[valid]))
        valid &= motion < 0.65
    if saturated:
        valid[:] = False
    return {
        "x": float(x),
        "y": float(y),
        "fluxes": fluxes,
        "flux": fluxes[-1],
        "error": np.sqrt(total_var[-1]),
        "radii": radii,
        "background": background,
        "sky_pixels": int(sky.sum()),
        "centroid_x": cx,
        "centroid_y": cy,
        "motion": motion,
        "saturated": saturated,
        "good": valid,
        "coverage": float(valid.mean()),
    }


@dataclass
class Cube(Pointing):
    time: np.ndarray
    quality: np.ndarray
    good: np.ndarray
    reference: tuple[float, float]
    earth: np.ndarray

    def time_at(self, ra, dec):
        """Keep the supplied spacecraft correction and add the Earth-projected angular difference."""
        delta = _unit(ra, dec) - _unit(*self.reference)
        return self.time + np.sum(self.earth * delta, axis=1)

    def cutout(self, x, y, *, half=3, session=None):
        if not self.inside(x, y, half):
            raise ValueError("Cutout touches non-science pixels")
        nt, _, nx = self.shape
        side = 2 * half + 1
        if side > 31:
            raise ValueError("Use a cutout no larger than 31 by 31")
        x0, y0 = round(x) - half, round(y) - half
        data = np.empty((nt, side, side, 2), dtype="f4")
        with _session(session) as client:
            for row in range(side):
                offset = HEADER + ((y0 + row) * nx + x0) * nt * 8
                raw, _, _ = _range(client, self.url, offset, side * nt * 8, etag=self.etag)
                data[:, row] = np.frombuffer(raw, dtype=">f4").reshape(side, nt, 2).transpose(1, 0, 2)
        return Stamp(data[..., 0], data[..., 1], x0, y0, self.etag)

    def extract(self, ra, dec, *, half=3, radii=(1.5, 2.1), recenter=False, session=None):
        x, y = self.project(ra, dec)
        stamp = self.cutout(x, y, half=half, session=session)
        return self.photometry(stamp, x, y, radii=radii, recenter=recenter, target=(ra, dec))

    def photometry(self, stamp, x, y, *, radii=(1.5, 2.1), recenter=False, target=None):
        """Measure another aperture on a retained cutout, with optional subpixel adjustment."""
        if stamp.etag != self.etag or len(stamp.flux) != len(self.time):
            raise ValueError("Stamp belongs to another cube")
        ra, dec = target if target is not None else self.wcs.all_pix2world([[x, y]], 0)[0]
        result = _measure(stamp, x, y, self.good, radii, recenter)
        result.update(time=self.time_at(ra, dec), quality=self.quality, etag=self.etag)
        return result


def _pointing_rows(client, url, version, offset, raw, first, cache):
    """Probe two further windows when all initial cadences are flagged."""
    stream = io.BytesIO(raw)
    header = fits.Header.fromfile(stream)
    nt, row = header["NAXIS2"], header["NAXIS1"]
    count = min(nt, 48)
    fallback = None
    for window in (0, 1, 2):
        if window == 0:
            table = first
        else:
            start = min(nt - count, window * nt // 3)
            pos = offset + stream.tell() + start * row
            data, _, _ = _range(client, url, pos, count * row, cache=cache, etag=version)
            header["NAXIS2"] = count
            table = fits.BinTableHDU.fromstring(header.tostring().encode("ascii") + data).data
        celestial = table["CTYPE1"] == "RA---TAN-SIP"
        if np.any(celestial & (table["DQUALITY"] == 0)):
            return table, 0
        if np.any(celestial & (table["DQUALITY"] == 2048)):
            fallback = table
    if fallback is not None:
        # A detector behind scattered light can still have a valid pointing. Never use
        # these rows for photometry. open_cube unconditionally requires DQUALITY == 0.
        return fallback, 2048
    raise ValueError("No usable WCS in the sampled pointing windows")


def _read(sector, camera, ccd, session, cache, partial):
    if sector < 1 or camera not in range(1, 5) or ccd not in range(1, 5):
        raise ValueError("Invalid TESS detector")
    url = f"{ROOT}/tess-s{sector:04d}-{camera}-{ccd}-cube.fits"
    with _session(session) as client:
        raw, total, version = _range(client, url, 0, HEADER, cache=cache)
        shape, offset = _parse_image(raw, sector, camera, ccd)
        length = min(POSITION, total - offset) if partial else total - offset
        raw, _, _ = _range(client, url, offset, length, cache=cache, etag=version)
        table = _table(raw, shape[0], partial=partial)
        required_quality = 0
        if partial:
            table, required_quality = _pointing_rows(client, url, version, offset, raw, table, cache)
    quality = np.array(table["DQUALITY"], dtype=np.int32)
    time = (table["TSTART"] + table["TSTOP"]) / 2
    good = (
        (quality == required_quality)
        & np.isfinite(time)
        & (table["TSTOP"] > table["TSTART"])
        & np.isfinite(table["BARYCORR"])
        & (table["CTYPE1"] == "RA---TAN-SIP")
    )
    valid = np.flatnonzero(good)
    if not len(valid):
        raise ValueError("No quality-zero frame with usable WCS")
    i = valid[len(valid) // 2]
    if (
        table["BJDREFI"][i] != 2457000
        or table["BJDREFF"][i] != 0
        or table["TIMESYS"][i] != "TDB"
        or table["TIMEREF"][i] != "SOLARSYSTEM"
        or table["TIMEUNIT"][i] != "d"
        or table["BUNIT"][i] != "electrons/s"
        or np.any(np.diff(time[good]) <= 0)
    ):
        raise ValueError("Unsupported time or flux convention")
    wcs = _wcs(table, i)
    fields = (sector, camera, ccd, url, version, shape, wcs)
    if partial:
        return Pointing(*fields, pointing_quality=required_quality)
    reference = tuple(wcs.all_pix2world([[table["BTC_PIX1"][i], table["BTC_PIX2"][i]]], 1)[0])
    earth = _earth_days(np.where(good, time - table["BARYCORR"], np.nan))
    return Cube(*fields, time, quality, good, reference, earth)


def get_pointing(sector, camera, ccd, *, session=None, cache=None) -> Pointing:
    """Use only the first few cadences to place preselected targets on a detector."""
    return _read(sector, camera, ccd, session, cache, True)


def open_cube(sector, camera, ccd, *, session=None, cache=None) -> Cube:
    """Read shared cadence metadata once per detector. Pixels stay remote until a cutout."""
    return _read(sector, camera, ccd, session, cache, False)
