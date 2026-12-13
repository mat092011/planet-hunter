"""Post-train on physical measurements using the original Halo trainer and template."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import yaml

from competition.planet.search.scout_text import prompt
from competition.planet.train import RECIPE, train


def build(path, output, epochs, seed, *, forecast=False, screen=False):
    if epochs not in (1, 3) or seed not in (3217, 5437):
        raise ValueError("Check study plan")
    if (forecast or screen) and (epochs, seed) != (3, 3217):
        raise ValueError("Check study plan for this task")
    classes = ("R", "U") if forecast else ("P", "F")
    rows = json.loads(path.read_bytes())
    if not rows or len({r["tic"] for r in rows}) != len(rows):
        raise ValueError("Empty or repeated data")
    output = output.resolve()
    output.mkdir(exist_ok=False, parents=True)
    data = output / "train.jsonl"
    config = yaml.safe_load(RECIPE.read_text())
    with data.open("x", encoding="utf-8", newline="\n") as f:
        for record in rows:
            if record["label"] not in classes:
                raise ValueError("Unknown class")
            messages = [
                {"role": "user", "content": prompt(record["vector"], forecast=forecast, screen=screen)},
                {"role": "assistant", "content": record["label"]},
            ]
            f.write(json.dumps({"messages": messages}, allow_nan=False) + "\n")
    config.update(num_train_epochs=epochs, seed=seed, dataset=[str(data)], output_dir=str(output / "output"))
    recipe = output / "sft.yaml"
    recipe.write_text(yaml.safe_dump(config, sort_keys=False))
    sys.stdout.write(
        f"{len(rows)} rows, {epochs} epochs, seed {seed}, SHA256 {hashlib.sha256(data.read_bytes()).hexdigest()}\n"
    )
    return recipe


def validate(recipe):
    from competition.planet.inference import load_tokenizer  # noqa: PLC0415

    config = yaml.safe_load(recipe.read_text())
    tokenizer = load_tokenizer()
    length = 0
    with Path(config["dataset"][0]).open() as file:
        for line in file:
            messages = json.loads(line)["messages"]
            template = tokenizer.apply_chat_template(messages, tokenize=False)
            prefix = tokenizer.apply_chat_template(messages[:1], tokenize=False, add_generation_prompt=True)
            label = messages[-1]["content"]
            if template != prefix + label + "<|return|>":
                raise ValueError("Generation prefix mismatch")
            ids = tokenizer.encode(template, add_special_tokens=False)
            if tokenizer.encode(label, add_special_tokens=False) != ids[-2:-1]:
                raise ValueError("Class token mismatch")
            length = max(length, len(ids))
    if length > config["max_length"]:
        raise ValueError("Truncated training row")
    sys.stdout.write(f"Maximum input and output length {length}\n")
    sys.stdout.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--prepare-only", action="store_true")
    task = parser.add_mutually_exclusive_group()
    task.add_argument("--forecast", action="store_true")
    task.add_argument("--screen", action="store_true")
    args = parser.parse_args()
    settings = build(args.data, args.out, args.epochs, args.seed, forecast=args.forecast, screen=args.screen)
    if not args.prepare_only:
        validate(settings)
        train(settings)
