"""Exercise fresh-question export and scoring without model calls."""

import hashlib
import json

import pytest

from competition.planet.study.draw import RESERVED, export, fresh, score
from competition.planet.study.logbook import log_pairs

pytestmark = pytest.mark.cpu


def test_rejects_all_registered_seeds():
    for seed in RESERVED:
        with pytest.raises(ValueError, match="earlier experiments"):
            fresh(seed, 40)


def test_questions_hide_references_and_scoring_uses_ids(tmp_path):
    seed = 164893
    export(log_pairs("dev", seed, 40), seed, tmp_path)
    questions = [json.loads(line) for line in (tmp_path / "questions.jsonl").read_text().splitlines()]
    key = [json.loads(line) for line in (tmp_path / "key.jsonl").read_text().splitlines()]
    assert len(questions) == 80
    assert all(
        set(q) == {"id", "user"} and hashlib.sha256(q["user"].encode()).hexdigest() == q["id"] for q in questions
    )
    assert sorted(q["id"] for q in questions) == sorted(r["id"] for r in key)
    assert [q["id"] for q in questions] != [r["id"] for r in key]
    oracle = [{"id": row["id"], "reply": " ".join(row["answer"])} for row in reversed(key)]
    assert score(key, oracle)["pair_fraction"] == 1
    assert score(key, oracle[:-1])["correct_pairs"] == 39
    assert score(key, [])["missing_or_invalid"] == 80
    oracle[2]["reply"] = "There are no valid choices"
    result = score(key, oracle[:-1])
    assert result["missing_or_invalid"] == 2 and result["correct_pairs"] == 38
    with pytest.raises(ValueError, match="duplicate"):
        score(key, oracle + [oracle[0]])
    with pytest.raises(ValueError, match="Unknown"):
        score(key, [{"id": "000", "reply": "- - - -"}])
