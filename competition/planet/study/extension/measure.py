"""Compare supported and unsupported estimates, preserving the dependence within each pair."""

from collections import Counter
from itertools import batched
from random import Random

from competition.planet.scoring import metrics, record
from competition.planet.study.science import science_counts

MODELS = ("base", "legacy", "tuned", "repeat")
DECODERS = ("single", "reverse", "agreement", "average")
METHODS = [f"{model}_{d}" for model in MODELS for d in DECODERS] + ["rule", "abstain"]
REPLICATES = 10_000
SEED = 823771


def agree(original: list[str], reverse: list[str]) -> list[str]:
    """Withhold only the slots on which two complete, independently decoded answers differ."""
    return [first if first == other else "-" for first, other in zip(original, reverse, strict=True)]


def attach(row: dict, prediction: dict) -> dict:
    """Apply the same four-slot estimator after inference, including to the simple controls."""
    if set(prediction) != {"id", *MODELS} or prediction["id"] != row["id"]:
        raise ValueError(f"Missing, mismatched or reordered prediction for {row['id']}")
    answers = {"abstain": ["-"] * 4}
    for model in MODELS:
        original, reverse, average = [s.split() for s in prediction[model]]
        answers[f"{model}_single"] = original
        answers[f"{model}_reverse"] = reverse
        answers[f"{model}_agreement"] = agree(original, reverse)
        answers[f"{model}_average"] = average
    return record(row, **answers)


def _events(rows: list[dict], method: str) -> dict:
    """A returned value is unsupported only if the corresponding reference was unavailable."""
    by_quantity = science_counts(rows, method)
    fields = ("missing", "unsupported", "available", "missed", "wrong", "recovered")
    breakdown = {key: {k: v[k] for k in fields} for key, v in by_quantity.items()}
    combined = {k: sum(q[k] for q in breakdown.values()) for k in fields}
    count = combined["recovered"] + combined["wrong"] + combined["unsupported"]
    return {
        **combined,
        "returned": count,
        "coverage": count / (2 * len(rows)),
        "by_quantity": breakdown,
    }


def _method(rows: list[dict], method: str) -> dict:
    counts = _events(rows, method)
    scores = metrics(rows, method)
    n = len(rows)
    return {
        "correct_pairs": round(scores["pair"] * (n // 2)),
        "correct_rows": round(scores["exact"] * n),
        "correct_choices": round(scores["choice"] * (4 * n)),
        **counts,
    }


def _disagreements(rows: list[dict], model: str) -> dict:
    gaps = [
        sum(a != b for a, b in zip(row[f"{model}_single"]["ids"], row[f"{model}_reverse"]["ids"], strict=True))
        for row in rows
    ]
    return {"rows": sum(x > 0 for x in gaps), "slots": sum(gaps)}


def describe(rows: list[dict]) -> dict:
    return {
        "pairs": len(rows) // 2,
        "slots": 4 * len(rows),
        "scores": {name: _method(rows, name) for name in METHODS},
        "order_disagreements": {name: _disagreements(rows, name) for name in MODELS},
    }


def difference(pair: tuple[dict, dict]) -> tuple[int, int, int, int]:
    """Give each matched pair a single contribution to all four registered differences."""
    left, right = pair
    if left["pair"] != right["pair"] or left["id"] == right["id"]:
        raise ValueError("Both records of the same pair are required")
    a = _method([left, right], "tuned_single")
    b = _method([left, right], "tuned_agreement")
    avoided = a["unsupported"] - b["unsupported"]
    lost = a["recovered"] - b["recovered"]
    if min(avoided, lost, a["wrong"] - b["wrong"], b["missed"] - a["missed"]) < 0:
        raise ValueError("The agreement rule may only withhold evidence")
    return avoided, lost, avoided - lost, b["correct_pairs"] - a["correct_pairs"]


def tradeoff(strata: list[list[dict]]) -> dict:
    """Bootstrap matched pairs within each source. Preserve counts and ties in every replicate."""
    data = [[difference(pair) for pair in batched(rows, 2)] for rows in strata]
    if not data or not all(data):
        raise ValueError("Every stratum needs at least one pair")
    names = ("unsupported_avoided", "recoveries_lost", "net", "pair_change")
    values = [row for group in data for row in group]
    totals = [sum(column) for column in zip(*values, strict=True)]
    rng = Random(SEED)
    samples = [[] for _ in names]
    for _ in range(REPLICATES):
        draw = [r for group in data for r in rng.choices(group, k=len(group))]
        for series, column in zip(samples, zip(*draw, strict=True), strict=True):
            series.append(sum(column))
    intervals = {}
    for key, draws in zip(names, samples, strict=True):
        draws.sort()
        intervals[key] = [draws[249], draws[9749]]
    pairs = Counter(v[-1] for v in values)
    return {
        **dict(zip(names, totals, strict=True)),
        "lost_per_avoided": totals[1] / totals[0] if totals[0] else None,
        "pair_wins": pairs[1],
        "pair_losses": pairs[-1],
        "pair_ties": pairs[0],
        "bootstrap_95": intervals,
        "seed": SEED,
        "replicates": REPLICATES,
        "stratum_sizes": [len(group) for group in data],
    }


def subsets(rows: list[dict]) -> dict:
    """Separate replacement from abstention based only on the two reference decisions."""
    classes = {"abstention": [], "replacement": []}
    for a, b in batched(rows, 2):
        changed = [(x, y) for x, y in zip(a["answer"], b["answer"], strict=True) if x != y]
        if len(changed) != 1:
            raise ValueError("Expected one changed reference slot")
        group = "abstention" if "-" in changed[0] else "replacement"
        classes[group].extend((a, b))
    return {name: describe(group) for name, group in classes.items() if group}


def summarize(cohorts: dict[str, list[dict]], outputs: list[dict]) -> dict:
    """Score only after all four models have answered the identical prompts."""
    if list(cohorts) != ["north", "south", "control"] or len(outputs) != sum(map(len, cohorts.values())):
        raise ValueError("Expected all three registered cohorts and every prediction")
    scored = {}
    predictions = iter(outputs)
    for name, rows in cohorts.items():
        scored[name] = [attach(row, next(predictions)) for row in rows]
    north, south, control = scored.values()
    authored = north + south
    return {
        "authored": {
            **describe(authored),
            "tradeoff": tradeoff([north, south]),
            "north": describe(north),
            "south": describe(south),
            "subsets": subsets(authored),
        },
        "control": {**describe(control), "tradeoff": tradeoff([control]), "subsets": subsets(control)},
    }
