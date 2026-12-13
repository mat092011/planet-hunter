"""Score decisions, scientific conclusions, and both sides of each intervention."""

from collections import Counter, defaultdict
from itertools import batched
from random import Random
from statistics import mean

from competition.planet.evidence import baseline, estimate

SEEDS = (1907, 2273, 3121)
PAIRS = 60


def record(row: dict, **predictions: list[str]) -> dict:
    """Attach the rule and any measured predictions after inference."""
    collision = predictions.keys() & (row.keys() | {"truth", "rule"})
    if collision:
        raise ValueError(f"Prediction names must be distinct from record fields: {sorted(collision)}")
    return dict(
        row,
        truth=estimate(row, row["answer"]),
        rule=estimate(row, baseline(row)),
        **{key: estimate(row, ids) for key, ids in predictions.items()},
    )


def metrics(rows: list[dict], method: str) -> dict:
    """Pair success requires all eight choices to be correct, including abstentions."""
    decisions = 0
    exact = 0
    flags = 0
    correct_pairs = 0
    unknown = 0
    unsupported = 0
    informative = 0
    recovered = 0
    for first, second in batched(rows, 2):
        if first["pair"] != second["pair"] or first["id"] == second["id"]:
            raise ValueError("Pairs must be contiguous and complete")
        success = True
        for row in (first, second):
            ids = row[method]["ids"]
            decisions += sum(a == b for a, b in zip(row["answer"], ids, strict=True))
            exact += ids == row["answer"]
            success &= ids == row["answer"]
            truth, actual = row["truth"]["result"], row[method]["result"]
            flags += all(value["flag"] == actual[k]["flag"] for k, value in truth.items())
            for key, value in truth.items():
                if value["value"] is None:
                    unknown += 1
                    unsupported += actual[key]["value"] is not None
                else:
                    informative += 1
                    recovered += actual[key] == value
        correct_pairs += success
    return {
        "pair": correct_pairs * 2 / len(rows),
        "exact": exact / len(rows),
        "choice": decisions / (4 * len(rows)),
        "flags": flags / len(rows),
        "unsupported": unsupported,
        "unknown": unknown,
        "recovered": recovered,
        "informative": informative,
    }


def paired_interval(rows: list[dict], method: str, reference: str) -> dict:
    """Resample whole matched pairs at fixed weights, including ties and losses."""
    gains = []
    for a, b in batched(rows, 2):
        tuned = all(r["answer"] == r[method]["ids"] for r in (a, b))
        base = all(r["answer"] == r[reference]["ids"] for r in (a, b))
        gains.append(int(tuned) - int(base))
    rng = Random(606)
    draws = sorted(mean(rng.choices(gains, k=len(gains))) for _ in range(4000))
    counts = Counter(gains)
    return {
        "gain": mean(gains),
        "wins": counts[1],
        "losses": counts[-1],
        "ties": counts[0],
        "bootstrap_95": [draws[99], draws[3899]],
    }


def summarize(rows: list[dict], methods: list[str] | None = None) -> dict:
    """Report each stratum, never pool the independently authored challenge with the main survey."""
    if methods is None:
        methods = [key for key in ("base", "tuned", "rule") if key in rows[0]]
    groups = defaultdict(list)
    for row in rows:
        groups[row["scenario"]].append(row)
    summary = {
        "pairs": len(rows) // 2,
        "scores": {name: metrics(rows, name) for name in methods},
        "by_scenario": {key: {name: metrics(group, name) for name in methods} for key, group in groups.items()},
    }
    if "tuned" in methods and "base" in methods:
        summary["paired"] = paired_interval(rows, "tuned", "base")
    return summary
