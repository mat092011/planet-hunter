"""Look for a second line profile in the Gaia DR4 scans of TIC 294671640."""

import argparse
import hashlib
import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import requests
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

from competition.planet.search import prospect

LOCK = Path(__file__).with_suffix(".lock.json")
BASE = "https://cdn.gea.esac.esa.int/Gaia/gdr4/Golden_sample/"
PART = 16 * 1024**2
WAVE = "nu_eff_used_in_astrometry"


def check(path, record):
    if path.stat().st_size != record["bytes"]:
        raise ValueError("Unexpected Gaia file size")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != record["sha256"]:
            raise ValueError("Unexpected Gaia checksum")


def archive(root, record, fetch):
    url = record["url"]
    if not url.startswith(BASE) or not url.endswith(".parquet"):
        raise ValueError("Expected a Gaia DR4 golden sample file")
    path = root / url.split("/")[-1]
    if fetch and not path.exists():
        root.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=root) as scratch, requests.Session() as session:
            raw = Path(scratch) / path.name
            length = record["bytes"]
            with raw.open("xb") as stream:
                headers = {"Accept-Encoding": "identity"}
                for left in range(0, length, PART):
                    right = min(length, left + PART) - 1
                    headers["Range"] = f"bytes={left}-{right}"
                    with session.get(url, headers=headers, timeout=100, stream=True) as resp:
                        resp.raise_for_status()
                        if (
                            resp.status_code != 206
                            or resp.headers.get("Content-Range") != f"bytes {left}-{right}/{length}"
                            or not resp.headers.get("ETag")
                            or headers.setdefault("If-Match", resp.headers["ETag"]) != resp.headers["ETag"]
                        ):
                            raise ValueError("Unexpected or mixed byte ranges")
                        block = resp.raw.read(right - left + 2)
                        if len(block) != right - left + 1:
                            raise ValueError("Check byte count")
                        stream.write(block)
            check(raw, record)
            raw.rename(path)
    check(path, record)
    return path


def table(path, fields, sources=None):
    filters = [("source_id", "in", list(sources))] if sources is not None else None
    return pq.read_table(path, columns=fields, filters=filters, partitioning=None, use_threads=False)


def controls(images, astrometry, target):
    """Select by astrometric metadata and proximity before processing any image samples."""
    cols = ("source_id", "ra0", "dec0")
    props = table(images, list(cols))
    ids, index = np.unique(props["source_id"].to_numpy(), return_index=True)
    ra, dec = [props[name].to_numpy()[index] for name in cols[1:]]
    keys = ["source_id", "g_mag", WAVE, "g_class", "blended", "multipeak"]
    astro = table(astrometry, keys, ids.tolist())
    sid, mag, nu, wc, blend, multi = [astro[name].to_numpy() for name in keys]
    eligible, brightness = {}, {}
    for value in ids:
        i = int(value)
        same = sid == i
        good = same & (wc == 2) & (mag > 14.45) & (mag < 15.95) & np.isfinite(nu)
        if np.any(same & np.isfinite(mag)):
            brightness[i] = float(np.nanmedian(mag[same]))
        if good.sum() >= 45 and not np.any((blend | multi) & same):
            eligible[i] = (float(np.median(nu[good])), float(np.median(mag[good])))
    w0, m0 = eligible.pop(target)
    ranked = sorted(eligible, key=lambda i: (abs(eligible[i][0] - w0) + 0.01 * abs(eligible[i][1] - m0), i))
    if len(ranked) < 88:
        raise ValueError("Insufficient comparison stars")
    # Use unit-vector chord distances to find local pairs, then tangent-plane offsets in mas.
    lon, lat = np.radians(ra), np.radians(dec)
    coords = np.column_stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])
    pairs = []
    for a, b in sorted(cKDTree(coords).query_pairs(np.radians(0.451 / 3600))):
        if not all(int(ids[j]) in brightness for j in (a, b)):
            raise ValueError("Missing brightness in the control pair")
        if brightness[int(ids[a])] > brightness[int(ids[b])]:
            a, b = b, a
        delta = np.array([(ra[b] - ra[a]) * np.cos(lat[a]), dec[b] - dec[a]]) * 3_600_000
        if 100 <= np.linalg.norm(delta) <= 450:
            pairs.append((int(ids[a]), int(ids[b]), delta.tolist()))
    return ranked[:24], ranked[24:88], pairs


def columns(images, astrometry, ids):
    img = table(
        images,
        [
            "source_id",
            "transit_id",
            "g_class",
            "shape_af",
            "gates",
            "af19_samples",
            "scan_pos_angle",
            "sample_pos_al",
            "sample_size_al",
            "n_samp_al",
            "n_samp_ac",
            "ccd_row",
        ],
        ids,
    )
    ast = table(
        astrometry,
        ["source_id", "transit_id", "centroid_pos_al", "used_by_agis_al", "ccd_proc_flags", "multipeak", "blended"],
        ids,
    )
    index = {}
    for row in ast.to_pylist():
        key = (row["source_id"], row["transit_id"])
        if key in index:
            raise ValueError("Repeated Gaia transit")
        index[key] = row
    seen, groups = set(), defaultdict(list)
    for r in img.to_pylist():
        key = (r["source_id"], r["transit_id"])
        if key in seen:
            raise ValueError("Repeated image")
        seen.add(key)
        groups[key[0]].append((r, index.get(key)))
    return groups


def windows(observations, *, strict=False):
    """Retain full 18-sample AF2–9 windows. Count one independent group per scan."""
    samples = []
    for image, astro in observations:
        if not astro or image["g_class"] != 2 or image["shape_af"] != [11] * 18:
            continue
        for c in range(2, 10):
            if image["n_samp_al"][c] != 18 or image["n_samp_ac"][c] != 1 or image["gates"][c] != 0:
                continue
            if strict and (not astro["used_by_agis_al"][c] or astro["ccd_proc_flags"][c] != 0):
                continue
            step = image["sample_size_al"][c]
            if step is None or not 57 < step < 61:
                continue
            centre = astro["centroid_pos_al"][c]
            angle = image["scan_pos_angle"][c]
            start = image["sample_pos_al"][c]
            if not all(x is not None and np.isfinite(x) for x in (centre, angle, start)):
                continue
            x = np.arange(18) + (start - centre) / step
            y = np.asarray(image["af19_samples"][c - 1], dtype=float)
            if y.shape != (18,) or not np.isfinite(y).all() or abs(x[np.argmax(y)]) > 1 or np.min(abs(x)) > 0.51:
                continue
            if x[0] > -5 or x[-1] < 5:
                continue
            samples.append((image["transit_id"], angle, step, x, y))
    if not samples:
        return None
    transit, theta, scale, coord, data = [np.asarray(c) for c in zip(*samples, strict=True)]
    return transit, np.radians(theta), scale, coord, data


def template(packets):
    """Bin normalized control profiles, including the actual pixel response at each phase."""
    x = np.concatenate([p[3] for p in packets])
    y = np.concatenate([p[4] for p in packets])
    baseline = np.nanmedian(np.where(abs(x) > 5.5, y, np.nan), axis=1)
    y = y - baseline[:, None]
    flux = y.sum(axis=1)
    use = flux > 10000
    u, v = x[use].ravel(), (y[use] / flux[use, None]).ravel()
    grid = np.arange(-90, 91) / 10
    edges = np.searchsorted(np.sort(u), np.arange(-90.5, 91.5) / 10)
    ordered = v[np.argsort(u)]
    profile = np.array([np.median(ordered[i:j]) for i, j in zip(edges[:-1], edges[1:], strict=True)])
    if not np.isfinite(profile).all() or np.min(np.diff(edges)) < 10:
        raise ValueError("Sparse line profile")
    return CubicSpline(grid, profile, bc_type="natural", extrapolate=False)


def grid(plan):
    """Position angle runs from north toward east, distances are milliarcseconds."""
    angle = np.radians(plan["angles_deg"])
    unit = np.stack([np.sin(angle), np.cos(angle)], axis=1)
    return np.concatenate([unit * r for r in plan["grid_mas"]])


def line(psf, x, order=0):
    return np.nan_to_num(psf(x, order), nan=0.0)


def fit_primary(data, x, psf):
    """Use a separate background, slope, amplitude and centroid derivative on each CCD."""
    weight = np.maximum(350, data) ** -0.5
    basis = np.stack([np.ones_like(x), x, line(psf, x), line(psf, x, 1)], axis=2)
    q, upper = np.linalg.qr(basis * weight[:, :, None], mode="reduced")
    z = weight * data
    compressed = np.einsum("ijk,ij->ik", q, z)
    beta = np.linalg.solve(upper, compressed[:, :, None])[:, :, 0]
    residue = z - np.einsum("ijk,ik->ij", q, compressed)
    return residue, q, weight * beta[:, 2, None], beta


def profile_columns(q, amplitude, x, offset, psf):
    z = (x[:, None, :] - offset[:, :, None]).ravel()
    # Values far outside a transmitted window have negligible leverage after background subtraction.
    h = line(psf, z).reshape(len(x), -1, 18) * amplitude[:, None, :]
    return h - (h @ q) @ q.transpose(0, 2, 1)


def measurements(packet, xy, primary, companion, *, inject=False):
    """Residual matched scores per scan, preserving correlations within a visit."""
    transit, theta, scale, x, y = packet
    resid, q, amp, beta = fit_primary(y, x, primary)
    valid = (beta[:, 2] > 10000) & (abs(beta[:, 3]) < 0.6 * beta[:, 2])
    ids, score, fractions, responses = [], [], [], []
    for t in np.unique(transit):
        good = valid & (transit == t)
        if good.sum() < 3:
            continue
        uv = np.stack([np.sin(theta[good]), np.cos(theta[good])], axis=1)
        offset = (uv @ xy.T) / scale[good, None]
        d = np.median(abs(offset), axis=0)
        h = profile_columns(q[good], amp[good], x[good], offset, primary)
        h = h.transpose(1, 0, 2).reshape(len(xy), -1)
        info = np.einsum("ij,ij->i", h, h)
        numerator = h @ resid[good].ravel()
        use = (d >= 1.2) & (d <= 7.5) & (info > 0)
        norm = np.sqrt(np.where(use, info, np.nan))
        ids.append(t)
        score.append(numerator / norm)
        fractions.append(numerator / norm**2)
        if inject:
            if companion is primary:
                kernel = h
            else:
                kernel = profile_columns(q[good], amp[good], x[good], offset, companion)
                kernel = kernel.transpose(1, 0, 2).reshape(len(xy), -1)
            responses.append(((kernel @ h.T) / norm[None, :]).astype(np.float32))
    return np.asarray(ids), np.asarray(score), np.asarray(fractions), np.asarray(responses)


def scores(matrix):
    """Require at least eight scans and one fifth of the visits to resolve the projection."""
    if len(matrix) < 8:
        raise ValueError("Too few scans")
    usable = np.isfinite(matrix).sum(axis=0) >= max(8, len(matrix) / 5)
    result = np.full(matrix.shape[1:], np.nan)
    if usable.any():
        result[usable] = np.nanmedian(matrix[:, usable], axis=0)
    return result


def peak(summary, xy, expected=None):
    if not np.isfinite(summary).any():
        return None
    j = int(np.nanargmax(summary))
    result = {
        "score": float(summary[j]),
        "east_mas": float(xy[j, 0]),
        "north_mas": float(xy[j, 1]),
        "radius_mas": float(np.linalg.norm(xy[j])),
        "index": j,
    }
    if expected is not None:
        result["error_mas"] = float(np.linalg.norm(xy[j] - expected))
    return result


def recover(xy, baseline, responses, ratio, threshold):
    """Add a companion in the projected data space. Keep sampling and noise weights fixed."""
    if ratio <= 0 or responses.shape != (len(baseline), len(xy), len(xy)):
        raise ValueError("Check injection geometry")
    rows = []
    for start in range(0, len(xy), 24):
        sub = responses[:, start : start + 24]
        grid_scores = scores(baseline[:, None, :] + ratio * sub)
        for k, row in enumerate(grid_scores, start):
            p = peak(row, xy, xy[k])
            rows.append(p is not None and p["score"] > threshold and p["error_mas"] <= 60)
    return np.asarray(rows, dtype=bool)


def report(observations, xy, psf, *, strict=False, inject=False, expected=None, alt=None):
    packet = windows(observations, strict=strict)
    meta = {
        "observations": len(observations),
        "windows": len(packet[0]) if packet else 0,
        "scans": 0,
        "peak": None,
    }
    if packet is None:
        return meta, None
    ids, values, ratios, response = measurements(packet, xy, psf, alt if alt is not None else psf, inject=inject)
    meta["scans"] = len(ids)
    if len(ids) < 8:
        return meta, None
    skymap = scores(values)
    match = peak(skymap, xy, expected)
    meta["peak"] = match
    if match is not None:
        column = match["index"]
        match["median_ratio"] = float(np.nanmedian(ratios[:, column]))
        match["support"] = int(np.sum(np.isfinite(values[:, column])))
    detail = None
    if inject:
        detail = (values, response)
        meta.update(
            map=[float(x) if np.isfinite(x) else None for x in skymap],
            groups=[str(g) for g in ids],
            counts=np.isfinite(values).sum(axis=0).tolist(),
        )
    return meta, detail


def run(root, fetch=False):
    plan = json.loads(LOCK.read_bytes())
    target = int(plan["target"])
    images, astro = [archive(root, plan[k], fetch) for k in ("epoch_image", "epoch_astrometry")]
    train, comparison, pairs = controls(images, astro, target)
    ids = {target, *train, *comparison, *(p[0] for p in pairs)}
    records = columns(images, astro, sorted(ids))
    psf = template([windows(records[i]) for i in train])
    xy = grid(plan)
    tests = {}
    for j, i in enumerate(comparison):
        tests[str(i)] = report(records[i], xy, psf)[0]
        if (j + 1) % 8 == 0:
            sys.stdout.write(f"Compared {j + 1} of {len(comparison)} field stars\n")
            sys.stdout.flush()
    if any(x["peak"] is None for x in tests.values()):
        raise ValueError("Incomplete comparison set")
    peaks = np.array([x["peak"]["score"] for x in tests.values()])
    threshold = float(peaks.max())
    known = [
        {
            "primary": str(i),
            "other": str(j),
            "truth_mas": r,
            **report(records[i], xy, psf, expected=r)[0],
        }
        for i, j, r in pairs
    ]
    lead, detail = report(records[target], xy, psf, inject=True)
    strict = report(records[target], xy, psf, strict=True)[0]
    values, response = detail
    recovery = {}
    for ratio in plan["relative_to_primary"]:
        ok = recover(xy, values, response, ratio, threshold)
        recovery[str(ratio)] = ok.reshape(-1, len(plan["angles_deg"])).sum(axis=1).tolist()
    return {
        "plan_sha256": prospect.digest(LOCK),
        "template_ids": [str(i) for i in train],
        "comparisons": tests,
        "pairs": known,
        "maximum_control": threshold,
        "control_percentiles_10_50_90": np.percentile(peaks, [10, 50, 90]).tolist(),
        "lead": lead,
        "lead_strict": strict,
        "other_stars_higher_or_equal": int(np.sum(peaks >= lead["peak"]["score"])),
        "recoveries": recovery,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True, help="Local folder holding the two public parquet files")
    p.add_argument("--fetch", action="store_true", help="Download missing Gaia files")
    p.add_argument("--out", type=Path, required=True, help="New results file")
    a = p.parse_args()
    if a.out.exists():
        p.error("Use a new report path")
    data = run(a.root, a.fetch)
    prospect.write_once(a.out, prospect.encode(data))
    sys.stdout.write(f"Target peak {data['lead']['peak']}\nLargest control {data['maximum_control']}\n")
    sys.stdout.write(json.dumps(data["recoveries"]) + "\n")
