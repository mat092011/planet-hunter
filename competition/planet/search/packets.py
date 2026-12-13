"""Preserve search inputs byte for byte and independently replay reserve outcomes on CPU."""

import argparse
import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from competition.planet.search import deep_rank

HERE = Path(__file__).parent
PARTS = {
    **{f"deep{i}": "deep" for i in range(1, 5)},
    **{f"bright{i}": "deep" for i in range(1, 3)},
    **{f"fast{i}": "cadence" for i in range(1, 4)},
    **{f"sky{i}": "screen" for i in range(1, 6)},
    **{f"more{i}": "deep" for i in range(1, 9)},
}
FIELDS = {"output": "screen", "filter_output": "screen", "forecast_output": "forecast", "scout_output": "scout2"}
REVIEW = re.compile(
    rb"(?i)(?:hf_[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{24,}|sk-[A-Za-z0-9_-]{20,}|file:///|[a-z]:[\\/]+(?:Users|Projects|Documents)[\\/]|Bearer [A-Za-z0-9.]{16,}|credit-coupon=|://127.0.0.1|localhost|[?&]token=)"
)


def inventory(part):
    """Only material explicitly listed in the pre-test lock and two post-test receipts."""
    group = PARTS[part]
    record = json.loads((HERE / f"{part}.lock.json").read_bytes())
    if record["part"] != part or set(record["hashes"]) != {
        "leads.json",
        "source.json",
        "checks.json",
        "predictions.json",
    }:
        raise ValueError("Check input register")
    checks = {f"{group}/{record['source']}": record["source_sha256"]}
    for name, value in record["hashes"].items():
        checks[f"{group}/{part}/{name}"] = value
    for field, folder in FIELDS.items():
        if field in record:
            checks[f"{folder}/{part}.raw.json"] = record[field]
    for name in ("repeats.jsonl", "metrics.json"):
        checks[f"{group}/{part}/{name}"] = None
    return checks


def validate(name, payload, expected):
    if expected and hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError(f"Different pre-test input for {name}")


def pack(root, dest, part):
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        path = Path(tmp) / "inputs.zip"
        with zipfile.ZipFile(path, "x") as z:
            for name, expected in sorted(inventory(part).items()):
                src = root / name
                if src.is_symlink() or not src.resolve().is_relative_to(root.resolve()):
                    raise ValueError(name)
                payload = src.read_bytes()
                if REVIEW.search(payload):
                    raise ValueError(f"Review {name} before export")
                validate(name, payload, expected)
                z.writestr(zipfile.ZipInfo(name), payload, compress_type=zipfile.ZIP_DEFLATED, compresslevel=5)
        path.rename(dest)


def replay(path, part):
    """No executable members. Rebuild the summary using the code in the checkout."""
    checks = inventory(part)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        with zipfile.ZipFile(path) as z:
            if sorted(z.namelist()) != sorted(checks) or any(v.file_size > 200_000_000 for v in z.infolist()):
                raise ValueError("Unexpected packet members")
            for name, expected in checks.items():
                target = work / name
                if not target.resolve().is_relative_to(work):
                    raise ValueError("Unexpected path")
                data = z.read(name)
                validate(name, data, expected)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        root = work / PARTS[part]
        scores = root / part / "metrics.json"
        recorded = json.loads(scores.read_bytes())
        scores.unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            deep_rank.score(root, part)
        if recorded != json.loads(scores.read_bytes()):
            raise ValueError("Different survey metrics")
        return recorded


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True, help="Search dataset snapshot")
    p.add_argument("--source", type=Path, help="Optionally construct a new packet from the original run")
    p.add_argument("parts", nargs="*")
    args = p.parse_args()
    for part in args.parts or PARTS:
        if part not in PARTS:
            raise ValueError(part)
        name = args.root / "batches" / (part + ".zip")
        if args.source:
            pack(args.source, name, part)
        summary = replay(name, part)
        first = summary.get("joint", summary.get("e3s3217"))
        count = max(int(k) for k in first)
        sys.stdout.write(f"{part}  {name.stat().st_size} bytes  {count} ranked  {first[str(count)]}\n")
        sys.stdout.flush()
