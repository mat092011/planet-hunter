"""VISTA Magellanic Clouds survey. Empirical point-source checks in the TIC 294671640 field.

Test shifted faint copies of the central star at fixed separations, refinding
the combined light peak. This uses real PSF wings, with their asymmetries and
local noise, and does not simulate a binary's color or time variability.
Angular samples are correlated. Never interpret fractions as planet odds.
"""

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS, FITSFixedWarning
from scipy.interpolate import RectBivariateSpline
from scipy.ndimage import gaussian_filter

from competition.planet.search import bands294, ground294, photometry, prospect

RINGS = (0.4, 0.55, 0.7, 0.85, 1.0, 1.2, 1.4, 1.7, 2.0, 2.5, 3.0, 4.0)
RATIOS = (0.003, 0.005, 0.01, 0.024, 0.05, 0.10)
ANGLE_COUNT = 48


def read_all(root):
    folder = root / "exterior" / "ground294"
    items = []
    for name, key, meta in ground294.vmc_table(folder):
        file = bands294.check(folder / "vmc", name)
        with fits.open(file) as h, warnings.catch_warnings():
            warnings.simplefilter("ignore", FITSFixedWarning)
            if len(h) != 2 or not np.isfinite(h[1].data).all():
                raise ValueError(f"{name} incomplete")
            hdr = h[1].header
            w = WCS(hdr)
            xy = np.asarray(w.world_to_pixel(bands294.TARGET))
            matrix = w.pixel_scale_matrix * 3600
            scale = np.sqrt(abs(np.linalg.det(matrix)))
            if np.linalg.norm(xy - 0.5 * np.asarray(h[1].data.shape)) > 4 or not 0.3 < scale < 0.4:
                raise ValueError("Check VMC cutout")
            items.append(
                {
                    "id": key,
                    "filter": h[0].header["FILTER"],
                    "fwhm": float(hdr["PSF_FWHM"]),
                    "obs": str(meta["obs_id"]),
                    "mjd": float(meta["t_min"]),
                    "saturation_ab": float(hdr["ABMAGSAT"]),
                    "scale": float(scale),
                    "xy": xy,
                    "tangent": matrix,
                    "array": h[1].data.astype(float),
                }
            )
    return items


class View:
    """Compensated PSF core. Position arguments here are in pixels."""

    def __init__(self, item, blur=1.0):
        xy = item["xy"]
        self.inv = np.linalg.inv(item["tangent"])
        a = item["array"]
        y, x = np.indices(a.shape)
        sig = blur * item["fwhm"] / 2.355 / item["scale"]
        core = gaussian_filter(a, sig) - gaussian_filter(a, 2.4 * sig)
        self.model = RectBivariateSpline(x[0], y[:, 0], core.T)
        self.uncentered = RectBivariateSpline(x[0], y[:, 0], a.T - np.median(a))
        self.peak = self.maximize(xy[None, :], np.zeros((1, 2)), np.zeros(1))[0]
        self.scale = float(self.model.ev(*self.peak))
        if self.scale <= 0 or np.linalg.norm(self.peak - xy) > 1:
            raise ValueError("Cannot center target")

    def maximize(self, init, shift, ratio):
        # Newton steps on the sum of the primary and a scaled translated copy.
        # Smooth-core filtering and image addition commute.
        xy = init.copy()
        for _ in range(6):

            def deriv(a, b, coords=xy):
                return self.model.ev(*coords.T, dx=a, dy=b) + ratio * self.model.ev(*(coords - shift).T, dx=a, dy=b)

            dx, dy = deriv(1, 0), deriv(0, 1)
            xx, yy, xy2 = deriv(2, 0), deriv(0, 2), deriv(1, 1)
            den = xx * yy - xy2**2
            if (den <= 0).any() or (xx >= 0).any():
                raise ValueError("No unique local maximum")
            delta = np.column_stack([yy * dx - xy2 * dy, xx * dy - xy2 * dx]) / den[:, None]
            xy -= delta
            if np.abs(delta).max() < 1e-8:
                break
        return xy

    def response(self, offsets, ratio):
        # Report at the proposed true position. Mirror through the adjusted
        # brightness maximum to measure the local PSF background.
        offset = offsets @ self.inv.T
        baseline = np.broadcast_to(self.peak, offset.shape)
        adjusted = self.maximize(baseline, offset, ratio)
        pos = baseline + offset
        mirror = 2 * adjusted - pos
        measure = self.model.ev
        high = measure(*pos.T) + ratio * self.scale
        low = measure(*mirror.T) + ratio * measure(*(mirror - offset).T)
        peak = measure(*adjusted.T) + ratio * measure(*(adjusted - offset).T)
        return (high - low) / peak

    def image(self, axis, raw=False):
        east, north = np.meshgrid(axis[::-1], axis)
        coords = self.peak + np.column_stack([east.ravel(), north.ravel()]) @ self.inv.T
        model = self.uncentered if raw else self.model
        return (model.ev(*coords.T) / model.ev(*self.peak)).reshape(east.shape)


def sample(files, blur=1.0):
    theta = np.arange(ANGLE_COUNT) * 2 * np.pi / ANGLE_COUNT
    u = np.column_stack([np.sin(theta), np.cos(theta)])
    radii = np.array(RINGS)
    ratios = np.array((0.0, *RATIOS))
    offsets = (radii[None, :, None, None] * u[None, None, :, :] + np.zeros((len(ratios), 1, 1, 1))).reshape(-1, 2)
    heights = np.repeat(ratios, len(theta) * len(radii))
    views = [View(r, blur) for r in files]
    values = np.asarray([v.response(offsets, heights) for v in views]).reshape(
        len(files), len(ratios), len(radii), len(theta)
    )
    score = np.median(values, axis=0)
    rows = []
    for k, r in enumerate(radii):
        control = score[0, k]
        limit = max(np.max(np.abs(control)), 5 * photometry.scatter(control))
        rows.append(
            {
                "radius": float(r),
                "max": float(np.max(control)),
                "threshold": float(limit),
                "above": [int(np.sum(curve > limit)) for curve in score[1:, k]],
                "median": np.median(score[1:, k], axis=1).tolist(),
                "control_pa_deg": float(np.argmax(control) * 360 / ANGLE_COUNT),
            }
        )
    axis = np.linspace(-7, 7, 141)
    ims = np.asarray([v.image(axis) for v in views])
    image = np.median(ims, axis=0)
    contrast = np.median(ims - ims[:, ::-1, ::-1], axis=0)
    # Positive control at the independently catalogued neighbor's location.
    b = np.array([[-2.85, -4.65]])
    bscore = [float(v.response(b, np.zeros(1))[0]) for v in views]
    dx, dy = np.meshgrid(axis[::-1], axis)
    where = np.hypot(dx - b[0, 0], dy - b[0, 1]) < 0.9
    peak = np.unravel_index(np.argmax(np.where(where, contrast, -np.inf)), contrast.shape)
    maps = {
        "image": image,
        "diff": contrast,
        "raw": np.median([v.image(axis, True) for v in views], axis=0),
        "axis": axis,
    }
    return {
        "visits": len(files),
        "fwhm": [min(r["fwhm"] for r in files), max(r["fwhm"] for r in files)],
        "neighbor": {
            "east": float(dx[peak]),
            "north": float(dy[peak]),
            "peak": float(contrast[peak]),
            "measured_median": float(np.median(bscore)),
            "sign": int(np.sum(np.asarray(bscore) > 0)),
        },
        "grid": rows,
    }, maps


def analyze(root):
    folder = root / "exterior" / "ground294"
    files = read_all(root)
    out = {
        "n_angles": ANGLE_COUNT,
        "ratios": RATIOS,
        "images": [{k: v for k, v in row.items() if k not in {"xy", "array", "tangent"}} for row in files],
    }
    panels = {}
    for band in ("Ks", "J", "Y"):
        selected = [f for f in files if f["filter"] == band]
        out[band], arrays = sample(selected)
        panels.update({band + "_" + k: v for k, v in arrays.items()})
        if band == "Ks":
            out["better_seeing"], _ = sample([r for r in selected if r["fwhm"] < 0.80])
            out["more_blur"], _ = sample(selected, 1.25)
    np.savez_compressed(folder / "maps.npz", **panels)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    res = analyze(opt.root)
    (opt.root / "exterior" / "ground294" / "contrast.json").write_bytes(prospect.encode(res))
    for k, row in res.items():
        if isinstance(row, dict):
            sys.stdout.write(
                f"{k} {row['visits']} {row['neighbor']} {[(r['radius'], r['above'][3]) for r in row['grid']]}\n"
            )
