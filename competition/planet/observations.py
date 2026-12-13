"""Paired fictional observing logs with independent survey vocabularies and random streams."""

from math import hypot
from random import Random
from string import ascii_uppercase
from typing import NamedTuple

from competition.planet.physics import solve

KINDS = ("host", "period", "depth", "rv")
SCENARIOS = ("withdrawal", "conflict", "scope", "revision", "limit")

# A separate stream varies how an observer describes a decision. It cannot change
# a value, a letter, a label, an ordering or the membership of a split.
_phrases = {
    "accepted": (
        "endorsed by the team",
        "selected for analysis",
        "fit stands",
        "passed quality checks",
        "preferred",
        "confirmed",
        "in force",
        "use this solution",
        "retained in catalogue",
        "validated",
        "recommended value",
        "approved by the panel",
        "review passed",
        "adopted for publication",
        "chosen",
        "team agrees",
    ),
    "withdrawn": ("invalidated", "discarded", "no longer valid", "ruled out", "cancelled", "rejected"),
    "superseded": ("out of date", "retired", "displaced by a newer solution", "old fit", "no longer used"),
    "tentative": ("tentative", "still being checked", "not yet reviewed", "awaiting approval", "preliminary"),
    "limit": ("limit with no detection", "only a bound", "ceiling only", "no significant detection"),
}


class _Survey(NamedTuple):
    prefixes: tuple[str, ...]
    labels: tuple[str, ...]
    accepted: tuple[str, ...]
    withdrawn: str
    superseded: str
    tentative: str
    limit: str
    formats: tuple[str, ...]


_surveys = {
    "train": _Survey(
        ("Fyn", "Sor", "Mav", "Ami"),
        ("host", "period", "depth", "RV K"),
        ("adopted", "approved", "current", "final"),
        "withdrawn",
        "superseded",
        "provisional",
        "upper limit only",
        ("{star} {field} {value} [{state}]", "{state} | {star} | {field} {value}", "{field} {value}, {star}, {state}"),
    ),
    "dev": _Survey(
        ("Wex", "Luv"),
        ("star", "orbital period", "transit depth", "RV amplitude"),
        ("accepted", "signed off"),
        "voided",
        "obsolete",
        "awaiting review",
        "upper bound only",
        ("{star} ({state}) {field} = {value}", "{field} for {star} {value} / {state}"),
    ),
    "test": _Survey(
        ("Ril", "Kav"),
        ("stellar fit", "orbit P", "transit dip", "Doppler K"),
        ("cleared for use", "ratified"),
        "retracted",
        "replaced",
        "unconfirmed",
        "non-detection, limit only",
        ("{state} {field} of {star} = {value}", "{field} ({state}) {value} for {star}"),
    ),
}


def _quantity(rng: Random, value: float, units: tuple, precision: tuple[float, float]) -> list:
    unit, scale = rng.choice(units)
    return [float(f"{value * scale:.5g}"), float(f"{value * scale * rng.uniform(*precision):.2g}"), unit]


def sample_measurements(rng: Random) -> dict:
    # A shared scale correlates deeper eclipses with larger RV signals without fixing a mass-radius law.
    scale = rng.uniform(0.25, 3.2)
    mass = round(rng.uniform(0.8, 1.24), 3)
    radius = round(mass * rng.uniform(0.93, 1.08), 3)
    return {
        "host": [mass, round(rng.uniform(0.015, 0.045), 3), radius, round(rng.uniform(0.01, 0.032), 3)],
        "period": _quantity(rng, rng.uniform(3, 32), (("d", 1), ("h", 24)), (0.0001, 0.001)),
        "depth": _quantity(rng, scale / 1000, (("ppm", 1e6), ("%", 100), ("fraction", 1)), (0.01, 0.05)),
        "rv": _quantity(rng, scale * rng.uniform(2, 4), (("m/s", 1), ("km/s", 0.001)), (0.025, 0.08)),
    }


def sample_claims(rng: Random, data: dict) -> dict:
    claims = {}
    for key, estimate in solve(**data, claims={}).items():
        value = estimate["value"]
        err = round(value * rng.uniform(0.01, 0.04), 5)
        offset = rng.choice((-1, 1)) * rng.choice((rng.uniform(0, 2), rng.uniform(4, 6)))
        claims[key] = [round(value + offset * hypot(err, estimate["sigma"]), 5), err]
    return claims


def measurement(kind: str, data: list) -> str:
    if kind == "host":
        mass, dm, radius, dr = data
        return f"{mass}±{dm} Msun, {radius}±{dr} Rsun"
    value, error, unit = data
    return f"{value}±{error} {unit}"


def _pair(rng: Random, survey: _Survey, pair_id: str, scenario: str, number: int) -> list[dict]:
    prefix = rng.choice(survey.prefixes)
    number += rng.randrange(2)
    target = f"{prefix}-{number:05d}"
    neighbor = f"{prefix}-{number ^ 1:05d}"
    primary, rival = sample_measurements(rng), sample_measurements(rng)
    claims = sample_claims(rng, primary)
    focus = rng.choice(("rv", "depth") if scenario == "limit" else KINDS)
    extras = rng.sample([k for k in KINDS if k != focus], rng.randrange(4))
    records = []
    for kind in KINDS:
        first = second = "accepted"
        if kind == focus:
            second = {
                "withdrawal": "withdrawn",
                "conflict": "accepted",
                "scope": "foreign",
                "revision": "superseded",
                "limit": "limit",
            }[scenario]
        elif rng.random() < 0.12:
            first = second = rng.choice(("tentative", "withdrawn", "foreign"))
        records.append((kind, primary[kind], first, second))
        if kind == focus and scenario in ("conflict", "revision"):
            records.append((kind, rival[kind], "superseded", "accepted"))
        elif kind in extras:
            state = rng.choice(("superseded", "withdrawn", "foreign", "tentative"))
            records.append((kind, rival[kind], state, state))

    rng.shuffle(records)
    letters = rng.sample(ascii_uppercase, len(records))
    notes = [[], []]
    selected = [{kind: [] for kind in KINDS} for _ in notes]
    language = Random(f"phrasing:{pair_id}")
    for letter, (kind, data, first, second) in zip(letters, records, strict=True):
        layout = rng.choice(survey.formats)
        field = survey.labels[KINDS.index(kind)]
        accepted = rng.choice(survey.accepted)
        paraphrase = survey is _surveys["train"] and language.random() < 0.8
        terms = {key: language.choice(values) for key, values in _phrases.items()} if paraphrase else {}
        for side, state in enumerate((first, second)):
            star = neighbor if state == "foreign" else target
            label = "accepted" if state == "foreign" else state
            status = terms.get(label, accepted if label == "accepted" else getattr(survey, label))
            text = layout.format(star=star, field=field, state=status, value=measurement(kind, data))
            notes[side].append({"id": letter, "kind": kind, "text": text, "data": data.copy()})
            if state == "accepted":
                selected[side][kind].append(letter)

    rows = []
    for side in rng.sample((0, 1), 2):
        rows.append(
            {
                "id": f"{pair_id}-{len(rows)}",
                "pair": pair_id,
                "scenario": scenario,
                "target": target,
                "notes": notes[side],
                "answer": [ids[0] if len(ids) == 1 else "-" for ids in selected[side].values()],
                "claims": claims,
            }
        )
    return rows


def build_pairs(split: str, count: int, seed: int) -> list[dict]:
    """Return adjacent counterfactual pairs with fixed measurements and a change to one evidence decision."""
    if split not in _surveys or count < 0:
        raise ValueError("Choose train, dev or test and a nonnegative pair count")
    rng = Random(f"{split}:{seed}")
    rows = []
    for index, number in enumerate(rng.sample(range(10000, 100000, 2), count)):
        scenario = SCENARIOS[index % len(SCENARIOS)]
        rows.extend(_pair(rng, _surveys[split], f"{split}-{seed}-{index}", scenario, number))
    return rows
