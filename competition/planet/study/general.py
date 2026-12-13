"""Unconstrained decoding and unrelated skill checks at fixed weights, outside model selection."""

import argparse
import hashlib
import json
import re
import sys
from itertools import batched
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

from competition.planet.controls import free_answers, measure
from competition.planet.evidence import choices, question
from competition.planet.inference import load_tokenizer
from competition.planet.reproduce import SHA256
from competition.planet.study.evaluate import digests, groups, predictors, visible

ARC = "allenai/ai2_arc"
REVISION = "210d026faf9955653af8916fad021475a3f00453"
VALIDATION = "ARC-Challenge/validation-00000-of-00001.parquet"
DIGEST = "395a5c88d1580d69855fbaee9450270578df1ad5af6259771cd0a42c20e99f05"


def load_arc() -> list[dict]:
    """Load the pinned AI2 ARC-Challenge validation set without credentials."""
    file = Path(hf_hub_download(ARC, VALIDATION, repo_type="dataset", revision=REVISION, token=False))
    if hashlib.sha256(file.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected ARC-Challenge validation file")
    rows = pq.read_table(file).to_pylist()
    if len(rows) != 299 or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Expected 299 unique validation questions")
    return rows


def arc_prompt(row: dict) -> str:
    """Preserve the original option order and labels, including digits."""
    options = "\n".join(f"{k}. {v}" for k, v in zip(row["choices"]["label"], row["choices"]["text"], strict=True))
    return f"Choose the best answer. Reply with the option label only.\n\n{row['question']}\n{options}"


def arc_answer(row: dict, response: str) -> bool | None:
    """Return None if the answer cannot be scored as an offered label."""
    found = re.fullmatch(r"([A-Za-z0-9])\.?", response.strip())
    if not found or found[1].upper() not in {x.upper() for x in row["choices"]["label"]}:
        return None
    return found[1].upper() == row["answerKey"].upper()


def evidence_answer(row: dict, response: str) -> bool | None:
    """Four whitespace-separated choices are mandatory. Invalid replies count as errors."""
    ids = response.split()
    if len(ids) != 4 or any(letter not in options for letter, options in zip(ids, choices(row), strict=True)):
        return None
    return ids == row["answer"]


def _measure(model, tokenizer, rows, prompt, score):
    decisions = []
    for batch in batched(rows, 8):
        responses = free_answers(model, tokenizer, [prompt(r) for r in batch], 32)
        decisions.extend(score(r, text) for r, text in zip(batch, responses, strict=True))
    return decisions


def compare_decisions(base: list, method: list) -> dict:
    """Count all unanswered or invalid cases as errors and report them separately."""
    matched = list(zip(base, method, strict=True))
    return {
        "items": len(method),
        "correct": method.count(True),
        "invalid": method.count(None),
        "wins": sum(not a and b is True for a, b in matched),
        "losses": sum(a is True and not b for a, b in matched),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--legacy", type=Path, required=True)
    parser.add_argument("--tuned", type=Path, required=True)
    args = parser.parse_args()
    adapters = {"legacy": args.legacy, "tuned": args.tuned}
    hashes = {name: digests(folder) for name, folder in adapters.items()}
    if hashes["legacy"] != SHA256:
        raise ValueError("Expected original D weights")
    arc = load_arc()
    evidence = [row for draw in groups("test").values() for row in draw[:80]]
    tokenizer = load_tokenizer()
    report = {"adapters": hashes, "arc_revision": REVISION, "arc_sha256": DIGEST}
    methods = {}
    for name, model in predictors(adapters):
        results = measure(model, tokenizer)
        results["synthetic"] = sum(results.values(), [])
        results["arc"] = _measure(model, tokenizer, arc, arc_prompt, arc_answer)
        decisions = _measure(model, tokenizer, evidence, lambda r: question(visible(r)), evidence_answer)
        results["free_rows"] = decisions
        results["free_pairs"] = [None if None in pair else all(pair) for pair in batched(decisions, 2)]
        methods[name] = results
        report[name] = {key: compare_decisions(methods["base"][key], values) for key, values in results.items()}
        sys.stdout.write(f"{name} {json.dumps(report[name])}\n")
    with args.out.open("x") as file:
        json.dump(report, file, indent=2, allow_nan=False)
        file.write("\n")


if __name__ == "__main__":
    main()
