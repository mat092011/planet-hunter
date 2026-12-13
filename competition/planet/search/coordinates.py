"""Cross-match CTL priorities, sky positions and historical QLP coverage for recent images."""

import gzip
import hashlib
import json
import sys
from pathlib import Path

import modal

app = modal.App("planet-hunter-crossmatch")
image = modal.Image.debian_slim(python_version="3.12").pip_install("requests==2.34.2")
CTL = "https://archive.stsci.edu/missions/tess/catalogs/xctl/exo_CTL_08.01.csv"
QLP = "https://stpubdata.s3.amazonaws.com/mast/hlsp/qlp/target_lists/s{:04d}.csv"


@app.function(image=image, cpu=2, memory=8192, timeout=1400, max_containers=1, region="us-east", retries=0)
def match(expected):
    import requests  # noqa: PLC0415
    from requests.adapters import HTTPAdapter  # noqa: PLC0415
    from urllib3.util.retry import Retry  # noqa: PLC0415

    stars = {}
    client = requests.Session()
    client.mount(
        "https://", HTTPAdapter(max_retries=Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503)))
    )

    def read(url):
        r = client.get(url, timeout=(10, 90))
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != expected[url]["sha256"]:
            raise ValueError(f"Source file changed {url}")
        return r.content

    for line in read(CTL).splitlines():
        tic, score, label, _ = line.split(b",")
        cool = b"cooldwarf" in label.lower()
        priority = float(score) if score else 0
        if priority >= (0.00060 if cool else 0.00110):
            stars[int(tic)] = [round(priority, 9), int(cool), None, None, []]
    sys.stdout.write(f"Looking up {len(stars)} targets\n")
    for s in range(98, 0, -1):
        for line in read(QLP.format(s)).splitlines()[1:]:
            if not line or line.startswith(b"#"):
                continue
            key, _, rest = line.partition(b",")
            star = stars.get(int(key))
            if star is not None:
                if star[2] is None:
                    ra, dec = rest.split(b",")[:2]
                    star[2:4] = [round(float(ra), 7), round(float(dec), 7)]
                star[-1].append(s)
        if s % 10 == 0:
            sys.stdout.write(f"through sector {s}\n")
            sys.stdout.flush()
    keep = {key: row for key, row in stars.items() if len(row[-1]) >= 2}
    sys.stdout.write(f"{len(keep)} with repeated observations\n")
    return gzip.compress(
        json.dumps({"sources": expected, "stars": keep}, allow_nan=False, separators=(",", ":")).encode(),
        compresslevel=3,
        mtime=0,
    )


@app.local_entrypoint()
def main(sources: str, dest: str):
    where = Path(dest)
    if where.exists():
        raise FileExistsError(where)
    expected = json.loads(Path(sources).read_bytes())
    if set(expected) != {CTL, *(QLP.format(s) for s in range(1, 99))}:
        raise ValueError("Check input manifest")
    payload = match.remote(expected)
    if not json.loads(gzip.decompress(payload))["stars"]:
        raise ValueError("Missing targets")
    where.write_bytes(payload)
    sys.stdout.write(f"{len(payload)} bytes, SHA256 {hashlib.sha256(payload).hexdigest()}\n")
