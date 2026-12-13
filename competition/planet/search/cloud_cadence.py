"""Separate, resumable CPU jobs for two-minute search and the locked test."""

import hashlib
import json
import sys
import time
from pathlib import Path

import modal

app = modal.App("planet-hunter-two-minute")
folder = Path(__file__).parent
files = ("tess", "photometry", "survey", "qlp", "profiles", "residual", "transit_fit", "fold", "deep", "cadence")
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


@app.cls(image=image, cpu=1, memory=2600, region="us-east", max_containers=24, timeout=430, retries=0)
class Scanner:
    @modal.enter()
    def setup(self):
        from competition.planet.search import fold, tess  # noqa: PLC0415

        self.client = tess.session()
        fold.warm()

    @modal.method()
    def search(self, job, patterns, test):
        from competition.planet.search import cadence  # noqa: PLC0415

        run = cadence.reserve if test else cadence.scan
        return run(job, patterns, self.client)

    @modal.exit()
    def close(self):
        self.client.close()


def digest(job):
    return hashlib.sha256(json.dumps(job, sort_keys=True, allow_nan=False).encode()).hexdigest()


def verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected[path.name]:
        raise ValueError(f"{path.name} changed")
    return json.loads(data)


@app.local_entrypoint()
def run(root: str, start: int = 0, end: int = 0, part: str = ""):
    src = Path(root)
    expected = json.loads((folder / "cadence.lock.json").read_bytes())["hashes"]
    patterns = verified(src / "patterns.json", expected)
    test = bool(part)
    if test:
        if start or end or not part.isalnum():
            raise ValueError("Check test batch")
        auth = json.loads((folder / (part + ".lock.json")).read_bytes())
        if not auth["source"].startswith("spoc-") or auth["part"] != part:
            raise ValueError("Wrong reserve")
        jobs = verified(src / part / "checks.json", auth["hashes"])
        out = src / part / "repeats.jsonl"
    else:
        roster = verified(src / "jobs.json", expected)
        if not 0 <= start < end <= len(roster) or end - start > 12000:
            raise ValueError("Check bounds")
        jobs = roster[start:end]
        out = src / f"spoc-{start}-{end}.jsonl"
    code = hashlib.sha256(
        b"".join((folder / (f + ".py")).read_bytes().replace(b"\r\n", b"\n") for f in (*files, "cloud_cadence"))
    ).hexdigest()
    prior = {j["tic"]: digest(j) for j in jobs}
    if (
        not jobs
        or len(prior) != len(jobs)
        or any(set(j) != ({"tic", "held", "timing"} if test else {"tic", "discovery"}) for j in jobs)
    ):
        raise ValueError("Check tasks")
    used = set()

    def register(x):
        i = x["tic"]
        if x["code"] != code or prior.get(i) != x["request"] or i in used:
            raise ValueError("Duplicate or stale result")
        used.add(i)

    if out.exists():
        with out.open() as file:
            for x in map(json.loads, file):
                register(x)
    todo = [j for j in jobs if j["tic"] not in used]

    def args():
        for j in todo:
            yield j, {str(s): patterns[str(s)] for s in j["held" if test else "discovery"]}, test

    clock = time.monotonic()
    sys.stdout.write(f"{len(todo)} requested. Code {code}\n")
    valid = errors = 0
    with out.open("a", encoding="utf-8", newline="\n") as file:
        for index, result in enumerate(Scanner().search.starmap(args(), order_outputs=False), 1):
            item = {**result, "code": code}
            register(item)
            file.write(json.dumps(item, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            valid += ("flux" in result["channels"]) if test else (result["status"] == "searched")
            errors += len(result["errors"])
            if index <= 6 or index % 50 == 0 or index == len(todo):
                sys.stdout.write(
                    f"{index}/{len(todo)}, {valid} measured, {errors} errors, {time.monotonic() - clock:.1f} s\n"
                )
                sys.stdout.flush()
    if used != prior.keys():
        raise ValueError("Lost record")
