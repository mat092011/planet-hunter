"""Verify that the visible evidence uniquely determines every counterfactual label."""

import re
from itertools import batched

import pytest

from competition.planet.observations import KINDS, SCENARIOS, build_pairs
from competition.planet.physics import solve

pytestmark = pytest.mark.cpu


@pytest.mark.parametrize("split", ["train", "dev", "test"])
def test_visible_labels(split):
    accepted = re.compile(
        r"\b(adopted|approved|current|final|accepted|signed off|cleared for use|ratified|endorsed by the team|"
        r"selected for analysis|fit stands|passed quality checks|preferred|confirmed|in force|use this solution|"
        r"retained in catalogue|validated|recommended value|review passed|chosen|team agrees)\b"
    )
    flags = {"mass": set(), "radius": set()}
    units = set()
    rows = build_pairs(split, 100, 54)
    assert len(rows) == len({row["id"] for row in rows}) == 200
    for row in rows:
        visible = {k: [] for k in KINDS}
        notes = {note["id"]: note for note in row["notes"]}
        assert len(notes) == len(row["notes"])
        for letter, note in notes.items():
            assert re.fullmatch("[A-Z]", letter)
            assert all(str(field) in note["text"] for field in note["data"])
            if note["kind"] != "host":
                units.add(note["data"][-1])
            if row["target"] in note["text"] and accepted.search(note["text"]):
                visible[note["kind"]].append(letter)
        assert row["answer"] == [letters[0] if len(letters) == 1 else "-" for letters in visible.values()]
        chosen = [notes[key]["data"] if key != "-" else None for key in row["answer"]]
        for field, result in solve(*chosen, row["claims"]).items():
            flags[field].add(result["flag"])
    assert units == {"d", "h", "fraction", "ppm", "%", "km/s", "m/s"}
    assert all(values == {"consistent", "inconsistent", "unknown"} for values in flags.values())


def test_intervention_changes_one_decision_without_changing_measurements():
    rows = build_pairs("train", 55, 17)
    assert {row["scenario"] for row in rows} == set(SCENARIOS)
    for before, after in batched(rows, 2):
        for key in ("pair", "target", "claims", "scenario"):
            assert before[key] == after[key]
        changes = [(x, y) for x, y in zip(before["answer"], after["answer"], strict=True) if x != y]
        assert len(changes) == 1
        assert ("-" in changes[0]) == (before["scenario"] != "revision")
        for x, y in zip(before["notes"], after["notes"], strict=True):
            assert (x["id"], x["kind"], x["data"]) == (y["id"], y["kind"], y["data"])


def test_survey_separation_and_replay():
    surveys = [build_pairs(split, 10, 78) for split in ("train", "dev", "test")]
    assert surveys[0] == build_pairs("train", 10, 78)
    assert surveys[0] != build_pairs("train", 10, 79)
    assert len({row["target"] for survey in surveys for row in survey}) == 30
    for field in ("text", "data"):
        seen = set()
        for survey in surveys:
            values = {str(note[field]) for row in survey for note in row["notes"]}
            assert seen.isdisjoint(values)
            seen.update(values)
