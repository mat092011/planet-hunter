"""Order averaging preserves the offered options and combines corresponding records only."""

import pytest
import torch

from competition.planet.evidence import reverse_log
from competition.planet.inference import EvidenceMenu, OrderAverage
from competition.planet.study.audit import disjointness
from competition.planet.study.logbook import log_pairs

pytestmark = pytest.mark.cpu


class Letters:
    def encode(self, piece, *, add_special_tokens):
        assert not add_special_tokens
        return [ord(piece.strip())]


def test_gate_rejects_high_unavailable_ids_after_averaging():
    row = {
        "notes": [
            {"id": a, "kind": k} for a, k in zip("ABCDE", ("host", "host", "period", "depth", "rv"), strict=True)
        ]
    }
    menu = EvidenceMenu([row, reverse_log(row)], Letters(), 1, "cpu")
    scores = torch.zeros((2, 128))
    scores[0, ord("A")] = 8
    scores[1, ord("B")] = 10
    scores[:, ord("C")] = 80
    ids = torch.ones((2, 1))
    assert menu(ids, scores).argmax(1).tolist() == [ord("A"), ord("B")]
    voted = OrderAverage()(ids, scores)
    assert voted[:, ord("A")].tolist() == [4, 4]
    assert voted[:, ord("B")].tolist() == [5, 5]
    assert menu(ids, voted).argmax(1).tolist() == [ord("B"), ord("B")]
    assert torch.equal(voted, OrderAverage()(ids, scores.flip(0)))


def test_order_pairs_preserve_correspondence_and_require_both_views():
    scores = torch.tensor([[2.0], [100.0], [4.0], [200.0]])
    assert OrderAverage()(None, scores).flatten().tolist() == [3, 150, 3, 150]
    with pytest.raises(ValueError, match="equal batch"):
        OrderAverage()(None, scores[:3])


def test_split_audit_ignores_labels_and_catches_reused_measurements():
    train = log_pairs("train", 1, 40)
    dev = log_pairs("dev", 2, 40)
    summary = disjointness({"train": train, "dev": dev})
    assert summary["train"]["unique_systems"] == 40
    assert summary["dev"]["unique_prompts"] == 80
    for original, copy in zip(train[:2], dev[:2], strict=True):
        copy["notes"] = [dict(n, text=n["text"] + " New wording.") for n in original["notes"][::-1]]
    with pytest.raises(ValueError, match="measurement set"):
        disjointness({"train": train, "dev": dev})
