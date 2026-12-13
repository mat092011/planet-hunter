"""Materialize only the requested discovery visits. Keep reserves out of worker requests."""

import argparse
import json
from pathlib import Path

from competition.planet.search import deep, prospect


def prepare(root):
    lock = root / "deep.lock.json"
    hashes = json.loads(lock.read_bytes())
    if any(prospect.digest(root / name) != sha for name, sha in hashes.items()):
        raise ValueError("Sample has changed")
    controls, faint = deep.samples(json.loads((root / "faint.json").read_bytes()))
    groups = {"injected": controls, "faint": faint}
    for group in ("known", "bright"):
        groups[group] = json.loads((root / (group + ".json")).read_bytes())
    seen = set()
    for group, rows in groups.items():
        name = group + ".jobs.json"
        if set(prospect.unique(rows)) & seen:
            raise ValueError("Sample overlap")
        seen.update(r["tic"] for r in rows)
        for r in rows:
            if set(r["discovery"]) & set(r["held"] + r["unused"]):
                raise ValueError("Visit overlap")
        payload = prospect.encode([deep.request(r) for r in rows])
        path = root / name
        prospect.write_once(path, payload)
        hashes[name] = prospect.digest(path)
    prospect.write_once(
        Path(__file__).with_name(lock.name), (json.dumps(hashes, indent=2, sort_keys=True) + "\n").encode()
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    opt = p.parse_args()
    prepare(opt.root)
