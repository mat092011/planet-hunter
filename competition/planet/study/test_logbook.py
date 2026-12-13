"""Audit labels from the development prose and test the paired training design."""

import hashlib
import re
from collections import Counter
from itertools import batched

import pytest

from competition.planet.evidence import choices, question
from competition.planet.observations import KINDS
from competition.planet.study.logbook import (
    CANDIDATES,
    DEV_PAIRS,
    DEV_SEED,
    LINKED,
    SCENARIOS,
    log_pairs,
    training_rows,
)
from competition.planet.train import TRAIN_PAIRS, prepare

pytestmark = pytest.mark.cpu


def _read_dev(notes: list[dict], target: str) -> list[str]:
    """Independently read the development wording without the scenario, letter order or annotations."""
    by_name = {}
    complete = " ".join(n["text"] for n in notes)
    approved = set()
    submitted = set()
    for note in notes:
        letter = note["id"]
        text = note["text"]
        name = re.search(r"\b([A-Z][a-z]+) (?:lists|found)\b", text)[1]
        by_name[f"the {name} fit"] = by_name[f"entry {letter}"] = letter
        if re.search(r"reference fit|value is official|catalogue took this result", text):
            location = re.search(r"aperture \d+", text.split(". ")[0])
            if location:
                loc = location[0]
                if f"{loc} specifically to {target}." in complete or f"{target} occupies {loc} " in complete:
                    approved.add(letter)
            elif target in text.split(". ")[0]:
                approved.add(letter)
        if re.search(r"separate verdict|review minutes for status", text):
            submitted.add(letter)
    if "A veto removed" in complete:
        rejected = {key for name, key in by_name.items() if f"veto removed {name}." in complete}
        assert len(rejected) == 1
        approved.update(submitted.difference(rejected))
    for phrase, letter in by_name.items():
        if letter not in submitted or phrase not in complete:
            continue
        if any(
            term in complete
            for term in (
                f"only {phrase} on the adoption list",
                f"Only {phrase} is official",
                f"publish {phrase} exclusively",
                f"have clearance for {phrase}",
                f"outcome for {phrase} was positive",
                "are official, with no ranking",
                "with equal standing",
            )
        ):
            approved.add(letter)
    answer = []
    for kind in KINDS:
        matches = [n["id"] for n in notes if n["kind"] == kind and n["id"] in approved]
        answer.append(matches[0] if len(matches) == 1 else "-")
    return answer


def test_development_uses_visible_facts():
    for row in log_pairs("dev", DEV_SEED, DEV_PAIRS):
        assert _read_dev(row["notes"], row["target"]) == row["answer"], question(row)


@pytest.mark.parametrize("split", ["train", "dev"])
def test_isolated_intervention(split):
    rows = log_pairs(split, 7, 400)
    assert rows == log_pairs(split, 7, 400)
    assert len({question(row) for row in rows}) == len(rows) == 800
    assert Counter(row["scenario"] for row in rows) == Counter(dict.fromkeys(SCENARIOS, 80))
    edits = Counter()
    for a, b in batched(rows, 2):
        for key in ("target", "claims", "pair", "scenario"):
            assert a[key] == b[key]
        for row in (a, b):
            assert all(key in menu for key, menu in zip(row["answer"], choices(row), strict=True))
            assert question(row) == question({"notes": row["notes"], "target": row["target"]})
        [(focus, x, y)] = [(k, x, y) for k, x, y in zip(KINDS, a["answer"], b["answer"], strict=True) if x != y]
        assert ("-" in (x, y)) == (a["scenario"] not in ("revision", "replace_id", "replace_source"))
        changed = []
        for left, right in zip(a["notes"], b["notes"], strict=True):
            for key in ("id", "kind", "data"):
                assert left[key] == right[key]
            if left["text"] != right["text"]:
                changed.append(left["kind"])
            assert all(str(field) in left["text"] and str(field) in right["text"] for field in left["data"])
        assert len(changed) == (2 if a["scenario"] == "revision" else 1)
        assert all((kind != focus) == (a["scenario"] in LINKED) for kind in changed)
        edits[a["scenario"], focus] += 1
    for scenario in SCENARIOS:
        for kind in KINDS:
            expected = 10 if scenario != "limit" else 20 * (kind in ("rv", "depth"))
            assert edits[scenario, kind] == expected


def test_exposure_and_split_boundaries():
    single, pair, double = (training_rows(k) for k in CANDIDATES[:3])
    single_ids, pair_ids, double_ids = ({r["id"] for r in rows} for rows in (single, pair, double))
    assert len(single_ids) == len(pair_ids) == 3840
    assert len(single_ids & pair_ids) == 1920
    assert len(double_ids) == 7680
    assert single_ids < double_ids and pair_ids < double_ids
    assert len({r["target"] for r in single}) == len({r["target"] for r in double}) == 3840
    assert len({r["target"] for r in pair}) == 1920
    development = log_pairs("dev", DEV_SEED, DEV_PAIRS)
    assert {r["target"] for r in double}.isdisjoint(r["target"] for r in development)
    assert {n["text"] for r in double for n in r["notes"]}.isdisjoint(
        n["text"] for r in development for n in r["notes"]
    )
    with pytest.raises(ValueError, match="multiple of forty"):
        log_pairs("train", 1, 49)


def test_original_survey_is_byte_identical(tmp_path):
    prepare(tmp_path, TRAIN_PAIRS)
    digest = hashlib.sha256((tmp_path / "train.jsonl").read_bytes()).hexdigest()
    assert digest == "4c69fdcf801a96ec4fa501e5cd49ea2f2faf48f2d52dc677cda65a8789cf0014"


def test_added_arms_hold_outcomes_and_counts_fixed():
    expanded = training_rows("expanded")
    varied = training_rows("varied")
    assert len(expanded) == len(varied) == 15360
    changes = 0
    for a, b in zip(expanded, varied, strict=True):
        for key in ("id", "pair", "target", "claims", "answer", "scenario"):
            assert a[key] == b[key]
        for x, y in zip(a["notes"], b["notes"], strict=True):
            assert (x["id"], x["kind"], x["data"]) == (y["id"], y["kind"], y["data"])
        changes += question(a) != question(b)
    assert changes == 7680
    mirror = training_rows("mirror")
    assert len({question(r) for r in mirror}) == len(mirror) == 15360
    seen = {}
    for row in mirror:
        if row["id"] in seen:
            previous = seen.pop(row["id"])
            assert previous["notes"] == row["notes"][::-1]
            assert previous["answer"] == row["answer"]
        else:
            seen[row["id"]] = row
    assert not seen
    with pytest.raises(ValueError, match="training set"):
        log_pairs("dev", 94, 40, vary_after=16)
