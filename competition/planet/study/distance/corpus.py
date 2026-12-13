"""Move one ruling across notes while holding the words, observations and labels fixed."""

from itertools import product
from random import Random
from string import ascii_uppercase
from typing import NamedTuple

from competition.planet.observations import KINDS, measurement, sample_measurements
from competition.planet.study.distance.language import TEST, TRAIN, Language
from competition.planet.study.logbook import TRAIN_PAIRS, TRAIN_SEED, log_pairs

PLACEMENTS = ("same", "distant")
EVENTS = ("condition", "authority", "conflict", "unavailable")
GRID = tuple(product(KINDS, EVENTS))
SEEDS = (8219, 14557)
CORPUS_SEED = 728293
CONTROL_SEED = 316021
SURVEY_SEED = 928481
CONTROL_PAIRS = 128
SURVEY_PAIRS = 120
ARMS = tuple(f"{place}_{seed}" for place, seed in product(PLACEMENTS, SEEDS))


class Decision(NamedTuple):
    """Two competing readings and a ruling for each version of a pair."""

    status: tuple[str, str]
    cues: tuple[str, str]
    eligible: tuple[tuple[int, ...], tuple[int, ...]]


def _conditional(rng: Random, lang: Language, states: tuple[str, str], active: int) -> str:
    """Pick a positive or negative expression of the same eligibility condition."""
    if rng.randrange(2):
        return rng.choice(lang.accept_if).format(state=states[active])
    return rng.choice(lang.exclude_if).format(state=states[1 - active])


def _decision(
    rng: Random, lang: Language, kind: str, event: str, states: tuple[str, str], panels: list[str]
) -> Decision:
    field = lang.names[KINDS.index(kind)]
    if event == "authority":
        first, second = [rng.choice(lang.endorsement).format(panel=panel) for panel in panels]
        ruling = rng.choice(lang.ruling)
        a, b = [ruling.format(panel=panel, field=field) for panel in panels]
        return Decision((first, second), (a, b), ((0,), (1,)))
    note = rng.choice(lang.observation)
    a, b = [note.format(state=state, field=field) for state in states]
    first = _conditional(rng, lang, states, 0)
    if event == "condition":
        second = _conditional(rng, lang, states, 1)
        eligible = ((0,), (1,))
    elif event == "conflict":
        second = rng.choice(lang.approved)
        eligible = ((0, 1), (1,))
    elif event == "unavailable":
        second = rng.choice(lang.excluded)
        eligible = ((0,), ())
    else:
        raise ValueError(f"Unknown event {event}")
    return Decision((first, second), (a, b), eligible)


def _insert(note: str, sentence: str, before: bool) -> str:
    return f"{sentence} {note}" if before else f"{note} {sentence}"


def _pair(
    pair_id: str, lang: Language, target: str, focus: str, event: str, extra: bool, placement: str
) -> list[dict]:
    rng = Random(f"planet:placement:{pair_id}")
    first, other = sample_measurements(rng), sample_measurements(rng)
    while any(first[k] == other[k] for k in KINDS):
        other = sample_measurements(rng)
    # Choose the position of each reading independently of its physical values and status.
    candidates = {}
    for kind in KINDS:
        candidates[kind] = rng.sample([first[kind], other[kind]], 2)
    positions = rng.sample(list(product(KINDS, range(2))), 8)
    letters = rng.sample(ascii_uppercase, 8)
    sources = rng.sample(lang.sources, 8)
    local = [i for i, (k, _) in enumerate(positions) if k == focus]
    remote = [i for i in range(8) if i not in local]
    # Draw both carriers even though only one is used. Placement must not advance any random stream.
    carriers = {"same": rng.choice(local), "distant": rng.choice(remote)}
    before = bool(rng.randrange(2))
    contexts = rng.sample(lang.conditions, 2)
    panels = rng.sample(lang.panels, 4)
    main = _decision(rng, lang, focus, event, contexts[0], panels[:2])
    decisions = {focus: main}
    secondary = rng.choice([k for k in KINDS if k != focus])
    fixed_anchor = None
    if extra:
        # Attach an unchanged second cue to a third group, distinct from both main carriers.
        fixed_anchor = rng.choice([i for i in remote if positions[i][0] != secondary and i != carriers["distant"]])
        mode = rng.choice(("condition", "authority"))
        background = _decision(rng, lang, secondary, mode, contexts[1], panels[2:])
        side = rng.randrange(2)
        decisions[secondary] = Decision(
            background.status, (background.cues[side],) * 2, (background.eligible[side],) * 2
        )
    for kind in KINDS:
        if kind not in decisions:
            approved = rng.randrange(2)
            status = [rng.choice(lang.excluded), rng.choice(lang.excluded)]
            status[approved] = rng.choice(lang.approved)
            decisions[kind] = Decision(tuple(status), ("", ""), ((approved,), (approved,)))
    notes = []
    for i, (kind, option) in enumerate(positions):
        values = candidates[kind][option]
        text = rng.choice(lang.layouts).format(
            target=target,
            author=sources[i],
            value=measurement(kind, values),
            field=lang.names[KINDS.index(kind)],
            status=decisions[kind].status[option],
        )
        if i == fixed_anchor:
            text = _insert(text, decisions[secondary].cues[0], bool(rng.randrange(2)))
        notes.append({"kind": kind, "id": letters[i], "data": values, "text": text})
    records = []
    for side in rng.sample((0, 1), 2):
        edited = [dict(n) for n in notes]
        carrier = edited[carriers[placement]]
        carrier["text"] = _insert(carrier["text"], main.cues[side], before)
        answer = []
        for kind in KINDS:
            eligible = decisions[kind].eligible[side]
            answer.append(letters[positions.index((kind, eligible[0]))] if len(eligible) == 1 else "-")
        records.append(
            {
                "id": f"{pair_id}-{len(records)}",
                "pair": pair_id,
                "target": target,
                "scenario": event,
                "focus": focus,
                "notes": edited,
                "answer": answer,
                "claims": {},
            }
        )
    return records


def dense(split: str, placement: str, count: int | None = None) -> list[dict]:
    """Generate an exact grid over group, intervention and a second background condition."""
    if placement not in PLACEMENTS or split not in ("train", "control"):
        raise ValueError("Expected a registered split and placement")
    lang, seed, size = (TRAIN, CORPUS_SEED, TRAIN_PAIRS) if split == "train" else (TEST, CONTROL_SEED, CONTROL_PAIRS)
    count = size if count is None else count
    if count <= 0 or count % (2 * len(GRID)):
        raise ValueError("Choose complete blocks of 32 pairs")
    rng = Random(f"planet:placement:systems:{seed}")
    numbers = rng.sample(range(100000, 1000000), count)
    records = []
    for i, number in enumerate(numbers):
        cycle, offset = divmod(i, len(GRID))
        focus, event = GRID[offset]
        key = f"binding-{split}-{seed}-{i}"
        target = f"{rng.choice(lang.catalogues)}-{number}"
        records.extend(_pair(key, lang, target, focus, event, bool(cycle % 2), placement))
    return records


def rehearsal() -> list[dict]:
    rows = log_pairs("train", TRAIN_SEED, TRAIN_PAIRS * 2, vary_after=TRAIN_PAIRS)
    rng = Random(CORPUS_SEED)
    blocks = rng.sample(range(96), 48) + rng.sample(range(96, 192), 48)
    return [record for block in blocks for record in rows[block * 80 : (block + 1) * 80]]


def training(placement: str) -> list[dict]:
    rows = rehearsal() + dense("train", placement)
    if len(rows) != 15360:
        raise ValueError("Incorrect registration counts")
    Random(TRAIN_SEED).shuffle(rows)
    return rows
