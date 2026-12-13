"""Integrity checks on the sealed transfer pairs, independent of model predictions."""

from collections import Counter
from itertools import batched

import pytest

from competition.planet.field_notes import field_pairs
from competition.planet.observations import KINDS
from competition.planet.physics import solve

pytestmark = pytest.mark.cpu


def test_field_records_are_self_contained():
    rows = field_pairs()
    assert len({row["id"] for row in rows}) == len(rows) == 32
    flags = {"mass": set(), "radius": set()}
    for row in rows:
        assert row["id"].startswith("field-")
        notes = {note["id"]: note for note in row["notes"]}
        assert len(notes) == len(row["notes"])
        for letter, note in notes.items():
            assert len(letter) == 1 and letter.isupper()
            assert not set("[]|@") & set(note["text"])
            assert all(str(field) in note["text"] for field in note["data"])
        inputs = {}
        for kind, key in zip(KINDS, row["answer"], strict=True):
            if key != "-":
                assert notes[key]["kind"] == kind
            inputs[kind] = None if key == "-" else notes[key]["data"]
        for kind, outcome in solve(**inputs, claims=row["claims"]).items():
            flags[kind].add(outcome["flag"])
    assert all(outcomes == {"consistent", "inconsistent", "unknown"} for outcomes in flags.values())


def test_each_field_intervention_changes_one_sentence_and_one_decision():
    changes = Counter()
    for left, right in batched(field_pairs(), 2):
        for key in ("pair", "target", "claims", "scenario"):
            assert left[key] == right[key]
        edits = 0
        for a, b in zip(left["notes"], right["notes"], strict=True):
            assert (a["id"], a["kind"], a["data"]) == (b["id"], b["kind"], b["data"])
            edits += a["text"] != b["text"]
        assert edits == 1
        [(kind, before, after)] = [
            (kind, a, b) for kind, a, b in zip(KINDS, left["answer"], right["answer"], strict=True) if a != b
        ]
        assert ("-" in (before, after)) == (left["scenario"] != "replacement")
        changes[kind, left["scenario"]] += 1
    assert changes == Counter(
        (kind, reason) for kind in KINDS for reason in ("attribution", "tie", "replacement", "clearance")
    )
