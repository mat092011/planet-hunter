"""Verify the paired manipulation and reference reader on every type of decision."""

from copy import deepcopy

import pytest

from competition.planet.study.distance.checks import inspect, reader
from competition.planet.study.distance.corpus import PLACEMENTS, dense
from competition.planet.study.distance.language import TEST, TRAIN

pytestmark = pytest.mark.cpu


@pytest.mark.parametrize(("split", "language"), [("train", TRAIN), ("control", TEST)])
def test_both_placements_give_the_same_answer_from_their_text(split, language):
    same, distant = [dense(split, place, 64) for place in PLACEMENTS]
    report = inspect(same, distant, language)
    assert report["pairs"] == 64
    assert report["pairs_per_cell"] == 4
    assert report["readings_reconstructed_from_text"] == 512
    assert set(report["edits"].values()) == {16}
    with pytest.raises(ValueError, match="did not move"):
        inspect(same, same, language)
    bad = deepcopy(distant)
    bad[0]["notes"][0]["text"] += " An extra instruction."
    with pytest.raises(ValueError, match="Unmatched words"):
        inspect(same, bad, language)
    bad = deepcopy(distant)
    bad[0]["answer"][0] = "-"
    with pytest.raises(ValueError, match="Changed metadata"):
        inspect(same, bad, language)


def test_an_unknown_split_or_placement_stops():
    with pytest.raises(ValueError, match="registered"):
        dense("dev", "same")
    with pytest.raises(ValueError, match="registered"):
        dense("train", "nearby")
    with pytest.raises(ValueError, match="blocks"):
        dense("train", "same", 34)
    with pytest.raises(ValueError, match="decision cues"):
        reader(TRAIN)([])


def test_other_vocabulary_has_no_shared_phrases():
    for field in TRAIN._fields:
        assert set(getattr(TRAIN, field)).isdisjoint(getattr(TEST, field))
