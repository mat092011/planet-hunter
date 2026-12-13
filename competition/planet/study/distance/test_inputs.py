"""Exercise authored schema verification using only generated fixtures."""

from copy import deepcopy

import pytest

from competition.planet.evidence import estimate, question
from competition.planet.observations import KINDS
from competition.planet.study.distance.corpus import GRID
from competition.planet.study.distance.inputs import AUTHORS, authored, pair
from competition.planet.study.evaluate import visible

pytestmark = pytest.mark.cpu


def fixtures(author="lumen"):
    """Deliberately simple records for testing the reader. These are never scored by the models."""
    items = []
    for i, (focus, event) in enumerate(GRID, 1):
        offset = (AUTHORS.index(author) * 16 + i) * 2
        notes = []
        for kind in KINDS:
            for n in (offset, offset + 1):
                data = {
                    "host": [1.0 + n / 1000, 0.02, 0.9, 0.03],
                    "period": [5 + n / 50, 0.002, "d"],
                    "depth": [350 + n, 2, "ppm"],
                    "rv": [10 + n / 50, 0.07, "m/s"],
                }
                notes.append([kind, data[kind], f"{author} number {n}, measurement {{x}}."])
        slot = KINDS.index(focus)
        first = 2 * slot + 1
        a = [1, 3, 5, 7]
        b = a.copy()
        changed = {
            "condition": (first, first + 1),
            "authority": (first + 1, first),
            "conflict": (0, first),
            "unavailable": (first, 0),
        }
        a[slot], b[slot] = changed[event]
        item = {
            "target": f"{author.title()}-{i:03}",
            "event": event,
            "focus": focus,
            "notes": notes,
            "edit": [1 + (slot + 1) % 4 * 2, "Updated note {x}."],
            "a": a,
            "b": b,
            "facts": ["Hidden answer sheet A.", "Hidden answer sheet B."],
        }
        items.append(item)
    return items


def test_render_and_balance():
    rows = []
    for name in AUTHORS:
        items = fixtures(name)
        group = authored(name, items)
        assert group == authored(name, items[::-1])
        for row in group:
            assert len({n["id"] for n in row["notes"]}) == 8
            assert "Hidden" not in question(row)
            assert question(visible(row)) == question(row)
            assert set(visible(row)) == {"target", "notes"}
            assert all(set(n) == {"id", "kind", "text"} for n in visible(row)["notes"])
            item = items[int(row["pair"][-3:]) - 1]
            key = item["b" if row["id"].endswith("-1") else "a"]
            assert row["answer"] == [row["notes"][k - 1]["id"] if k else "-" for k in key]
        rows.extend(group)
    actual = [estimate(r, r["answer"])["result"] for r in rows]
    assert sum(r["mass"]["value"] is None for r in actual) == 24
    assert sum(r["radius"]["value"] is None for r in actual) == 16


def test_reject_unbalanced_or_repeated_cases():
    items = fixtures()
    with pytest.raises(ValueError, match="assigned"):
        authored("lumen", items[:-1])
    bad = deepcopy(items)
    bad[0]["a"], bad[0]["b"] = bad[0]["b"], bad[0]["a"]
    with pytest.raises(ValueError, match="Unbalanced"):
        authored("lumen", bad)
    bad = deepcopy(items)
    bad[0]["event"] = "authority"
    with pytest.raises(ValueError, match="grid"):
        authored("lumen", bad)
    bad = deepcopy(items)
    bad[1]["notes"][0][1] = items[0]["notes"][0][1]
    with pytest.raises(ValueError, match="Repeated"):
        authored("lumen", bad)


@pytest.mark.parametrize(
    ("field", "value", "why"),
    [
        ("extra", True, "fields"),
        ("b", [2, 4, 5, 7], "Exactly one"),
        ("b", [0, 3, 5, 7], "kind of answer"),
        ("a", [True, 3, 5, 7], "one-based"),
        ("edit", [1, "Changed {x}."], "affected group"),
        ("edit", [3, "Changed."], "single-line"),
        ("edit", [3, "New " * 40 + "{x}."], "40 words"),
        ("edit", [3, "lumen number 2, measurement {x}."], "did not change"),
        ("edit", [3, "{x} <|channel|>"], "placeholders"),
        ("facts", ["Missing."], "justifications"),
    ],
)
def test_malformed_cases(field, value, why):
    with pytest.raises(ValueError, match=why):
        pair({**fixtures()[0], field: value})
