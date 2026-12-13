"""Follow the 11 small-radius proposals in the stored TESS pointings."""

import argparse
import concurrent.futures
import json
import sys
from pathlib import Path

from competition.planet.search import loss, precise, prospect, stamps

PLAN = Path(__file__).with_name("small.lock.json")


def tasks(star):
    """Treat all existing assignments, including unused visits, as seen."""
    tic = star["tic"]
    visits = {v[0] for v in star["detectors"]}
    seen = set(star["used"])
    proposed = set(star["new"])
    if (
        len(visits) != len(star["detectors"])
        or len(seen) != len(star["used"])
        or len(proposed) != len(star["new"])
        or proposed != visits - seen
    ):
        raise ValueError("Check detector assignments")
    return [(tic, *row, star["ra"], star["dec"]) for row in star["detectors"]]


def acquire(root, plan, jobs):
    """Fetch only the locked detectors. Retain the reason for every absent visit."""
    wanted = [(entry[1] not in t["new"], entry) for t in plan for entry in tasks(t)]
    rows = {t["tic"]: [] for t in plan}
    if len(rows) != len(plan):
        raise ValueError("Repeated target")
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = {pool.submit(stamps.extract, root, entry): entry for _, entry in sorted(wanted)}
        for count, future in enumerate(concurrent.futures.as_completed(pending), 1):
            tic, sector = pending[future][:2]
            try:
                r = future.result()
            except (OSError, ValueError, RuntimeError) as err:
                r = {"tic": tic, "sector": sector, "failure": str(err).split(" for url")[0][:160]}
            rows[tic].append(r)
            sys.stdout.write(f"{count}/{len(pending)} {tic} S{sector} {r.get('failure', r.get('good'))}\n")
            sys.stdout.flush()
    for t in plan:
        records = sorted(rows[t["tic"]], key=lambda r: r["sector"])
        (root / "exterior" / "cubes" / str(t["tic"]) / "log.json").write_bytes(prospect.encode(records))


def compare(series, timing, new, channels):
    """Compare equal-weight event means. These apertures measure many of the same pixels."""
    rows = loss.fit_events(series, timing)
    groups = {
        "new": [r for r in rows if r[0] in new],
        "prior": [r for r in rows if r[0] not in new],
        "all": rows,
        "odd": [r for r in rows if r[1] % 2],
        "even": [r for r in rows if r[1] % 2 == 0],
        "opposite": loss.fit_events(series, timing, shift=0.5),
        "quadratic": loss.fit_events(series, timing, order=2),
    }
    for start in range(1, 100, 13):
        groups[str(start)] = [r for r in rows if start <= r[0] < start + 13]
    return {str(name): {key: loss.describe(v, i) for key, v in groups.items()} for i, name in enumerate(channels)}


def analyze(root, target):
    tic = target["tic"]
    folder = root / "exterior" / "cubes" / str(tic)
    records = json.loads((folder / "log.json").read_bytes())
    if sorted((r["tic"], r["sector"]) for r in records) != sorted(r[:2] for r in tasks(target)):
        raise ValueError("Coverage mismatch")
    timing = target["timing"]
    series, spatial, failures = [], [], []
    for record in records:
        if "failure" in record:
            failures.append(record)
            continue
        try:
            series.append(loss.source(root, record))
        except ValueError as exc:
            if "Too few valid measurements" not in str(exc):
                raise
            failures.append({"sector": record["sector"], "aperture": str(exc)})
        try:
            spatial.append(precise.extract(root, record, timing, tic=tic)[0])
        except ValueError as exc:
            if not str(exc).startswith(("Too few", "Check time ordering")):
                raise
            failures.append({"sector": record["sector"], "spatial": str(exc)})
    new = target["new"]
    return {
        "tic": tic,
        "aperture": compare(series, timing, new, loss.RADII),
        "spatial": compare(spatial, timing, new, [c[0] for c in precise.CONFIGS]),
        "failures": failures,
        "observed": [r[0] for r in series],
        "missing_from_pointing_list": sorted(set(target["used"]) - {r["sector"] for r in records}),
        "spatial_visits": [r[0] for r in spatial],
    }


def compact(root, results):
    """Keep immutable pixel digests and the measurements used in the short report."""
    plan = json.loads(PLAN.read_bytes())["targets"]
    if [t["tic"] for t in plan] != [r["tic"] for r in results]:
        raise ValueError("Check measurement order")
    evidence = []
    for r in results:
        log = root / "exterior" / "cubes" / str(r["tic"]) / "log.json"
        records = json.loads(log.read_bytes())
        digests = {str(x["sector"]): x["sha256"] for x in records if "failure" not in x}
        summary = {k: r[k] for k in ("tic", "failures", "missing_from_pointing_list", "spatial_visits")}
        summary["sha256"] = digests
        summary["aperture_2_25"] = {k: r["aperture"]["2.25"][k] for k in ("new", "all")}
        summary["nominal"] = {
            k: r["spatial"]["nominal"][k] for k in ("new", "all", "odd", "even", "opposite", "quadratic")
        }
        evidence.append(summary)
    return {"plan_sha256": prospect.digest(PLAN), "stars": evidence}


def run(root, jobs, fetch):
    plan = json.loads(PLAN.read_bytes())["targets"]
    out = root / "small"
    out.mkdir(exist_ok=True, parents=True)
    if fetch:
        acquire(root, plan, jobs)
    results = []
    for target in plan:
        row = analyze(root, target)
        results.append(row)
        new, total = row["aperture"]["2.25"]["new"], row["spatial"]["nominal"]["all"]
        sys.stdout.write(f"{row['tic']} {len(row['observed'])} visits\n")
        for label, x in [("new", new), ("all", total)]:
            if x:
                sys.stdout.write(f"{label} {x['positive']}/{x['n']} {x['mean']:.4f} +/- {x['error']:.4f}\n")
        sys.stdout.flush()
    (out / "results.json").write_bytes(prospect.encode(results))
    (out / "summary.json").write_bytes(prospect.encode(compact(root, results)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=4)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    run(args.root, args.jobs, args.fetch)
