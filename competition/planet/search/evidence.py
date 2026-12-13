"""Collect the explicitly selected case evidence for the research dataset."""

import argparse
import gzip
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

from competition.planet.search import bundle, packets

HERE = Path(__file__).parent
LEAD = 294671640
SECOND = 269849102
NORTH = (258875279, 275578357)
SIX = (446156758, 90288035, 238730542)
SEVEN = (400338615, 468296051, 395691612, 416773716, 138538550)
SPOT = (418636660, 41030988, 404930362, *SIX, *SEVEN)
GROUND = (195726418, 427388960, 459904865, 468406500)
VISITS = (LEAD, SECOND, *NORTH, *SPOT, *GROUND, 121546063, 279573822, 352303345)
PIXELS = "METHOD.md README.md events.csv evidence.npz figure.py inputs.json results.json sectors.csv sources.csv spatial-check.png verify.py"
PHYSICAL = (
    "METHODS.md README.md export.py geometry.py requirements.txt test_verify.py verify.py "
    "data/comparison.png data/display.csv data/observations.npz data/phase_controls.csv data/profiles.csv "
    "data/record.json data/sources.json"
)
ROTATION = "check_tars.py comparison.json manifest.json metadata.gz README.md test_tars.py trial.csv"


def check(path, payload):
    if packets.REVIEW.search(payload) or b"halo-private" in payload:
        raise ValueError(f"Review {path.name}")
    if path.suffix == ".npz":
        with np.load(io.BytesIO(payload), allow_pickle=False) as z:
            for name in z.files:
                if z[name].dtype.hasobject:
                    raise ValueError(name)
    if path.suffix == ".gz":
        check(path.with_suffix(""), gzip.decompress(payload))


def transfer(origin, dest, files):
    for name in files.split():
        f = origin / name
        if not f.resolve().is_relative_to(origin.resolve()) or f.is_symlink() or f.stat().st_size > 10_000_000:
            raise ValueError(name)
        payload = f.read_bytes()
        check(f, payload)
        bundle.write(dest / name, payload)


def spatial(src, out, keys):
    with zipfile.ZipFile(src) as z:
        if sorted(keys.split()) != sorted(z.namelist()):
            raise ValueError("Check spatial contents")
        for key in keys.split():
            data = z.read(key)
            check(Path(key), data)
            bundle.write(out / key, data)


def audits(root, out):
    base = root / "lead-review"
    d = out / "evidence"
    transfer(base / "portable294/release", d / "pixels" / str(LEAD), PIXELS)
    transfer(base / "physical294", d / "physics" / str(LEAD), PHYSICAL)
    transfer(base / "catalogs294/portable", d / "rotation" / str(LEAD), ROTATION)
    spatial(
        base / "localize269/review269.zip",
        d / "pixels" / str(SECOND),
        "BRIEF.md evidence.npz review269.py summary.json visits.csv figure269.py spatial-check.png",
    )
    for tic in NORTH:
        spatial(
            base / f"localizeNorth/{tic}/review-{tic}.zip",
            d / "pixels" / str(tic),
            "GUIDE.md reviewN.py figureN.py BRIEF.md summary.json visits.csv source-check.png evidence.npz",
        )
    # Keep raw catalog subsets separate. Include attribution and frozen counts.
    transfer(base / "catalogs269/replay", d / "catalogs", "PROVENANCE.md snapshots.json")
    transfer(
        base / "catalogsE",
        d / "gaia",
        "gaia_epochs.py epoch_parquet.py augment.py page_read.py sources/g4-error-renorm.zip.receipt",
    )
    for tic in (LEAD, SECOND, *GROUND, *SIX, *SEVEN):
        key = Path("lead-review") / f"epochs{tic}"
        transfer(root / key, out / key, "photometry.json color.json comparison.json")


def record(root, out):
    bundle.copy(HERE / "cards/evidence.md", out / "evidence/README.md")
    for tic in VISITS:
        parent = Path("leads") / str(tic)
        transfer(root / parent, out / parent, "visits.json")
    cases = {
        "display": "extra.json new-cases.json",
        "exterior": "primary.json",
        "exterior/cubes": "log.json",
        "exterior/cubes/294671640": "clock-41204.json loss-144.json precise.json",
        "exterior/cubes/269849102": "log.json report.json grazing-fit.json",
        "exterior/ground294": "maps.npz field.npz contrast.json field.json rv.json diagnostic.json beam.json",
        "exterior/ground269": "measure.json",
        "leads/147605393": "bright.json QLPcheck.json",
        "leads/178870190": "pair.json",
    }
    for tic in NORTH:
        cases[f"exterior/cubes/{tic}"] = "log.json report.json north-fit.json multiples.json"
    for tic in (*GROUND, 121546063):
        cases[f"exterior/cubes/{tic}"] = "log.json report.json north-fit.json"
    cases["exterior/ztf"] = " ".join(
        [f"{tic}.{kind}.json" for tic in (*NORTH, *GROUND, *SEVEN) for kind in ("receipt", "results")]
        + [f"{tic}.paired.json" for tic in (*GROUND, *SEVEN)]
    )
    for tic in SPOT:
        cases[f"exterior/cubes/{tic}"] = "log.json report.json"
        if tic in SIX or tic in SEVEN:
            cases[f"exterior/cubes/{tic}"] += " north-fit.json"
    cases["exterior/cubes/395691612"] += " multiples.json"
    for key, files in cases.items():
        transfer(root / key, out / key, files)
    for part, ids in {
        "deep2": (LEAD, 279573816),
        "deep4": (SECOND,),
        "more1": NORTH,
        "sky4": (418636660,),
        "sky5": (41030988, 404930362),
        "more4": (427388960,),
        "more5": (195726418, 459904865, 468406500, 121546063),
        "more6": SIX,
        "more7": SEVEN,
    }.items():
        folder = Path(packets.PARTS[part]) / part
        transfer(root / folder, out / folder, " ".join(f"follow/{i}.json" for i in ids))
    for f in (HERE / "ground294.lock.json", HERE / "exterior.lock.json"):
        rec = json.loads(f.read_bytes())
        if "precise_sha256" in rec:
            path = out / "exterior/cubes/294671640/precise.json"
            packets.validate(path.name, path.read_bytes(), rec["precise_sha256"])
        else:
            for star in rec["targets"]:
                tic = star["tic"]
                path = out / "leads" / str(tic if tic in VISITS else star["selected_from"]) / "visits.json"
                packets.validate(path.name, path.read_bytes(), star["visits_sha256"])


def include_search(root, out, batch_root):
    """Recheck every preserved member against both the run and its pre-test lock."""
    bundle.release_inputs(root, out)
    transfer(batch_root / "audit", out / "audit", "summary.json")
    for part in packets.PARTS:
        audit_path = Path("audit") / part
        transfer(batch_root / audit_path, out / audit_path, "signals.json")
        d = root / packets.PARTS[part] / part
        transfer(d, out / audit_path, "multiples.json divisors.json")
        if (d / "spatial/positions.json").exists():
            transfer(d / "spatial", out / audit_path, "positions.json")
        else:
            ids = [r["tic"] for r in json.loads((batch_root / audit_path / "signals.json").read_bytes())]
            measurements = [json.loads((d / f"pixels/{i}-fit.json").read_bytes())["combined"] for i in ids]
            if [r["tic"] for r in measurements] != ids:
                raise ValueError(f"Location mismatch for {part}")
            bundle.write(out / audit_path / "positions.json", json.dumps(measurements, allow_nan=False).encode())
        path = batch_root / "batches" / f"{part}.zip"
        checks = packets.inventory(part)
        if path.is_symlink() or not path.resolve().is_relative_to(batch_root.resolve()):
            raise ValueError(f"Unexpected path {path.name}")
        with zipfile.ZipFile(path) as z:
            if sorted(z.namelist()) != sorted(checks):
                raise ValueError(f"Unexpected contents for {part}")
            for name, expected in checks.items():
                source = root / name
                if source.is_symlink() or not source.resolve().is_relative_to(root.resolve()):
                    raise ValueError(name)
                if z.getinfo(name).file_size != source.stat().st_size or source.stat().st_size > 200_000_000:
                    raise ValueError(name)
                data = z.read(name)
                if data != source.read_bytes():
                    raise ValueError(f"Updated contents for {name}")
                packets.validate(name, data, expected)
                check(Path(name), data)
        bundle.copy(path, out / "batches" / path.name)
        sys.stdout.write(f"Checked {part}\n")
        sys.stdout.flush()


def assemble(root, out, batch_root=None):
    if out.exists():
        raise FileExistsError(out)
    audits(root, out)
    record(root, out)
    if batch_root is not None:
        include_search(root, out, batch_root)
    bundle.finish(out)
    sys.stdout.write(f"Ready at {out.name}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--packets", type=Path, help="Include the model studies and all survey packets in one snapshot")
    args = p.parse_args()
    assemble(args.root, args.out, args.packets)
