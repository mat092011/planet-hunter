"""Read the four independent answer sheets and enforce the preregistered balance."""

import json
from collections import Counter
from pathlib import Path
from random import Random
from string import ascii_uppercase

from competition.planet.evidence import estimate
from competition.planet.observations import KINDS
from competition.planet.study.distance.corpus import GRID, PLACEMENTS, SURVEY_PAIRS, SURVEY_SEED, dense
from competition.planet.study.extension.logs import _answer, _reading, _text
from competition.planet.study.logbook import log_pairs

DIRECTORY = Path(__file__).parent
AUTHORS = ("lumen", "mica", "opal", "vale")
COHORTS = (*AUTHORS, *PLACEMENTS, "survey")
FIELDS = frozenset({"target", "focus", "event", "notes", "edit", "a", "b", "facts"})


def _unique(items: list) -> dict:
    item = dict(items)
    if len(item) != len(items):
        raise ValueError("Duplicate JSON field")
    return item


def pair(item: dict) -> list[dict]:
    """Assign letters before version order. Neither depends on the answer sheet."""
    if not isinstance(item, dict) or item.keys() != FIELDS:
        raise ValueError("Unexpected author fields")
    target, focus, event = item["target"], item["focus"], item["event"]
    notes, edit, facts = item["notes"], item["edit"], item["facts"]
    if (focus, event) not in GRID:
        raise ValueError(f"Unknown group or type of edit in {target}")
    if not isinstance(notes, list) or not all(isinstance(n, list) and len(n) == 3 for n in notes):
        raise ValueError(f"Expected triples in {target}")
    if Counter(n[0] for n in notes) != Counter(dict.fromkeys(KINDS, 2)):
        raise ValueError(f"Every group needs two candidates in {target}")
    if not isinstance(edit, list) or len(edit) != 2 or type(edit[0]) is not int or not 1 <= edit[0] <= 8:
        raise ValueError(f"Invalid edit index in {target}")
    index, replacement = edit
    if notes[index - 1][0] == focus:
        raise ValueError(f"Ruling in the affected group in {target}")
    if not isinstance(facts, list) or len(facts) != 2 or not all(isinstance(v, str) and v.strip() for v in facts):
        raise ValueError(f"Missing justifications in {target}")
    rng = Random(f"planet:remote-author:{target}")
    letters = rng.sample(ascii_uppercase, 8)
    first = rng.randrange(2)
    keys = [_answer(item[side], notes, letters) for side in ("a", "b")]
    changed = [kind for kind, a, b in zip(KINDS, *keys, strict=True) if a != b]
    if changed != [focus] or any(keys[0][i] == "-" for i, kind in enumerate(KINDS) if kind != focus):
        raise ValueError(f"Exactly one decision must change with the other three supported in {target}")
    gap = any("-" in key for key in keys)
    if gap != (event in ("conflict", "unavailable")):
        raise ValueError(f"Incorrect kind of answer change in {target}")
    rows = []
    for side in (first, 1 - first):
        rendered = []
        for pos, (kind, data, original) in enumerate(notes, 1):
            prose = replacement if side and pos == index else original
            text = _text(prose, target, _reading(kind, data))
            if len(prose.split()) > 40:
                raise ValueError(f"Over 40 words in {target} note {pos}")
            rendered.append({"id": letters[pos - 1], "kind": kind, "data": data, "text": text})
        row = {
            "id": f"{target}-{side}",
            "target": target,
            "pair": target,
            "scenario": event,
            "focus": focus,
            "notes": rendered,
            "answer": keys[side],
            "claims": {},
        }
        estimate(row, row["answer"])
        rows.append(row)
    if rows[0]["notes"][index - 1] == rows[1]["notes"][index - 1]:
        raise ValueError(f"The edited note did not change in {target}")
    return rows


def authored(author: str, items: list[dict]) -> list[dict]:
    """Test the grid, both answer directions and the 128 measurements independently for each author."""
    targets = {f"{author.title()}-{n:03}" for n in range(1, 17)}
    if author not in AUTHORS or len(items) != 16 or {item["target"] for item in items} != targets:
        raise ValueError(f"Expected the sixteen assigned targets for {author}")
    rows = [r for item in sorted(items, key=lambda it: it["target"]) for r in pair(item)]
    if Counter((r["focus"], r["scenario"]) for r in rows[::2]) != Counter(GRID):
        raise ValueError(f"Missing or duplicated grid cell for {author}")
    measured = {(n["kind"], *n["data"]) for r in rows[::2] for n in r["notes"]}
    if len(measured) != 128:
        raise ValueError(f"Repeated measurement in {author}")
    orientations = Counter()
    for item in items:
        focus = item["focus"]
        choice = item["a"][KINDS.index(focus)]
        options = [i for i, n in enumerate(item["notes"], 1) if n[0] == focus]
        switch = item["event"] in ("condition", "authority")
        direction = options.index(choice) if switch else 2 + int(choice > 0)
        orientations[focus, direction] += 1
    if any(orientations[kind, number] != 1 for kind in KINDS for number in range(4)):
        raise ValueError(f"Unbalanced switches or abstentions in {author}")
    return rows


def cohorts(source: Path) -> dict[str, list[dict]]:
    groups = {}
    for author in AUTHORS:
        items = json.loads((source / f"{author}.json").read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
        groups[author] = authored(author, items)
    for placement in PLACEMENTS:
        groups[placement] = dense("control", placement)
    groups["survey"] = log_pairs("test", SURVEY_SEED, SURVEY_PAIRS)
    return groups
