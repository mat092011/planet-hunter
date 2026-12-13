"""Apply the frozen search to the additional CTL sample, with resumable receipts."""

import hashlib
import json
import sys
import time
from pathlib import Path

import modal

folder = Path(__file__).parent
app = modal.App("planet-hunter-extension")
files = (
    "tess",
    "photometry",
    "survey",
    "qlp",
    "profiles",
    "residual",
    "transit_fit",
    "fold",
    "deep",
    "physical",
    "repeat",
    "recovery",
    "catalogs",
    "triage",
    "screen",
    "extend_scan",
)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "astropy==8.0.3",
        "bottleneck==1.6.1",
        "numpy==2.5.5",
        "requests==2.34.2",
        "scipy==1.18.1",
        "numba==0.68.1",
        "batman-package==2.5.3",
        "setuptools==80.10.2",
    )
    .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NUMBA_NUM_THREADS": "1"})
    .add_local_file(folder.parent / "physics.py", "/root/competition/planet/physics.py")
)
for f in files:
    image = image.add_local_file(folder / (f + ".py"), "/root/competition/planet/search/" + f + ".py")


@app.cls(image=image, cpu=1, memory=2500, region="us-east", max_containers=30, timeout=490, retries=0)
class Telescope:
    @modal.enter()
    def setup(self):
        from competition.planet.search import fold, tess  # noqa: PLC0415

        self.client = tess.session()
        fold.warm()

    @modal.method()
    def observe(self, job):
        from competition.planet.search import extend_scan  # noqa: PLC0415

        return extend_scan.scan(job, self.client)

    @modal.exit()
    def close(self):
        self.client.close()


def recipe():
    return hashlib.sha256(
        b"".join((folder / (f + ".py")).read_bytes().replace(b"\r\n", b"\n") for f in files)
    ).hexdigest()


def check(task):
    return hashlib.sha256(json.dumps(task, sort_keys=True, allow_nan=False).encode()).hexdigest()


@app.local_entrypoint()
def discover(root: str, group: str, start: int, end: int):
    src = Path(root)
    if group != "extension":
        raise ValueError("Check sample")
    data = src / "extension.jobs.json"
    expected = json.loads((folder / "extension.lock.json").read_bytes())["files"][data.name]
    if hashlib.sha256(data.read_bytes()).hexdigest() != expected:
        raise ValueError("Check locked cohort")
    roster = json.loads(data.read_bytes())
    if not 0 <= start < end <= len(roster) or end - start > 12000:
        raise ValueError("Check bounds")
    jobs = roster[start:end]
    out = src / f"{group}-{start}-{end}.jsonl"
    signature = recipe()
    hashes = {j["tic"]: check(j) for j in jobs}
    if len(hashes) != len(jobs) or any(set(j) != {"tic", "discovery"} for j in jobs):
        raise ValueError("Invalid request")
    seen = set()
    if out.exists():
        with out.open() as file:
            for line in file:
                x = json.loads(line)
                i = x["tic"]
                if x["code"] != signature or x["request"] != hashes.get(i) or i in seen:
                    raise ValueError("Stale records or repeated request")
                seen.add(i)
    todo = [j for j in jobs if j["tic"] not in seen]
    sys.stdout.write(f"{len(todo)} requested, {len(seen)} complete. Code {signature}\n")
    clock = time.monotonic()
    searched = 0
    with out.open("a", encoding="utf-8") as file:
        for index, result in enumerate(Telescope().observe.map(todo, order_outputs=False), 1):
            t = result["tic"]
            if result["request"] != hashes.get(t) or t in seen:
                raise ValueError("Mismatch")
            seen.add(t)
            searched += result["status"] == "searched"
            file.write(json.dumps({"code": signature, **result}, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            if index <= 4 or index % 40 == 0 or index == len(todo):
                sys.stdout.write(f"{index}/{len(todo)}, {searched} searched, {time.monotonic() - clock:.1f} s\n")
                sys.stdout.flush()
    if seen != hashes.keys():
        raise ValueError("Unreturned jobs")
