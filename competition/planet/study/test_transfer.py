"""Verify transfer coverage, counterfactual isolation and counterbalancing."""

import math
from collections import Counter
from itertools import batched, product

import pytest

from competition.planet.evidence import choices, estimate, question, reverse_log
from competition.planet.study.transfer import transfer_pairs

pytestmark = pytest.mark.cpu

_KINDS = ("host", "period", "depth", "rv")
_SCENARIOS = ("conditional", "conflict", "replacement", "ambiguity", "source_mapping")


def test_one_local_edit_for_every_scenario_and_slot(subtests):
    rows = transfer_pairs()
    assert len(rows) == 40
    assert len({row["target"] for row in rows}) == 20
    assert len({question(row) for row in rows}) == 40
    coverage = Counter()
    for left, right in batched(rows, 2):
        with subtests.test(left["target"]):
            pair = f"field-{left['target']}"
            assert left["pair"] == right["pair"] == pair
            assert [left["id"], right["id"]] == [f"{pair}-0", f"{pair}-1"]
            for key in ("target", "scenario", "claims"):
                assert left[key] == right[key]
            edits = []
            for before, after in zip(left["notes"], right["notes"], strict=True):
                assert dict(before, text=after["text"]) == after
                if before["text"] != after["text"]:
                    edits.append(before["kind"])
            changed = [k for k, a, b in zip(_KINDS, left["answer"], right["answer"], strict=True) if a != b]
            assert len(changed) == 1
            assert edits == changed
            coverage[left["scenario"], changed[0]] += 1
    assert coverage == Counter(product(_SCENARIOS, _KINDS))


def test_measurements_and_annotations_survive_the_public_interface(subtests):
    rows = transfer_pairs()
    assert len(rows) == 40
    readings = set()
    claims = set()
    for left, right in batched(rows, 2):
        with subtests.test(left["target"]):
            for note in left["notes"]:
                reading = tuple(note["data"])
                assert reading not in readings
                readings.add(reading)
                numbers = reading if note["kind"] == "host" else reading[:-1]
                assert all(math.isfinite(x) and x > 0 for x in numbers)
            assert left["claims"].keys() == {"radius", "mass"}
            for claim in left["claims"].values():
                assert len(claim) == 2 and all(math.isfinite(x) and x > 0 for x in claim)
                assert tuple(claim) not in claims
                claims.add(tuple(claim))
            for row in (left, right):
                assert sorted(n["id"] for n in row["notes"]) == list("ABCDEFGH")
                for note in row["notes"]:
                    assert all(str(x) in note["text"] for x in note["data"])
                    if note["kind"] == "host":
                        assert "Msun" in note["text"] and "Rsun" in note["text"]
                prompt = question(row)
                assert "{" not in prompt and "}" not in prompt
                for order in (row, reverse_log(row)):
                    menu = choices(order)
                    for answer, ids in zip(row["answer"], menu, strict=True):
                        assert len(ids) == 3 and answer in ids
                    # Exercise both values in every group, even records never selected in the pair.
                    result = estimate(order, [ids[0] for ids in menu])["result"]
                    assert all(math.isfinite(result[key]["value"]) for key in ("radius", "mass"))


def test_both_sides_balance_answer_letters_and_positions():
    rows = transfer_pairs()
    for side in (0, 1):
        letters = Counter()
        positions = Counter()
        unchanged = Counter()
        for pair in batched(rows, 2):
            row, other = pair[side], pair[1 - side]
            for kind, a, b, ids in zip(_KINDS, row["answer"], other["answer"], choices(row), strict=True):
                if a == b:
                    unchanged[ids.index(a)] += 1
                else:
                    letters[a] += 1
                    positions[kind, ids.index(a)] += 1
        assert letters == Counter("ABCDEFGH" * 2 + "----")
        assert unchanged == {0: 30, 1: 30}
        assert positions == Counter(product(_KINDS, (0, 0, 1, 1, 2)))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
