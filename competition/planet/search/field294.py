"""Control the asymmetry in the VMC images against other bright stars on the same chips."""

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
from astropy.io import fits
from astropy.table import Table
from astropy.wcs import WCS, FITSFixedWarning

from competition.planet.search import bands294, contrast294, ground294, photometry, prospect


def fetch(root):
    folder = root / "exterior" / "ground294"
    cat = ground294.fetch(
        folder,
        "2mass.tbl",
        ground294.IRSA,
        ground294.irsa(
            "fp_psc",
            ground294.RA,
            ground294.DEC,
            270,
            "designation,ra,dec,j_m,h_m,k_m,ph_qual,rd_flg,cc_flg,prox,bl_flg",
        ),
    )
    specs = ground294.vmc_table(folder)
    for name, key, _ in specs:
        ground294.fetch(
            folder / "vmc-wide",
            name,
            "https://dataportal.eso.org/dataPortal/soda/sync",
            {"ID": key, "CIRCLE": f"{ground294.RA} {ground294.DEC} {163 / 3600.0}"},
            4_000_000,
        )
    return len(cat), len(specs)


def process(folder):
    tab = Table.read(bands294.check(folder, "2mass.tbl"), format="ascii.ipac")
    stars = tab[(tab["dist"] < 150) & (tab["k_m"] < 13) & (tab["prox"] >= 10) & (tab["cc_flg"] == "000")]
    stars.sort("dist")
    if stars[0]["designation"] != "04423212-6948082":
        raise ValueError("Check central source")
    for name, key, _ in ground294.vmc_table(folder):
        file = bands294.check(folder / "vmc-wide", name)
        with fits.open(file) as hd, warnings.catch_warnings():
            warnings.simplefilter("ignore", FITSFixedWarning)
            views = {}
            for h in hd[1:]:
                w = WCS(h.header)
                x, y = w.world_to_pixel_values(stars["ra"], stars["dec"])
                if not (25 < x[0] < h.data.shape[1] - 25 and 25 < y[0] < h.data.shape[0] - 25):
                    continue
                tangent = w.pixel_scale_matrix * 3600
                for star, c, r in zip(stars, x, y, strict=True):
                    i, j = round(r), round(c)
                    if min(i, j, h.data.shape[0] - i, h.data.shape[1] - j) < 25:
                        continue
                    data = h.data[i - 24 : i + 25, j - 24 : j + 25].astype(float)
                    if not np.isfinite(data).all():
                        continue
                    meta = {
                        "xy": np.array([24 + c - j, 24 + r - i]),
                        "array": data,
                        "scale": np.sqrt(abs(np.linalg.det(tangent))),
                        "tangent": tangent,
                        "fwhm": float(h.header["PSF_FWHM"]),
                    }
                    try:
                        views[str(star["designation"])] = contrast294.View(meta)
                    except ValueError:
                        continue
            if len(views) < 4 or str(stars[0]["designation"]) not in views:
                raise ValueError(f"{name} insufficient stars")
            yield key, hd[0].header["FILTER"], views


def locations():
    theta = np.arange(contrast294.ANGLE_COUNT) * 2 * np.pi / contrast294.ANGLE_COUNT
    angle = np.column_stack([np.sin(theta), np.cos(theta)])
    return np.reshape(np.array(contrast294.RINGS)[:, None, None] * angle[None, :, :], (-1, 2))


def visit(record):
    key, band, views = record
    axis = np.linspace(-4.5, 4.5, 91)
    points = locations()
    n = len(points)
    center = next(iter(views.values()))
    ins = np.repeat([0.0, *contrast294.RATIOS], n)
    inject = center.response(np.tile(points, (len(contrast294.RATIOS) + 1, 1)), ins).reshape(-1, n)
    masks = np.array([v.response(points, np.zeros(n)) for v in views.values()])
    controls = np.median(masks[1:], axis=0)
    section = contrast294.RINGS.index(0.85)
    sl = slice(section * contrast294.ANGLE_COUNT, (section + 1) * contrast294.ANGLE_COUNT)
    rho = float(np.corrcoef(controls[sl], masks[0, sl])[0, 1])
    images = np.array([v.image(axis) for v in views.values()])
    metadata = {"id": key, "filter": band, "used": list(views.keys()), "correlation": rho}
    return metadata, inject - controls[None, :], images[0] - np.median(images[1:], axis=0), controls, masks[0]


def stack(group):
    cases = np.median([r[1] for r in group], axis=0).reshape(1 + len(contrast294.RATIOS), len(contrast294.RINGS), -1)
    improvements = []
    for j, radius in enumerate(contrast294.RINGS):
        a = cases[0, j]
        level = max(np.max(abs(a)), 5 * photometry.scatter(a))
        improves = [int(np.sum(v > level)) for v in cases[1:, j]]
        improvements.append({"radius": radius, "max": float(a.max()), "threshold": float(level), "above": improves})
    residual = np.median([r[2] for r in group], axis=0)
    rho = np.array([r[0]["correlation"] for r in group])
    return {
        "visits": len(group),
        "median_correlation": float(np.median(rho)),
        "positive": int(sum(rho > 0)),
        "grid": improvements,
    }, residual


def analyze(root):
    folder = root / "exterior" / "ground294"
    items = [visit(rec) for rec in process(folder)]
    report = {"visits": [q[0] for q in items], "ratios": contrast294.RATIOS, "angles": contrast294.ANGLE_COUNT}
    images = {}
    for band in ["Ks", "J", "Y", "all"]:
        sel = [q for q in items if band == "all" or q[0]["filter"] == band]
        report[band], images[band] = stack(sel)
    np.savez_compressed(folder / "field.npz", **images)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    fetch(opt.root)
    res = analyze(opt.root)
    (opt.root / "exterior" / "ground294" / "field.json").write_bytes(prospect.encode(res))
    for k, row in res.items():
        if isinstance(row, dict):
            sys.stdout.write(
                f"{k} {row['visits']} {row['median_correlation']:.3f} {row['positive']} {[(r['radius'], r['above'][3]) for r in row['grid']]}\n"
            )
