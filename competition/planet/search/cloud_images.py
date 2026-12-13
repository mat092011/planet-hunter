"""Small cutouts in S3, measured on private CPU workers near the archive."""

import hashlib
import json
import os
import sys
import time
from functools import lru_cache
from itertools import batched
from pathlib import Path

import modal

app = modal.App("planet-hunter-images")
folder = Path(__file__).parent
files = ("tess.py", "survey.py", "photometry.py", "qlp.py", "cube.py", "image_search.py")
reference_env = os.environ.get("HALO_CCD_REFERENCE")
if reference_env:
    files += ("comparison.py", "profiles.py")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2")
    .env({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
)
for name in files:
    image = image.add_local_file(folder / name, "/root/competition/planet/search/" + name)
if reference_env:
    image = image.add_local_dir(
        Path(reference_env),
        "/root/ccd",
        ignore=lambda p: not (p.name.startswith("comparison-") and p.suffix == ".npz"),
    )
memory = {}


@lru_cache(maxsize=8)
def basis(key):
    from competition.planet.search import comparison  # noqa: PLC0415

    data = (Path("/root/ccd") / comparison.sector_name(key)).read_bytes()
    return comparison.decode(data), hashlib.sha256(data).hexdigest()


@app.function(image=image, cpu=1, memory=2432, region="us-east", max_containers=8, timeout=500, retries=0)
def measure(tasks, corrected=False):
    from competition.planet.search import image_search  # noqa: PLC0415

    return image_search.batch(tasks, memory, basis=basis if corrected else None)


@app.local_entrypoint()
def main(source: str, dest: str, start: int, end: int, batch_size: int = 12, control: bool = False):
    if control:
        records = [
            {"tic": 22529346, "ra": 107.6002312, "dec": -39.0972705, "frames": [[109, 3, 3, 211, 365]], "held": [7]}
        ]
    else:
        source = Path(source)
        targets = json.loads((source / "targets.json").read_bytes())
        if not (0 <= start < end <= len(targets)) or end - start > 20000 or not 1 <= batch_size <= 24:
            raise ValueError("Check bounds")
        records = targets[start:end]
    digest = hashlib.sha256(b"".join((folder / f).read_bytes().replace(b"\r\n", b"\n") for f in files))
    if reference_env:
        # Pin the complete calibration set, including files used by other batches of the same campaign.
        used = {tuple(v[:3]) for r in records for v in r["frames"]}
        have = set()
        for item in sorted(Path(reference_env).glob("comparison-*.npz")):
            have.add(tuple(map(int, item.stem.split("-")[1:])))
            digest.update(item.name.encode())
            digest.update(item.read_bytes())
        if used - have:
            raise ValueError(f"Missing comparison sets {used - have}")
    sha = digest.hexdigest()
    path = Path(dest)
    done = set()
    allowed = {t["tic"] for t in records}
    if path.exists():
        with path.open() as file:
            for line in file:
                record = json.loads(line)
                if record["program"] != sha or record["tic"] not in allowed or record["tic"] in done:
                    raise ValueError("Different program or repeated index")
                done.add(record["tic"])
    pending = sorted((r for r in records if r["tic"] not in done), key=lambda r: [tuple(v[:3]) for v in r["frames"]])
    sys.stdout.write(f"{len(pending)} to go, program {sha}\n")
    errors, n = 0, 0
    start_time = time.monotonic()
    with path.open("a", encoding="utf-8") as file:
        for group in measure.map(
            batched(pending, batch_size), kwargs={"corrected": bool(reference_env)}, order_outputs=False
        ):
            for obs in group:
                if obs["tic"] in done or obs["tic"] not in allowed:
                    raise ValueError("Unexpected target")
                done.add(obs["tic"])
                n += 1
                errors += int(obs["status"] == "error")
                file.write(json.dumps({"program": sha, **obs}, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            if n <= 120 or n % 120 == 0:
                sys.stdout.write(f"{n} stars, {errors} errors after {time.monotonic() - start_time:.1f} s\n")
                sys.stdout.flush()
            if n >= 48 and errors > 0.1 * n:
                raise RuntimeError("Too many errors")
    if len(done) != len(records):
        raise RuntimeError("Incomplete run")
    sys.stdout.write(f"{len(done)} records, {errors} errors in new batch\n")
