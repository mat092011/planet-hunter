"""Descriptive timing stress test. Condition on the discovery fold, preserving within-season structure."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import lead
from competition.planet.search import photometry as ph


def phase_grid(segments, trial, epoch, bins, widths):
    """Fold detrended raw aperture flux, retaining equal observation gaps for real and shifted tests."""
    grid = np.arange(bins)
    all_scores = np.zeros((len(widths), len(trial), bins), dtype=np.float32)
    for t, y, precision in segments:
        offsets = t - epoch
        for index, p in enumerate(trial):
            phase = np.rint((offsets / p % 1) * bins).astype(int) % bins
            n = np.bincount(phase, minlength=bins)
            f = np.bincount(phase, weights=y, minlength=bins)
            for k, width in enumerate(widths):
                h = max(1, int(round(0.5 * width * bins / p)))
                # Use one fully symmetric folded box and two off boxes, separated by 1.4 widths.
                pre = int(round(1.4 * width * bins / p))

                def integrate(z, grid=grid, h=h, bins=bins, pre=pre):
                    s = np.cumsum(np.r_[0, np.tile(z, 3)])
                    centers = grid[None, :] + bins + np.array([-pre, 0, pre])[:, None]
                    return s[centers + h + 1] - s[centers - h]

                counts = integrate(n)
                values = integrate(f) / np.maximum(counts, 1)
                contrast = 0.5 * (values[0] + values[2]) - values[1]
                denominator = np.sum(np.array([[0.25], [1.0], [0.25]]) / np.maximum(counts, 1), axis=0)
                weight = precision / np.sqrt(denominator)
                score = np.where(counts.min(axis=0) >= 2, contrast * weight, 0)
                all_scores[k, index, :] += score
    # Empirical standardization over phase includes the dip, retaining the non-Gaussian tails.
    median = np.median(all_scores, axis=2, keepdims=True)
    robust = np.median(np.abs(all_scores - median), axis=2, keepdims=True) * 1.4826
    return (all_scores - median) / np.maximum(robust, 0.5)


def maxima(tensor, orders, offsets):
    """Apply one phase shift per observing season, shared by every width, frequency and event."""
    # (season, width, period, phase). Precompute wrapped offsets and evaluate in small chunks.
    n = len(orders)
    result = np.empty(n)
    b = tensor.shape[-1]
    reference = None
    for start in range(0, n, 64):
        group = orders[start : start + 64]
        value = None
        for block, offset in zip(tensor, group.T, strict=True):
            pull = (offset[:, None] + offsets[None, :]) % b
            x = block[:, :, pull]
            value = x if value is None else value + x
        value /= np.sqrt(len(tensor))
        if start == 0:
            reference = value[:, :, 0, :].copy()
        result[start : start + len(group)] = np.max(value, axis=(0, 1, 3))
    return reference, result


def phase_controls(groups, solution, n=8192, seed=67357, bins=512):
    widths = solution["duration"] * np.array([1.0, 1.35, 1.8])
    epoch = solution["epoch"]
    period = solution["period"]
    offset = np.arange(-4, 5)
    trial = period * (1 + np.linspace(-0.002, 0.002, 321))
    tensor = np.stack([phase_grid(g, trial, epoch, bins, widths) for g in groups])
    generator = np.random.default_rng(seed)
    draws = generator.integers(bins, size=(n + 1, len(groups)))
    draws[0] = 0
    reference, values = maxima(tensor, draws, offset)
    k, j, z = np.unravel_index(np.argmax(reference), reference.shape)
    # The central frequency index and phase summarize the unshifted, unrefined discovery prediction.
    return {
        "seed": seed,
        "n_draws": n,
        "phase_bins": bins,
        "max_relative_period_change": 0.002,
        "period_steps": len(trial),
        "widths": widths.tolist(),
        "max_offset_days": float(np.max(offset) * period / bins),
        "unadjusted_index": float(reference[0, len(trial) // 2, len(offset) // 2]),
        "best": {
            "index": float(values[0]),
            "period": float(trial[j]),
            "epoch": float(epoch + offset[z] * trial[j] / bins),
            "width": float(widths[k]),
            "by_season": tensor[:, k, j, offset[z] % bins].tolist(),
        },
        "at_least_as_high": int(np.sum(values[1:] >= values[0])),
        "null_quantiles": np.percentile(values[1:], [50, 90, 95, 99, 99.9, 100]).tolist(),
        "null_histogram": np.histogram(values[1:], bins=np.arange(-10, 30.01, 0.25))[0].tolist(),
    }


def main(root, out):
    info, _, series = lead.observation(root)
    src = root / info["source"]
    target = next(z for z in json.loads((src / "leads.json").read_bytes()) if z["tic"] == info["tic"])
    if sorted(target["discovery"]) != [87, 88] or info["sector"] != 109:
        raise ValueError("Check prior sectors")
    # Keep both initial sectors and all of sector 109 out of the three older groups.
    groups = []
    for visits in ([6, 7], [33, 34], [61]):
        group = []
        for sector in visits:
            _, raw = series[sector]
            c = ph.flatten(raw["time"], raw["sap"], raw["err"], window=0.75)
            scatter = ph.scatter(c.flux)
            group.append((c.time, c.flux.clip(-5 * scatter, 5 * scatter), 1 / scatter))
        groups.append(group)
    result = phase_controls(groups, target["signal"])
    with out.open("xb") as file:
        file.write(json.dumps(result, allow_nan=False).encode())
    sys.stdout.write(f"{result['best']}, {result['at_least_as_high']}/{result['n_draws']}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    opt = p.parse_args()
    main(opt.root, opt.out)
