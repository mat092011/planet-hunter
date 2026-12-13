"""Ask whether an apparent box is a small part of a larger wave in the input light curve."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binned_statistic

from competition.planet.search import photometry as ph
from competition.planet.search import rediscover


def sector(raw, signal, field):
    p, w = signal["period"], signal["duration"]
    t = raw["time"]
    y = raw[field]
    use = np.isfinite(y) & np.isfinite(t) & (y > 0)
    if np.sum(use) < 100:
        return None
    d = ph.phase(t[use], p, signal["epoch"]) / p
    norm = y[use] / np.median(y[use]) - 1
    phase, edges, _ = binned_statistic(d, norm, statistic="median", bins=90, range=(-0.5, 0.5))
    centers = (edges[:-1] + edges[1:]) / 2
    out = np.isfinite(phase) & (np.abs(centers) > min(0.2, 1.3 * w / p))
    if out.sum() < 48:
        return None
    x = centers[out]
    terms = [np.ones(len(x))]
    for j in range(1, 5):
        terms.extend((np.cos(2 * np.pi * j * x), np.sin(2 * np.pi * j * x)))
    mat = np.array(terms).T
    values = phase[out]
    coef = np.linalg.lstsq(mat, values, rcond=None)[0]
    full = np.column_stack(
        [np.ones(len(centers))] + [fun(2 * np.pi * j * centers) for j in range(1, 5) for fun in (np.cos, np.sin)]
    )
    trend = full @ coef
    residual = phase - trend
    span = float(np.ptp(trend))
    scatter = ph.scatter(residual[out])
    count = np.sum(np.abs(centers) < w / (2 * p))
    if span <= 0 or scatter <= 0:
        return None
    residual_depth = None
    if count > 0 and np.isfinite(residual[np.abs(centers) < w / (2 * p)]).all():
        residual_depth = float(-np.mean(residual[np.abs(centers) < w / (2 * p)]) * 1e6)
    return {
        "span_ppm": span * 1e6,
        "scatter_ppm": scatter * 1e6,
        "contrast": span / scatter,
        "residual_ppm": residual_depth,
        "shape": (trend - trend.mean()) / span,
    }


def coherent(series, solution):
    result = {}
    for field in ("sap", "flux"):
        reports = []
        for _, m, raw, _ in series:
            entry = sector(raw, solution, field)
            if entry is not None:
                reports.append({**entry, "sector": m["sector"]})
        if len(reports) < 2:
            continue
        profiles = np.array([v.pop("shape") for v in reports])
        i, j = np.triu_indices(len(profiles), 1)
        matched = np.corrcoef(profiles)[i, j]
        typical = float(np.median([r["span_ppm"] for r in reports]))
        snr = float(np.median([r["contrast"] for r in reports]))
        r = float(np.median(matched))
        ratio = typical / max(solution["depth_ppm"], 1)
        result[field] = {
            "amplitude_ppm": typical,
            "contrast": snr,
            "coherence": r,
            "ratio": ratio,
            "flag": bool(r > 0.55 and snr > 4.5 and ratio > 1.3),
            "measurements": reports,
        }
    return result


def campaign(root, cache):
    fits = {r["tic"]: r for r in map(json.loads, (root / "physical.jsonl").read_text().splitlines())}
    result = {}
    for target in rediscover.campaigns(root):
        tic = target["tic"]
        if tic in fits and "joint" in fits[tic]:
            series = rediscover.collection(target, None, cache, offline=True)
            result[tic] = coherent(series, fits[tic]["joint"])
    (root / "modulation.json").write_bytes(json.dumps(result, allow_nan=False).encode())
    sys.stdout.write(
        f"{len(result)} assessed. {sum(any(v['flag'] for v in w.values()) for w in result.values())} coherent modulation flags.\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="+", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    for path in args.folder:
        campaign(path, args.cache)
