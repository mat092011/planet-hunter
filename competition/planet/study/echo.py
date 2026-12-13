"""Explore exact option-line echoes on ARC after preserving every original label-only aggregate."""

import argparse
import json
from itertools import batched
from pathlib import Path

from competition.planet.controls import free_answers
from competition.planet.inference import load_tokenizer
from competition.planet.study.evaluate import digests, predictors
from competition.planet.study.general import DIGEST, REVISION, arc_answer, arc_prompt, compare_decisions, load_arc


def answer(row: dict, response: str) -> tuple[bool | None, bool | None]:
    """Accept an exact rendered line only when the strict scorer rejected the reply as invalid."""
    strict = arc_answer(row, response)
    if strict is not None:
        return strict, strict
    options = row["choices"]
    for key, text in zip(options["label"], options["text"], strict=True):
        if response == f"{key}. {text}":
            return None, key.upper() == row["answerKey"].upper()
    return None, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy", type=Path, required=True)
    parser.add_argument("--tuned", type=Path, required=True)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    adapters = {"legacy": args.legacy, "tuned": args.tuned}
    hashes = {name: digests(folder) for name, folder in adapters.items()}
    original = json.loads(args.original.read_text())
    reference = {"adapters": hashes, "arc_revision": REVISION, "arc_sha256": DIGEST}
    if any(original[k] != value for k, value in reference.items()):
        raise ValueError("The data or adapters differ from the original ARC check")
    rows = load_arc()
    tokenizer = load_tokenizer()
    strict, echoed = {}, {}
    report = dict(reference)
    for name, model in predictors(adapters):
        replies = []
        for batch in batched(rows, 8):
            responses = free_answers(model, tokenizer, [arc_prompt(r) for r in batch], 32)
            replies.extend(answer(r, text) for r, text in zip(batch, responses, strict=True))
        strict[name] = [decision[0] for decision in replies]
        echoed[name] = [decision[1] for decision in replies]
        check = compare_decisions(strict["base"], strict[name])
        if check != original[name]["arc"]:
            raise ValueError(f"{name} strict counts {check} differ from {original[name]['arc']}")
        report[name] = {
            "strict": check,
            "label_or_exact_line": compare_decisions(echoed["base"], echoed[name]),
            "correct_echoes": replies.count((None, True)),
            "wrong_echoes": replies.count((None, False)),
        }
    with args.out.open("x") as file:
        json.dump(report, file, indent=2, allow_nan=False)
        file.write("\n")


if __name__ == "__main__":
    main()
