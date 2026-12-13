"""Evaluate frozen residual periods in independent sectors using CPU workers."""

import hashlib
import json
import sys
from pathlib import Path

import modal

app = modal.App("planet-hunter-companion-repeats")
folder = Path(__file__).parent
files = ("tess", "photometry", "survey", "qlp", "profiles", "residual")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2")
    .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
)
for f in files:
    image = image.add_local_file(folder / (f + ".py"), "/root/competition/planet/search/" + f + ".py")


@app.function(image=image, cpu=1, memory=1792, region="us-east", max_containers=8, timeout=420, retries=0)
def measure(job):
    import tempfile  # noqa: PLC0415

    from competition.planet.search import qlp, residual, tess  # noqa: PLC0415

    with tess.session() as client, tempfile.TemporaryDirectory() as path:
        records, curves, errors = residual.acquire(job, client, Path(path))
        raw_curves = []
        for r in records:
            name = r["name"]
            loader = qlp if r.get("product") == "QLP" else tess
            _, raw = loader.download(name, client, Path(path))
            try:
                raw_curves.append(residual.trimmed(raw, job["mask"], "sap")[0])
            except ValueError:
                continue
        tests = []
        for peak in job["peaks"]:
            row = peak.copy()
            for field, items in (("fit", curves), ("raw", raw_curves)):
                try:
                    row[field] = residual.details(items, peak["period"], peak["epoch"], peak["duration"], full=True)
                except ValueError as exc:
                    row[field + "_error"] = str(exc)[:155]
            tests.append(row)
        return {"tic": job["tic"], "observed": records, "errors": errors, "checks": tests}


@app.local_entrypoint()
def reserve(root: str):
    path = Path(root)
    lock = json.loads((folder / "additional.lock.json").read_bytes())
    for name, digest in lock["hashes"].items():
        if hashlib.sha256((path / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Check lock for {name}")
    jobs = json.loads((path / "reserved.json").read_bytes())
    if not 0 < len(jobs) == lock["n_hosts"] <= 2000:
        raise ValueError("Check limits")
    with (path / "reserve.jsonl").open("x", encoding="utf-8") as file:
        for i, row in enumerate(measure.map(jobs, order_outputs=False), 1):
            file.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            if i % 20 == 0 or i == len(jobs):
                sys.stdout.write(f"{i}/{len(jobs)}\n")
                sys.stdout.flush()
    if i != len(jobs):
        raise ValueError("Missing tests")
