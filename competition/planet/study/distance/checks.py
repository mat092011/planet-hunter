"""Audit the placement manipulation and read synthetic labels back from the text."""

import re
from collections import Counter
from functools import lru_cache
from itertools import batched

from competition.planet.evidence import choices, question, reverse_log
from competition.planet.observations import KINDS
from competition.planet.study.distance.corpus import GRID
from competition.planet.study.distance.language import Language


def _scan(table: dict):
    """Match complete phrases, with longer forms first, for a generator consistency check."""
    keys = sorted(table, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(key) for key in keys))

    @lru_cache(maxsize=256)
    def scan(text):
        return [table[key] for key in pattern.findall(text)]

    return scan


def reader(lang: Language):
    """Resolve labels from the printed statements without access to the expected choice or type of edit."""
    status = {phrase: ("fixed", True) for phrase in lang.approved}
    status.update({phrase: ("fixed", False) for phrase in lang.excluded})
    evidence = {}
    for pair in lang.conditions:
        for i, state in enumerate(pair):
            for form in lang.accept_if:
                status[form.format(state=state)] = ("requires", state)
            for form in lang.exclude_if:
                status[form.format(state=state)] = ("requires", pair[1 - i])
            for kind, field in zip(KINDS, lang.names, strict=True):
                for form in lang.observation:
                    evidence[form.format(field=field, state=state)] = (kind, state)
    for panel in lang.panels:
        for form in lang.endorsement:
            status[form.format(panel=panel)] = ("requires", panel)
        for kind, field in zip(KINDS, lang.names, strict=True):
            for form in lang.ruling:
                evidence[form.format(field=field, panel=panel)] = (kind, panel)
    facts = _scan(evidence)
    directives = _scan(status)

    def decode(notes: list[dict]) -> list[str]:
        cues = [fact for note in notes for fact in facts(note["text"])]
        signals = dict(cues)
        if not 1 <= len(signals) == len(cues) <= 2:
            raise ValueError(f"Missing or conflicting decision cues {signals}")
        approved = {kind: [] for kind in KINDS}
        for note in notes:
            kind = note["kind"]
            [(mode, expected)] = directives(note["text"])
            accepted = expected if mode == "fixed" else signals[kind] == expected
            if accepted:
                approved[kind].append(note["id"])
        return [ids[0] if len(ids) == 1 else "-" for ids in approved.values()]

    return decode


def inspect(same: list[dict], distant: list[dict], lang: Language) -> dict:
    """Check all records from both placements, including the duplicate readings in a pair."""
    if len(same) != len(distant) or not same or len(same) % 64:
        raise ValueError("Both placements need the same complete 32-pair blocks")
    decode = reader(lang)
    observed = Counter()
    combinations = Counter()
    changed = Counter()
    for local_pair, remote_pair in zip(batched(same, 2), batched(distant, 2), strict=True):
        focus, mode = local_pair[0]["focus"], local_pair[0]["scenario"]
        observed[focus, mode] += 1
        for a, b in zip(local_pair, remote_pair, strict=True):
            if any(a[k] != b[k] for k in ("pair", "id", "target", "answer", "focus", "scenario", "claims")):
                raise ValueError(f"Changed metadata in {a['pair']}")
            if Counter(question(a).split()) != Counter(question(b).split()):
                raise ValueError(f"Unmatched words in {a['pair']}")
            moves = []
            for x, y in zip(a["notes"], b["notes"], strict=True):
                if any(x[k] != y[k] for k in ("id", "kind", "data")):
                    raise ValueError(f"Changed candidates in {a['pair']}")
                if x["text"] != y["text"]:
                    moves.append(x["kind"])
            if len(moves) != 2 or moves.count(focus) != 1:
                raise ValueError(f"The ruling did not move across groups in {a['pair']}")
            for row in (a, b):
                if any(len(options) != 3 for options in choices(row)):
                    raise ValueError("Each group must contain two candidates and abstention")
                if decode(row["notes"]) != row["answer"] or decode(reverse_log(row)["notes"]) != row["answer"]:
                    raise ValueError(f"Text does not match the answer in {row['id']}")
        for placement, (a, b) in (("same", local_pair), ("distant", remote_pair)):
            [(kind, x, y)] = [(k, i, j) for k, i, j in zip(KINDS, a["answer"], b["answer"], strict=True) if i != j]
            [(first, second)] = [(i, j) for i, j in zip(a["notes"], b["notes"], strict=True) if i != j]
            if kind != focus or (first["kind"] == focus) != (placement == "same"):
                raise ValueError("Wrong note changed for this placement")
            if any(first[k] != second[k] for k in ("id", "kind", "data")):
                raise ValueError("Non-text change inside a pair")
            if ("-" in (x, y)) != (mode in ("conflict", "unavailable")):
                raise ValueError("Wrong kind of decision change")
            changed[placement, focus] += 1
        menus = choices(local_pair[0])
        for option, kind, menu in zip(local_pair[0]["answer"], KINDS, menus, strict=True):
            combinations[f"{kind}_first_log_option_{menu.index(option)}"] += 1
    per_cell = len(same) // (2 * len(GRID))
    if observed != Counter(dict.fromkeys(GRID, per_cell)):
        raise ValueError("The group by decision grid is not balanced")
    return {
        "pairs": len(same) // 2,
        "pairs_per_cell": per_cell,
        "readings_reconstructed_from_text": len(same) * 4,
        "edits": {f"{arm}_{kind}": count for (arm, kind), count in sorted(changed.items())},
        "choices_in_first_version": dict(sorted(combinations.items())),
    }
