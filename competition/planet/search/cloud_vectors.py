"""Reproduce the discovery profiles for ranking without any access to reserved light curves."""

import json
import sys
from itertools import batched
from pathlib import Path

import modal

app = modal.App("planet-hunter-early-profiles")
folder = Path(__file__).parent
files = ["tess", "qlp", "photometry", "survey", "profiles"]
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("astropy==8.0.3", "bottleneck==1.6.1", "numpy==2.5.5", "requests==2.34.2")
    .env({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
)
for name in files:
    image = image.add_local_file(folder / (name + ".py"), "/root/competition/planet/search/" + name + ".py")


@app.function(image=image, cpu=1, memory=1536, region="us-east", max_containers=8, timeout=360, retries=0)
def measure(jobs):
    from competition.planet.search import photometry as ph  # noqa: PLC0415
    from competition.planet.search import profiles, qlp, survey, tess  # noqa: PLC0415

    results = []
    with tess.session() as client:
        for tic, observations, peak in jobs:
            try:
                curves = []
                for item in observations:
                    use_qlp = item.get("product") == "QLP"
                    if not use_qlp and survey.usable(item):
                        continue
                    data = qlp if use_qlp else tess
                    m, raw = data.download(item["name"], client)
                    if m["sha256"] != item["sha256"] or m["tic"] != tic:
                        raise ValueError(f"Data have changed for {tic}")
                    curves.append(ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.56 if use_qlp else 0.8))
                c = ph.join(curves)
                fit = ph.diagnostics(c, peak["period"], peak["epoch"], peak["duration"])
                if abs(fit["depth_ppm"] - peak["depth_ppm"]) > 1e-4 or fit["n"] != peak["n"]:
                    raise ValueError(f"Could not reproduce dip in {tic}")
                r = observations[0]["radius"]
                results.append({"tic": tic, "vector": profiles.summary(c, peak, r) if r and r > 0 else None})
            except OSError as exc:
                results.append({"tic": tic, "error": str(exc)[:240]})
    return results


@app.local_entrypoint()
def prepare(root: str):
    directory = Path(root)
    if (directory / "followup.jsonl").exists():
        raise ValueError("These holdouts have been opened")
    queue = json.loads((directory / "leads.json").read_bytes())
    if not 0 < len(queue) <= 12000:
        raise ValueError("Check limits")
    jobs = []
    for r in queue:
        if not {i["sector"] for i in r["observed"]} <= set(r["discovery"]) or set(r["discovery"]) & set(r["held"]):
            raise ValueError("Split mismatch")
        jobs.append((r["tic"], r["observed"], r["signal"]))
    done = 0
    with (directory / "early.jsonl").open("x", encoding="utf-8") as file:
        for batch in measure.map(batched(jobs, 16), order_outputs=False):
            for r in batch:
                file.write(json.dumps(r, allow_nan=False, separators=(",", ":")) + "\n")
                done += 1
            file.flush()
            if done % 160 == 0:
                sys.stdout.write(f"{done} of {len(queue)}\n")
    if len(jobs) != done:
        raise ValueError("Incomplete run")
    sys.stdout.write(f"Finished {done} profiles\n")
