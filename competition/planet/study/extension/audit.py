"""Verify the frozen file hashes, split separation and data quality before running prediction."""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from huggingface_hub import hf_hub_download

from competition.planet.evidence import estimate, question, reverse_log
from competition.planet.field_notes import field_pairs
from competition.planet.inference import load_tokenizer
from competition.planet.observations import build_pairs
from competition.planet.scoring import PAIRS, SEEDS
from competition.planet.study.audit import disjointness
from competition.planet.study.evaluate import groups
from competition.planet.study.extension.logs import CONTROL_SEED, DIRECTORY, REPLACEMENTS, cohorts
from competition.planet.study.logbook import training_rows
from competition.planet.study.reproduce import MODEL
from competition.planet.study.transfer import transfer_pairs
from competition.planet.train import TRAIN_PAIRS, TRAIN_SEED


def file_hashes(source: Path) -> dict:
    return {f"{a}.json": hashlib.sha256((source / f"{a}.json").read_bytes()).hexdigest() for a in REPLACEMENTS}


def source_path() -> Path:
    """Download only the two recorded files. A separate local cache works before public release."""
    ref = json.loads((DIRECTORY / "inputs.json").read_text())
    if not re.fullmatch(r"[a-f0-9]{40}", ref["revision"]) or set(ref["files"]) != {"north.json", "south.json"}:
        raise ValueError("Both input files must come from the pinned revision")
    paths = {
        Path(
            hf_hub_download(MODEL, "order/" + name, repo_type="dataset", revision=ref["revision"], token=False)
        ).parent
        for name in ref["files"]
    }
    if len(paths) != 1:
        raise ValueError("The order logs must resolve to one dataset revision")
    return paths.pop()


def fingerprint(rows: list[dict]) -> str:
    """Include the exact ordered prompts, labels, numerical data and both members of every pair."""
    records = [[row, question(row), question(reverse_log(row))] for row in rows]
    return hashlib.sha256(json.dumps(records, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def locked(source: Path | None = None) -> dict[str, list[dict]]:
    source = source or source_path()
    freeze = json.loads((DIRECTORY / "inputs.json").read_text())
    if freeze["files"] != file_hashes(source) or freeze["control_seed"] != CONTROL_SEED:
        raise ValueError("Changed inputs or seed")
    sets = cohorts(source)
    if {name: fingerprint(rows) for name, rows in sets.items()} != freeze["fingerprints"]:
        raise ValueError("Rendered prompts, record order or answer keys changed")
    return sets


def _separation(sets: dict) -> dict:
    """Check all new inputs against both versions of each system and all earlier surveys."""
    old = {
        "legacy-dev-123": build_pairs("dev", 30, 123),
        **{f"legacy-test-{seed}": build_pairs("test", PAIRS, seed) for seed in SEEDS},
        "legacy-field": field_pairs(),
        **groups("dev"),
        **groups("test"),
        "field": transfer_pairs(),
    }
    checks = {}
    legacy = build_pairs("train", TRAIN_PAIRS, TRAIN_SEED)
    signatures = {tag: {(n["kind"], *n["data"]) for r in group for n in r["notes"]} for tag, group in sets.items()}
    for name in ("expanded", "varied"):
        training = training_rows(name)
        earlier = {"train": training, **old}
        checks[name] = disjointness({**earlier, **sets})
        prior = {"legacy_train": legacy, **earlier}
        previous_ids = {row["id"] for rows in prior.values() for row in rows}
        new_ids = [r["id"] for rows in sets.values() for r in rows]
        if len(set(new_ids)) != len(new_ids) or previous_ids.intersection(new_ids):
            raise ValueError("Repeated record ID")
        for split, records in prior.items():
            earlier_values = {(n["kind"], *n["data"]) for r in records for n in r["notes"]}
            checks[name][split]["shared_individual_measurements"] = {
                tag: len(values & earlier_values) for tag, values in signatures.items()
            }
    return checks


def audit(source: Path) -> dict:
    sets = cohorts(source)
    rows = [r for author in REPLACEMENTS for r in sets[author]]
    signatures = [(n["kind"], *n["data"]) for r in rows[::2] for n in r["notes"]]
    if len(set(signatures)) != len(signatures):
        raise ValueError(f"Repeating authored measurements: {[s for s, n in Counter(signatures).items() if n > 1]}")
    absent = Counter()
    for row in rows:
        result = estimate(row, row["answer"])["result"]
        absent.update(key for key, value in result.items() if value["value"] is None)
    if absent != {"mass": 30, "radius": 20}:
        raise ValueError(f"Unexpected availability: {absent}")
    checks = _separation(sets)
    tokenizer = load_tokenizer()
    summary = {}
    for name, cohort in sets.items():
        lengths = []
        for record in cohort:
            for view in (record, reverse_log(record)):
                chat = [{"role": "user", "content": question(view)}]
                prompt = tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
                lengths.append(len(tokenizer.encode(prompt, add_special_tokens=False)))
        summary[name] = {
            "pairs": len(cohort) // 2,
            "typed_measurements": sum(len(r["notes"]) for r in cohort[::2]),
            "min_prompt_tokens": min(lengths),
            "max_prompt_tokens": max(lengths),
            "scenario_counts": dict(Counter(r["scenario"] for r in cohort[::2])),
        }
    return {
        "files": file_hashes(source),
        "control_seed": CONTROL_SEED,
        "fingerprints": {name: fingerprint(cohort) for name, cohort in sets.items()},
        "sets": summary,
        "authored_missing": dict(absent),
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Local copy of the order/ dataset folder")
    parser.add_argument("--out", type=Path, help="New path for the computed input hashes and counts")
    args = parser.parse_args()
    report = audit(args.source or source_path())
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf-8") as file:
            file.write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
