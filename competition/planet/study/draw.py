"""Export a new synthetic survey for a reviewer, keeping questions separate from the key."""

import argparse
import hashlib
import json
import sys
from itertools import batched
from pathlib import Path
from random import Random

from competition.planet.evidence import choices, question
from competition.planet.scoring import SEEDS as EARLIER_TEST
from competition.planet.study.audit import disjointness
from competition.planet.study.evaluate import groups
from competition.planet.study.logbook import DEV_SEED, TEST_SEEDS, TRAIN_SEED, log_pairs, training_rows
from competition.planet.study.transfer import transfer_pairs
from competition.planet.train import TRAIN_SEED as EARLIER_TRAIN

RESERVED = {EARLIER_TRAIN, *EARLIER_TEST, 123, TRAIN_SEED, DEV_SEED, *TEST_SEEDS, 14557, 9077, 583079}


def fresh(seed: int, pairs: int) -> tuple[list[dict], dict]:
    """Raise on overlap. Never replace a chosen seed, sample or case automatically."""
    if seed in RESERVED:
        raise ValueError("Choose a seed outside the earlier experiments")
    rows = log_pairs("test", seed, pairs)
    evaluation = {**groups("dev"), **groups("test"), "field": transfer_pairs(), "fresh": rows}
    checks = {name: disjointness({"train": training_rows(name), **evaluation}) for name in ("expanded", "varied")}
    return rows, checks


def export(rows: list[dict], seed: int, out: Path) -> None:
    """Assign prompt digests so shuffled questions reveal no pair IDs or neighboring records."""
    questions = []
    with (out / "key.jsonl").open("x", encoding="utf-8") as file:
        for row in rows:
            text = question(row)
            uid = hashlib.sha256(text.encode()).hexdigest()
            questions.append({"id": uid, "user": text})
            key = {"id": uid, "pair": row["pair"], "answer": row["answer"], "menus": choices(row)}
            file.write(json.dumps(key, ensure_ascii=False) + "\n")
    Random(f"planet:review:{seed}").shuffle(questions)
    with (out / "questions.jsonl").open("x", encoding="utf-8") as file:
        for prompt in questions:
            file.write(json.dumps(prompt, ensure_ascii=False) + "\n")


def score(key: list[dict], responses: list[dict]) -> dict:
    """Count missing and invalid answers as errors, and reject duplicate or foreign IDs."""
    ids = {row["id"] for row in key}
    if not ids or len(ids) != len(key) or len({row["pair"] for row in key}) * 2 != len(key):
        raise ValueError("Expected distinct keys for complete pairs")
    replies = {}
    for row in responses:
        if row["id"] not in ids or row["id"] in replies:
            raise ValueError("Unknown or duplicate response ID")
        replies[row["id"]] = row["reply"]
    invalid = correct = pairs = 0
    for first, second in batched(key, 2):
        if first["pair"] != second["pair"]:
            raise ValueError("The original key must keep the pairs together")
        solved = 0
        for row in (first, second):
            response = replies.get(row["id"])
            tokens = response.split() if isinstance(response, str) else []
            valid = len(tokens) == 4 and all(t in options for t, options in zip(tokens, row["menus"], strict=True))
            invalid += not valid
            solved += valid and tokens == row["answer"]
        correct += solved
        pairs += solved == 2
    return {
        "records": len(key),
        "correct_records": correct,
        "missing_or_invalid": invalid,
        "pairs": len(key) // 2,
        "correct_pairs": pairs,
        "pair_fraction": pairs * 2 / len(key),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(dest="command", required=True)
    draw = mode.add_parser("generate")
    draw.add_argument("--seed", type=int, required=True)
    draw.add_argument("--pairs", type=int, default=120)
    draw.add_argument("--out", type=Path, required=True)
    check = mode.add_parser("score")
    check.add_argument("--key", type=Path, required=True)
    check.add_argument("--responses", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "generate":
        rows, checks = fresh(args.seed, args.pairs)
        args.out.mkdir(exist_ok=False, parents=True)
        export(rows, args.seed, args.out)
        details = {"seed": args.seed, "pairs": args.pairs, "audit": checks}
        (args.out / "audit.json").write_text(json.dumps(details, indent=2) + "\n")
    else:
        key, replies = ([json.loads(line) for line in p.read_text().splitlines()] for p in (args.key, args.responses))
        sys.stdout.write(json.dumps(score(key, replies), indent=2) + "\n")


if __name__ == "__main__":
    main()
