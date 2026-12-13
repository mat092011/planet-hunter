"""Score with the two relevant token logits. Never supply identity or discovery labels."""

import argparse
import hashlib
import json
import math
import sys
import time
from itertools import batched
from pathlib import Path

import torch

from competition.planet.inference import load_tokenizer
from competition.planet.search.scout_text import prompt
from competition.planet.study.evaluate import digests, predictors


@torch.inference_mode()
def margins(model, tokenizer, examples, batch_size, *, forecast=False, screen=False):
    labels = ("R", "U") if forecast else ("P", "F")
    classes = [tokenizer.encode(s, add_special_tokens=False) for s in labels]
    if any(len(x) != 1 for x in classes) or classes[0] == classes[1]:
        raise RuntimeError("Two single tokens required")
    result = []
    for group in batched(examples, batch_size):
        prompts = [
            tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt(x, forecast=forecast, screen=screen)}],
                tokenize=False,
                add_generation_prompt=True,
            )
            for x in group
        ]
        batch = tokenizer(prompts, padding=True, add_special_tokens=False, return_tensors="pt").to(model.device)
        if batch["input_ids"].shape[1] > 766 or not batch["attention_mask"][:, -1].all().item():
            raise ValueError("Check prompt length and left padding")
        positions = batch["attention_mask"].long().cumsum(-1) - 1
        positions.masked_fill_(batch["attention_mask"] == 0, 1)
        output = model(**batch, position_ids=positions, use_cache=False, logits_to_keep=1)
        scores = output.logits[:, -1, [x[0] for x in classes]].float()
        result.extend((scores[:, 0] - scores[:, 1]).cpu().tolist())
        del output
    if len(result) != len(examples) or not all(math.isfinite(x) for x in result):
        raise RuntimeError("Invalid prediction")
    return result


def compare(path, out, adapters, batch_size=8, *, forecast=False, screen=False):
    raw = path.read_bytes()
    vectors = json.loads(raw)
    if not vectors or any(
        not isinstance(x, list) or len(x) != (52 if screen else 40) or not all(math.isfinite(v) for v in x)
        for x in vectors
    ):
        raise ValueError("Expected anonymous numerical profiles")
    if out.exists():
        raise FileExistsError(out)
    start = time.monotonic()
    report = {
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "adapters": {key: digests(folder) for key, folder in adapters.items()},
        "batch_size": batch_size,
        "cases": len(vectors),
        "hardware": torch.cuda.get_device_name(),
        "scores": {},
    }
    tokenizer = load_tokenizer()
    if forecast:
        report["task"] = "forecast"
    if screen:
        report["task"] = "screen"
    for name, model in predictors(adapters):
        report["scores"][name] = margins(model, tokenizer, vectors, batch_size, forecast=forecast, screen=screen)
        sys.stdout.write(f"{name}, {len(vectors)} results, {time.monotonic() - start:.2f} s elapsed\n")
    report["seconds"] = round(time.monotonic() - start, 3)
    out.write_bytes(json.dumps(report, indent=2, allow_nan=False).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--adapter", nargs="+", type=Path, required=True)
    task = parser.add_mutually_exclusive_group()
    task.add_argument("--forecast", action="store_true")
    task.add_argument("--screen", action="store_true")
    args = parser.parse_args()
    compare(args.data, args.out, {p.name: p for p in args.adapter}, forecast=args.forecast, screen=args.screen)
