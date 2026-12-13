"""Join the follow-up checks to every fixed repeat. Selection is never a planet label."""

import argparse
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from competition.planet.search import deep_rank, packets, prospect

HERE = Path(__file__).parent
KEYS = ("available", "fixed", "supported")
COHORTS = ("deep", "bright", "fast", "sky", "more")
AUDIT = ("catalog", "shorter", "longer", "offset", "alternating", "smooth", "duration")


def read(path):
    return json.loads(path.read_bytes())


def by_tic(rows):
    out = {r["tic"]: r for r in rows}
    if len(out) != len(rows):
        raise ValueError("Repeated TIC in one batch")
    return out


def catalog(path):
    out = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            tic = r["query"]["tic"]
            if tic in out:
                raise ValueError("Repeated TIC in lookup")
            c = r["counts"]
            out[tic] = [c["same_id_periods_or_aliases"], c["nearby_periods_or_aliases"]]
    return out


def record(x, fits, c, pos, short, long):
    t = fits["trapezoid"]
    warnings = t["warnings"]
    original = fits["original"]
    oe = original.get("odd_even_sigma")
    half = original.get("secondary_snr")
    ds = [m["divisor"] for m in short["tests"] if m["review"]]
    mult = long["multiple"] if long["repeated"] and long["delta"] > 25 else None
    tests = {
        "catalog": any(sum(v) > 0 for v in c),
        "shorter": bool(ds),
        "longer": bool(mult),
        "offset": pos["status"] == "offset",
        "alternating": (oe or 0) > 4 or (half or 0) > 4,
        "smooth": "smooth_as_good_on_holdout" in warnings,
        "duration": "longer_than_circular_envelope" in warnings,
    }
    return {
        "tic": x["tic"],
        "ranks": x["ranks"],
        "period": x["period"],
        "depth_ppm": x["depth"],
        "supported": x["supported"],
        "initial_catalog_counts": c,
        "position": pos["status"],
        "offset_arcsec": pos.get("offset_arcsec"),
        "position_snr": pos.get("signed_snr"),
        "position_flags": pos.get("flags", []),
        "multiplicity": mult,
        "intervening": ds,
        "alternating": oe,
        "opposite": half,
        "shape_flags": warnings,
        "flags": [k for k in AUDIT if tests[k]],
    }


def collect(root, part):
    path = root / packets.PARTS[part] / part
    fixed = by_tic([r for r in read(path / "results.json") if r["fixed"]])
    a, b = [catalog(path / (k + ".jsonl")) for k in ("registry", "tev3")]
    short, long = [by_tic(read(path / (k + ".json"))) for k in ("divisors", "multiples")]
    if part in ("deep1", "bright1"):
        positions = {i: read(path / "pixels" / f"{i}-fit.json")["combined"] for i in fixed}
    else:
        positions = by_tic(read(path / "spatial/positions.json"))
    if not fixed.keys() == a.keys() == b.keys() == short.keys() == long.keys() == positions.keys():
        raise ValueError(f"{part} has incomplete follow-up")
    rows = []
    for i, x in fixed.items():
        fit = read(path / "follow" / f"{i}.json")
        if fit["tic"] != i or positions[i]["tic"] != i or x["period"] != short[i]["initial"]["period"]:
            raise ValueError("Wrong star or epoch")
        rows.append(record(x, fit, [a[i], b[i]], positions[i], short[i], long[i]))
    return sorted(rows, key=lambda a: a["tic"])


def resample(values, reference, draws=20000):
    """Resample entire paired batches. The observing fields and priorities can overlap."""
    delta = np.asarray(values) - np.asarray(reference)
    if delta.ndim != 1 or len(delta) < 2:
        raise ValueError("Need several paired batches")
    rng = np.random.default_rng(74621)
    samples = rng.choice(delta, (draws, len(delta)), replace=True).sum(axis=1)
    return {
        "gains": delta.tolist(),
        "total": int(delta.sum()),
        "range": np.quantile(samples, [0.025, 0.975], method="nearest").tolist(),
    }


def group_metrics(metrics):
    out = {}
    for family in COHORTS:
        tables = [m for name, m in metrics.items() if name.startswith(family)]
        if not tables:
            continue
        first = tables[0]
        if any(m.keys() != first.keys() for m in tables):
            raise ValueError("Unmatched rankers")
        top = {}
        for key in first:
            top[key] = {}
            for k in ("20", "100", "all"):
                values = [m[key][k if k != "all" else str(max(map(int, m[key])))] for m in tables]
                top[key][k] = {v: sum(x[v] for x in values) for v in KEYS}
        n = sum(max(map(int, next(iter(m.values())))) for m in tables)
        result = {"ranked": n, "batches": len(tables), "counts": top}
        if family == "more" and len(tables) > 1:
            result["forecast_minus"] = {
                name: resample(
                    [m["forecast"]["100"]["fixed"] for m in tables], [m[name]["100"]["fixed"] for m in tables]
                )
                for name in ("forecast_base", "forecast_trees", "joint", "snr")
            }
        out[family] = result
    return out


def audit(rows):
    counts = Counter(k for x in rows for k in x["flags"])
    counts["any"] = sum(bool(x["flags"]) for x in rows)
    return {"n": len(rows), "positions": dict(Counter(x["position"] for x in rows)), "warnings": dict(counts)}


def verify(folder):
    """Recreate all fixed signals from the saved model ranking and flux measurements."""
    metrics = {}
    roster = {}
    for part, group in packets.PARTS.items():
        root = f"{group}/{part}/"
        path = folder / "batches" / f"{part}.zip"
        with zipfile.ZipFile(path) as z:
            checks = packets.inventory(part)
            if sorted(z.namelist()) != sorted(checks):
                raise ValueError(part)
            for name in ("predictions.json", "leads.json"):
                packets.validate(root + name, z.read(root + name), checks[root + name])
            leads = by_tic(json.loads(z.read(root + "leads.json")))
            predictions = by_tic(json.loads(z.read(root + "predictions.json")))
            outcomes = {}
            with z.open(root + "repeats.jsonl") as stream:
                for line in stream:
                    row = json.loads(line)
                    i = row["tic"]
                    ch = row["channels"]
                    if i in outcomes:
                        raise ValueError("Duplicate observation")
                    outcomes[i] = deep_rank.mark(leads[i]["signal"], ch.get("flux"), ch.get("sap"))
            if not outcomes.keys() == predictions.keys() == leads.keys():
                raise ValueError(part)
            metrics[part] = json.loads(z.read(root + "metrics.json"))
        ledger = by_tic(read(folder / "audit" / part / "signals.json"))
        if ledger.keys() != {i for i, r in outcomes.items() if r["fixed"]}:
            raise ValueError("Incomplete fixed set")
        for i, r in ledger.items():
            first = leads[i]["signal"]
            if (
                r["ranks"] != predictions[i]["ranks"]
                or r["supported"] != outcomes[i]["supported"]
                or r["period"] != first["period"]
                or r["depth_ppm"] != first["depth_ppm"]
            ):
                raise ValueError(f"Different prediction for {i}")
        roster[part] = audit(ledger.values())
    return {"surveys": group_metrics(metrics), "followup": roster}


def prepare(root, folder):
    summaries = {}
    metrics = {}
    for part, group in packets.PARTS.items():
        path = folder / "audit" / part
        path.mkdir(exist_ok=True, parents=True)
        rows = collect(root, part)
        summaries[part] = audit(rows)
        metrics[part] = read(root / group / part / "metrics.json")
        (path / "signals.json").write_bytes(prospect.encode(rows))
        sys.stdout.write(f"{part} {len(rows)}\n")
        sys.stdout.flush()
    result = {"surveys": group_metrics(metrics), "followup": summaries}
    (folder / "audit" / "summary.json").write_bytes(prospect.encode(result))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True, help="Research dataset with batches and audit")
    p.add_argument("--source", type=Path, help="Assemble from an original run")
    args = p.parse_args()
    if args.source:
        prepare(args.source, args.root)
    result = verify(args.root)
    if result != read(args.root / "audit" / "summary.json"):
        raise ValueError("Summary differs")
    for group, m in result["surveys"].items():
        sys.stdout.write(f"{group} {m['ranked']} ranked, {next(iter(m['counts'].values()))['all']}\n")
    sys.stdout.write(json.dumps(result["surveys"]["more"]["forecast_minus"]) + "\n")
