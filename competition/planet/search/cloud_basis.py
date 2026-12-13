"""Construct small reproducible correction tables from stars outside the full-frame evaluation."""

import hashlib
import json
import sys
import time
from pathlib import Path

import modal

app = modal.App("planet-hunter-ccd-calibration")
folder = Path(__file__).parent
files = ("tess.py", "survey.py", "photometry.py", "qlp.py", "cube.py", "image_search.py", "comparison.py")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2")
    .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
)
for f in files:
    image = image.add_local_file(folder / f, "/root/competition/planet/search/" + f)


@app.function(image=image, cpu=1, memory=1860, region="us-east", max_containers=6, timeout=420, retries=0)
def reference(job):
    from competition.planet.search import comparison  # noqa: PLC0415

    try:
        return comparison.estimate(job)
    except (ValueError, OSError) as exc:
        return {"frame": job["frame"], "error": str(exc)[:155]}, b""


@app.local_entrypoint()
def prepare(root: str, limit: int = 0):
    directory = Path(root)
    plans = json.loads((directory / "plan.json").read_bytes())
    if not 0 <= limit <= len(plans) or len(plans) > 128:
        raise ValueError("Check bounds")
    if any(len(p["stars"]) > 36 for p in plans):
        raise ValueError("Too many references")
    dest = directory / "measurements.jsonl"
    finished = set()
    if dest.exists():
        for obs in map(json.loads, dest.read_text().splitlines()):
            if "sha256" in obs:
                data = (directory / "comparison-{}-{}-{}.npz".format(*obs["frame"])).read_bytes()
                if hashlib.sha256(data).hexdigest() != obs["sha256"]:
                    raise ValueError("Changed basis")
                finished.add(tuple(obs["frame"]))
    jobs = [j for j in plans[: limit or len(plans)] if tuple(j["frame"]) not in finished]
    start = time.monotonic()
    failures = 0
    with dest.open("a", encoding="utf-8") as file:
        for i, (obs, result) in enumerate(reference.map(jobs, order_outputs=False), 1):
            if "error" in obs:
                failures += 1
                sys.stdout.write(f"{obs}\n")
            else:
                if hashlib.sha256(result).hexdigest() != obs["sha256"]:
                    raise ValueError("Data integrity")
                with (directory / "comparison-{}-{}-{}.npz".format(*obs["frame"])).open("xb") as table:
                    table.write(result)
                sys.stdout.write(
                    f"{i}/{len(jobs)} {obs['frame']} from {len(obs['sources'])} stars, kept {obs['kept']}/{obs['n']}, {time.monotonic() - start:.1f} s\n"
                )
            file.write(json.dumps(obs, allow_nan=False) + "\n")
            file.flush()
            sys.stdout.flush()
            if failures >= 4:
                raise RuntimeError("Too many failures")
