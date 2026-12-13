"""Check the component counts using synthetic prediction errors."""

import pytest

from competition.planet.study.distance.diagnostic import partition

pytestmark = pytest.mark.cpu


def observation(index: int, reply: str) -> dict:
    return {"id": index, "pair": index // 2, "answer": "ABCD" if index % 2 == 0 else "EBCD", "m": {"ids": reply}}


def test_separate_ruling_and_background_errors():
    outputs = ["ABCD", "EBCD", "ABCD", "ABCD", "ABCD", "EBC-", "-BC-", "ABC-"]
    rows = [observation(i, reply) for i, reply in enumerate(outputs)]
    counts = partition(rows, "m")
    assert counts == {
        "disputed_both_correct": 2,
        "other_six_correct": 2,
        "all_eight_correct": 1,
        "disputed_same_answer": 1,
        "any_unrelated_change": 1,
    }
    with pytest.raises(ValueError, match="Both logs"):
        partition(rows[1:3], "m")
