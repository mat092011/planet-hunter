"""Separate changes in the disputed group from mistakes elsewhere, using saved replies only."""

import argparse
import hashlib
import json
import sys
from itertools import batched
from pathlib import Path

from competition.planet.study.distance.audit import locked
from competition.planet.study.distance.corpus import EVENTS
from competition.planet.study.distance.inputs import AUTHORS, COHORTS, DIRECTORY
from competition.planet.study.distance.measure import METHODS, attach


def partition(rows: list[dict], method: str) -> dict:
    """The two exact component tests must both pass for the registered pair to succeed."""
    focus = background = both = same = background_changed = 0
    for a, b in batched(rows, 2):
        if a["pair"] != b["pair"] or a["id"] == b["id"]:
            raise ValueError("Both logs of one system are required")
        [slot] = [i for i in range(4) if a["answer"][i] != b["answer"][i]]
        other = [i for i in range(4) if i != slot]
        changed_ok = all(row[method]["ids"][slot] == row["answer"][slot] for row in (a, b))
        stable_ok = all(row[method]["ids"][i] == row["answer"][i] for row in (a, b) for i in other)
        focus += changed_ok
        background += stable_ok
        both += changed_ok and stable_ok
        same += a[method]["ids"][slot] == b[method]["ids"][slot]
        background_changed += any(a[method]["ids"][i] != b[method]["ids"][i] for i in other)
    return {
        "disputed_both_correct": focus,
        "other_six_correct": background,
        "all_eight_correct": both,
        "disputed_same_answer": same,
        "any_unrelated_change": background_changed,
    }


def diagnose(groups: dict, outputs: list[dict]) -> dict:
    """The diagnostic uses original order only and keeps all four sets separate."""
    if tuple(groups) != COHORTS or sum(map(len, groups.values())) != len(outputs):
        raise ValueError("Expected complete predictions for all seven groups")
    it = iter(outputs)
    results = {k: [attach(k, r, next(it))[0] for r in rows] for k, rows in groups.items()}
    authored = [r for key in AUTHORS for r in results[key]]
    sets = {"authored": authored, **{k: results[k] for k in ("same", "distant", "survey")}}
    for event in EVENTS:
        sets[f"authored_{event}"] = [r for r in authored if r["scenario"] == event]
    return {
        key: {"pairs": len(rows) // 2, "methods": {method: partition(rows, method) for method in METHODS}}
        for key, rows in sets.items()
    }


def check(results: Path, source: Path | None) -> dict:
    ref = json.loads((results / "scores.json").read_text())
    path = results / "answers.jsonl"
    digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != ref["prediction_sha256"]:
        raise ValueError("The answers differ from the scored run")
    report = diagnose(locked(source), [json.loads(line) for line in path.read_text().splitlines()])
    for name, group in report.items():
        for key, counts in group["methods"].items():
            if name.startswith("authored_"):
                event = name.removeprefix("authored_")
                expected = ref["authored"]["by_event"][event][key]
            else:
                expected = ref[name]["scores"][key]["correct_pairs"]
            if counts["all_eight_correct"] != expected:
                raise ValueError(f"Incorrect score for {key} on {name}")
    return {"prediction_sha256": digest, **report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=DIRECTORY / "results")
    parser.add_argument("--source", type=Path, help="Local copy of the four files under distance/")
    parser.add_argument("--out", type=Path, help="New file for the decomposition")
    args = parser.parse_args()
    text = json.dumps(check(args.results, args.source), indent=2, allow_nan=False) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf-8") as file:
            file.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
