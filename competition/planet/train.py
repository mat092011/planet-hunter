"""Build the training messages and run a single-GPU Halo SFT job."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

from competition.planet.evidence import question
from competition.planet.observations import build_pairs

RECIPE = Path(__file__).with_name("recipe.yaml")
TRAIN_SEED = 7613
TRAIN_PAIRS = 800


def prepare_rows(folder: Path, rows: list[dict], seed: int) -> Path:
    """Write all training rows and a resolved recipe in scratch, outside the checkout."""
    folder = folder.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    data = folder / "train.jsonl"
    config = yaml.safe_load(RECIPE.read_text())
    if not rows:
        raise ValueError("Training requires at least one record")
    config["seed"] = seed
    with data.open("x", encoding="utf-8") as file:
        for row in rows:
            messages = [
                {"role": "user", "content": question(row)},
                {"role": "assistant", "content": " ".join(row["answer"])},
            ]
            file.write(json.dumps({"messages": messages}, ensure_ascii=False) + "\n")
    config["dataset"] = [str(data)]
    config["output_dir"] = str(folder / config["output_dir"])
    recipe = folder / "sft.yaml"
    recipe.write_text(yaml.safe_dump(config, sort_keys=False))
    sys.stdout.write(f"{len(rows)} rows, SHA256 {hashlib.sha256(data.read_bytes()).hexdigest()}\n")
    sys.stdout.flush()
    return recipe


def prepare(folder: Path, pairs: int) -> Path:
    """Recreate the original survey training set and recipe."""
    return prepare_rows(folder, build_pairs("train", pairs, TRAIN_SEED), TRAIN_SEED)


def train(recipe: Path):
    """Run Halo once and export its final adapter beside the resolved recipe."""
    subprocess.run([sys.executable, "scripts/training/sft.py", str(recipe)], check=True)
    checkpoints = list((recipe.parent / "output").glob("checkpoint-*/adapter_model.safetensors"))
    if len(checkpoints) != 1:
        raise RuntimeError(f"Expected one saved adapter, found {len(checkpoints)}")
    checkpoint = checkpoints[0].parent
    destination = recipe.parent / "adapter"
    destination.mkdir()
    for name in ("adapter_model.safetensors", "adapter_config.json", "training_provenance.json"):
        if name != "training_provenance.json" or (checkpoint / name).exists():
            shutil.copyfile(checkpoint / name, destination / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pairs", type=int, default=TRAIN_PAIRS)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    recipe = prepare(args.out, args.pairs)
    if not args.prepare_only:
        train(recipe)


if __name__ == "__main__":
    main()
