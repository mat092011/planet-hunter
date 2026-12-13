"""Evidence changes and scientific consequences under a controlled reversal of the observing log."""

from itertools import batched

from competition.planet.scoring import metrics, paired_interval, summarize
from competition.planet.study.logbook import CANDIDATES, DIRECT, LINKED


def robustness(original: list[dict], reversed_rows: list[dict], method: str) -> dict:
    """A stable success gets both logs right in both reading orders."""
    stable = correct = correct_reversed = flips = 0
    for pair, other in zip(batched(original, 2), batched(reversed_rows, 2), strict=True):
        if len(pair) != 2 or pair[0]["pair"] != pair[1]["pair"] or pair[0]["id"] == pair[1]["id"]:
            raise ValueError("Expected two different records of one pair")
        for a, b in zip(pair, other, strict=True):
            if a["id"] != b["id"] or a["answer"] != b["answer"] or a["notes"] != b["notes"][::-1]:
                raise ValueError("The reversed log must differ only in order")
            flips += a[method]["ids"] != b[method]["ids"]
        one = all(r["answer"] == r[method]["ids"] for r in pair)
        two = all(r["answer"] == r[method]["ids"] for r in other)
        stable += one and two
        correct += one
        correct_reversed += two
    return {
        "stable_pairs": stable,
        "correct_pairs": correct,
        "reversed_pairs": correct_reversed,
        "changed_rows": flips,
    }


def science_counts(rows: list[dict], method: str) -> dict:
    """Count missed estimates, wrong measurements and flag errors separately for mass and radius."""
    output = {}
    for key in ("mass", "radius"):
        unknown = unsupported = missed = wrong = false_alarms = missed_alarms = recoveries = inconsistent = 0
        for row in rows:
            expected = row["truth"]["result"][key]
            actual = row[method]["result"][key]
            if expected["value"] is None:
                unknown += 1
                unsupported += actual["value"] is not None
            else:
                missed += actual["value"] is None
                wrong += actual["value"] is not None and actual != expected
                recoveries += actual == expected
            inconsistent += expected["flag"] == "inconsistent"
            false_alarms += actual["flag"] == "inconsistent" and expected["flag"] != "inconsistent"
            missed_alarms += actual["flag"] != "inconsistent" and expected["flag"] == "inconsistent"
        output[key] = {
            "missing": unknown,
            "unsupported": unsupported,
            "available": len(rows) - unknown,
            "missed": missed,
            "wrong": wrong,
            "recovered": recoveries,
            "inconsistent": inconsistent,
            "false_alarms": false_alarms,
            "missed_alarms": missed_alarms,
        }
    return output


def study_summary(rows: list[dict], reverse: list[dict], methods: list[str]) -> dict:
    """Use one score per distinct pair, with the reversed outcomes as a secondary diagnostic."""
    report = summarize(rows, methods)
    if "tuned" in methods and "legacy" in methods:
        report["vs_legacy"] = paired_interval(rows, "tuned", "legacy")
    report["robustness"] = {m: robustness(rows, reverse, m) for m in methods}
    report["science"] = {m: science_counts(rows, m) for m in methods}
    for group, scenarios in (("direct", DIRECT), ("linked", LINKED)):
        subset = [r for r in rows if r["scenario"] in scenarios]
        if subset:
            report[group] = {"pairs": len(subset) // 2, "scores": {m: metrics(subset, m) for m in methods}}
    return report


def select(report: dict, candidates: tuple[str, ...] = CANDIDATES) -> str:
    """Select on development only, using the tie breakers in the registered plan."""
    if report["split"] != "dev":
        raise ValueError("Selection requires development data")
    survey = report["survey"]
    return max(
        candidates,
        key=lambda method: (
            survey["robustness"][method]["stable_pairs"],
            -survey["scores"][method]["unsupported"],
            survey["robustness"][method]["correct_pairs"],
            -report["training_rows"][method],
        ),
    )
