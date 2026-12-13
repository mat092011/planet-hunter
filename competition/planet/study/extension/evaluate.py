"""Run the fixed comparison or verify the stored ID predictions without a GPU."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import torch

from competition.planet.evidence import reverse_log
from competition.planet.inference import load_tokenizer, predict
from competition.planet.study.evaluate import digests, predictors, visible, write_predictions
from competition.planet.study.extension.audit import locked
from competition.planet.study.extension.logs import DIRECTORY
from competition.planet.study.extension.measure import MODELS, summarize
from competition.planet.study.reproduce import RESULTS, adapters


def answers(model, tokenizer, prompts: list[dict]) -> list[list[str]]:
    """One direct and one reversed greedy decode, then one shared-prefix two-view decode."""
    size = len(prompts)
    both = prompts + [reverse_log(r) for r in prompts]
    separate = predict(model, tokenizer, both, batch_size=8)
    average = predict(model, tokenizer, prompts, batch_size=4, both_orders=True)
    return [
        [" ".join(x), " ".join(y), " ".join(z)]
        for x, y, z in zip(separate[:size], separate[size:], average, strict=True)
    ]


def compare(out: Path, source: Path | None = None):
    """Run all four selectors on every input. Cache identifiers and choices only."""
    start = time.monotonic()
    out.mkdir(exist_ok=False, parents=True)
    cohorts = locked(source)
    rows = [r for group in cohorts.values() for r in group]
    prompts = [visible(row) for row in rows]
    predictions = [{"id": row["id"]} for row in rows]
    selected = adapters()
    tokenizer = load_tokenizer()
    for name, model in predictors(selected):
        if name not in MODELS:
            raise ValueError(f"Unregistered model {name}")
        for output, choices in zip(predictions, answers(model, tokenizer, prompts), strict=True):
            output[name] = choices
        sys.stdout.write(
            f"{name} returned all three answers for {len(rows)} logs in {time.monotonic() - start:.1f}s\n"
        )
        sys.stdout.flush()
    digest = write_predictions(out / "answers.jsonl", predictions)
    report = {
        "hardware": torch.cuda.get_device_name(),
        "adapter_revision": json.loads((RESULTS / "hub.json").read_text())["model"],
        "dataset_revision": json.loads((DIRECTORY / "inputs.json").read_text())["revision"],
        "adapters": {name: digests(path) for name, path in selected.items()},
        "prediction_sha256": digest,
        "prompts_per_batch": 8,
        **summarize(cohorts, predictions),
    }
    report["seconds"] = time.monotonic() - start
    (out / "scores.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for group in ("authored", "control"):
        sys.stdout.write(f"{group} {json.dumps(report[group]['tradeoff'])}\n")


def replay(results: Path, source: Path | None = None):
    """Check all scores and intervals from the two input files, seed and logged choices."""
    cohorts = locked(source)
    report = json.loads((results / "scores.json").read_text())
    dataset_revision = json.loads((DIRECTORY / "inputs.json").read_text())["revision"]
    model_revision = json.loads((RESULTS / "hub.json").read_text())["model"]
    if report["dataset_revision"] != dataset_revision or report["adapter_revision"] != model_revision:
        raise ValueError("The reported dataset or model differs from the original snapshot")
    if report["adapters"] != json.loads((RESULTS / "confirmation.json").read_text())["adapters"]:
        raise ValueError("The registered adapter hashes have changed")
    path = results / "answers.jsonl"
    digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != report["prediction_sha256"]:
        raise ValueError("Prediction digest does not match")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    measurements = summarize(cohorts, rows)
    for name, group in measurements.items():
        if report[name] != group:
            raise ValueError(f"Changed measurements for {name}")
        sys.stdout.write(f"{name} verified {group['pairs']} pairs and all registered intervals\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="New directory for an inference run")
    mode.add_argument("--replay", type=Path, help="Existing results folder to rescore on CPU")
    parser.add_argument("--source", type=Path, help="Local copy of the order/ dataset folder")
    args = parser.parse_args()
    if args.replay:
        replay(args.replay, args.source)
    else:
        compare(args.out, args.source)


if __name__ == "__main__":
    main()
