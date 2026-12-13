"""Screen TESS proposals against a separate snapshot of published searches."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import sys
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

import requests

from .catalogs import FIELDS, CatalogIndex, Entry, _alias, digest, validate_cone
from .catalogs_build import TAP, download_source

SEARCHES = ("", "_faint_t1", "_faint_t2", "_long", "_long_toi_hosts", "_tce", "_toi_hosts")
REPORTS = (
    "candidates.csv",
    "candidates_2026-10-08.csv",
    "candidates_2026-10-08b.csv",
    "candidates_2026-10-08c.csv",
    "candidates_2026-10-08d.csv",
    "candidates_allsky.csv",
    "tiers_earlier_candidates.csv",
)
RAVEN = {
    "nsfp09": "initial",
    "vet": "vetted",
    "val_rp8": "large-radius list",
    "val": "validated list",
}
PLANODIA = "planodia_s25_candidates.csv.gz"
EB = "NEW_ONLY_eb_candidates_v8.csv"
IOP = "https://content.cld.iop.org/journals/0067-0049/284/1/19/revision3/"
REVISION = "e2eee928fd621f75c1621f6b4206d34bb222ae59"
GITHUB = f"https://raw.githubusercontent.com/eumemic/exoplanets/{REVISION}/results_public/"
# SHA-256 of sorted "filename sha256\n" lines for the 31 versioned tables.
PIN = "01db37c8b160f3b16b141f1c3a22b1fc5ff88ef3abf30bb4e95171df356048c0"
SNAPSHOT = "literature.csv.gz"
MINIMUM = {
    "RAVEN": 14815,
    "T16": 11554,
    "DTARPS": 772,
    "ULTRASAT": 1376,
    "Awasthi-EB": 983,
    "Gaia-DR3-transit": 214,
    "Gaia-DR4-transit": 1007,
    "Kepler-KOI": 9564,
    "K2": 1806,
    "Eumemic-candidate": 3146,
    "Eumemic-vetted": 17836,
    "Eumemic-peak": 264468,
    "Planodia-peak": 225111,
}
PEAKS = {"Eumemic-peak", "Planodia-peak"}


def _versioned():
    urls = {f"t16_{n}.txt": f"{IOP}apjsae5b6ct{n}_mrt.txt" for n in (1, 2)}
    for record, names in (
        (19661443, [f"{part}_table.csv" for part in RAVEN]),
        (23504163, ["candidate_table.txt", "tce_table.txt"]),
        (20481440, [EB]),
        (23680658, [PLANODIA]),
    ):
        for name in names:
            urls[name] = f"https://zenodo.org/api/records/{record}/files/{name}/content"
    urls["vet_table.csv"] = "https://zenodo.org/records/19661443/files/vet_table.csv?download=1"
    for name in (*REPORTS, *(f"{stage}_signals{s}.csv.gz" for s in SEARCHES for stage in ("all", "vetted"))):
        urls["eum_" + name] = GITHUB + name
    return urls


def _live():
    urls = {
        "k2_named.csv": f"{TAP}tic_id,epic_candname,pl_name,ra,dec,pl_orbper,disposition+from+k2pandc+"
        "where+default_flag=1+order+by+epic_candname,pl_name&format=csv",
        "koi.csv": f"{TAP}kepid,kepoi_name,ra,dec,koi_period,koi_disposition+from+cumulative&format=csv",
        "DTARPS.tsv": "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?-source=J%2FAJ%2F167%2F203&-out.max=10000&-oc.form=dec",
    }
    for v in (3, 4):
        query = (
            f"SELECT d.source_id,d.ra,d.dec,b.transit_period FROM gaiadr{v}.gaia_source AS d "
            f"JOIN gaiadr{v}.vari_planetary_transit AS b ON d.source_id=b.source_id ORDER BY d.source_id"
        )
        params = {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query, "MAXREC": 50000}
        urls[f"gaia{v}.csv"] = "https://gea.esac.esa.int/tap-server/tap/sync?" + urlencode(params)
    return urls


def _mast(ids):
    params = {"columns": "ID,ra,dec", "filters": [{"paramName": "ID", "values": list(map(str, ids))}]}
    request = {
        "service": "Mast.Catalogs.Filtered.Tic",
        "format": "json",
        "params": params,
        "pagesize": 10000,
        "page": 1,
    }
    return "https://mast.stsci.edu/api/v0/invoke?" + urlencode({"request": json.dumps(request, separators=(",", ":"))})


def _coordinates(fetch, label, tics, size):
    """Resolve missing positions by TIC. Only public IDs from the source tables are queried."""
    sky = {}
    ordered = sorted(tics)
    for start in range(0, len(ordered), size):
        ids = ordered[start : start + size]
        name = f"{label}_tic_{ids[0]}_{ids[-1]}.json"
        # MAST occasionally returns a transient 404 for an identical public query.
        for attempt in range(9):
            try:
                data = json.loads(fetch(name, _mast(ids)).read_text(encoding="utf-8"))
                break
            except requests.HTTPError as error:
                if attempt == 8 or error.response is None or error.response.status_code != 404:
                    raise
                time.sleep(min(2**attempt, 8))
        rows = data["data"]
        keys = {int(row["ID"]) for row in rows}
        if data.get("status") != "COMPLETE" or keys != set(ids) or len(keys) != len(rows):
            raise ValueError(f"Missing, extra or duplicated MAST positions in {name}")
        sky.update((int(row["ID"]), (row["ra"], row["dec"])) for row in rows)
    return sky


def _csv(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if None in row or None in row.values():
                raise ValueError(f"Misaligned columns in {path.name}")
            yield row


def _mrt(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    start = max(i for i, line in enumerate(lines) if line.startswith("-----")) + 1
    return [line for line in lines[start:] if line.strip()]


def _raven(root):
    records = {}
    for part, label in RAVEN.items():
        for r in _csv(root / f"{part}_table.csv"):
            key = f"{r['ticid']}.{r['candidate']}"
            if part != "nsfp09" and key not in records:
                raise ValueError(f"Unmatched RAVEN subset record {key}")
            records[key] = ("RAVEN", key, r["ticid"], r["ra"], r["dec"], r["bls_per"], label)
    yield from records.values()


def _t16(root, fetch):
    rows = _mrt(root / "t16_1.txt") + _mrt(root / "t16_2.txt")
    missing = {int(r[20:30]) for r in rows if not r[438:458].strip() or not r[459:479].strip()}
    sky = _coordinates(fetch, "t16", missing, 120)
    for r in rows:
        tic = int(r[20:30])
        ra, dec = sky.get(tic, (r[438:458].strip(), r[459:479].strip()))
        period = r[163:175].strip()
        yield "T16", r[:19].strip(), tic, ra, dec, period, "periodic" if period else "single transit"


def _surveys(root):
    for v in (3, 4):
        for r in _csv(root / f"gaia{v}.csv"):
            yield f"Gaia-DR{v}-transit", r["source_id"], "", r["ra"], r["dec"], r["transit_period"], "transit"
    for r in _csv(root / "koi.csv"):
        yield "Kepler-KOI", r["kepoi_name"], "", r["ra"], r["dec"], r["koi_period"], r["koi_disposition"]
    for r in _csv(root / "k2_named.csv"):
        tic = r["tic_id"].removeprefix("TIC ")
        key = r["epic_candname"] or r["pl_name"]
        yield "K2", key, tic, r["ra"], r["dec"], r["pl_orbper"], r["disposition"]
    for r in _csv(root / EB):
        yield "Awasthi-EB", r["rank"], r["ticid"], r["ra"], r["dec"], r["tce_period"], "EB candidate"
    new = {(r.split()[0], r.split()[4]) for r in _mrt(root / "candidate_table.txt")}
    for i, line in enumerate(_mrt(root / "tce_table.txt"), 1):
        fields = line.split()
        tic, _, ra, dec, period = fields[:5]
        status = "candidate list" if (tic, period) in new else fields[-1]
        yield "ULTRASAT", str(i), tic, ra, dec, period, status
    fields = []
    for line in (root / "DTARPS.tsv").read_text(encoding="utf-8").splitlines():
        if line.startswith(("DTARPS\t", "TIC\t")):
            fields = line.split("\t")
        elif line.strip() and line.strip()[0].isdigit():
            r = dict(zip(fields, map(str.strip, line.split("\t")), strict=True))
            key = r.get("DTARPS", "plane-" + r["TIC"])
            status = "disposition " + r["Disp"] if "Disp" in r else "Galactic plane"
            yield "DTARPS", key, r["TIC"], r["RA_ICRS"], r["DE_ICRS"], r["Period"], status


def _independent(root, fetch):
    items = []
    for name in (*REPORTS, *(f"vetted_signals{s}.csv.gz" for s in SEARCHES)):
        for i, r in enumerate(_csv(root / ("eum_" + name)), 1):
            if "TIC" in r:
                data = "Eumemic-candidate", int(r["TIC"]), r["P_d"], r.get("tier") or "candidate list"
            else:
                data = "Eumemic-vetted", int(r["tic"]), r["period"], r["known_status"] or "screened"
            items.append((f"{name}#{i}", *data))
    sky = _coordinates(fetch, "eum", {item[2] for item in items}, 240)
    for key, source, tic, period, status in items:
        yield source, key, tic, *sky[tic], period, status


def _peaks(root):
    for suffix in SEARCHES:
        name = f"all_signals{suffix}.csv.gz"
        for i, r in enumerate(_csv(root / ("eum_" + name)), 1):
            yield "Eumemic-peak", f"{name}#{i}", r["tic"], "", "", r["period"], ""
    for i, r in enumerate(_csv(root / PLANODIA), 1):
        yield "Planodia-peak", str(i), r["tic"], "", "", r["period"], ""


def _check_counts(counts):
    if set(counts) != set(MINIMUM) or any(counts[key] < n for key, n in MINIMUM.items()):
        raise ValueError(f"Incomplete literature tables {counts}")


def _audit(root, receipts):
    known = _versioned() | _live()
    sources = {r["name"]: r for r in receipts}
    if len(sources) != len(receipts) or not set(known).issubset(sources):
        raise ValueError("Missing or repeated source receipts")
    for label, count in (("t16", 6), ("eum", 72)):
        if sum(name.startswith(f"{label}_tic_") for name in sources) != count:
            raise ValueError("Incomplete TIC position receipts")
    for name, source in sources.items():
        if Path(name).name != name or source["sha256"] != digest(root / name):
            raise ValueError(f"Changed input {name}")
        if name in known and source["url"] != known[name]:
            raise ValueError(f"Changed source URL {name}")


class LiteratureEntry(Entry):
    __slots__ = ()

    def __post_init__(self):
        validate_cone(self.tic if self.tic is not None else 1, self.ra, self.dec, 120)
        if self.source not in MINIMUM or self.source in PEAKS or not self.key:
            raise ValueError("Invalid literature entry")
        if self.period is not None and not 0 < self.period < math.inf:
            raise ValueError("Invalid literature period")


class LiteratureIndex(CatalogIndex):
    def __init__(self, rows, fingerprint, peaks):
        super().__init__(rows, fingerprint)
        self.peaks = peaks

    def match(self, tic: int, ra: float, dec: float, period: float, radius_arcsec: float = 120) -> dict:
        report = super().match(tic, ra, dec, period, radius_arcsec)
        peaks = self.peaks.get(tic, ())
        report["same_tic_peak_count"] = len(peaks)
        report["peak_aliases"] = [
            {"source": source, "key": key, "period": p, "period_ratio": ratio}
            for source, key, p in peaks
            if (ratio := _alias(period, p))
        ]
        if report["peak_aliases"]:
            report["blocked"] = True
            if report["status"] == "unmatched":
                report["status"] = "peak"
        return report


def _read(path):
    rows, counts, peaks = [], Counter(), defaultdict(list)
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        if tuple(next(reader)) != FIELDS:
            raise ValueError("Unexpected columns")
        for source, key, tic, ra, dec, period, status in reader:
            counts[source] += 1
            if source in PEAKS:
                if not key or int(tic) <= 0 or not 0 < float(period) < math.inf:
                    raise ValueError("Invalid peak")
                peaks[int(tic)].append((source, key, float(period)))
            else:
                rows.append(
                    LiteratureEntry(
                        source,
                        key,
                        int(tic) if tic else None,
                        float(ra),
                        float(dec),
                        float(period) if period else None,
                        status,
                    )
                )
    _check_counts(counts)
    return LiteratureIndex(rows, digest(path), peaks), counts


def build(root: Path, offline=False):
    """Reuse a source cache. Build in a new directory to request a fresh snapshot."""
    prior = root / "manifest.json"
    if prior.exists():
        _audit(root, json.loads(prior.read_text(encoding="utf-8"))["sources"])
    receipts = []

    def fetch(name, url):
        receipts.append(download_source(root, (name, url), offline))
        return root / name

    for name, url in sorted(_versioned().items()):
        fetch(name, url)
    inputs = "".join(f"{r['name']} {r['sha256']}\n" for r in receipts)
    if hashlib.sha256(inputs.encode("ascii")).hexdigest() != PIN:
        raise ValueError("The versioned survey files changed")
    for name, url in _live().items():
        fetch(name, url)
    part = root / (SNAPSHOT + ".part")
    with (
        part.open("wb") as file,
        gzip.GzipFile(filename="", mode="wb", fileobj=file, mtime=0) as compressed,
        io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream,
    ):
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIELDS)
        for rows in (_raven(root), _t16(root, fetch), _surveys(root), _independent(root, fetch), _peaks(root)):
            writer.writerows(rows)
    index, counts = _read(part)
    manifest = {
        "schema": 1,
        "built_utc": datetime.now(UTC).isoformat(),
        "sources": receipts,
        "counts": counts,
        "unique_tics": len(index.excluded),
        "sha256": index.fingerprint,
    }
    part.replace(root / SNAPSHOT)
    (root / "excluded.txt").write_bytes("".join(f"{n}\n" for n in sorted(index.excluded)).encode("ascii"))
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {k: v for k, v in manifest.items() if k != "sources"}


def load_literature(root: Path, *, audit=False) -> LiteratureIndex:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema"] != 1 or manifest["sha256"] != digest(root / SNAPSHOT):
        raise ValueError("Invalid literature snapshot")
    if audit:
        _audit(root, manifest["sources"])
    index, counts = _read(root / SNAPSHOT)
    ids = list(map(int, (root / "excluded.txt").read_text(encoding="ascii").splitlines()))
    if counts != manifest["counts"] or len(ids) != manifest["unique_tics"] or ids != sorted(index.excluded):
        raise ValueError("Inconsistent literature snapshot")
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--build", action="store_true")
    action.add_argument("--targets", type=Path, help="CSV columns tic,ra,dec,period")
    action.add_argument("--query", nargs=4, metavar=("TIC", "RA", "DEC", "PERIOD"))
    parser.add_argument("--radius", type=float, default=120)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    if args.build:
        result = build(args.root, args.offline)
    else:
        index = load_literature(args.root, audit=args.audit)
        if args.targets:
            queries = [(r["tic"], r["ra"], r["dec"], r["period"]) for r in _csv(args.targets)]
            if not queries:
                parser.error("Empty target list")
        else:
            queries = [args.query]
        result = [
            index.match(int(tic), float(ra), float(dec), float(period), args.radius)
            for tic, ra, dec, period in queries
        ]
    json.dump(result, sys.stdout, indent=2, allow_nan=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
