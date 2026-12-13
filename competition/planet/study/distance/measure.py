"""Score all eight model choices per pair and resample matched systems at fixed weights."""

from collections import Counter
from itertools import batched
from random import Random

from competition.planet.evidence import reverse_log
from competition.planet.scoring import record
from competition.planet.study.distance.corpus import ARMS, EVENTS, SEEDS
from competition.planet.study.distance.inputs import AUTHORS, COHORTS
from competition.planet.study.extension.measure import _method
from competition.planet.study.science import robustness

MODELS = ("base", "legacy", "tuned", "repeat", *ARMS)
METHODS = (*MODELS, "rule", "abstain")
SEED = 632041
DRAWS = 10_000


def attach(name: str, row: dict, output: dict) -> tuple[dict, dict]:
    """The log ID repeats across the two matched views. Require its group as well."""
    if set(output) != {"group", "id", *MODELS} or output["group"] != name or output["id"] != row["id"]:
        raise ValueError(f"Missing, mismatched or reordered prediction for {name} {row['id']}")
    direct = {"abstain": ["-"] * 4}
    reverse = {"abstain": ["-"] * 4}
    for model in MODELS:
        first, second = output[model]
        direct[model], reverse[model] = first.split(), second.split()
    return record(row, **direct), record(reverse_log(row), **reverse)


def describe(groups: list[tuple[dict, dict]]) -> dict:
    direct, reverse = map(list, zip(*groups, strict=True))
    return {
        "pairs": len(direct) // 2,
        "slots": 4 * len(direct),
        "scores": {name: _method(direct, name) for name in METHODS},
        "robustness": {name: robustness(direct, reverse, name) for name in METHODS},
    }


def counts(rows: list[dict]) -> dict:
    """Breakdowns use only the original order, with the same strict all-eight criterion."""
    return {"pairs": len(rows) // 2, **{name: _method(rows, name)["correct_pairs"] for name in METHODS}}


def differences(pair: tuple[dict, dict]) -> tuple[int, int, int, int]:
    """Return one matched contrast per seed, never two independent observations."""
    left, right = pair
    if left["pair"] != right["pair"] or left["id"] == right["id"]:
        raise ValueError("Both logs of one system are required")

    def solved(model):
        return int(all(row["answer"] == row[model]["ids"] for row in pair))

    near = [solved(f"same_{seed}") for seed in SEEDS]
    far = [solved(f"distant_{seed}") for seed in SEEDS]
    old = [solved("tuned"), solved("repeat")]
    return far[0] - near[0], far[1] - near[1], far[0] - old[0], far[1] - old[1]


def paired(data: list[list[tuple]]) -> dict:
    """Resample all four contrasts together, preserving the number of systems per source."""
    if not data or not all(data):
        raise ValueError("Each stratum must contribute pairs")
    rows = [v for group in data for v in group]
    n = len(rows)
    names = ("distant_minus_same", "distant_minus_varied")
    samples = [[] for _ in names]
    rng = Random(SEED)
    for _ in range(DRAWS):
        draw = [r for group in data for r in rng.choices(group, k=len(group))]
        totals = [sum(column) for column in zip(*draw, strict=True)]
        for sample, (a, b) in zip(samples, batched(totals, 2), strict=True):
            sample.append((a + b) / (2 * n))
    report = {"seed": SEED, "replicates": DRAWS, "stratum_sizes": [len(group) for group in data]}
    columns = zip(*rows, strict=True)
    for name, draws, contrasts in zip(names, samples, batched(columns, 2), strict=True):
        draws.sort()
        by_seed = {}
        for seed, contrast in zip(SEEDS, contrasts, strict=True):
            histogram = Counter(contrast)
            by_seed[str(seed)] = {
                "rate_difference": sum(contrast) / n,
                "pair_differences": {str(k): histogram[k] for k in sorted(histogram)},
            }
        report[name] = {
            "by_seed": by_seed,
            "mean_rate_difference": sum(map(sum, contrasts)) / (2 * n),
            "bootstrap_95": [draws[249], draws[9749]],
        }
    return report


def interaction(same: list[dict], distant: list[dict]) -> list[tuple]:
    """Moving the cue in the test log changes the training contrast by this amount."""
    output = []
    for near, far in zip(batched(same, 2), batched(distant, 2), strict=True):
        for a, b in zip(near, far, strict=True):
            if a["id"] != b["id"] or a["answer"] != b["answer"]:
                raise ValueError("Unmatched systems across test placements")
        output.append(tuple(y - x for x, y in zip(differences(near), differences(far), strict=True)))
    return output


def summarize(groups: dict[str, list[dict]], outputs: list[dict]) -> dict:
    """Score only after all eight models have made all their predictions."""
    if tuple(groups) != COHORTS or len(outputs) != sum(map(len, groups.values())):
        raise ValueError("Expected complete predictions for all seven groups")
    it = iter(outputs)
    results = {name: [attach(name, r, next(it)) for r in rows] for name, rows in groups.items()}
    direct = {name: [r for r, _ in rows] for name, rows in results.items()}
    diffs = {k: [differences(pair) for pair in batched(v, 2)] for k, v in direct.items()}
    authors = [record for a in AUTHORS for record in results[a]]
    report = {
        "authored": {
            **describe(authors),
            "contrasts": paired([diffs[a] for a in AUTHORS]),
            "by_author": {a: counts(direct[a]) for a in AUTHORS},
            "by_event": {e: counts([r for r, _ in authors if r["scenario"] == e]) for e in EVENTS},
        },
        "interaction": paired([interaction(direct["same"], direct["distant"])]),
    }
    for key in ("same", "distant", "survey"):
        report[key] = {**describe(results[key]), "contrasts": paired([diffs[key]])}
    return report
