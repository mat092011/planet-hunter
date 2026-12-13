"""Validate and render the two authored sets using the original measurement and question format."""

import json
from collections import Counter
from math import isfinite
from pathlib import Path
from random import Random
from string import ascii_uppercase

from competition.planet.evidence import estimate
from competition.planet.observations import KINDS, measurement
from competition.planet.study.logbook import log_pairs

DIRECTORY = Path(__file__).parent
CONTROL_SEED = 583079
REPLACEMENTS = {"north": (3, 2, 3, 2), "south": (2, 3, 2, 3)}
UNITS = {"period": ("d", "h"), "depth": ("ppm", "%"), "rv": ("m/s",)}


def _reading(kind: str, data: list) -> str:
    if not isinstance(data, list) or kind not in KINDS:
        raise ValueError(f"Unknown kind or malformed measurement {kind} {data}")
    if kind == "host":
        if len(data) != 4:
            raise ValueError("Host requires two measured values and two errors")
        values = data
    else:
        if len(data) != 3 or data[2] not in UNITS[kind]:
            raise ValueError(f"Invalid value, uncertainty or unit for {kind}")
        values = data[:2]
    if not all(type(v) in (float, int) and isfinite(v) and v > 0 for v in values):
        raise ValueError(f"Measurements and uncertainties must be finite and positive for {kind}")
    if any(error >= value for value, error in zip(values[::2], values[1::2], strict=True)):
        raise ValueError(f"Uncertainty at least as large as {kind} measurement")
    if kind == "depth" and values[0] >= {"ppm": 1e6, "%": 100}[data[2]]:
        raise ValueError("Transit would absorb the full stellar flux")
    return measurement(kind, data)


def _text(prose: str, target: str, value: str) -> str:
    if not isinstance(prose, str) or prose.count("{x}") != 1 or len(prose.splitlines()) != 1:
        raise ValueError(f"Expected a single-line note with one reading in {target}")
    text = prose.replace("{x}", value).replace("{t}", target)
    if "{" in text or "}" in text or "<|" in text or text.strip() != text:
        raise ValueError(f"Check placeholders and whitespace in {target}")
    return text


def _answer(key: list[int], notes: list, letters: list[str]) -> list[str]:
    if not isinstance(key, list) or len(key) != len(KINDS):
        raise ValueError("Expected one index per measurement group")
    answer = []
    for kind, index in zip(KINDS, key, strict=True):
        if type(index) is not int or not 0 <= index <= len(notes) or (index and notes[index - 1][0] != kind):
            raise ValueError(f"Invalid one-based index {index} for {kind}")
        answer.append(letters[index - 1] if index else "-")
    return answer


def pair(item: dict) -> list[dict]:
    """Assign fixed IDs independently of the answer and interpolate one edited note."""
    if set(item) != {"target", "notes", "edit", "a", "b"}:
        raise ValueError("Expected target, notes, edit and keys a and b")
    target, notes = item["target"], item["notes"]
    index, replacement = item["edit"]
    if not isinstance(notes, list) or not 5 <= len(notes) <= 9 or {n[0] for n in notes} != set(KINDS):
        raise ValueError(f"Expected five to nine notes with all four kinds in {target}")
    if type(index) is not int or not 1 <= index <= len(notes):
        raise ValueError(f"Invalid edit index in {target}")
    rng = Random(f"planet:independent:{target}")
    letters = rng.sample(ascii_uppercase, len(notes))
    keys = [_answer(item[side], notes, letters) for side in ("a", "b")]
    changed = [k for k, (a, b) in enumerate(zip(*keys, strict=True)) if a != b]
    if len(changed) != 1 or any("-" in key[: changed[0]] + key[changed[0] + 1 :] for key in keys):
        raise ValueError(f"Expected one decision change with all other slots supported in {target}")
    focus = KINDS[changed[0]]
    scenario = "abstention" if any("-" in key for key in keys) else "replacement"
    rows = []
    first = rng.randrange(2)
    for side in (first, 1 - first):
        rendered = []
        for pos, (kind, data, prose) in enumerate(notes, 1):
            value = _reading(kind, data)
            text = _text(replacement if side and pos == index else prose, target, value)
            rendered.append({"id": letters[pos - 1], "kind": kind, "data": data, "text": text})
        row = {
            "id": f"{target}-{side}",
            "pair": target,
            "scenario": scenario,
            "focus": focus,
            "target": target,
            "notes": rendered,
            "claims": {},
            "answer": keys[side],
        }
        estimate(row, row["answer"])
        rows.append(row)
    if rows[0]["notes"][index - 1]["text"] == rows[1]["notes"][index - 1]["text"]:
        raise ValueError(f"Edit did not change the rendered notes in {target}")
    return rows


def authored(author: str, items: list[dict]) -> list[dict]:
    """Require the full registered sample, including the planned balance in each slot."""
    targets = {f"{author.title()}-{n:03}" for n in range(1, 31)}
    if len(items) != len(targets) or {item["target"] for item in items} != targets:
        raise ValueError(f"Expected exactly thirty different targets for {author}")
    rows = [r for item in sorted(items, key=lambda it: it["target"]) for r in pair(item)]
    observed = Counter((r["scenario"], r["focus"]) for r in rows[::2])
    for kind, count in zip(KINDS, REPLACEMENTS[author], strict=True):
        if observed["abstention", kind] != 5 or observed["replacement", kind] != count:
            raise ValueError(f"Unexpected {author} balance for {kind}: {observed}")
    return rows


def cohorts(source: Path) -> dict[str, list[dict]]:
    groups = {name: authored(name, json.loads((source / f"{name}.json").read_text())) for name in REPLACEMENTS}
    groups["control"] = log_pairs("test", CONTROL_SEED, 120)
    return groups
