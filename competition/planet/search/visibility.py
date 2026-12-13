"""An offline, geometric observing-window calculator for a testable repeat prediction.

Use zenith dot products in the terrestrial frame. Angles are geometric, without refraction.
The Sun's geocentric approximation has parallax below 0.003 degrees. The grid is a
planning aid. Check a current site ephemeris and local horizon before observing.
"""

import hashlib
import struct
import zipfile

import numpy as np
from astropy import units as u
from astropy.coordinates import ITRS, SkyCoord, get_body, get_sun
from astropy.time import Time
from astropy.utils import iers

LAND_URL = "https://naturalearth.s3.amazonaws.com/110m_physical/ne_110m_land.zip"
LAND_SHA = "1926c621afd6ac67c3f36639bb1236134a48d82226dc675d3e3df53d02d2a3de"
HALF_WINDOW = 105
STEP = 15


def coasts(path):
    """Read just the polygon rings of the pinned public-domain Natural Earth 1:110m land file."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != LAND_SHA:
        raise ValueError(f"Check Natural Earth file from {LAND_URL}")
    with zipfile.ZipFile(path) as archive:
        data = archive.read("ne_110m_land.shp")
    rings = []
    pos = 100
    while pos < len(data):
        size = struct.unpack_from(">I", data, pos + 4)[0] * 2
        pos += 8
        parts, points = struct.unpack_from("<ii", data, pos + 36)
        if struct.unpack_from("<i", data, pos)[0] != 5 or size != 44 + 4 * parts + 16 * points:
            raise ValueError("Check polygon layout")
        start = np.frombuffer(data, "<i4", parts, pos + 44).tolist() + [points]
        pairs = np.frombuffer(data, "<f8", points * 2, pos + 44 + 4 * parts).reshape(-1, 2)
        for a, b in zip(start[:-1], start[1:], strict=True):
            rings.append(np.round(pairs[a:b], 2).ravel().tolist())
        pos += size
    return rings


def direction(source, frame):
    vectors = source.transform_to(frame).cartesian.xyz.value
    return np.moveaxis(vectors / np.linalg.norm(vectors, axis=0), 0, -1)


def geometry(lock, windows):
    """Store Earth-fixed unit vectors, sufficient for all terrestrial locations."""
    star = SkyCoord(lock["ra"], lock["dec"], unit="deg")
    mid = Time([x["utc"][:-1] for x in windows], format="isot", scale="utc")
    minutes = np.arange(-HALF_WINDOW, HALF_WINDOW + 1, STEP)
    with iers.conf.set_temp("auto_download", False), iers.conf.set_temp("auto_max_age", None):
        frame = ITRS(obstime=mid[:, None] + minutes * u.min)
        target = direction(star, frame)
        sun = direction(get_sun(frame.obstime), frame)
        moon = direction(get_body("moon", mid), ITRS(obstime=mid))
    out = []
    for a, s, m in zip(target, sun, moon, strict=True):
        j = len(minutes) // 2
        # The distant-Sun approximation to the reflected fraction at geocenter.
        out.append(
            {
                "rays": np.round(np.hstack((a, s)), 7).tolist(),
                "moonAngle": round(float(np.rad2deg(np.arccos(m @ a[j]))), 1),
                "illumination": round(float(50 * (1 - m @ s[j])), 1),
            }
        )
    return out


def plan(root, lock, windows):
    return {
        "minutes": HALF_WINDOW,
        "events": geometry(lock, windows),
        "rings": coasts(root / "display/ne_110m_land.zip"),
    }
