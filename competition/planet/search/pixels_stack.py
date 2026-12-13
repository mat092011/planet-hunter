"""Cross-sector localization of a fixed ephemeris in sky coordinates."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from .pixels import vet_pixels

_STEP = 2
_LIMIT = 70
_FLOOR_ARCSEC = 3.2


def _spatial_score(result, sky_offsets, width):
    """Fit a constant plus positive source at each sky offset with independent sector amplitudes."""
    image = np.array(result["difference"], dtype=float)
    sigma = np.array(result["difference_err"], dtype=float)
    good = np.isfinite(image) & np.isfinite(sigma) & (sigma > 0)
    if good.sum() < 16:
        raise ValueError("Too few pixels with valid uncertainties to combine.")
    sky = np.array(result["tangent_arcsec_per_pixel"])
    px = np.array(result["target_px"])[:, None] + np.linalg.inv(sky) @ sky_offsets
    yy, xx = np.where(good)
    dist2 = (xx[:, None] - px[0]) ** 2 + (yy[:, None] - px[1]) ** 2
    template = np.exp(-dist2 / (2 * width**2))
    weights = sigma[good] ** -2
    template -= np.average(template, axis=0, weights=weights)
    info = np.sum(weights[:, None] * template**2, axis=0)
    response = np.sum((weights * image[good])[:, None] * template, axis=0)
    return np.where(dist2.min(axis=0) <= 0.9**2, response / np.sqrt(np.maximum(info, 1e-30)), 0.0)


def _joint_peak(maps):
    score = np.maximum(maps, 0) ** 2
    return int(np.argmax(score.sum(axis=0)))


def _check_inputs(reports):
    if not reports:
        raise ValueError("Supply at least one pixel report.")
    if len({r["sector"] for r in reports}) != len(reports):
        raise ValueError("Only one result per sector is allowed.")
    for key in ("tic", "period", "epoch", "duration"):
        if len({r[key] for r in reports}) != 1:
            raise ValueError(f"Every sector must use the same {key}.")


def combine_pixels(reports):
    """Fit a shared relative source location. Inconclusive cases remain in the returned sector list."""
    _check_inputs(reports)
    results = sorted(reports, key=lambda r: r["sector"])
    usable = [r for r in results if "difference_err" in r and r["depth_ppm"] is not None]
    combined = {
        "tic": results[0]["tic"],
        "status": "inconclusive",
        "flags": [],
        "sectors": [r["sector"] for r in results],
        "used": [r["sector"] for r in usable],
        "n_events": sum(r["n_events"] for r in usable),
        "offset_arcsec": None,
        "sensitivity_arcsec": None,
        "depth_ppm": None,
        "depth_err_ppm": None,
        "gaia_flags": sorted({flag for r in results if r.get("gaia") for flag in r["gaia"]["flags"]}),
    }
    flags = combined["flags"]
    if len(usable) < 2:
        flags.append("few_sectors")
        return combined
    if len(usable) != len(results):
        flags.append("missing_sector_data")
    if combined["n_events"] < 4:
        flags.append("few_events")
    depth = np.array([r["depth_ppm"] for r in usable])
    errors = np.array([r["depth_err_ppm"] for r in usable])
    weights = errors**-2
    estimate = np.average(depth, weights=weights)
    scale = max(1.0, np.sqrt(np.sum((depth - estimate) ** 2 * weights) / (len(usable) - 1)))
    uncertainty = scale / np.sqrt(weights.sum())
    # Different optimal apertures can capture different fractions of a contaminating eclipse.
    recurrence = float(np.sum(depth / errors) / np.sqrt(len(usable)))
    combined.update(
        depth_ppm=float(estimate),
        depth_err_ppm=float(uncertainty),
        depth_scatter_scale=float(scale),
        signed_snr=recurrence,
    )
    if scale > 3:
        flags.append("heterogeneous_depths")
    if recurrence < 5 or np.sum(depth / errors >= 2) < 2:
        flags.append("weak_recurrence")
    if np.min(depth / errors) < -3 or np.mean(depth > 0) < 0.7:
        flags.append("inconsistent_depths")

    grid = np.arange(-_LIMIT, _LIMIT + 1, _STEP)
    offsets = np.array(np.meshgrid(grid, grid)).reshape(2, -1)
    maps = np.array([_spatial_score(r, offsets, 0.8) for r in usable])
    peak = _joint_peak(maps)
    xy = offsets[:, peak]
    power = np.maximum(maps, 0) ** 2
    total = power.sum(axis=0)
    radial = np.linalg.norm(offsets - xy[:, None], axis=0)
    radius = radial[total >= total[peak] - 9].max()
    leave_one = np.argmax(total[None, :] - power, axis=1)
    other_widths = [_joint_peak(np.array([_spatial_score(r, offsets, w) for r in usable])) for w in (0.65, 1.05)]
    model_shift = float(radial[other_widths].max())
    jack_shift = float(radial[leave_one].max())
    sensitivity = float(np.hypot(_FLOOR_ARCSEC, max(radius / 3, jack_shift, model_shift)))
    distance = float(np.linalg.norm(xy))
    center = len(grid) ** 2 // 2
    combined.update(
        east_arcsec=int(xy[0]),
        north_arcsec=int(xy[1]),
        offset_arcsec=distance,
        sensitivity_arcsec=sensitivity,
        profile_radius_arcsec=float(radius),
        jackknife_shift_arcsec=jack_shift,
        model_shift_arcsec=model_shift,
        target_score=float(total[center]),
        peak_score=float(total[peak]),
        sector_checks=[
            {
                "sector": r["sector"],
                "status": r["status"],
                "spoc_snr": float(depth[i] / errors[i]),
                "source_snr": float(maps[i, peak]),
                "target_snr": float(maps[i, center]),
                "omit_shift_arcsec": float(radial[leave_one[i]]),
            }
            for i, r in enumerate(usable)
        ],
    )
    if total[peak] < 36 or np.sum(maps[:, peak] > 2) < 2:
        flags.append("weak_source")
    if np.max(np.abs(xy)) >= _LIMIT - _STEP:
        flags.append("edge_peak")
    if sensitivity > 10:
        flags.append("unstable_location")
    if {r["status"] for r in usable} >= {"offset", "consistent"}:
        flags.append("sector_conflict")
    if not set(flags) - {"heterogeneous_depths"}:
        if distance > max(16, 3 * sensitivity) and total[peak] - total[center] > 9:
            combined["status"] = "offset"
        elif distance < 10 and sensitivity < 7 and not flags and all(r["status"] != "offset" for r in usable):
            combined["status"] = "consistent"
        else:
            flags.append("ambiguous_location")
    return combined


def vet_sectors(tic, sectors, period, epoch, duration, cache, *, gaia=False):
    """Check all requested sectors before comparing source positions. Do not silently drop retrieval failures."""
    if len(set(sectors)) != len(sectors) or not sectors:
        raise ValueError("Select distinct sectors.")
    reports = [vet_pixels(tic, s, period, epoch, duration, cache, gaia=gaia) for s in sorted(sectors)]
    return {"sectors": reports, "combined": combine_pixels(reports)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tic", type=int)
    parser.add_argument("period", type=float, help="Days")
    parser.add_argument("epoch", type=float, help="BTJD")
    parser.add_argument("duration", type=float, help="Days")
    parser.add_argument("--sectors", type=int, nargs="+", required=True)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--gaia", action="store_true")
    args = parser.parse_args()
    json.dump(vet_sectors(**vars(args)), sys.stdout, allow_nan=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
