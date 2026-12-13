"""Explore the distribution behind the catalogue medians without redistributing the measurements."""

import argparse
import json
from bisect import bisect_right
from pathlib import Path
from statistics import median

from competition.planet.physics import solve
from competition.planet.study.catalogue import agreement, inputs, read_archive

EDGES = (0.01, 0.05, 0.2)


def residuals(rows: list[dict]) -> dict:
    """Retain every signed fractional difference. Negative values mean the estimate is smaller."""
    summary = agreement(rows)
    differences = []
    for row in rows:
        data, published = inputs(row)
        values = solve(**data, claims={})
        changes = {k: (values[k]["value"] - p[0]) / p[0] for k, p in published.items()}
        differences.append({"planet": row["pl_name"], **changes})
    counts = {}
    for key in ("mass", "radius"):
        distances = [abs(r[key]) for r in differences]
        if median(distances) != summary["median_absolute_fractional_difference"][key]:
            raise ValueError(f"{key} median differs from the original calculation")
        histogram = [0] * (len(EDGES) + 1)
        for value in distances:
            histogram[bisect_right(EDGES, value)] += 1
        counts[key] = histogram
    return {
        "definition": "(calculated - published) / published",
        "absolute_bin_lower_bounds": [0.0, *EDGES],
        "counts": counts,
        "fractional_differences": differences,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows, reference = read_archive(args.csv.read_bytes())
    original = Path(__file__).with_name("results")
    if json.loads((original / "sources.json").read_text()) != reference:
        raise ValueError("The catalogue sources have changed")
    if json.loads((original / "numerical.json").read_text()) != agreement(rows):
        raise ValueError("The registered catalogue summary has changed")
    with args.out.open("x") as file:
        json.dump(residuals(rows), file, indent=2, allow_nan=False)
        file.write("\n")


if __name__ == "__main__":
    main()
