"""Check the scoring boundary, the development tie breakers, and the cost of unsupported estimates."""

from itertools import batched

import pytest

from competition.planet.evidence import choices, question, reverse_log
from competition.planet.scoring import paired_interval, record
from competition.planet.study.evaluate import visible
from competition.planet.study.logbook import CANDIDATES, log_pairs, training_size
from competition.planet.study.science import robustness, science_counts, select, study_summary

pytestmark = pytest.mark.cpu


def test_order_probes_preserve_values_and_keep_labels_out_of_prompts():
    for row in log_pairs("dev", 83, 40):
        assert question(visible(row)) == question(row)
        assert set(visible(row)) == {"notes", "target"}
        assert all(set(n) == {"id", "kind", "text"} for n in visible(row)["notes"])
        altered = reverse_log(row)
        assert reverse_log(altered) == row
        for forward, reverse in zip(choices(row), choices(altered), strict=True):
            assert forward[:-1] == reverse[:-1][::-1]
            assert forward[-1] == reverse[-1] == "-"


def test_reversal_requires_all_sides_and_exact_ids():
    a, b = log_pairs("dev", 9, 40)[:2]
    first = [record(r, base=a["answer"], tuned=r["answer"]) for r in (a, b)]
    other = [record(reverse_log(r), base=a["answer"], tuned=a["answer"]) for r in (a, b)]
    assert robustness(first, other, "tuned") == {
        "correct_pairs": 1,
        "reversed_pairs": 0,
        "changed_rows": 1,
        "stable_pairs": 0,
    }
    assert robustness(first, other, "base")["stable_pairs"] == 0
    assert paired_interval(first, "tuned", "base")["wins"] == 1
    assert paired_interval(first, "base", "tuned")["losses"] == 1
    with pytest.raises(ValueError, match="only in order"):
        robustness(first, other[::-1], "tuned")
    with pytest.raises(ValueError, match="two different"):
        robustness(first[:1], other[:1], "base")


def test_method_names_cannot_overwrite_a_pair_id():
    rows = log_pairs("dev", 84, 40)
    with pytest.raises(ValueError, match="distinct from record fields"):
        record(rows[0], pair=rows[0]["answer"])
    methods = ["base", "legacy", *CANDIDATES]
    original = [record(r, **dict.fromkeys(methods, r["answer"])) for r in rows]
    reverse = [record(reverse_log(r), **dict.fromkeys(methods, r["answer"])) for r in rows]
    assert [r["pair"] for r in original] == [r["pair"] for r in rows]
    summary = study_summary(original, reverse, methods)
    assert all(summary["robustness"][m]["stable_pairs"] == 40 for m in methods)
    assert summary["direct"]["pairs"] == summary["linked"]["pairs"] == 20


def test_recovery_distinguishes_wrong_values_from_false_positives():
    source = log_pairs("dev", 41, 120)
    picks = [
        record(
            r,
            tuned=r["answer"],
            none=["-"] * 4,
            first=[options[0] for options in choices(r)],
            flip=y["answer"] if r is x else x["answer"],
        )
        for x, y in batched(source, 2)
        for r in (x, y)
    ]
    for key in ("mass", "radius"):
        perfect = science_counts(picks, "tuned")[key]
        abstain = science_counts(picks, "none")[key]
        guess = science_counts(picks, "first")[key]
        flip = science_counts(picks, "flip")[key]
        assert perfect["missing"] + perfect["available"] == len(source)
        assert perfect["recovered"] == perfect["available"] > 0
        assert perfect["false_alarms"] == perfect["missed_alarms"] == 0
        assert abstain["missed"] == perfect["available"]
        assert abstain["missed_alarms"] == perfect["inconsistent"] > 0
        assert guess["unsupported"] == perfect["missing"] > 0
        assert flip["wrong"] > 0
        assert flip["missed"] + flip["wrong"] + flip["recovered"] == perfect["available"]


def test_rank_uses_only_registered_metrics_and_tie_breaks():
    robust = {name: {"stable_pairs": 58, "correct_pairs": 60} for name in CANDIDATES}
    scores = {name: {"unsupported": 12} for name in CANDIDATES}
    report = {
        "split": "dev",
        "survey": {"robustness": robust, "scores": scores},
        "training_rows": {k: training_size(k) for k in CANDIDATES},
    }
    assert select(report) == "single"
    robust["single"]["correct_pairs"] -= 1
    assert select(report) == "paired"
    scores["double"]["unsupported"] -= 1
    assert select(report) == "double"
    robust["single"]["stable_pairs"] += 1
    assert select(report) == "single"
    with pytest.raises(ValueError, match="development data"):
        select(dict(report, split="test"))
