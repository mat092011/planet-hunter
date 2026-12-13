"""Build a local TESS sky index from public CSVs and MAST file manifests."""

import argparse
import csv
import gzip
import io
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .catalogs import CATALOG, FIELDS, SOURCES, Entry, digest

MAST = "https://archive.stsci.edu"
TESS = "https://tess.mit.edu/public/target_lists"
EXOFOP = "https://exofop.ipac.caltech.edu/tess"
TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+"
FFI = f"{MAST}/hlsps/tess-spoc"
INDEXES = (
    ("toi.csv", f"{EXOFOP}/download_toi.php?sort=toi&output=csv"),
    ("ctoi.csv", f"{EXOFOP}/download_ctoi.php?sort=ctoi&output=csv"),
    ("planets.csv", f"{TAP}tic_id,pl_name,ra,dec,pl_orbper+from+pscomppars&format=csv"),
    ("nea_toi.csv", f"{TAP}tid,toi,ra,dec,pl_orbper,tfopwg_disp+from+toi&format=csv"),
    (
        "eb_full.csv",
        "https://tessebs.villanova.edu/search_results?order_by=tic&display_format=csv"
        "&c=tic__tess_id&c=tic__ra&c=tic__dec&c=period&c=in_catalog",
    ),
    ("tce.csv", f"{MAST}/tess/bulk_downloads/bulk_downloads_tce.html"),
    ("targets.html", f"{TESS}/target_lists.html"),
    ("tess_spoc.csv", f"{MAST}/hlsp/tess-spoc"),
)


def download_source(root: Path, item: tuple[str, str], offline: bool) -> dict:
    name, url = item
    path = root / name
    if not path.exists():
        if offline:
            raise FileNotFoundError(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        retry = Retry(total=2, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504))
        with requests.Session() as session:
            session.mount("https://", HTTPAdapter(max_retries=retry))
            session.headers["User-Agent"] = "PlanetHunterResearch/1 (public TESS catalogs)"
            with session.get(url, timeout=(15, 180), stream=True) as response:
                response.raise_for_status()
                part = path.with_suffix(path.suffix + ".part")
                with part.open("wb") as stream:
                    for chunk in response.iter_content(2**16):
                        stream.write(chunk)
                part.replace(path)
    return {
        "name": name,
        "url": url,
        "sha256": digest(path),
        "bytes": path.stat().st_size,
        "file_time": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(),
    }


def _products(root: Path) -> dict:
    tce = re.findall(
        r'href="(/missions/tess/catalogs/tce/tess\d+-s\d{4}-s\d{4}_dvr-tcestats\.csv)"',
        (root / "tce.csv").read_text(encoding="utf-8"),
    )
    targets = re.findall(
        r'href="(2m/all_targets_S\d+_v\d+\.csv)"', (root / "targets.html").read_text(encoding="utf-8")
    )
    ffi = re.findall(
        r'href="https://archive\.stsci\.edu/hlsps/tess-spoc/download_scripts/hlsp_tess-spoc_tess_phot_(s\d{4}(?:-s\d{4})?)_tess_v1_dl-dv\.sh"',
        (root / "tess_spoc.csv").read_text(encoding="utf-8"),
    )
    sectors = [re.search(r"-s(\d{4})-s(\d{4})_", p).groups() for p in tce]
    latest = max((int(last) for _, last in sectors), default=0)
    required = set(range(1, latest + 1))
    target_lists = [p for p in targets if int(p.split("_S")[1].split("_")[0]) <= latest]
    target_sectors = {int(p.split("_S")[1].split("_")[0]) for p in target_lists}
    if {int(a) for a, b in sectors if a == b} != required or len(set(tce)) < 134 or target_sectors != required:
        raise ValueError("Check MAST TCE and MIT two-minute target links for missing sectors")
    if len(set(ffi)) < 52 or not {f"s{s:04d}" for s in range(36, 87)}.issubset(ffi):
        raise ValueError("Missing TESS-SPOC validation manifests")
    return {
        "tce": {f"tce/{Path(p).name}": MAST + p for p in sorted(tce)},
        "targets": {f"targets/{Path(p).name}": f"{TESS}/{p}" for p in sorted(target_lists)},
        "ffi": {
            f"ffi/{s}.txt": f"{FFI}/download_scripts/hlsp_tess-spoc_tess_phot_{s}_tess_v1_dl-dv.sh"
            for s in sorted(ffi)
        },
        "positions": {f"ffi/{s}.csv": f"{FFI}/target_lists/{s}.csv" for s in sorted(ffi)},
    }


def _degrees(value: str, *, hours: bool = False) -> float:
    if ":" not in value:
        return float(value)
    primary, minutes, seconds = map(float, value.split(":"))
    if not (0 <= minutes < 60 and 0 <= seconds <= 60):
        raise ValueError("Invalid sexagesimal position")
    sign = -1 if value.startswith("-") else 1
    return sign * (abs(primary) + minutes / 60 + seconds / 3600) * (15 if hours else 1)


def _objects(root: Path):
    for filename, source, tic, key in (
        ("toi.csv", "TOI", "TIC ID", "TOI"),
        ("ctoi.csv", "CTOI", "TIC ID", "CTOI"),
        ("nea_toi.csv", "NEA-TOI", "tid", "toi"),
        ("planets.csv", "NEA-PS", "tic_id", "pl_name"),
    ):
        with (root / filename).open(encoding="utf-8-sig", newline="") as stream:
            # Some ExoFOP comments end with an unescaped arcsecond quote. Require exact column counts.
            for row in csv.DictReader(stream):
                if None in row or None in row.values():
                    raise ValueError(f"Unaligned columns in {filename}")
                if source in ("TOI", "CTOI"):
                    ra = _degrees(row["RA"], hours=True)
                    dec = _degrees(row["Dec"])
                    status = (
                        row["TFOPWG Disposition"] or row.get("User Disposition") or row.get("TESS Disposition", "")
                    )
                    period = row["Period (days)"]
                else:
                    ra, dec = float(row["ra"]), float(row["dec"])
                    status = row.get("tfopwg_disp", "PSCompPars")
                    period = row["pl_orbper"]
                yield Entry(
                    source,
                    row[key],
                    int(row[tic].removeprefix("TIC ")) if row[tic] else None,
                    ra,
                    dec,
                    float(period or 0) or None,
                    status,
                )
    # Villanova wraps its CSV in HTML and adds a trailing comma to each data row.
    content = (root / "eb_full.csv").read_text(encoding="utf-8")
    body = content.split("in_catalog,tic__tess_id,tic__ra,tic__dec,period")[1].split("<br>")
    if "</html>" not in body[-1]:
        raise ValueError("Incomplete Villanova response")
    for line in body[1:-1]:
        flag, tic, ra, dec, period, trailer = (field.strip() for field in line.split(","))
        if trailer or flag not in ("True", "False"):
            raise ValueError("Unexpected Villanova record")
        status = "EB" if flag == "True" else "not in confirmed EB catalog"
        yield Entry("Villanova", tic, int(tic), float(ra), float(dec), float(period) if period else None, status)


def _short_cadence(root: Path, products: dict):
    events = []
    for name in products["tce"]:
        with (root / name).open(encoding="utf-8-sig") as stream:
            lines = (line for line in stream if not line.startswith("#") and line.strip())
            header = next(lines).split(",")
            if header[:2] != ["tceid", "ticid"] or header[5] != "tce_period":
                raise ValueError(f"Unexpected SPOC columns in {name}")
            sectors = name.split("_dvr")[0].split("-", 1)[1]
            start = len(events)
            for line in lines:
                if not line.endswith("\n") or line.count(",") != len(header) - 1:
                    raise ValueError(f"Truncated SPOC row in {name}")
                key, tic, _, _, _, period, _ = line.split(",", 6)
                events.append((int(tic), f"{sectors}/{key}", float(period)))
            if len(events) == start:
                raise ValueError(f"Empty SPOC file {name}")
    ids = {tic for tic, _, _ in events}
    positions = {}
    for name in products["targets"]:
        with (root / name).open(encoding="utf-8-sig") as stream:
            lines = (line for line in stream if not line.startswith("#") and line.strip())
            if next(lines).strip() != "TICID,Camera,CCD,Tmag,RA,Dec":
                raise ValueError(f"Unexpected MIT target columns in {name}")
            for line in lines:
                tic, _, _, _, ra, dec = line.split(",")
                if int(tic) in ids:
                    positions[int(tic)] = float(ra), float(dec)
    for tic, key, period in events:
        yield Entry("SPOC", key, tic, *positions[tic], period, "TCE")


def _full_frame(root: Path, products: dict):
    # A target with a DV report had a threshold crossing. Never run the linked shell scripts.
    pattern = re.compile(r"hlsp_tess-spoc_tess_phot_(\d+)-s\d+-s\d+_tess_v\d+_dvr\.pdf")
    for name in products["ffi"]:
        path = root / name
        ids = {int(tic) for tic in pattern.findall(path.read_text(encoding="utf-8"))}
        if not ids:
            raise ValueError(f"No report IDs in {name}")
        with path.with_suffix(".csv").open(encoding="utf-8-sig") as stream:
            if next(stream).strip().upper() != "#TIC_ID,RA,DEC":
                raise ValueError(f"Unexpected columns for {name}")
            for line in stream:
                tic, ra, dec = line.split(",")
                if int(tic) in ids:
                    ids.remove(int(tic))
                    yield Entry("TESS-SPOC", path.stem, int(tic), float(ra), float(dec), None, "FFI DV")
        if ids:
            raise ValueError(f"{len(ids)} missing positions for {name}")


def build_snapshot(root: Path, offline: bool = False) -> dict:
    """Fetch missing inputs, parse all sources and write the catalog plus a provenance receipt."""
    root.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(3) as pool:
        acquire = partial(download_source, root, offline=offline)
        inputs = list(pool.map(acquire, INDEXES))
        products = _products(root)
        for group in products.values():
            inputs.extend(pool.map(acquire, group.items()))
    receipt = root / "catalog.json"
    prior_report = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else None
    if prior_report is not None:
        prior = prior_report["inputs"]
        if [(i["url"], i["sha256"]) for i in inputs] != [(i["url"], i["sha256"]) for i in prior]:
            raise ValueError("Source checksums changed. Use a fresh directory for a new snapshot.")
    staging = root / (CATALOG + ".part")
    ids = set()
    counts = Counter()
    with (
        staging.open("wb") as file,
        gzip.GzipFile(filename="", fileobj=file, mode="wb", mtime=0) as archive,
        io.TextIOWrapper(archive, encoding="utf-8", newline="") as text,
    ):
        writer = csv.writer(text, lineterminator="\n")
        writer.writerow(FIELDS)
        for stream in (_objects(root), _short_cadence(root, products), _full_frame(root, products)):
            for entry in stream:
                writer.writerow(
                    (entry.source, entry.key, entry.tic, entry.ra, entry.dec, entry.period, entry.disposition)
                )
                counts[entry.source] += 1
                if entry.tic:
                    ids.add(entry.tic)
    if set(counts) != SOURCES:
        raise ValueError("Missing sources in the crossmatch index")
    fingerprint = digest(staging)
    if prior_report is not None and prior_report["sha256"] != fingerprint:
        raise ValueError("Rebuilt catalog changed. Use a fresh directory to preserve the original snapshot.")
    staging.replace(root / CATALOG)
    (root / "excluded.txt").write_text("".join(f"{tic}\n" for tic in sorted(ids)), encoding="utf-8", newline="\n")
    if prior_report is not None:
        return prior_report
    report = {
        "schema": 1,
        "created_utc": datetime.now(UTC).isoformat(),
        "counts": dict(counts),
        "unique_tics": len(ids),
        "sha256": fingerprint,
        "inputs": inputs,
    }
    receipt.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    result = build_snapshot(args.root, args.offline)
    json.dump({key: value for key, value in result.items() if key != "inputs"}, sys.stdout, indent=2)
    sys.stdout.write("\n")
