"""Predict from redacted menus alone in the unmodified Halo 1.3.1 Hopper image."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import torch

from competition.planet.evidence import reverse_log
from competition.planet.inference import load_tokenizer, predict
from competition.planet.study.evaluate import digests, predictors
from competition.planet.study.reproduce import RESULTS, adapters


def run(prompts, out, local=None):
    if out.exists():
        raise FileExistsError(out)
    start = time.monotonic()
    adapter = local if local else adapters()["tuned"]
    expected = json.loads((RESULTS / "confirmation.json").read_text())["adapters"]["tuned"]
    if digests(adapter) != expected:
        raise ValueError("Unexpected adapter")
    raw = prompts.read_bytes()
    rows = json.loads(raw)
    for row in rows:
        if set(row) != {"target", "notes"} or any(set(note) != {"kind", "id", "text"} for note in row["notes"]):
            raise ValueError("Unexpected field in inference deck")
    report = {
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "adapter": expected,
        "hardware": torch.cuda.get_device_name(),
        "batch": 8,
        "records": len(rows),
    }
    tokenizer = load_tokenizer()
    for name, model in predictors({"tuned": adapter}):
        report[name] = predict(model, tokenizer, rows, 8)
        report[name + "_reverse"] = predict(model, tokenizer, [reverse_log(r) for r in rows], 8)
        if len(report[name]) != len(rows) or len(report[name + "_reverse"]) != len(rows):
            raise RuntimeError(f"Missing answers for {name}")
        sys.stdout.write(f"{name} {len(rows)} logs in each order, {time.monotonic() - start:.2f} s elapsed\n")
    report["seconds"] = round(time.monotonic() - start, 3)
    out.write_text(json.dumps(report, allow_nan=False, indent=2) + "\n")
    sys.stdout.write(f"Output {hashlib.sha256(out.read_bytes()).hexdigest()}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--local", type=Path)
    args = parser.parse_args()
    run(args.prompts, args.out, args.local)
