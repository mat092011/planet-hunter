"""Cross-match TESS stars against public research titles, including records absent from TOI lists."""

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

URL = "https://api.datacite.org/dois"
SEARCHES = {
    "stars": 'titles.title:"TIC" AND (titles.title:"TESS" OR titles.title:"transit" OR titles.title:"planet" OR titles.title:"exoplanet")',
    "phantom": 'titles.title:"PHANTOM Candidate TIC"',
    "planodia": 'titles.title:"Planodia"',
}
IDS = re.compile(r"\bTIC[ ._#:-]*([0-9]{4,16})\b", re.IGNORECASE)


def build(path):
    path.mkdir(exist_ok=True, parents=True)
    records = {}
    manifest = {}
    with requests.Session() as client:
        for name, query in SEARCHES.items():
            n = 1
            by_doi = set()
            snapshots = []
            while True:
                file = path / f"{name}-{n:02d}.json"
                args = {"query": query, "page[size]": 100, "page[number]": n, "sort": "created"}
                if not file.exists():
                    res = client.get(URL, params=args, timeout=(8, 90))
                    res.raise_for_status()
                    if "data" not in res.json():
                        raise ValueError("Check registry response")
                    file.write_bytes(res.content)
                    time.sleep(0.7)
                raw = file.read_bytes()
                d = json.loads(raw)
                snapshots.append({"name": file.name, "sha256": hashlib.sha256(raw).hexdigest(), "params": args})
                for entry in d["data"]:
                    doi = entry["id"]
                    if doi in by_doi:
                        raise ValueError("Overlapping pages in changing registry")
                    by_doi.add(doi)
                    row = entry["attributes"]
                    title = row["titles"][0]["title"]
                    records[doi] = {
                        "doi": doi,
                        "title": title,
                        "tics": sorted({int(z) for z in IDS.findall(title)}),
                        "registered": row.get("registered"),
                        "updated": row.get("updated"),
                    }
                total = d["meta"]["total"]
                if len(by_doi) == total:
                    break
                if n > 100 or not d["data"]:
                    raise ValueError("Incomplete registry snapshot")
                n += 1
            manifest[name] = {"query": query, "n": len(by_doi), "snapshots": snapshots}
    rows = [records[d] for d in sorted(records)]
    tics = sorted({n for r in rows for n in r["tics"]})
    data = json.dumps(rows, allow_nan=False, indent=2).encode()
    report = {
        "endpoint": URL,
        "derived_at": datetime.now(UTC).isoformat(),
        "sources": manifest,
        "records": len(rows),
        "tics": len(tics),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    (path / "manifest.json").write_bytes(json.dumps(report, indent=2).encode())
    (path / "titles.json").write_bytes(data)
    (path / "flagged.txt").write_bytes("".join(f"{n}\n" for n in tics).encode())
    sys.stdout.write(f"{len(tics)} targets named explicitly in {len(rows)} distinct DOI records\n")


def match(path, targets):
    raw = (path / "titles.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != json.loads((path / "manifest.json").read_bytes())["sha256"]:
        raise ValueError("Catalog changed")
    result = {int(tic): [] for tic in targets}
    for r in json.loads(raw):
        for tic in r["tics"]:
            if tic in result:
                result[tic].append(r)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--check", type=int, nargs="+")
    a = p.parse_args()
    if a.check:
        sys.stdout.write(json.dumps(match(a.folder, a.check), indent=2) + "\n")
    else:
        build(a.folder)
