"""Distribute independent photometric searches. No trials or uploads of predictions outside this app."""

import hashlib
import json
import sys
import time
from itertools import batched
from pathlib import Path

import modal

app = modal.App("planet-hunter-photometry")
folder = Path(__file__).parent
files = ("tess.py", "photometry.py", "survey.py")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2")
    .env({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
)
extras = ("qlp.py", "recovery.py", "repeat.py")
for name in files + extras:
    image = image.add_local_file(folder / name, "/root/competition/planet/search/" + name)


@app.function(image=image, cpu=1, memory=1536, region="us-east", max_containers=12, timeout=300, retries=0)
def measure(jobs):
    from competition.planet.search import qlp, survey  # noqa: PLC0415

    return (qlp if jobs[0][1][0].startswith("hlsp_qlp") else survey).run_batch(jobs)


@app.function(image=image, cpu=1, memory=2048, region="us-east", max_containers=8, timeout=360, retries=0)
def confirm(jobs):
    from competition.planet.search import qlp, repeat, tess  # noqa: PLC0415

    product = qlp if jobs[0]["hold_names"][0].startswith("hlsp_qlp") else tess
    return repeat.map_checks(jobs, source=product.download)


@app.local_entrypoint()
def main(source: str, dest: str, start: int, end: int, batch_size: int = 24):
    directory = Path(source)
    rows = json.loads((directory / "targets.json").read_text())
    patterns = json.loads((directory / "patterns.json").read_text())
    if not (0 <= start < end <= len(rows)) or end - start > 40000 or not 1 <= batch_size <= 48:
        raise ValueError("Check bounds and batch size")
    scripts = files + (("qlp.py",) if next(iter(patterns.values())).startswith("hlsp_qlp") else ())
    program = hashlib.sha256(b"".join((folder / f).read_bytes().replace(b"\r\n", b"\n") for f in scripts))
    run_id = program.hexdigest()
    results = Path(dest)
    done = set()
    jobs = [(r["tic"], [patterns[str(s)].format(tic=r["tic"]) for s in r["discovery"]]) for r in rows[start:end]]
    expected = dict(jobs)
    if results.exists():
        for line in results.read_text().splitlines():
            record = json.loads(line)
            if record["program"] != run_id or record["names"] != expected.get(record["tic"]):
                raise ValueError("Existing output belongs to another run")
            done.add(record["tic"])
    pending = [job for job in jobs if job[0] not in done]
    sys.stdout.write(f"Source {run_id}, remaining {len(pending)}\n")
    clock = time.monotonic()
    errors = 0
    count = 0
    with results.open("a", encoding="utf-8") as file:
        for batch in measure.map(batched(pending, batch_size), order_outputs=False):
            for result in batch:
                tic = result["tic"]
                if tic in done:
                    raise ValueError("Duplicate result")
                done.add(tic)
                count += 1
                errors += int(result["status"] == "error")
                file.write(
                    json.dumps(
                        dict(program=run_id, names=expected[tic], **result), allow_nan=False, separators=(",", ":")
                    )
                    + "\n"
                )
            file.flush()
            if count <= 96 or count % 240 == 0:
                sys.stdout.write(f"{count} TICs, {errors} errors, {time.monotonic() - clock:.1f} s\n")
                sys.stdout.flush()
            if count >= 64 and errors > 0.1 * count:
                raise RuntimeError("Too many download errors")
    if len(done) != len(jobs):
        raise RuntimeError("Incomplete run")
    sys.stdout.write(f"Done {len(done)}, new errors {errors}\n")


@app.local_entrypoint()
def recheck(source: str, dest: str):
    tasks = json.loads(Path(source).read_bytes())
    if not tasks or len(tasks) > 12000 or len({x["tic"] for x in tasks}) != len(tasks):
        raise ValueError("Check holdout list")
    total = 0
    with Path(dest).open("x", encoding="utf-8") as file:
        for batch in confirm.map(batched(tasks, 12), order_outputs=False):
            for record in batch:
                file.write(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
                total += 1
            file.flush()
            if total % 120 == 0:
                sys.stdout.write(f"{total} held-out checks\n")
    if total != len(tasks):
        raise ValueError("Incomplete follow-up")
    sys.stdout.write(f"Finished {total} checks\n")
