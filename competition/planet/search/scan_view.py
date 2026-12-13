"""Produce a compact collection of Gaia response maps for the offline viewer."""

import argparse
import json
from pathlib import Path

import numpy as np

from competition.planet.search import prospect, scan

HERE = Path(__file__).parent
OUTPUTS = HERE / "results"


def read(path):
    return json.loads(path.read_bytes())


def maps(root):
    plan = read(scan.LOCK)
    saved = read(OUTPUTS / "scan.json")
    stress = read(OUTPUTS / "scan_stress.json")
    target = int(plan["target"])
    images, astro = [scan.archive(root, plan[k], False) for k in ("epoch_image", "epoch_astrometry")]
    xy = scan.grid(plan)
    train = list(map(int, saved["template_ids"]))
    # The second pair illustrates a successful position. Pair four is a position failure.
    pairs = [saved["pairs"][j] for j in (1, 3)]
    groups = scan.columns(images, astro, [target, *train, *(int(p["primary"]) for p in pairs)])
    profile = scan.template([scan.windows(groups[i]) for i in train])
    actual, (scores, response) = scan.report(groups[target], xy, profile, inject=True)
    np.testing.assert_allclose(actual["map"], saved["lead"]["map"], rtol=1e-8, atol=1e-8)
    angle = 60
    indices = np.arange(len(plan["grid_mas"])) * len(plan["angles_deg"]) + plan["angles_deg"].index(angle)
    injections = {}
    for value in plan["relative_to_primary"]:
        cube = scan.scores(scores[:, None, :] + value * response[:, indices, :])
        if not np.isfinite(cube).all():
            raise ValueError("Missing injection positions")
        injections[str(value)] = np.round(cube, 3).tolist()
    controls = []
    for p in pairs:
        uid = p["primary"]
        packet = scan.windows(groups[int(uid)])
        ids, v, _, _ = scan.measurements(packet, xy, profile, profile)
        summary = scan.scores(v)
        match = scan.peak(summary, xy, p["truth_mas"])
        if not match or match["index"] != p["peak"]["index"] or len(ids) != p["scans"]:
            raise ValueError("Pair check failed")
        controls.append(
            {
                "source": uid,
                "other": p["other"],
                "scans": int(len(ids)),
                "truth": p["truth_mas"],
                "scores": [round(float(z), 3) if np.isfinite(z) else None for z in summary],
            }
        )
    return {
        "radii": plan["grid_mas"],
        "angles": plan["angles_deg"],
        "scans": actual["scans"],
        "windows": actual["windows"],
        "total": actual["observations"],
        "scores": np.round(actual["map"], 3).tolist(),
        "n": actual["counts"],
        "comparison": sorted(round(r["peak"]["score"], 3) for r in saved["comparisons"].values()),
        "bearing": angle,
        "injections": injections,
        "recoveries": saved["recoveries"],
        "controls": controls,
        "stress": {
            key: {total: sum(x[total] for x in rows) for total in ["above_threshold", "recovered", "tested"]}
            for key, rows in stress["results"].items()
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    prospect.write_once(args.out, prospect.encode(maps(args.root)))
