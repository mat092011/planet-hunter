"""Reconstruct QLP v01 timestamps in orbits 210–220 from public TICA spacecraft states.

Standalone opt-in check for new observations. See TIMING.md before combining products.
"""

import argparse
import hashlib
import io
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import requests
from astropy.coordinates import SkyCoord
from astropy.io import fits
from scipy.interpolate import CubicHermiteSpline

from competition.planet.search import qlp

DAY = 86400.0
LIGHT_KM_S = 299792.458
CAMERA_SECONDS = {1: 0.0, 3: 0.5, 4: 1.0, 2: 1.5}
# Empirical fingerprint of the v01 clipping point, used only to reject bad matches.
FREEZE_TJD = 4071.5
VERSION = "tica-midpoint-hermite-v1"
HEADER_DIGEST = "12dc3ca4f8c05a7ca377d9486d3b694aa5654cf62ea55b412fb0533e8c1fd34f"
TABLE_DIGEST = "28d2148d8220e3f2185585dd17a05158ef72a3e423e92e390340d090388c06a7"
# Absolute QLP orbit, first, middle and last TICA exposure of each interval.
# Sector 102 contains atypical gaps. ORB_SEG letters are unreliable here.
INTERVALS = {
    95: (
        (197, 1146903, 1148169, 1149435),
        (197, 1149527, 1150880, 1152233),
        (198, 1152324, 1153669, 1155012),
        (198, 1155104, 1156453, 1157802),
    ),
    96: (
        (199, 1157894, 1159281, 1160667),
        (199, 1160759, 1162072, 1163385),
        (200, 1163477, 1164871, 1166265),
        (200, 1166357, 1167671, 1168985),
    ),
    97: (
        (201, 1169076, 1170602, 1172127),
        (201, 1172219, 1173501, 1174782),
        (202, 1174874, 1176386, 1177898),
        (202, 1177989, 1179340, 1180691),
        (203, 1180782, 1182237, 1183692),
        (203, 1183763, 1185297, 1186830),
        (204, 1186922, 1188401, 1189880),
        (204, 1189972, 1191324, 1192676),
    ),
    98: (
        (205, 1192767, 1194303, 1195838),
        (205, 1195929, 1197437, 1198944),
        (206, 1199036, 1200508, 1201979),
        (206, 1202070, 1203550, 1205030),
        (207, 1205121, 1206680, 1208238),
        (207, 1208330, 1209856, 1211382),
        (208, 1211474, 1212949, 1214424),
        (208, 1214516, 1216041, 1217565),
    ),
    99: (
        (209, 1217657, 1219067, 1220477),
        (209, 1220569, 1221193, 1221816),
        (210, 1224959, 1225861, 1226763),
        (210, 1226855, 1228232, 1229609),
    ),
    100: (
        (211, 1229701, 1231153, 1232604),
        (211, 1232671, 1234055, 1235439),
        (212, 1235531, 1236961, 1238391),
        (212, 1238483, 1239803, 1241138),
    ),
    101: (
        (213, 1241230, 1242608, 1243985),
        (213, 1244077, 1245431, 1246785),
        (214, 1246877, 1248237, 1249596),
        (214, 1249688, 1251103, 1252517),
    ),
    102: (
        (215, 1252609, 1253896, 1255182),
        (215, 1255213, 1256550, 1257887),
        (216, 1258100, 1259482, 1260864),
        (216, 1260907, 1262104, 1263306),
    ),
    103: (
        (217, 1263413, 1264897, 1266381),
        (217, 1266473, 1267793, 1269113),
        (218, 1269205, 1270529, 1271853),
        (218, 1272089, 1273441, 1274793),
    ),
    104: (
        (219, 1274885, 1276234, 1277582),
        (219, 1277674, 1279129, 1280583),
        (220, 1280675, 1281972, 1283268),
        (220, 1283360, 1284872, 1286384),
    ),
}

# Some cameras have different coverage at segment boundaries.
ALTERNATES = {1195929: (2, 1), 1202070: (2, 1), 1205121: (2, 1), 1263306: (4, 3)}


def _header_bytes(cache, url, client):
    path = cache / (url.rsplit("/", 1)[-1] + ".head")
    if not path.is_file() and client is not None:
        with client.get(url, stream=True, timeout=(6, 30), headers={"Range": "bytes=0-11519"}) as response:
            if response.status_code != 206 or not response.headers.get("Content-Range", "").startswith(
                "bytes 0-11519/"
            ):
                raise ValueError(f"TICA did not return the requested header range for {url}")
            data = response.content
        if len(data) != 11520 or not data.startswith(b"SIMPLE"):
            raise ValueError(f"Truncated or invalid TICA header for {url}")
        cache.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
    return path.name, path.read_bytes()


def _rows(cache, client):
    digest = hashlib.sha256()
    rows = []
    for sector, intervals in INTERVALS.items():
        for orbit, *cadences in intervals:
            for c in cadences:
                camera, ccd = ALTERNATES.get(c, (1, 1))
                tag = f"cam{camera}-ccd{ccd}"
                number = orbit - intervals[0][0] + 1
                name = f"hlsp_tica_tess_ffi_s{sector:04d}-o{number}-{c:08d}-{tag}_tess_v01_img.fits"
                url = f"https://archive.stsci.edu/hlsps/tica/s{sector:04d}/{tag}/{name}"
                file, raw = _header_bytes(cache, url, client)
                digest.update(file.encode())
                digest.update(raw)
                h = fits.Header.fromstring(raw)
                fields = {
                    "TELESCOP": "TESS",
                    "TJD_ZERO": 2457000,
                    "INT_TIME": 200,
                    "ORBIT_ID": orbit,
                    "CADENCE": c,
                    "CAMNUM": camera,
                    "CCDNUM": ccd,
                    "EQUINOX": 2000,
                }
                if any(h.get(k) != v for k, v in fields.items()):
                    raise ValueError(f"Unexpected TICA header {file}")
                rows.append(
                    {
                        "sector": sector,
                        "orbit": orbit,
                        "cadence": c,
                        "camera": camera,
                        "mid": h["MIDTJD"],
                        "xyz": [h["TESS_" + a] for a in "XYZ"],
                        "velocity": [h["TESS_V" + a] for a in "XYZ"],
                        "sha256": hashlib.sha256(raw).hexdigest(),
                        "url": url,
                    }
                )
    if digest.hexdigest() != HEADER_DIGEST:
        raise ValueError("TICA header set changed. Review releases and revalidate before proceeding.")
    return json.dumps(
        {"version": VERSION, "header_digest": HEADER_DIGEST, "rows": rows},
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


@dataclass(frozen=True)
class SectorClock:
    first: int
    orbit: np.ndarray
    midpoint: np.ndarray
    xyz: np.ndarray


def _expand(rows):
    # All interpolation is strictly local to one uninterrupted observing interval.
    out = {}
    for sector, intervals in INTERVALS.items():
        first = intervals[0][1]
        size = intervals[-1][-1] - first + 1
        clock = SectorClock(first, np.full(size, -1, dtype=int), np.full(size, np.nan), np.full((size, 3), np.nan))
        for orbit, *cadences in intervals:
            sample = [rows[c] for c in cadences]
            x = np.array(cadences)
            timestamps = np.array([r["mid"] for r in sample])
            xyz = np.array([r["xyz"] for r in sample])
            velocity = np.array([r["velocity"] for r in sample])
            stagger = np.array([CAMERA_SECONDS[r["camera"]] for r in sample])
            # Normalize each sample to the camera-1 phase before interpolation.
            timestamps -= stagger / DAY
            xyz -= velocity * stagger[:, None]
            grid = np.arange(x[0], x[-1] + 1)
            index = grid - first
            clock.orbit[index] = orbit
            mid = np.interp(grid, x, timestamps)
            clock.midpoint[index] = mid
            spline = CubicHermiteSpline(timestamps, xyz, velocity * DAY, extrapolate=False)
            clock.xyz[index] = spline(mid)
        for data in (clock.orbit, clock.midpoint, clock.xyz):
            data.setflags(write=False)
        out[sector] = clock
    return out


def load_calibration(path):
    """Load once per worker. No network calls or writes."""
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != TABLE_DIGEST:
        raise ValueError("Unverified TICA calibration")
    return _expand({row["cadence"]: row for row in json.loads(data)["rows"]})


def _integer_column(table, name):
    col = np.asarray(table.data[name])
    if col.ndim != 1 or col.dtype.kind not in "iu":
        raise ValueError(f"Expected integral {name}")
    return col.astype(np.int64)


def _check_input(header, table):
    expect = {"ORIGIN": "MIT/QLP", "TELESCOP": "TESS", "RADESYS": "ICRS", "EQUINOX": 2000}
    dates = {"BJDREFI": 2457000, "TIMEUNIT": "d", "TIMEREF": "SOLARSYSTEM", "TIMESYS": "TDB"}
    if any(header.get(k) != v for k, v in expect.items()) or any(table.header.get(k) != v for k, v in dates.items()):
        raise ValueError("Unsupported QLP origin, coordinate system or time scale")
    if (
        any(table.header.get(k, 0) != 0 for k in ("BJDREFR", "BJDREFF", "TIMEZERO"))
        or abs(table.header["TIMEDEL"] * DAY - 200) > 1e-5
        or not np.isfinite(table.header["TIMEDEL"])
    ):
        raise ValueError("Unexpected QLP epoch or exposure time")
    if any(table.header.get(k) != header[k] for k in ("TICID", "RA_OBJ", "DEC_OBJ")):
        raise ValueError("Inconsistent QLP target")
    if header["CAMERA"] not in CAMERA_SECONDS or header["CCD"] not in range(1, 5):
        raise ValueError("Invalid QLP camera or CCD")
    if not (0 <= header["RA_OBJ"] < 360 and -90 <= header["DEC_OBJ"] <= 90 and header["TICID"] > 0):
        raise ValueError("Invalid target coordinates or TIC")
    if header["SECTOR"] not in INTERVALS:
        raise ValueError("Only validated QLP sectors 95–104 are supported")


def corrected_times(header, table, calibration):
    """Return BTJD for each original FITS row and an audit record. Never change input data."""
    _check_input(header, table)
    sector = header["SECTOR"]
    clock = calibration[sector]
    cad = _integer_column(table, "CADENCENO")
    orbit = _integer_column(table, "ORBITID")
    raw = np.asarray(table.data["TIME"], dtype=float)
    if raw.ndim != 1 or not len(raw) or np.any(~np.isfinite(raw)) or np.any(np.diff(raw) <= 0):
        raise ValueError("Empty, nonfinite or unordered QLP times")
    if np.any(np.diff(cad) <= 0) or cad[0] < clock.first or cad[-1] >= clock.first + len(clock.orbit):
        raise ValueError("Cadences unordered or outside TICA coverage")
    idx = cad - clock.first
    if np.any(orbit <= 0) or np.any(clock.orbit[idx] != orbit):
        raise ValueError("Gap or orbit mismatch against the TICA calibration")
    ra, dec = np.deg2rad([header["RA_OBJ"], header["DEC_OBJ"]])
    sightline = np.array([np.cos(ra) * np.cos(dec), np.sin(ra) * np.cos(dec), np.sin(dec)])
    stagger = CAMERA_SECONDS[header["CAMERA"]]
    mid = clock.midpoint[idx] + stagger / DAY
    # Position changes by under 0.2 ms of light time during the camera stagger.
    geometric = (clock.xyz[idx] @ sightline) / LIGHT_KM_S
    estimate = mid + geometric / DAY
    delta = (estimate - raw) * DAY
    if np.any(~np.isfinite(estimate)) or np.max(np.abs(delta)) > 1100:
        raise ValueError("Implausible QLP versus TICA offset")
    # Even a constant one-cadence shift can look smooth. Compare with the
    # observed signature of the affected products before replacing any times.
    apparent_s = (raw - mid) * DAY
    if 99 <= sector <= 101:
        ref = calibration[99]
        at_end = np.nanargmin(np.abs(ref.midpoint - FREEZE_TJD))
        frozen_s = ref.xyz[at_end] @ sightline / LIGHT_KM_S
        expected = np.where(mid < FREEZE_TJD, geometric, frozen_s)
        if not np.all(np.abs(expected - apparent_s) < 1):
            raise ValueError("QLP series inconsistent with the observed v01 ephemeris cutoff")
    elif sector >= 102 and np.max(np.abs(apparent_s)) > 20:
        raise ValueError("QLP series inconsistent with the observed v01 velocity error")
    details = []
    for o in np.unique(orbit):
        k = orbit == o
        offset = delta[k]
        apparent = apparent_s[k]
        if o < 210 and np.max(np.abs(offset)) > 1:
            raise ValueError("Unchanged control times disagree with TICA")
        # In this affected release the apparent correction is frozen in 211–220.
        # Reject a changed pipeline and catch misaligned rows before deriving times.
        if o >= 211 and np.ptp(apparent) > 0.1:
            raise ValueError("Unexpected nonconstant QLP correction in orbits 211–220")
        if np.any(np.abs(np.diff(apparent)) > 0.1 * np.diff(cad[k])):
            raise ValueError("QLP cadence and midpoint mismatch")
        details.append(
            {
                "orbit": int(o),
                "n": int(k.sum()),
                "replaced": bool(o >= 210),
                "estimate_minus_file_s": [float(v) for v in np.percentile(offset, [0, 50, 100])],
            }
        )
    result = np.where(orbit >= 210, estimate, raw)
    if np.any(np.diff(result) <= 0):
        raise ValueError("Nonmonotonic reconstructed times")
    audit = {
        "method": VERSION,
        "calibration_sha256": TABLE_DIGEST,
        "sector": int(sector),
        "tic": int(header["TICID"]),
        "timescale": "BJD(TDB)-2457000",
        "camera_stagger_s": stagger,
        "orbits": details,
        "replaced": int(np.count_nonzero(orbit >= 210)),
        "screening_allowance_s": 3.0,
    }
    return result, audit


def photometry(content, name, calibration):
    """Like qlp.photometry, with timing metadata and a new time vector. Requires QLP v01."""
    match = qlp.PATTERN.fullmatch(name)
    if not match or int(match[1]) not in INTERVALS or match[3] != "1":
        raise ValueError("Expected a validated QLP v01 file")
    meta, raw = qlp.photometry(content, name)
    with fits.open(io.BytesIO(content), memmap=False) as hdus:
        corrected, meta["timing"] = corrected_times(hdus[0].header, hdus[1], calibration)
        original = hdus[1].data["TIME"]
        idx = np.searchsorted(original, raw["time"])
        if np.any(idx >= len(original)) or not np.array_equal(original[idx], raw["time"]):
            raise ValueError("Quality-selected QLP rows changed")
        raw["time"] = corrected[idx]
    return meta, raw


def match_cutout(header, table, cutout, calibration):
    """Return original SPOC pixel row indices, target BTJD and clock checks for a cached TESScut HDUList."""
    btjd, audit = corrected_times(header, table, calibration)
    ph = cutout[0].header
    px = cutout["PIXELS"]
    if (
        ph.get("FFI_TYPE") != "SPOC"
        or ph.get("SIMDATA", False)
        or any(ph.get(k) != header[k] for k in ("TELESCOP", "SECTOR", "CAMERA", "CCD"))
    ):
        raise ValueError("Expected a real SPOC cutout on the QLP detector")
    target = SkyCoord(header["RA_OBJ"], header["DEC_OBJ"], unit="deg")
    center = SkyCoord(ph["RA_OBJ"], ph["DEC_OBJ"], unit="deg")
    if not target.separation(center).arcsec < 21:
        raise ValueError("Cutout pointing differs by at least one nominal TESS pixel. Check proper motion.")
    if (
        px.header.get("TIMEPIXR") != 0.5
        or not abs(px.header["TIMEDEL"] * DAY - 200) < 1e-4
        or any(px.header.get(k) != table.header[k] for k in ("TIMESYS", "TIMEUNIT", "BJDREFI", "TIMEREF"))
        or any(px.header.get(k, 0) != 0 for k in ("TIMEZERO", "BJDREFR", "BJDREFF"))
    ):
        raise ValueError("SPOC time convention differs from QLP")
    raw = px.data["TIME"] - px.data["TIMECORR"]
    keep = np.flatnonzero((px.data["QUALITY"] == 0) & np.isfinite(raw))
    if len(keep) < 100 or not np.isfinite(raw[0]) or not isinstance(ph["FFIINDEX"], int):
        raise ValueError("No reliable starting clock or insufficient eligible cutout rows")
    # TESScut can fill CADENCENO with zeros. Anchor the first image instead.
    ffi_cad = ph["FFIINDEX"] + np.rint((raw[keep] - raw[0]) * DAY / 200).astype(int)
    if np.any(np.diff(ffi_cad) <= 0):
        raise ValueError("Duplicated or unordered SPOC exposure")
    cad, i, j = np.intersect1d(ffi_cad, table.data["CADENCENO"], return_indices=True)
    if len(cad) < 0.95 * len(keep):
        raise ValueError("Too few unique exposure matches with this QLP file")
    clock = calibration[header["SECTOR"]]
    mid = clock.midpoint[cad - clock.first] + audit["camera_stagger_s"] / DAY
    residual = (mid - raw[keep[i]]) * DAY
    if not np.max(np.abs(residual)) <= audit["screening_allowance_s"]:
        raise ValueError("Cutout and TICA exposure clocks disagree")
    audit["cutout"] = {
        "eligible": len(keep),
        "matched": len(cad),
        "tica_minus_spoc_s": [float(v) for v in np.percentile(residual, [0, 50, 100])],
    }
    return keep[i], btjd[j], audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="Fetch missing 11520-byte TICA header samples serially")
    args = parser.parse_args()
    with requests.Session() as client:
        blob = _rows(args.cache, client if args.fetch else None)
    if hashlib.sha256(blob).hexdigest() != TABLE_DIGEST:
        raise ValueError("Calibration changed. Inspect the headers before use.")
    if args.build.exists() and args.build.read_bytes() != blob:
        raise FileExistsError("Refusing to overwrite an existing different calibration")
    args.build.write_bytes(blob)
    sys.stdout.write(f"{args.build} SHA256 {TABLE_DIGEST}\n")


if __name__ == "__main__":
    main()
