"""Verify training alignment, separate all sources, then bind both prompt orders to their keys."""

import argparse
import hashlib
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

from huggingface_hub import hf_hub_download

from competition.planet.evidence import estimate, question, reverse_log
from competition.planet.inference import load_tokenizer
from competition.planet.study.distance.checks import inspect
from competition.planet.study.distance.corpus import PLACEMENTS, SEEDS, dense, training
from competition.planet.study.distance.inputs import AUTHORS, DIRECTORY, cohorts
from competition.planet.study.distance.language import TEST, TRAIN
from competition.planet.study.extension.audit import _separation, fingerprint
from competition.planet.study.extension.audit import locked as prior_logs
from competition.planet.study.logbook import training_rows
from competition.planet.study.reproduce import MODEL
from competition.planet.train import prepare_rows


def files(source: Path) -> dict[str, str]:
    return {f"{a}.json": hashlib.sha256((source / f"{a}.json").read_bytes()).hexdigest() for a in AUTHORS}


def source_path() -> Path:
    revision = json.loads((DIRECTORY / "lock.json").read_text())["dataset"]
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Expected an immutable dataset revision")
    paths = {
        Path(hf_hub_download(MODEL, f"distance/{a}.json", repo_type="dataset", revision=revision, token=False)).parent
        for a in AUTHORS
    }
    if len(paths) != 1:
        raise ValueError("The four files must resolve to one snapshot")
    return paths.pop()


def locked(source: Path | None = None) -> dict[str, list[dict]]:
    path = source or source_path()
    report = json.loads((DIRECTORY / "inputs.json").read_text())
    if report["files"] != files(path):
        raise ValueError("Authored inputs changed")
    groups = cohorts(path)
    if report["fingerprints"] != {name: fingerprint(rows) for name, rows in groups.items()}:
        raise ValueError("Rendered inputs, order or labels changed")
    return groups


def lengths(tokenizer, lines: list[str]) -> dict:
    """Check the exact token boundary between the prompt and the four target IDs."""
    counts = []
    for line in lines:
        messages = json.loads(line)["messages"]
        full = tokenizer.apply_chat_template(messages, tokenize=False)
        prefix = tokenizer.apply_chat_template(messages[:1], tokenize=False, add_generation_prompt=True)
        answer = messages[1]["content"]
        if full != prefix + answer + tokenizer.eos_token:
            raise ValueError("Training and inference prompts differ")
        tokens = tokenizer.encode(full, add_special_tokens=False)
        prompt = tokenizer.encode(prefix, add_special_tokens=False)
        choices = tokenizer.encode(answer, add_special_tokens=False)
        if len(choices) != 4 or tokens != prompt + choices + [tokenizer.eos_token_id]:
            raise ValueError("Expected exactly four target tokens followed by the end token")
        counts.append(len(tokens))
    if max(counts) > 768:
        raise ValueError("A training example would be clipped")
    return {"rows": len(counts), "min": min(counts), "max": max(counts), "tokens": sum(counts)}


def training_audit(tokenizer) -> dict:
    """Hash the unmodified training messages. Compare the complete files at both placements."""
    members = {}
    report = {}
    with tempfile.TemporaryDirectory() as temp:
        for name in (*PLACEMENTS, "varied"):
            rows = training_rows(name) if name == "varied" else training(name)
            folder = Path(temp) / name
            prepare_rows(folder, rows, SEEDS[0])
            raw = (folder / "train.jsonl").read_bytes()
            lines = raw.decode().splitlines()
            if len(set(lines)) != len(lines) or len(lines) != 15360:
                raise ValueError("Unexpected number of distinct examples")
            members[name] = lines
            if name in PLACEMENTS:
                report[name] = {**lengths(tokenizer, lines), "sha256": hashlib.sha256(raw).hexdigest()}
    common = set(members["same"]) & set(members["distant"])
    if len(common) != 7680 or not common.issubset(members["varied"]):
        raise ValueError("Expected exactly half of each file to rehearse Varied")
    same = aligned = 0
    for a, b in zip(members["same"], members["distant"], strict=True):
        x, y = [json.loads(line)["messages"] for line in (a, b)]
        if x[1] != y[1] or Counter(x[0]["content"].split()) != Counter(y[0]["content"].split()):
            raise ValueError("A training label or word changed across placements")
        same += a == b
        aligned += 1
    if same != len(common):
        raise ValueError("Rehearsed rows are out of order")
    return {**report, "same_rows": same, "aligned_word_sets_and_labels": aligned}


def _summary(rows: list[dict], tokenizer) -> dict:
    sizes = []
    for row in rows:
        for view in (row, reverse_log(row)):
            chat = [{"role": "user", "content": question(view)}]
            prompt = tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
            sizes.append(len(tokenizer.encode(prompt, add_special_tokens=False)))
    return {
        "pairs": len(rows) // 2,
        "min_prompt_tokens": min(sizes),
        "max_prompt_tokens": max(sizes),
        "scenario_counts": dict(Counter(r["scenario"] for r in rows[::2])),
    }


def audit(source: Path, previous: Path | None = None) -> dict:
    groups = cohorts(source)
    authored = {a: groups[a] for a in AUTHORS}
    rows = [r for cohort in authored.values() for r in cohort]
    missing = Counter()
    for row in rows:
        result = estimate(row, row["answer"])["result"]
        missing.update(k for k, v in result.items() if v["value"] is None)
    if missing != {"mass": 24, "radius": 16}:
        raise ValueError(f"Unexpected quantity availability {missing}")
    signatures = {(n["kind"], *n["data"]) for r in rows[::2] for n in r["notes"]}
    earlier = prior_logs(previous)
    new = {name: dense("train", name) for name in PLACEMENTS}
    # The two arms intentionally share the same systems. Audit each separately against all prior splits.
    checks = {}
    for name in PLACEMENTS:
        other = {"new_train": new[name], "synthetic": groups[name], "survey": groups["survey"]}
        results = _separation({**earlier, **other, **authored})
        checks[name] = {fit: {key: counts[key] for key in (*other, *authored)} for fit, counts in results.items()}
    tokenizer = load_tokenizer()
    return {
        "files": files(source),
        "fingerprints": {k: fingerprint(v) for k, v in groups.items()},
        "sets": {k: _summary(v, tokenizer) for k, v in groups.items()},
        "authored_missing": dict(missing),
        "authored_distinct_measurements": len(signatures),
        "alignment": training_audit(tokenizer),
        "train": inspect(new["same"], new["distant"], TRAIN),
        "control": inspect(groups["same"], groups["distant"], TEST),
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Local copy of the four files under distance/")
    parser.add_argument("--previous", type=Path, help="Local copy of the earlier files under order/")
    parser.add_argument("--out", type=Path, help="New file for the input checks")
    args = parser.parse_args()
    report = audit(args.source or source_path(), args.previous)
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf-8") as file:
            file.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
