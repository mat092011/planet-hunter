"""Evaluate the frozen placement experiment on one GPU or replay the recorded choices on CPU."""

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import torch
from huggingface_hub import hf_hub_download

from competition.planet.evidence import reverse_log
from competition.planet.inference import load_tokenizer, predict
from competition.planet.study.distance.audit import locked
from competition.planet.study.distance.corpus import ARMS
from competition.planet.study.distance.inputs import DIRECTORY
from competition.planet.study.distance.measure import MODELS, summarize
from competition.planet.study.evaluate import digests, predictors, visible, write_predictions
from competition.planet.study.reproduce import MODEL, RESULTS, adapters


def reference() -> dict:
    lock = json.loads((DIRECTORY / "lock.json").read_text())
    old = json.loads((RESULTS / "confirmation.json").read_text())["adapters"]
    if set(lock["new"]) != set(ARMS):
        raise ValueError("The matched comparison needs exactly four new fits")
    if any(not re.fullmatch(r"[a-f0-9]{40}", lock[k]) for k in ("dataset", "model")):
        raise ValueError("Expected two immutable snapshots")
    all_files = {**old, **lock["new"]}
    if len({v["adapter_model.safetensors"] for v in all_files.values()}) != len(MODELS) - 1:
        raise ValueError("Expected seven different adapters")
    return {
        "dataset_revision": lock["dataset"],
        "new_revision": lock["model"],
        "earlier_revision": json.loads((RESULTS / "hub.json").read_text())["model"],
        "adapters": all_files,
        "prompts_per_batch": 8,
    }


def select_files(ref: dict, directory: Path | None = None) -> dict[str, Path]:
    """The earlier three adapters keep their original, separately pinned revision."""
    paths = adapters()
    for arm in ARMS:
        if directory is not None:
            paths[arm] = directory / arm
            continue
        folders = set()
        for filename in ref["adapters"][arm]:
            name = f"distance/{arm}/{filename}"
            path = hf_hub_download(MODEL, name, revision=ref["new_revision"], token=False)
            folders.add(Path(path).parent)
        if len(folders) != 1:
            raise ValueError(f"{arm} must come from one snapshot")
        paths[arm] = folders.pop()
    if tuple(paths) != MODELS[1:] or {k: digests(v) for k, v in paths.items()} != ref["adapters"]:
        raise ValueError("Changed weights, config or order of fitting arms")
    return paths


def compare(out: Path, source: Path | None = None, directory: Path | None = None):
    start = time.monotonic()
    out.mkdir(exist_ok=False, parents=True)
    ref = reference()
    groups = locked(source)
    selected = select_files(ref, directory)
    rows = [r for group in groups.values() for r in group]
    prompts = [visible(row) for row in rows] + [visible(reverse_log(row)) for row in rows]
    predictions = [{"group": key, "id": r["id"]} for key, group in groups.items() for r in group]
    tokenizer = load_tokenizer()
    for name, model in predictors(selected):
        replies = predict(model, tokenizer, prompts, batch_size=ref["prompts_per_batch"])
        for dst, a, b in zip(predictions, replies[: len(rows)], replies[len(rows) :], strict=True):
            dst[name] = [" ".join(a), " ".join(b)]
        sys.stdout.write(f"{name} returned {len(replies)} responses in {time.monotonic() - start:.1f}s total\n")
        sys.stdout.flush()
    digest = write_predictions(out / "answers.jsonl", predictions)
    report = {
        **ref,
        "hardware": torch.cuda.get_device_name(),
        "prediction_sha256": digest,
        **summarize(groups, predictions),
    }
    report["seconds"] = time.monotonic() - start
    (out / "scores.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for section in ("authored", "same", "distant", "survey"):
        scores = report[section]["scores"]
        counts = {name: m["correct_pairs"] for name, m in scores.items()}
        sys.stdout.write(f"{section} pairs {json.dumps(counts)}\n")


def replay(results: Path, source: Path | None = None):
    """Check all scores and intervals from decisions alone, without downloading any model."""
    groups = locked(source)
    report = json.loads((results / "scores.json").read_text())
    for name, value in reference().items():
        if report[name] != value:
            raise ValueError(f"Incorrect source for {name}")
    path = results / "answers.jsonl"
    digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != report["prediction_sha256"]:
        raise ValueError("Prediction digest does not match")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    for key, group in summarize(groups, rows).items():
        if report[key] != group:
            raise ValueError(f"Changed measurements for {key}")
        sys.stdout.write(f"{key} scores and intervals verified\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="New directory for an inference run")
    mode.add_argument("--replay", type=Path, help="Existing results folder to rescore on CPU")
    parser.add_argument("--source", type=Path, help="Local copy of the dataset distance/ directory")
    parser.add_argument("--adapters", type=Path, help="Local copy of the model distance/ directory")
    args = parser.parse_args()
    if args.replay:
        replay(args.replay, args.source)
    else:
        compare(args.out, args.source, args.adapters)


if __name__ == "__main__":
    main()
