"""Locate a dimming in public full-frame pixels and retain every failed attempt."""

import argparse
import concurrent.futures
import sys
from pathlib import Path
from zipfile import BadZipFile

from competition.planet.search import deep_follow, pixels_cube, pixels_ffi, pixels_stack, prospect, tess


def measure(star, m, fit, folder, cache):
    i = star["tic"]
    s = m["sector"]
    out = folder / f"{i}-S{s}-fit.json"
    if out.exists():
        r = deep_follow.read(out)
        if any(fit[k] != r[k] for k in ("period", "epoch", "duration")) or r["sector"] != s or r["tic"] != i:
            raise ValueError("Source changed")
        return r
    try:
        r = pixels_ffi.vet_ffi(i, s, fit["period"], fit["epoch"], fit["duration"], cache / "pixels", gaia=True)
    except (ValueError, BadZipFile, OSError) as exc:
        # Some QLP clocks cannot be uniquely matched. Use the actual SPOC cube time.
        if isinstance(exc, ValueError) and "exposure matches" not in str(exc):
            raise
        a = dict(m, camera=int(m["camera"]), ccd=int(m["ccd"]))
        with tess.session() as cli:
            r = pixels_cube.evaluate(a, fit, cli, cache / "photometry", gaia=True)
        r["fallback_reason"] = type(exc).__name__ if isinstance(exc, OSError) else str(exc)[:155]
    prospect.write_once(out, prospect.encode(r))
    return r


def collect(dest, tics, limit, jobs):
    roster = deep_follow.subset(dest)
    folder = dest / "pixels"
    folder.mkdir(exist_ok=True)
    if not set(tics) <= roster.keys() or len(set(tics)) != len(tics):
        raise ValueError("Check targets")

    def analyze(tic):
        s = roster[tic]
        fit = deep_follow.read(dest / f"follow/{tic}.json")["trapezoid"]["fit"]
        metadata = s["observed"] + s["repeat_meta"]
        # Prefer shorter cadences, with the highest number of measurements.
        visits = sorted(metadata, key=lambda m: (-m["n"], m["sector"]))[:limit]
        results = []
        errors = []
        for m in visits:
            try:
                results.append(measure(s, m, fit, folder, dest.parent.parent))
            except (ValueError, KeyError, OSError, FloatingPointError, RuntimeError) as err:
                errors.append([m["sector"], str(err).split(" for url")[0][:140]])
        combined = pixels_stack.combine_pixels(results) if results else {}
        entry = {"sectors": results, "combined": combined, "failures": errors}
        (folder / f"{tic}-fit.json").write_bytes(prospect.encode(entry))
        sys.stdout.write(
            f"{tic} {len(results)} visits, {len(errors)} errors. {combined.get('status')}, {combined.get('offset_arcsec')} arcsec\n"
        )
        sys.stdout.flush()

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(analyze, tics))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--jobs", type=int, choices=(1, 2, 3, 4), default=2)
    p.add_argument("--limit", type=int, choices=range(1, 23), default=3)
    p.add_argument("tic", nargs="+", type=int)
    args = p.parse_args()
    collect(args.root, args.tic, args.limit, args.jobs)
