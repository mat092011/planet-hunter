"""Check the replay projection with generated unit-test responses only."""

import json

import pytest

from competition.planet.evidence import question
from competition.planet.study.distance.inputs import authored
from competition.planet.study.distance.space import _sign, cases, instruction, platform_text, render
from competition.planet.study.distance.test_inputs import fixtures
from competition.planet.study.distance.test_measure import fake_output
from competition.planet.study.logbook import log_pairs

pytestmark = pytest.mark.cpu


def test_effect_on_static_page_rounds_half_tenths_like_the_interactive_text():
    assert _sign(4 / 64) == "+6.3"
    assert _sign(-4 / 64) == "−6.3"
    assert _sign(0.0) == "0.0"


def test_platform_note_keeps_tenths_of_seconds():
    runs = [{"optimizer_steps": 960, "examples": 15360, "reported_train_runtime": 30.1}] * 4
    assert "120.4 trainer seconds" in platform_text(runs)
    with pytest.raises(ValueError, match="training records"):
        platform_text(runs[:3])


def test_replay_preserves_both_versions_and_annotations():
    items = fixtures()
    facts = {item["target"]: item["facts"] for item in items}
    rows = authored("lumen", items)
    outputs = [fake_output("lumen", row) for row in rows]
    packed = cases({"lumen": rows}, outputs, facts)
    assert len(packed) == 16
    for case in packed:
        assert case["source"] == "lumen"
        assert case["group"] == "authored"
        for side, log in enumerate(case["sides"]):
            raw = rows[log["idx"]]
            assert raw["id"] == f"{case['id']}-{side}"
            assert log["fact"] == facts[case["target"]][side]
            assert log["truth"] == " ".join(raw["answer"])
            assert log["values"]["- - - -"] == [None, None]
            assert instruction().format(target=case["target"]) == question(raw).split("\n\n")[0]
            for note, shown in zip(raw["notes"], case["notes"], strict=True):
                assert note["id"] == shown[0]
                assert note["text"] == shown[3 if side and len(shown) == 4 else 2]
    with pytest.raises(ValueError, match="Unmatched"):
        cases({"lumen": rows}, outputs + outputs[:1], facts)


def test_survey_revisions_update_both_notes():
    rows = log_pairs("train", 338172, 40)
    outputs = [fake_output("survey", r) for r in rows]
    packed = cases({"survey": rows}, outputs, {})
    assert len(packed) == 40
    for pair in packed:
        edited = sum(len(n) == 4 for n in pair["notes"])
        assert edited == (2 if pair["event"] == "revision" else 1)


def test_render_keeps_raw_lines_and_escapes_all_notes():
    effect = {"mean_rate_difference": -0.125, "bootstrap_95": [-0.25, 0.0]}
    report = {
        "dataset_revision": "a" * 40,
        "new_revision": "b" * 40,
        "authored": {"contrasts": {"distant_minus_same": effect}},
    }
    data = {"report": report, "note": "</script>"}
    raw = json.dumps({"id": "test", "base": ["- - - -", "- - - -"]}) + "\n"
    page = render(data, "https://example.test/planet", raw, "Example <probe>")
    assert "−12.5" in page and "−25.0 to 0.0" in page
    assert "Example &lt;probe&gt;" in page
    assert "@" * 2 not in page
    script = page.split('id="observations-data" type="application/json">')[1].split("</script>", 1)[0]
    assert raw in page and json.loads(script) == data
    assert "\\u003c/script>" in page
    with pytest.raises(ValueError, match="unsafe raw"):
        render(data, "https://example.test/planet", "</script>", "")
