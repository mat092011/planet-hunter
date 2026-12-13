"""Measure catalog stars without passing labels or periods to the detector."""

import json
import sys
import time
from itertools import batched
from pathlib import Path

import modal

app = modal.App("planet-hunter-controls")
folder = Path(__file__).parent
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2")
    .env({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
)
for name in ("photometry", "tess", "survey", "qlp", "profiles", "scout_data"):
    image = image.add_local_file(folder / f"{name}.py", f"/root/competition/planet/search/{name}.py")


@app.function(image=image, cpu=1, memory=1536, region="us-east", max_containers=8, timeout=420, retries=0)
def measure(batch):
    import requests  # noqa: PLC0415

    from competition.planet.search import scout_data  # noqa: PLC0415

    with requests.Session() as client:
        return [scout_data.evaluate(job, client) for job in batch]


@app.local_entrypoint()
def main(directory: str):
    source = Path(directory)
    jobs = json.loads((source / "jobs.json").read_bytes())
    if not 1 <= len(jobs) <= 5000 or any(set(row) != {"tic", "files"} for row in jobs):
        raise ValueError("Check input format")
    dest = source / "observed.jsonl"
    seen = set()
    if dest.exists():
        with dest.open() as file:
            for line in file:
                record = json.loads(line)
                if record["tic"] in seen:
                    raise ValueError("Duplicate record")
                seen.add(record["tic"])
    clock = time.monotonic()
    with dest.open("a", encoding="utf-8") as file:
        pending = (row for row in jobs if row["tic"] not in seen)
        for group in measure.map(batched(pending, 10), order_outputs=False):
            for row in group:
                if row["tic"] in seen:
                    raise ValueError("Duplicate result")
                seen.add(row["tic"])
                file.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            if len(seen) % 100 == 0 or len(seen) <= 20:
                sys.stdout.write(f"{len(seen)} controls processed in {time.monotonic() - clock:.1f} s\n")
    if len(seen) != len(jobs):
        raise RuntimeError("Incomplete observation list")
