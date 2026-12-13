"""Check option-preserving formatting and exact free decoding with synthetic fixtures only."""

import pytest

from competition.planet.study.echo import answer
from competition.planet.study.general import arc_answer, arc_prompt, compare_decisions, evidence_answer
from competition.planet.study.logbook import log_pairs

pytestmark = pytest.mark.cpu


def test_exact_line_echo_keeps_label_precedence_and_exact_format():
    row = {"choices": {"label": ["2", "B"], "text": ["two", "one"]}, "answerKey": "2"}
    assert answer(row, "2.") == (True, True)
    assert answer(row, " b ") == (False, False)
    assert answer(row, "2. two") == (None, True)
    assert answer(row, "B. one") == (None, False)
    for reply in ("two", "2. Two", "b. one", "2.  two", "2. two.", "2. two ", "2. two\n", "A. two"):
        assert answer(row, reply) == (None, None)


def test_arc_uses_digit_labels_and_original_order():
    example = {"question": "Choose two.", "choices": {"label": ["2", "B"], "text": ["two", "one"]}, "answerKey": "2"}
    assert (
        arc_prompt(example)
        == "Choose the best answer. Reply with the option label only.\n\nChoose two.\n2. two\nB. one"
    )
    assert arc_answer(example, " 2.\n") is True
    assert arc_answer(example, " b ") is False
    for invalid in ("1", "Two", "Answer 2", "2, B", ""):
        assert arc_answer(example, invalid) is None


def test_invalid_responses_are_errors():
    assert compare_decisions([True, False, None], [None, True, False]) == {
        "items": 3,
        "correct": 1,
        "invalid": 1,
        "wins": 1,
        "losses": 1,
    }
    one, two = log_pairs("dev", 76, 40)[:2]
    assert evidence_answer(one, " ".join(one["answer"])) is True
    assert evidence_answer(one, " ".join(two["answer"])) is False
    assert evidence_answer(one, "Q 2 3") is None
    assert evidence_answer(one, "1 2 3 4") is None
