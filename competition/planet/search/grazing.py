"""Check a V-shaped lead from the faint sample. Count flux loss in electrons per second."""

import argparse
import concurrent.futures
import json
import sys
from pathlib import Path

from competition.planet.search import loss, prospect, stamps


def analyze(root):
    lock = json.loads((stamps.HERE / "grazing.lock.json").read_bytes())
    star = lock["targets"][0]
    tic = star["tic"]
    if prospect.digest(root / "deep" / "deep4" / "follow" / f"{tic}.json") != star["fit_sha256"]:
        raise ValueError("Check prior")
    outside = {r["sector"] for r in star["visits"]}
    if len(outside) != 7 or outside & set(star["used"]):
        raise ValueError("Repeated measurements")
    return measure(root, star)


def measure(root, star):
    """Use exactly one predetermined timing for all the requested full-frame visits."""
    tic = star["tic"]
    outside = {r["sector"] for r in star["visits"]}
    items = stamps.tasks(root, {"targets": [star]})
    if outside & set(star["used"]) or {t[1] for t in items} != outside | set(star["used"]):
        raise ValueError("Check exposure split")
    out = root / "exterior" / "cubes" / str(tic)
    records = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        future = {pool.submit(stamps.extract, root, entry): entry for entry in items}
        for f in concurrent.futures.as_completed(future):
            i, s = future[f][:2]
            try:
                entry = f.result()
            except (OSError, ValueError, RuntimeError) as exc:
                entry = {"tic": i, "sector": s, "failure": str(exc).split(" for url")[0][:160]}
            records.append(entry)
            sys.stdout.write(f"{len(records)}/{len(future)} S{s} {entry.get('failure', entry.get('good'))}\n")
            sys.stdout.flush()
    records.sort(key=lambda t: t["sector"])
    (out / "log.json").write_bytes(prospect.encode(records))
    series = [loss.source(root, r) for r in records if "failure" not in r]
    fit = star["timing"]
    d = loss.fit_events(series, fit)
    b = loss.fit_events(series, fit, shift=0.5)
    results = {"tic": tic, "sectors": [s for s, *_ in series]}
    for name, poolsec in [("added", outside), ("prior", set(star["used"])), ("all", outside | set(star["used"]))]:
        measured = [e for e in d if e[0] in poolsec]
        groups = {
            "both": measured,
            "even": [e for e in measured if e[1] % 2 == 0],
            "odd": [e for e in measured if e[1] % 2],
            "opposite": [e for e in b if e[0] in poolsec],
        }
        results[name] = {
            str(r): {key: loss.describe(rows, k) for key, rows in groups.items()} for k, r in enumerate(loss.RADII)
        }
    (out / "report.json").write_bytes(prospect.encode(results))
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    res = analyze(opt.root)
    for k in ("added", "prior", "all"):
        sys.stdout.write(
            k
            + " "
            + " ".join(
                f"{key} {d['positive']}/{d['n']} {d['mean']:.3f}+/-{d['error']:.3f}"
                for key, d in res[k]["2.25"].items()
                if d
            )
            + "\n"
        )
