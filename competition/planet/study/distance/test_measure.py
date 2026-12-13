"""Verify the comparison with analytic answers and impossible pairings."""

import pytest

from competition.planet.study.distance.corpus import PLACEMENTS, dense
from competition.planet.study.distance.inputs import AUTHORS, authored
from competition.planet.study.distance.measure import MODELS, attach, differences, interaction, paired, summarize
from competition.planet.study.distance.test_inputs import fixtures

pytestmark = pytest.mark.cpu


def fake_output(name, row):
    answer, absent = " ".join(row["answer"]), "- - - -"
    model_answers = {model: [absent, absent] for model in MODELS}
    for model in ("tuned", "same_14557", "distant_14557"):
        model_answers[model] = [answer, answer]
    winner = "same_8219" if name == "same" else "distant_8219"
    model_answers[winner] = [answer, absent]
    return {"id": row["id"], "group": name, **model_answers}


def test_paired_contrasts_and_interaction():
    groups = {name: authored(name, fixtures(name)) for name in AUTHORS}
    for placement in PLACEMENTS:
        groups[placement] = dense("control", placement, 32)
    groups["survey"] = groups["lumen"][:4]
    outputs = [fake_output(k, row) for k, rows in groups.items() for row in rows]
    report = summarize(groups, outputs)
    one = report["authored"]
    assert one["pairs"] == 64
    assert one["slots"] == 512
    assert one["scores"]["tuned"]["correct_pairs"] == 64
    assert one["scores"]["tuned"]["recovered"] == 216
    assert one["scores"]["abstain"]["missed"] == 216
    assert one["robustness"]["distant_8219"]["stable_pairs"] == 0
    assert one["robustness"]["distant_14557"]["stable_pairs"] == 64
    assert all(c["pairs"] == c["tuned"] == 16 for c in one["by_event"].values())
    assert all(c["pairs"] == c["tuned"] == 16 for c in one["by_author"].values())
    assert one["contrasts"]["stratum_sizes"] == [16] * 4
    name = "distant_minus_same"
    contrast = one["contrasts"][name]
    assert contrast["by_seed"]["8219"]["pair_differences"] == {"1": 64}
    assert contrast["by_seed"]["14557"]["pair_differences"] == {"0": 64}
    assert contrast["mean_rate_difference"] == 0.5
    assert contrast["bootstrap_95"] == [0.5, 0.5]
    assert report["same"]["contrasts"][name]["bootstrap_95"] == [-0.5, -0.5]
    assert report["distant"]["contrasts"][name]["bootstrap_95"] == [0.5, 0.5]
    assert report["interaction"][name]["bootstrap_95"] == [1, 1]
    assert report["interaction"][name]["by_seed"]["8219"]["pair_differences"] == {"2": 32}
    with pytest.raises(ValueError, match="complete predictions"):
        summarize(groups, outputs[:-1])


def test_pairing_is_checked():
    a, b, c, _ = authored("lumen", fixtures())[:4]
    with pytest.raises(ValueError, match="mismatched"):
        attach("lumen", a, fake_output("survey", a))
    with pytest.raises(ValueError, match="wrong kind"):
        attach("lumen", a, {**fake_output("lumen", a), "base": ["? ? ? ?", "- - - -"]})
    with pytest.raises(ValueError, match="Both logs"):
        differences((a, c))
    with pytest.raises(ValueError, match="Unmatched"):
        interaction([a, b], [a, c])


def test_bootstrap_preserves_author_counts_and_joint_seed_outcomes():
    always = (1, 1, 1, -1)
    never = (-1, -1, -1, 1)
    report = paired([[always], [never] * 3])
    contrast = report["distant_minus_same"]
    assert contrast["mean_rate_difference"] == -0.5
    assert contrast["bootstrap_95"] == [-0.5, -0.5]
    mixed = paired([[always, never]])
    assert mixed["distant_minus_varied"]["bootstrap_95"] == [0, 0]
    assert mixed["distant_minus_same"]["bootstrap_95"] == [-1, 1]
    with pytest.raises(ValueError, match="stratum"):
        paired([[]])
