"""Run locked predictions on additional archival exposures. No ephemeris changes."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import future


def combine(rows):
    results = {}
    for col in ("flux", "small", "large"):
        events = [e for r in rows for e in r["bands"][col]["events"]]
        values = np.array([q["depth"] for q in events])
        if len(values) < 2:
            results[col] = {"n": len(events)}
            continue
        if len({e["cycle"] for e in events}) != len(events):
            raise ValueError("Overlapping observations")
        floor = np.linalg.norm([r["floor"] for r in events]) / len(events)
        stderr = values.std(ddof=1) / np.sqrt(len(events))
        results[col] = {
            "n": len(values),
            "depth": float(values.mean()),
            "positive": int(sum(values > 0)),
            "error": float(max(floor, stderr)),
            "without_deepest": float((values.sum() - values.max()) / (len(values) - 1)),
        }
    return results


def run(plan, root):
    for target in json.loads(plan.read_bytes()):
        folder = root / "leads" / str(target["tic"])
        folder.mkdir(parents=True, exist_ok=True)
        checks = []
        for sector, camera, ccd in target["frames"]:
            name = folder / f"S{sector}.lock.json"
            record = folder / f"S{sector}.json"
            if sector in target["prior_sectors"]:
                raise ValueError("Exposure overlap")
            job = dict(target, sector=sector, camera=camera, ccd=ccd)
            data = json.dumps(job, allow_nan=False).encode()
            if name.exists() and name.read_bytes() != data:
                raise ValueError("Check existing request")
            name.write_bytes(data)
            if not record.exists():
                future.run(name, root / "photometry", record)
            result = json.loads(record.read_bytes())
            if hashlib.sha256(data).hexdigest() != result["input_sha256"]:
                raise ValueError("Check saved prediction")
            if result["meta"]["tic"] != target["tic"] or result["meta"]["sector"] != sector:
                raise ValueError("Unexpected observation")
            checks.append(result)
            sys.stdout.flush()
        combined = combine(checks)
        (folder / (plan.stem + ".summary.json")).write_bytes(json.dumps(combined, allow_nan=False).encode())
        sys.stdout.write(f"{target['tic']} {combined['flux']}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    run(opt.plan, opt.root)
