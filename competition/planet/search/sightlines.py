"""Project the eligible stars onto actual detector footprints before any new photometry."""

import argparse
import gzip
import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from competition.planet.search import cube, tess


def xyz(ra, dec):
    ra, dec = np.deg2rad(ra), np.deg2rad(dec)
    return np.stack((np.cos(ra) * np.cos(dec), np.sin(ra) * np.cos(dec), np.sin(dec)), axis=-1)


def intersect(sky, sectors, cache, *, skip=frozenset(), margin=22):
    ids = np.array(list(sky), dtype=np.int64)
    ra, dec = np.array([(star[2], star[3]) for star in sky.values()]).T
    tree = cKDTree(xyz(ra, dec))
    pairs = {}
    detectors = []
    with tess.session() as client:
        for index in product(sectors, range(1, 5), range(1, 5)):
            try:
                view = cube.get_pointing(*index, cache=cache, session=client)
                if view.pointing_quality:
                    raise ValueError(f"No usable reference exposure, quality {view.pointing_quality}")
            except ValueError as exc:
                detectors.append({"index": index, "error": str(exc)[:152]})
                continue
            # The diagonal from field center to corner is about 8.5 degrees.
            candidates = np.array(tree.query_ball_point(xyz(*view.center), 2 * np.sin(np.deg2rad(11) / 2)), dtype=int)
            x, y = view.project(ra[candidates], dec[candidates])
            inside = view.inside(x, y, half=margin)
            detectors.append(
                {
                    "index": index,
                    "shape": view.shape,
                    "center": view.center,
                    "etag": view.etag,
                    "url": view.url,
                    "in_frame": int(inside.sum()),
                }
            )
            for i, j in enumerate(candidates):
                if not inside[i] or int(ids[j]) in skip:
                    continue
                tic = int(ids[j])
                if tic not in pairs:
                    priority, cool, longitude, latitude, history = sky[str(tic)]
                    pairs[tic] = {
                        "tic": tic,
                        "priority": priority,
                        "cool": cool,
                        "ra": longitude,
                        "dec": latitude,
                        "past": history,
                        "frames": [],
                    }
                pairs[tic]["frames"].append([*index, round(float(x[i]), 2), round(float(y[i]), 2)])
    return detectors, pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sky", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exclude", nargs="+", type=Path, required=True)
    parser.add_argument("--previous", nargs="*", type=Path, default=[])
    parser.add_argument("--sectors", nargs="+", type=int, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    sky = json.loads(gzip.decompress(args.sky.read_bytes()))["stars"]
    skip = set()
    for path in args.exclude:
        skip.update(map(int, path.read_text().splitlines()))
    for path in args.previous:
        skip.update(row["tic"] for row in json.loads(path.read_bytes()))
    detectors, stars = intersect(sky, args.sectors, args.cache, skip=skip)
    table = sorted(stars.values(), key=lambda x: (-x["priority"], x["tic"]))
    raw = json.dumps({"detectors": detectors, "targets": table}, separators=(",", ":"), allow_nan=False).encode()
    args.out.write_bytes(gzip.compress(raw, compresslevel=3, mtime=0))
    counts = Counter((row["cool"], len(row["frames"])) for row in table)
    sys.stdout.write(
        f"{len(table)} eligible targets, {counts}, {sum('error' in d for d in detectors)} missing detectors\n"
    )


if __name__ == "__main__":
    main()
