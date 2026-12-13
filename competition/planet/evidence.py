"""Select records for each measurement, then pass only those records to the fixed estimator."""

import re
from collections import defaultdict

from competition.planet.observations import KINDS
from competition.planet.physics import solve

GROUPS = ("stellar mass and radius", "period", "transit depth", "RV semi-amplitude")
REJECTED = re.compile(
    r"\b(withdrawn|superseded|provisional|upper (limit|bound)|voided|obsolete|awaiting review|rejected)\b",
    re.IGNORECASE,
)


def choices(row: dict) -> list[list[str]]:
    """Use the archive's typed columns. The model must decide which record, if any, is admissible."""
    return [[note["id"] for note in row["notes"] if note["kind"] == k] + ["-"] for k in KINDS]


def reverse_log(row: dict) -> dict:
    """Reverse both the note order and the menu derived from that order. Keep the IDs fixed."""
    return dict(row, notes=row["notes"][::-1])


def question(row: dict) -> str:
    """Expose note text and the candidate letters, never the numerical claims or the answer."""
    records = "\n".join(f"{n['id']}. {n['text']}" for n in row["notes"])
    menu = "\n".join(f"{name}: {' / '.join(ids)}" for name, ids in zip(GROUPS, choices(row), strict=True))
    return (
        f"For {row['target']}, pick the unique currently adopted record in each group. "
        "Exclude other targets, rejected, superseded or tentative results, and upper limits. "
        "Read all notes together. Order gives no priority. If none or two still qualify, use - for that group. "
        "Return four IDs separated by spaces in the order shown.\n\n"
        f"{records}\n\n{menu}"
    )


def baseline(row: dict) -> list[str]:
    """Match the target and skip negative status phrases from training and development."""
    found = defaultdict(list)
    for note in row["notes"]:
        if row["target"] in note["text"] and not REJECTED.search(note["text"]):
            found[note["kind"]].append(note["id"])
    return [found[k][0] if len(found[k]) == 1 else "-" for k in KINDS]


def estimate(row: dict, ids: list[str]) -> dict:
    """Resolve the selected IDs to typed values. The estimator never reads the labels."""
    by_id = {n["id"]: n["data"] for n in row["notes"]}
    if any(key not in options for key, options in zip(ids, choices(row), strict=True)):
        raise ValueError(f"Unknown record or wrong kind in {ids}")
    return {"ids": ids, "result": solve(*(by_id.get(key) for key in ids), claims=row["claims"])}
