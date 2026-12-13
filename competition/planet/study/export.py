"""Export the measured training corpus, selection controls, and separate synthetic test cohorts."""

import argparse
import gzip
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

from competition.planet.dataset import write_cases
from competition.planet.study.audit import disjointness
from competition.planet.study.evaluate import groups
from competition.planet.study.logbook import CANDIDATES, TRAIN_SEED, training_rows
from competition.planet.study.transfer import transfer_pairs
from competition.planet.train import TRAIN_PAIRS, prepare, prepare_rows


def _control(out: Path, file: Path):
    with out.open("xb") as stream, gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as compressed:
        compressed.write(file.read_bytes())


def export(out: Path, candidate: str, training_file: Path):
    """Regenerate each training file and reject any mismatch with the selected run."""
    out.mkdir(parents=True, exist_ok=False)
    controls = out / "controls"
    controls.mkdir()
    with tempfile.TemporaryDirectory() as scratch:
        temp = Path(scratch)
        prepare(temp / "legacy", TRAIN_PAIRS)
        _control(controls / "legacy.jsonl.gz", temp / "legacy" / "train.jsonl")
        for method in CANDIDATES:
            prepare_rows(temp / method, training_rows(method), TRAIN_SEED)
            generated = temp / method / "train.jsonl"
            if method == candidate:
                if generated.read_bytes() != training_file.read_bytes():
                    raise ValueError(f"{method} differs from the training file")
                shutil.copyfile(training_file, out / "train.jsonl")
            else:
                _control(controls / f"{method}.jsonl.gz", generated)

    evaluation = {**groups("dev"), **groups("test"), "field": transfer_pairs()}
    # These arms cover every training measurement. Reversing a log changes none of them.
    audits = {
        method: disjointness({"train": training_rows(method), **evaluation}) for method in ("expanded", "varied")
    }
    (out / "audit.json").write_text(json.dumps(audits, indent=2) + "\n")
    for name, rows in evaluation.items():
        write_cases(out, name, rows)
    checksums = []
    for path in sorted(out.rglob("*")):
        if path.is_file():
            checksums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(out).as_posix()}")
    report = "\n".join(checksums) + "\n"
    (out / "SHA256SUMS").write_text(report)
    sys.stdout.write(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--candidate", choices=CANDIDATES, required=True)
    parser.add_argument("--train-file", type=Path, required=True)
    args = parser.parse_args()
    export(args.out, args.candidate, args.train_file)


if __name__ == "__main__":
    main()
