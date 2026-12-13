"""Use only signed, fixed-ephemeris requests in the follow-up worker."""

import hashlib
import json
import sys
import time
from pathlib import Path

import modal

folder = Path(__file__).parent
app = modal.App("planet-hunter-visit-check")
files = ("tess", "photometry", "survey", "qlp", "profiles", "residual", "transit_fit", "fold", "deep", "deep_reserve")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2", "scipy==1.18.1", "numba==0.68.1"
    )
    .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NUMBA_NUM_THREADS": "1"})
    .add_local_file(folder.parent / "physics.py", "/root/competition/planet/physics.py")
)
for f in files:
    image = image.add_local_file(folder / (f + ".py"), "/root/competition/planet/search/" + f + ".py")


@app.cls(image=image, cpu=1, memory=1820, max_containers=12, timeout=390, retries=0, region="us-east")
class Measure:
    @modal.enter()
    def setup(self):
        from competition.planet.search import tess  # noqa: PLC0415

        self.client = tess.session()

    @modal.method()
    def observe(self, task):
        from competition.planet.search import deep_reserve  # noqa: PLC0415

        return deep_reserve.observe(task, self.client)

    @modal.exit()
    def close(self):
        self.client.close()


@app.local_entrypoint()
def verify(root: str, part: str):
    if not part.isalnum():
        raise ValueError("Invalid sample name")
    src = Path(root) / part
    seal = json.loads((folder / (part + ".lock.json")).read_bytes())
    for name, value in seal["hashes"].items():
        if hashlib.sha256((src / name).read_bytes()).hexdigest() != value:
            raise ValueError(f"{name} changed")
    data = json.loads((src / "checks.json").read_bytes())
    hashes = {
        x["tic"]: hashlib.sha256(json.dumps(x, sort_keys=True, allow_nan=False).encode()).hexdigest() for x in data
    }
    if not 0 < len(hashes) == len(data) <= 12000 or part != seal["part"]:
        raise ValueError("Check input")
    out = src / "repeats.jsonl"
    signature = hashlib.sha256(
        b"".join((folder / (f + ".py")).read_bytes().replace(b"\r\n", b"\n") for f in files)
    ).hexdigest()
    seen = set()

    def validate(r):
        if r["tic"] in seen or hashes.get(r["tic"]) != r["request"] or r["code"] != signature:
            raise ValueError("Invalid measurement")
        seen.add(r["tic"])

    if out.exists():
        with out.open() as file:
            for line in file:
                validate(json.loads(line))
    todo = [r for r in data if r["tic"] not in seen]
    start = time.monotonic()
    sys.stdout.write(f"{len(todo)} requests. Code {signature}\n")
    with out.open("a", encoding="utf-8") as file:
        for i, r in enumerate(Measure().observe.map(todo, order_outputs=False), 1):
            record = {"code": signature, **r}
            validate(record)
            file.write(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            if i <= 2 or i % 120 == 0 or i == len(todo):
                sys.stdout.write(f"{i}/{len(todo)}, {time.monotonic() - start:.1f} s\n")
                sys.stdout.flush()
    if seen != hashes.keys():
        raise ValueError("Missing measurements")
