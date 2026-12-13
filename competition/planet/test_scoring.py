"""Regression checks for scoring, prompt isolation and exact split separation."""

from itertools import batched

import pytest

from competition.planet.evidence import choices, estimate, question
from competition.planet.field_notes import field_pairs
from competition.planet.observations import build_pairs
from competition.planet.report import interventions
from competition.planet.scoring import PAIRS, SEEDS, metrics, record, summarize
from competition.planet.train import TRAIN_PAIRS, TRAIN_SEED

pytestmark = pytest.mark.cpu


def test_manual_replay_uses_the_same_estimates_for_both_sides():
    for a, b in batched(build_pairs("dev", 10, 123), 2):
        options = interventions(a)
        assert options == interventions(b)
        for row in (a, b):
            h, p, d, k = row["answer"]
            expected = estimate(row, row["answer"])["result"]
            assert options["mass"][h + p + k] == expected["mass"]
            assert options["radius"][h + d] == expected["radius"]


def test_one_correct_side_never_passes_pair():
    a, b = build_pairs("dev", 1, 44)
    assert a["answer"] != b["answer"]
    rows = [record(row, base=a["answer"], tuned=row["answer"]) for row in (a, b)]
    result = summarize(rows)
    assert result["scores"]["base"]["exact"] == 0.5
    assert result["scores"]["base"]["pair"] == 0
    assert result["scores"]["tuned"]["pair"] == result["scores"]["tuned"]["flags"] == 1
    assert result["paired"]["wins"] == 1
    assert result["paired"]["bootstrap_95"] == [1, 1]
    with pytest.raises(ValueError):
        metrics([rows[0], rows[0]], "tuned")


def test_decisions_do_not_read_claims_or_reference():
    row = build_pairs("dev", 1, 45)[0]
    control = {key: row[key] for key in ("notes", "target")}
    assert question(control) == question(row)
    assert choices(control) == choices(row)
    with pytest.raises(ValueError):
        estimate(row, ["Z9"] * 4)


def test_always_abstain_has_zero_recovery():
    a, b = build_pairs("dev", 1, 11)
    rows = [record(row, always=["-"] * 4) for row in (a, b)]
    result = metrics(rows, "always")
    assert result["recovered"] == 0
    assert result["unknown"] + result["informative"] == 4
    assert result["unsupported"] == 0


def test_id_and_value_separation():
    surveys = [
        build_pairs("train", TRAIN_PAIRS, TRAIN_SEED),
        build_pairs("dev", 30, 123),
        *[build_pairs("test", PAIRS, seed) for seed in SEEDS],
        field_pairs(),
    ]
    seen = set()
    for survey in surveys:
        for first, second in batched(survey, 2):
            assert first["target"] == second["target"]
            # Ignore all changing statuses, IDs and survey terminology.
            signature = tuple(sorted((n["kind"], *n["data"]) for n in first["notes"]))
            assert signature not in seen
            seen.add(signature)
