"""Fetch only required DR24 HATS row groups for northern field checks.

See https://caltech-ipac.github.io/irsa-tutorials/ztf-lightcurves/ for the archive.
The two tests require about 0.52 GB from public S3 plus the local range cache.
"""

import argparse
import csv
import hashlib
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import requests
from astropy import units as u
from astropy_healpix import HEALPix

from competition.planet.search import prospect

LOCK = Path(__file__).with_name("ztf.lock.json")
PLAN = json.loads(LOCK.read_bytes())
URL = PLAN["archive"]
COLS = [
    "objectid",
    "filterid",
    "fieldid",
    "rcid",
    "objra",
    "objdec",
    "nepochs",
    "lightcurve.hmjd",
    "lightcurve.mag",
    "lightcurve.magerr",
    "lightcurve.catflags",
]


class Remote(io.RawIOBase):
    def __init__(self, folder, k, fetch):
        self.k = k
        self.ptr = 0
        self.folder = folder
        self.fetch = fetch
        self.reads = {}
        self.etag = None
        b = self.block(-65536)
        self.size = int(self.reads[(-65536, None)]["Content-Range"].split("/")[-1])
        size = struct.unpack("<I", b[-8:-4])[0] + 8
        if not b.endswith(b"PAR1") or size > self.size:
            raise ValueError("Wrong footer")
        if size > len(b):
            b = self.block(-size)
        self.meta = pq.read_metadata(io.BytesIO(b"PAR1" + b[-size:]))

    def block(self, start, end=None):
        name = self.folder / (self.k.split("/")[-2] + f"_{start}_{end}")
        receipt = name.with_name(name.name + ".header")
        if not name.exists():
            if not self.fetch:
                raise FileNotFoundError(name)
            spec = f"bytes={start}-{end}" if end is not None else f"bytes={start}"
            r = requests.get(URL + self.k, headers={"Range": spec}, timeout=(18, 275))
            if r.status_code != 206:
                raise ValueError("Range read failed")
            meta = {h: r.headers[h] for h in ("Content-Range", "ETag", "Last-Modified")}
            receipt.write_text(json.dumps(meta))
            name.write_bytes(r.content)
        data = name.read_bytes()
        meta = json.loads(receipt.read_bytes())
        self.etag = self.etag or meta["ETag"]
        lo, hi = map(int, meta["Content-Range"].split(" ")[1].split("/")[0].split("-"))
        if self.etag != meta["ETag"] or hi - lo + 1 != len(data) or (start >= 0 and (lo, hi) != (start, end)):
            raise ValueError("Inconsistent S3 response")
        self.reads[start, end] = {**meta, "sha256": hashlib.sha256(data).hexdigest()}
        return data

    def seek(self, offset, whence=0):
        self.ptr = [0, self.ptr, self.size][whence] + offset
        return self.ptr

    def seekable(self):
        return True

    def read(self, n=-1):
        start = self.ptr
        n = min(n, self.size - start) if n >= 0 else self.size - start
        if n <= 0:
            return b""
        self.ptr += n
        return self.block(start, start + n - 1)

    def tell(self):
        return self.ptr

    def readable(self):
        return True


def extract(folder, star, fetch):
    ra, dec, tic = star["ra"], star["dec"], star["tic"]
    index = folder / "partition_info.csv"
    if not index.exists():
        if not fetch:
            raise FileNotFoundError(index)
        r = requests.get(URL + index.name, timeout=(15, 45))
        r.raise_for_status()
        index.write_bytes(r.content)
    with index.open() as f:
        parts = {(int(r["Norder"]), int(r["Npix"])): int(r["num_rows"]) for r in csv.DictReader(f)}

    def pixels(n, radius):
        return HEALPix(nside=1 << n, order="nested").cone_search_lonlat(ra * u.deg, dec * u.deg, radius * u.arcsec)

    tables = []
    reports = []
    for n in sorted({k[0] for k in parts}):
        for p in pixels(n, 37):
            if (n, p) not in parts:
                continue
            key = f"dataset/Norder={n}/Dir={p // 10000 * 10000}/Npix={p}/part0.snappy.parquet"
            reader = Remote(folder, key, fetch)
            h = reader.meta
            if h.num_rows != parts[n, p] or h.schema.names[0] != "_healpix_29":
                raise ValueError("Check partition")
            groups = []
            for i in range(h.num_row_groups):
                s = h.row_group(i).column(0).statistics
                if not any((int(pix) + 1) * 2**40 > s.min and int(pix) * 2**40 <= s.max for pix in pixels(9, 36)):
                    continue
                meta = pq.ParquetFile(reader, metadata=h, pre_buffer=False)
                t = meta.read_row_group(i, columns=["objra", "objdec"], use_threads=False)
                dist = 3600 * np.hypot(
                    (t["objra"].to_numpy() - ra) * np.cos(np.deg2rad(dec)), t["objdec"].to_numpy() - dec
                )
                idx = np.flatnonzero(dist <= 36)
                if len(idx):
                    tables.append(meta.read_row_group(i, columns=COLS, use_threads=False).take(idx))
                    groups.append(i)
            reports.append({"url": URL + key, "groups": groups, "requests": list(reader.reads.values())})
    t = pa.concat_tables(tables)
    f = folder / f"{tic}.parquet"
    if not f.exists():
        pq.write_table(t, f)
    if not t.equals(pq.ParquetFile(f).read()):
        raise ValueError("Content mismatch")
    rec = {
        "tic": tic,
        "rows": len(t),
        "file_sha256": prospect.digest(f),
        "index": prospect.digest(index),
        "sources": reports,
    }
    (folder / f"{tic}.receipt.json").write_bytes(prospect.encode(rec))
    sys.stdout.write(f"{tic} {len(t)} groups of observations, {rec['file_sha256']}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--fetch", action="store_true")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--second", action="store_true")
    group.add_argument("--third", action="store_true")
    p.add_argument("--tic", type=int)
    args = p.parse_args()
    dest = args.root / "exterior" / "ztf"
    dest.mkdir(parents=True, exist_ok=True)
    lock = (
        LOCK.with_name("ztf3.lock.json") if args.third else LOCK.with_name("ztf2.lock.json") if args.second else LOCK
    )
    plan = json.loads(lock.read_bytes())
    if plan["archive"] != URL or (args.tic and args.tic not in {r["tic"] for r in plan["targets"]}):
        raise ValueError("Check ZTF release and target")
    for entry in plan["targets"]:
        if args.tic is None or entry["tic"] == args.tic:
            extract(dest, entry, args.fetch)
