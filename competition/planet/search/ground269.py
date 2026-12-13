"""Follow the 3.360312-day candidate at a fixed clock in older infrared and optical releases."""

import argparse
import sys
from pathlib import Path

import numpy as np
from astropy.coordinates import SkyCoord

from competition.planet.search import bands294 as bands
from competition.planet.search import ground294 as ground
from competition.planet.search import photometry, prospect

TARGET = (68.72478676109817, -81.4042171881802)
CLOCK = {
    "period": 3.360312406704486,
    "epoch": 3162.4647359783935,
    "duration": 1.3397809241754803 / 24,
    "ingress_fraction": 0.5,
}


def measure(data, phase=0.0, *, parity=None, fit=CLOCK):
    t, y, labels, original = data
    x, c = bands.template(t, phase, fit)
    if parity is not None:
        keep = (c % 2 == parity) | (x == 0)
        x, c, labels, y = [v[keep] for v in (x, c, labels, y)]
    inside = x > 0
    events = np.unique(c[inside])
    z = bands.solve(y, x, labels, c)
    summary = {"fetched": original, "valid": len(t), "in": int(inside.sum()), "cycles": events.tolist()}
    if not z:
        return summary
    depth, *scales = z
    omit = []
    for i in events:
        k = c != i
        result = bands.solve(y[k], x[k], labels[k], c[k])
        if result is not None:
            omit.append(result[0] * 1000)
    return {
        **summary,
        "depth_ppt": depth * 1000,
        "sigmas_ppt": [v * 1000 for v in scales],
        "leave_range_ppt": [min(omit), max(omit)] if omit else None,
    }


def checks(data):
    all_events = measure(data)
    other = []
    for shift in np.arange(1, 600) / 600:
        if min(shift, 1 - shift) * CLOCK["period"] < 2.6 * CLOCK["duration"]:
            continue
        x, c = bands.template(data[0], float(shift), CLOCK)
        z = bands.solve(data[1], x, data[2], c)
        if z:
            other.append(1000 * z[0])
    result = {
        "all": all_events,
        "half": measure(data, 0.5),
        "even": measure(data, parity=0),
        "odd": measure(data, parity=1),
    }
    if "depth_ppt" in all_events and len(other) > 4:
        noise = [float(np.std(other, ddof=1)), float(photometry.scatter(np.asarray(other)))]
        result.update(
            shifted_sigma_ppt=noise,
            error_ppt=max(*noise, *all_events["sigmas_ppt"]),
            controls=len(other),
            at_least_as_deep=sum(d >= all_events["depth_ppt"] for d in other),
        )
    return result


def run(folder):
    data = bands.wise(folder, SkyCoord(*TARGET, unit="deg"))
    data.update(bands.asas(folder, "asas-91788776.parquet"))
    results = {name: checks(values) for name, values in data.items()}
    for name, q in results.items():
        sys.stdout.write(f"{name} {q['all']} error {q.get('error_ppt')}\n")
    (folder / "measure.json").write_bytes(prospect.encode(results))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    base = args.root / "exterior" / "ground269"
    if args.fetch:
        ground.metadata(base, TARGET)
        ground.neowise(base, TARGET)
        ground.optical(base, TARGET)
    run(base)
