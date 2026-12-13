"""Run the same evidence test on the unmodified model and a PEFT adapter in one process."""

import argparse
import json
import sys
import time
from pathlib import Path

import torch
from peft import PeftModel

from competition.planet.field_notes import field_pairs
from competition.planet.inference import load_model, load_tokenizer, predict
from competition.planet.observations import build_pairs
from competition.planet.scoring import PAIRS, SEEDS, record, summarize


def cohorts(split, count, seeds):
    """Use independent matched draws and keep the hand-authored transfer set separate."""
    groups = {f"{split}-{seed}": build_pairs(split, count, seed) for seed in seeds}
    if split == "test":
        groups["field"] = field_pairs()
    return groups


def _write(output, tag, examples):
    with (output / f"{tag}.jsonl").open("x", encoding="utf-8") as file:
        for example in examples:
            file.write(json.dumps(example, ensure_ascii=False, allow_nan=False) + "\n")
    report = summarize(examples)
    sys.stdout.write(f"{tag} {json.dumps(report['scores'])}\n")
    sys.stdout.flush()
    return report


def compare(args):
    groups = cohorts(args.split, args.pairs, args.seeds)
    args.out.mkdir(exist_ok=False, parents=True)
    start = time.monotonic()
    predictions = {key: {} for key in groups}
    if not args.rule_only:
        tokenizer = load_tokenizer()
        model = load_model(args.device)
        labels = ["base", "tuned"] if args.adapter else ["base"]
        for label in labels:
            if label == "tuned":
                model = PeftModel.from_pretrained(model, args.adapter, is_trainable=False).eval()
            for tag, rows in groups.items():
                predictions[tag][label] = predict(model, tokenizer, rows, args.batch_size)
                sys.stdout.write(f"{label} {tag} {len(rows)} rows, {time.monotonic() - start:.1f} s elapsed\n")
                sys.stdout.flush()
    report = {
        "split": args.split,
        "seeds": args.seeds,
        "batch_size": args.batch_size,
        "hardware": torch.cuda.get_device_name() if not args.rule_only and args.device == "cuda" else "CPU",
    }
    survey = []
    for tag, rows in groups.items():
        scored = [
            record(row, **{key: values[i] for key, values in predictions[tag].items()}) for i, row in enumerate(rows)
        ]
        report[tag] = _write(args.out, tag, scored)
        if tag != "field":
            survey.extend(scored)
    report["survey"] = summarize(survey)
    report["seconds"] = time.monotonic() - start
    (args.out / "scores.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    sys.stdout.write(json.dumps(report["survey"]["scores"]) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--adapter", help="Path or Hub ID. Scores the base and the adapter.")
    modes.add_argument("--base-only", action="store_true")
    modes.add_argument("--rule-only", action="store_true")
    parser.add_argument("--split", choices=("dev", "test"), default="test")
    parser.add_argument("--pairs", type=int, default=PAIRS)
    parser.add_argument("--seeds", type=int, nargs="+", default=SEEDS)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    args = parser.parse_args()
    if args.pairs < 1 or args.batch_size < 1 or len(set(args.seeds)) != len(args.seeds):
        parser.error("Use positive counts and unique seeds")
    compare(args)


if __name__ == "__main__":
    main()
