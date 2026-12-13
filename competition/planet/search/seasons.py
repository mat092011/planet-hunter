"""Lock every unused QLP season on stars that survive the photometric screen."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import photometry as ph
from competition.planet.search import qlp, residual, tess


def encode(data):
    return json.dumps(data, allow_nan=False, indent=2).encode() + b"\n"


def propose(root, tag, out):
    src = root / "field" / tag
    results = src / "results.json"
    records = []
    for r in json.loads(results.read_bytes()):
        if r["flags"]:
            continue
        folder = root / r["survey"]
        i = r["tic"]
        row = next(x for x in json.loads((folder / "ranked.json").read_bytes()) if x["tic"] == i)
        prior = set(row["discovery"]) | set(row["checked"])
        left = sorted(set(row["held"]) - prior)
        if not left:
            continue
        fit = next(
            x["joint"] for x in map(json.loads, (folder / "physical.jsonl").read_text().splitlines()) if x["tic"] == i
        )
        records.append(
            {
                "tic": i,
                "source": r["survey"],
                "used": sorted(prior),
                "new": left,
                "ephemeris": {k: fit[k] for k in ("period", "epoch", "duration")},
                "earlier_depth_ppm": fit["depth_ppm"],
                "ranks": r.get("ranks"),
                "evidence_review": (r.get("evidence") or {}).get("tuned"),
            }
        )
    proposal = {
        "wave": tag,
        "field_sha256": hashlib.sha256(results.read_bytes()).hexdigest(),
        "forecasts": records,
        "check": "Fixed box at the saved period, epoch and duration. Report event and sector counts and sign, raw and alternate apertures, half-phase, alternating depths and strongest-event removal. No timing changes.",
    }
    with out.open("xb") as f:
        f.write(encode(proposal))
    sys.stdout.write(f"{len(records)} projections. {sum(len(r['new']) for r in records)} unseen sectors\n")


def score(samples, timing):
    p, t, w = [timing[k] for k in ("period", "epoch", "duration")]
    result = {}
    for field in ("flux", "sap", "small", "large"):
        curves = []
        sector_stats = []
        for sec, (_, raw) in samples.items():
            if field not in raw:
                continue
            try:
                c = ph.flatten(raw["time"], raw[field], raw["err"], window=0.8)
            except ValueError:
                continue
            curves.append(c)
            sector_stats.append({"sector": int(sec), **ph.diagnostics(c, p, t, w)})
        if not curves:
            continue
        try:
            stats = residual.details(curves, p, t, w, full=True)
        except ValueError:
            continue
        values = np.array([r["depth_ppm"] for r in sector_stats if r["n"] > 0])
        stats["by_sector"] = sector_stats
        stats["equal_sector_mean"] = float(np.mean(values))
        stats["equal_sector_sem"] = float(np.std(values, ddof=1) / np.sqrt(len(values))) if len(values) > 1 else None
        result[field] = stats
    return result


def verify(root, path):
    plan = json.loads(path.read_bytes())
    for star in plan["forecasts"]:
        tic = star["tic"]
        if set(star["used"]) & set(star["new"]):
            raise ValueError("Check prior sectors")
        folder = root / "leads" / str(tic)
        folder.mkdir(exist_ok=True, parents=True)
        data, errors = {}, []
        with tess.session() as client:
            for sec in star["new"]:
                try:
                    data[sec] = qlp.download(qlp.pattern(sec).format(tic=tic), client, root / "photometry")
                except (KeyError, ValueError, OSError) as exc:
                    errors.append([sec, str(exc)[:155]])
        stats = score(data, star["ephemeris"])
        report = {
            "tic": tic,
            "prediction_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "meta": [m for m, _ in data.values()],
            "errors": errors,
            "measurements": stats,
        }
        with (folder / (plan["wave"] + "-held.json")).open("xb") as f:
            f.write(encode(report))
        for name, value in stats.items():
            sys.stdout.write(
                f"{tic} {name} {value['positive_sectors']}/{value['sectors']} sectors, {value['positive']}/{value['n']} events, {value['depth_ppm']:.1f} ± {value['err_ppm']:.1f}, odd-even {value['odd_even_sigma']}, secondary {value['secondary_snr']}\n"
            )
        sys.stdout.flush()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--prepare")
    opt = p.parse_args()
    if opt.prepare:
        propose(opt.root, opt.prepare, opt.plan)
    else:
        verify(opt.root, opt.plan)
