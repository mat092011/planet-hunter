"""Intersect the TESS exoplanet CTL with the MIT QLP sector lists on an AWS-near CPU."""

import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import modal

app = modal.App("planet-hunter-coverage")
image = modal.Image.debian_slim(python_version="3.12").pip_install("requests==2.34.2")
CTL = "https://archive.stsci.edu/missions/tess/catalogs/xctl/exo_CTL_08.01.csv"
QLP = "https://stpubdata.s3.amazonaws.com/mast/hlsp/qlp/target_lists/s{:04d}.csv"


@app.function(image=image, cpu=2, memory=8192, timeout=1600, max_containers=1, region="us-east", retries=0)
def coverage():
    import requests  # noqa: PLC0415
    from requests.adapters import HTTPAdapter  # noqa: PLC0415
    from urllib3.util.retry import Retry  # noqa: PLC0415

    client = requests.Session()
    client.mount(
        "https://", HTTPAdapter(max_retries=Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503)))
    )
    sources = {}
    stars = {}
    counts = Counter()

    def fetch(url):
        r = client.get(url, timeout=(10, 90))
        r.raise_for_status()
        sources[url] = {"size": len(r.content), "sha256": hashlib.sha256(r.content).hexdigest()}
        return r.content

    table = fetch(CTL)
    for line in table.splitlines():
        tic, score, label, _ = line.split(b",")
        counts[label] += 1
        cool = b"cooldwarf" in label.lower()
        priority = float(score) if score else 0.0
        if cool or priority >= 0.00018:
            stars[int(tic)] = [round(priority, 9), int(cool), []]
    del table
    sys.stdout.write(f"CTL selected {len(stars)} from {counts.most_common(5)}\n")
    for sector in range(98, 0, -1):
        content = fetch(QLP.format(sector))
        if b"TIC" not in content.splitlines()[0].upper():
            raise ValueError(f"Unknown table for sector {sector}")
        for line in content.splitlines()[1:]:
            if not line.strip() or line.startswith(b"#"):
                continue
            tic = int(line.partition(b",")[0])
            if tic in stars:
                stars[tic][2].append(sector)
        if sector == 80:
            stars = {tic: row for tic, row in stars.items() if row[2]}
        if sector % 10 == 0:
            sys.stdout.write(f"Read sector {sector}, {len(stars)} retained\n")
            sys.stdout.flush()
    keep = {tic: row for tic, row in stars.items() if len(set(row[2])) >= 2}
    return gzip.compress(json.dumps({"sources": sources, "targets": keep}, separators=(",", ":")).encode(), mtime=0)


@app.local_entrypoint()
def main(dest: str):
    path = Path(dest)
    if path.exists():
        raise FileExistsError(path)
    blob = coverage.remote()
    data = json.loads(gzip.decompress(blob))
    if len(data["sources"]) != 99:
        raise ValueError("Missing sector lists")
    sys.stdout.write(f"{len(data['targets'])} stars with at least two visits\n")
    path.write_bytes(blob)
