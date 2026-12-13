"""Export the exact Halo training rows and a separate, reconstructible evaluation table."""

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from competition.planet.evidence import estimate, question
from competition.planet.field_notes import field_pairs
from competition.planet.observations import build_pairs
from competition.planet.scoring import PAIRS, SEEDS
from competition.planet.train import TRAIN_PAIRS, TRAIN_SEED, prepare


def write_cases(folder, split, rows):
    with (folder / f"{split}.jsonl").open("x", encoding="utf-8") as file:
        for row in rows:
            case = {
                "id": row["id"],
                "pair": row["pair"],
                "scenario": row["scenario"],
                "user": question(row),
                "answer": " ".join(row["answer"]),
                "catalogue_json": json.dumps(row["notes"], ensure_ascii=False),
                "claims_json": json.dumps(row["claims"]),
                "result_json": json.dumps(estimate(row, row["answer"])["result"]),
            }
            file.write(json.dumps(case, ensure_ascii=False, allow_nan=False) + "\n")


def export(out: Path, train_file: Path):
    """Refuse a dataset that differs from the records supplied to Halo."""
    out.mkdir(parents=True, exist_ok=False)
    reference = out.parent / f"{out.name}-verification"
    prepare(reference, TRAIN_PAIRS)
    if train_file.read_bytes() != (reference / "train.jsonl").read_bytes():
        raise ValueError(f"Training file differs from the reference at seed {TRAIN_SEED}")
    shutil.copyfile(train_file, out / "train.jsonl")
    write_cases(out, "dev", build_pairs("dev", 30, 123))
    write_cases(out, "test", [row for seed in SEEDS for row in build_pairs("test", PAIRS, seed)])
    write_cases(out, "field", field_pairs())
    hashes = [f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}" for path in sorted(out.glob("*.jsonl"))]
    text = "\n".join(hashes) + "\n"
    (out / "SHA256SUMS").write_text(text)
    sys.stdout.write(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-file", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    export(args.out, args.train_file)


if __name__ == "__main__":
    main()
