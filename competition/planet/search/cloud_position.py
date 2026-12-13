"""Bounded public image extraction for fixed repeats. Receives no flags, labels or model scores."""

import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import modal

app = modal.App("planet-hunter-positions")
folder = Path(__file__).parent
files = (
    "cube",
    "tess",
    "photometry",
    "survey",
    "qlp",
    "pixels",
    "pixels_ffi",
    "pixels_cube",
    "pixels_measure",
    "pixels_gaia",
    "pixels_stack",
)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2", "scipy==1.18.1")
    .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
)
for name in files:
    image = image.add_local_file(folder / (name + ".py"), "/root/competition/planet/search/" + name + ".py")


def digest(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, allow_nan=False).encode()).hexdigest()


@app.cls(image=image, cpu=1, memory=3300, timeout=850, retries=0, region="us-east", max_containers=8)
class Sky:
    @modal.enter()
    def setup(self):
        from competition.planet.search import tess  # noqa: PLC0415

        self.client = tess.session()

    @modal.exit()
    def close(self):
        self.client.close()

    @modal.method()
    def observe(self, job):
        from competition.planet.search import pixels_cube  # noqa: PLC0415

        reports = []
        failures = []
        for m in job["visits"]:
            try:
                with tempfile.TemporaryDirectory() as cache:
                    result = pixels_cube.evaluate(m, job["timing"], self.client, cache)
                    json.dumps(result, allow_nan=False)
                    reports.append(result)
            except (ValueError, KeyError, OSError, FloatingPointError, RuntimeError) as err:
                failures.append([m["sector"], type(err).__name__ + " " + str(err).split(" for url")[0][:140]])
        return {"tic": job["tic"], "sectors": reports, "failures": failures, "request": digest(job)}


@app.local_entrypoint()
def measure(root: str):
    src = Path(root) / "spatial"
    tasks = json.loads((src / "requests.json").read_bytes())["jobs"]
    signature = hashlib.sha256(
        b"".join((folder / (f + ".py")).read_bytes().replace(b"\r\n", b"\n") for f in files + ("cloud_position",))
    ).hexdigest()
    ids = {j["tic"]: digest(j) for j in tasks}
    if not 1 <= len(tasks) <= 500 or len(ids) != len(tasks) or any(len(j["visits"]) > 24 for j in tasks):
        raise ValueError("Check queue")
    seen = set()
    out = src / "coordinates.jsonl"
    if out.exists():
        with out.open() as stream:
            for line in stream:
                item = json.loads(line)
                i = item["tic"]
                if item["code"] != signature or ids.get(i) != item["request"] or i in seen:
                    raise ValueError("Changed inputs or duplicate")
                seen.add(i)
    jobs = [j for j in tasks if j["tic"] not in seen]
    start = time.monotonic()
    sys.stdout.write(f"Remaining {len(jobs)} stars. Code {signature}\n")
    with out.open("a", encoding="utf-8", newline="\n") as file:
        for index, item in enumerate(Sky().observe.map(jobs, order_outputs=False), 1):
            i = item["tic"]
            if ids.get(i) != item["request"] or i in seen:
                raise ValueError("Unexpected star")
            seen.add(i)
            file.write(json.dumps({**item, "code": signature}, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            sys.stdout.write(
                f"{index}/{len(jobs)} {i} {len(item['sectors'])} visits {len(item['failures'])} missing, {time.monotonic() - start:.1f} s\n"
            )
            sys.stdout.flush()
    if seen != ids.keys():
        raise ValueError("Incomplete run")
