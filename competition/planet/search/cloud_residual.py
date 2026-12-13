"""Run the residual discovery and post-lock follow-up analyses on CPU workers."""

import hashlib
import json
import sys
import time
from pathlib import Path

import modal

app = modal.App("planet-hunter-companions")
folder = Path(__file__).parent
files = ("tess", "photometry", "survey", "qlp", "profiles", "residual")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2")
    .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
)
for f in files:
    image = image.add_local_file(folder / (f + ".py"), "/root/competition/planet/search/" + f + ".py")


@app.function(image=image, cpu=1, memory=1792, region="us-east", max_containers=20, timeout=420, retries=0)
def measure(job):
    from competition.planet.search import residual, tess  # noqa: PLC0415

    with tess.session() as client:
        return residual.run(job, client)


def payload(row, patterns):
    # This thin launcher has no local numerical dependencies. Only discovery file names are sent.
    if set(row["discovery"]) & set(row["held"]):
        raise ValueError("Check split")
    job = {k: row[k] for k in ("tic", "radius", "mask")}
    job["files"] = []
    for sector in row["discovery"]:
        tic = row["tic"]
        v = 2 if 74 <= sector <= 79 else 1
        qlp = f"hlsp_qlp_tess_ffi_s{sector:04d}-{tic:016d}_tess_v0{v}_llc.fits"
        job["files"].append([sector, patterns[str(sector)].format(tic=tic), qlp])
    return job


@app.local_entrypoint()
def search(root: str, part: str, limit: int = 0):
    if part not in ("controls", "residual"):
        raise ValueError("Choose a discovery sample")
    path = Path(root)
    rows = json.loads((path / (part + ".json")).read_bytes())
    patterns = json.loads((path / "patterns.json").read_bytes())
    if not 0 <= limit <= len(rows) or not 1 <= len(rows) <= 2500:
        raise ValueError("Check bounds")
    jobs = [payload(r, patterns) for r in rows[: limit or len(rows)]]
    code = hashlib.sha256(
        b"".join((folder / (f + ".py")).read_bytes().replace(b"\r\n", b"\n") for f in files)
    ).hexdigest()
    digests = {j["tic"]: hashlib.sha256(json.dumps(j, sort_keys=True).encode()).hexdigest() for j in jobs}
    dest = path / (part + ".jsonl")
    done = set()
    if dest.exists():
        for line in dest.read_text().splitlines():
            result = json.loads(line)
            t = result["tic"]
            if result["code"] != code or result["request"] != digests.get(t) or t in done:
                raise ValueError("Different or duplicated job")
            done.add(t)
    todo = [r for r in jobs if r["tic"] not in done]
    sys.stdout.write(f"{part}: {len(todo)} pending, {code}\n")
    clock = time.monotonic()
    searched = 0
    with dest.open("a", encoding="utf-8") as file:
        for index, result in enumerate(measure.map(todo, order_outputs=False), 1):
            t = result["tic"]
            if t in done or t not in digests:
                raise ValueError("Duplicate or unknown star")
            done.add(t)
            searched += result["status"] == "searched"
            file.write(
                json.dumps(dict(code=code, request=digests[t], **result), allow_nan=False, separators=(",", ":"))
                + "\n"
            )
            file.flush()
            if index % 20 == 0 or index < 4 or index == len(todo):
                sys.stdout.write(f"{index}/{len(todo)}, searched {searched}, {time.monotonic() - clock:.1f} s\n")
                sys.stdout.flush()
            if index >= 60 and searched < index * 0.25:
                raise RuntimeError("Too many missing observations")
    if len(done) != len(jobs):
        raise ValueError("Incomplete run")
