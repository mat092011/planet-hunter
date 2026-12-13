"""Create matched logs where one disposition changes and all measured values stay fixed."""

from random import Random
from string import ascii_uppercase
from typing import NamedTuple

from competition.planet.evidence import reverse_log
from competition.planet.observations import KINDS, measurement, sample_claims, sample_measurements
from competition.planet.study.language import DEV, TEST, TRAIN, VARIED, Language

DIRECT = ("withdrawal", "conflict", "scope", "revision", "limit")
LINKED = ("replace_id", "replace_source", "tie", "clearance", "assignment")
SCENARIOS = DIRECT + LINKED
TRAIN_SEED = 8219
TRAIN_PAIRS = 3840
DEV_SEED = 3803
DEV_PAIRS = 160
TEST_SEEDS = (18731, 25609, 34963)
TEST_PAIRS = 120
CANDIDATES = ("single", "paired", "double", "mirror", "expanded", "varied")


class Entry(NamedTuple):
    kind: str
    measurements: list
    states: tuple[str, str]


def _entries(rng: Random, kind: str, scenario: str, first: dict, second: dict) -> list[Entry]:
    """The first entry is eligible before the change. A second fit can replace or conflict with it."""
    initial = "reported" if scenario in LINKED else "accepted"
    other = {
        "withdrawal": rng.choice(("rejected", "tentative")),
        "conflict": "accepted",
        "scope": "foreign",
        "revision": "rejected",
        "limit": "limit",
    }.get(scenario, "reported")
    rows = [Entry(kind, first[kind], (initial, other))]
    if scenario in ("conflict", "revision"):
        rows.append(Entry(kind, second[kind], (rng.choice(("tentative", "rejected")), "accepted")))
    if scenario in ("replace_id", "replace_source", "tie"):
        rows.append(Entry(kind, second[kind], ("reported", "reported")))
    if scenario == "assignment":
        rows[0] = Entry(kind, first[kind], ("located", "located"))
    return rows


def _background(rng: Random, primary: dict, rival: dict, focus: str) -> list[Entry]:
    rows = []
    remaining = [kind for kind in KINDS if kind != focus]
    anchor = rng.choice(remaining)
    for kind in remaining:
        state = "accepted"
        if kind != anchor and rng.random() < 0.18:
            state = rng.choice(("tentative", "rejected", "foreign"))
        rows.append(Entry(kind, primary[kind], (state, state)))
        if rng.random() < 0.48:
            # One unresolved dispute elsewhere can make another slot unanswerable.
            state = rng.choice(("tentative", "foreign", "rejected", "foreign", "rejected", "accepted"))
            rows.append(Entry(kind, rival[kind], (state, state)))
    return rows


def _verdict(
    rng: Random, language: Language, scenario: str, kind: str, letters: list[str], sources: list[str]
) -> tuple[str, str]:
    """Return one memo per version. The IDs and source names are fixed across versions."""
    refer_by_name = scenario == "replace_source" or (scenario in ("tie", "clearance") and rng.random() < 0.5)
    candidates = [f"the {s} fit" for s in sources[:2]] if refer_by_name else [f"entry {i}" for i in letters[:2]]
    field = language.fields[KINDS.index(kind)]
    if scenario in ("replace_id", "replace_source"):
        phrase = rng.choice(language.replace)
        a, b = candidates
        return phrase.format(winner=a, loser=b, field=field), phrase.format(winner=b, loser=a, field=field)
    before, after = rng.choice(language.tie if scenario == "tie" else language.review)
    names = {"winner": candidates[0], "loser": candidates[1]}
    return before.format(**names), after.format(**names)


def _answers(entries: list[Entry], letters: list[str], scenario: str, side: int) -> list[str]:
    """Resolve the binding decision, then require exactly one eligible ID for each group."""
    current = {kind: [] for kind in KINDS}
    for i, (entry, letter) in enumerate(zip(entries, letters, strict=True)):
        if scenario in LINKED and entry.kind == entries[0].kind:
            if scenario in ("replace_id", "replace_source"):
                eligible = i == side
            elif scenario == "tie":
                eligible = i == 0 or side == 1
            else:
                eligible = side == 0
        else:
            eligible = entry.states[side] == "accepted"
        if eligible:
            current[entry.kind].append(letter)
    return [options[0] if len(options) == 1 else "-" for options in current.values()]


def _render(
    rng: Random,
    language: Language,
    entry: Entry,
    source: str,
    target: str,
    neighbor: str,
    location: str,
) -> tuple[str, str]:
    layout = rng.choice(language.layouts)
    accepted = rng.choice(language.accepted)
    states = {
        "accepted": accepted,
        "foreign": accepted,
        "located": accepted,
        "reported": rng.choice(language.reported),
        "rejected": rng.choice(language.rejected),
        "tentative": rng.choice(language.tentative),
        "limit": rng.choice(language.limit),
    }
    words = {
        "source": source,
        "value": measurement(entry.kind, entry.measurements),
        "field": language.fields[KINDS.index(entry.kind)],
    }
    names = {"foreign": neighbor, "located": location}
    left, right = entry.states
    return (
        layout.format(**words, star=names.get(left, target), status=states[left]),
        layout.format(**words, star=names.get(right, target), status=states[right]),
    )


def _pair(pair_id: str, language: Language, number: int, focus: str, scenario: str) -> list[dict]:
    rng = Random(f"planet:log:{pair_id}")
    words = Random(f"planet:wording:{pair_id}")
    number += rng.randrange(2)
    catalogue = rng.choice(language.catalogues)
    target = f"{catalogue}-{number}"
    neighbor = f"{catalogue}-{number ^ 1}"
    location = f"aperture {rng.randint(11, 99)}"
    primary, rival = sample_measurements(rng), sample_measurements(rng)
    claims = sample_claims(rng, primary)
    entries = _entries(rng, focus, scenario, primary, rival) + _background(rng, primary, rival, focus)
    letters = rng.sample(ascii_uppercase, len(entries))
    sources = words.sample(language.sources, len(entries))
    texts = [
        _render(words, language, entry, source, target, neighbor, location)
        for entry, source in zip(entries, sources, strict=True)
    ]
    if scenario in LINKED:
        if scenario == "assignment":
            pattern = words.choice(language.match)
            memo = [pattern.format(star=star, location=location) for star in (target, neighbor)]
        else:
            memo = _verdict(words, language, scenario, focus, letters, sources)
        anchor = rng.choice([i for i, e in enumerate(entries) if e.kind != focus and e.states[0] == "accepted"])
        a, b = texts[anchor]
        texts[anchor] = (f"{a} {memo[0]}", f"{b} {memo[1]}")
    order = rng.sample(range(len(entries)), len(entries))
    rows = []
    for side in rng.sample((0, 1), 2):
        notes = [
            {"id": letters[i], "kind": entries[i].kind, "data": entries[i].measurements.copy(), "text": texts[i][side]}
            for i in order
        ]
        rows.append(
            {
                "id": f"{pair_id}-{len(rows)}",
                "pair": pair_id,
                "scenario": scenario,
                "target": target,
                "notes": notes,
                "claims": claims,
                "answer": _answers(entries, letters, scenario, side),
            }
        )
    return rows


def log_pairs(split: str, seed: int, count: int, *, vary_after: int | None = None) -> list[dict]:
    """Balance the ten scenarios and four slots. Limits only apply to depth and velocity."""
    if count <= 0 or count % (len(SCENARIOS) * len(KINDS)):
        raise ValueError("Choose a positive multiple of forty pairs")
    if vary_after is not None and (split != "train" or not 0 <= vary_after < count):
        raise ValueError("Language variation requires a valid offset inside the training set")
    language = {"train": TRAIN, "dev": DEV, "test": TEST}[split]
    rng = Random(f"planet:catalogue:{split}:{seed}")
    numbers = rng.sample(range(100000, 1000000, 2), count)
    pairs = []
    for index, number in enumerate(numbers):
        cycle, offset = divmod(index, len(SCENARIOS))
        scenario = SCENARIOS[offset]
        kinds = ("depth", "rv") if scenario == "limit" else KINDS
        kind = kinds[cycle % len(kinds)]
        wording = VARIED if vary_after is not None and index >= vary_after else language
        pairs.extend(_pair(f"log-{split}-{seed}-{index}", wording, number, kind, scenario))
    return pairs


def training_size(candidate: str) -> int:
    """Count training conversations after augmentation."""
    if candidate not in CANDIDATES:
        raise ValueError(f"Expected a training candidate in {CANDIDATES}")
    return TRAIN_PAIRS * {"single": 1, "paired": 1, "double": 2}.get(candidate, 4)


def training_rows(candidate: str) -> list[dict]:
    """The singleton arm takes one randomly oriented version from each of the same original logs."""
    size = training_size(candidate)
    count = TRAIN_PAIRS if candidate in ("single", "mirror") else size // 2
    vary = TRAIN_PAIRS if candidate == "varied" else None
    rows = log_pairs("train", TRAIN_SEED, count, vary_after=vary)
    if candidate == "single":
        rows = rows[::2]
    elif candidate == "mirror":
        rows += [reverse_log(r) for r in rows]
    if len(rows) != size:
        raise ValueError(f"Wrong number of examples for {candidate}")
    Random(TRAIN_SEED).shuffle(rows)
    return rows
