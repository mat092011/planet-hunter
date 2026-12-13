"""Use tiny local fixtures to check input validation, evidence withholding and resampling."""

import json

import pytest

from competition.planet.evidence import choices, question, reverse_log
from competition.planet.study.evaluate import visible
from competition.planet.study.extension import audit, evaluate
from competition.planet.study.extension.audit import file_hashes, fingerprint
from competition.planet.study.extension.logs import CONTROL_SEED, pair
from competition.planet.study.extension.measure import MODELS, agree, attach, describe, difference, tradeoff

pytestmark = pytest.mark.cpu


def _example():
    return {
        "target": "Example",
        "notes": [
            ["host", [1.01, 0.02, 0.98, 0.02], "Adopted star {x}"],
            ["period", [8.015, 0.006, "d"], "Keep the period {x} for {t}"],
            ["depth", [1470, 20, "ppm"], "Approved depth {x}"],
            ["rv", [5.1, 0.7, "m/s"], "Signed amplitude {x}"],
            ["period", [8.1, 0.12, "d"], "Retired period {x}"],
        ],
        "edit": [2, "Remove the period {x} from consideration"],
        "a": [1, 2, 3, 4],
        "b": [1, 0, 3, 4],
    }


def _output(row, original, reverse):
    return {"id": row["id"], **{model: [" ".join(x) for x in (original, reverse, original)] for model in MODELS}}


def test_only_the_text_of_one_entry_changes():
    a, b = pair(_example())
    assert {a["id"], b["id"]} == {"Example-0", "Example-1"}
    assert a["answer"][1] != b["answer"][1]
    assert [i for i in range(5) if a["notes"][i] != b["notes"][i]] == [1]
    for x, y in zip(a["notes"], b["notes"], strict=True):
        for key in ("id", "kind", "data"):
            assert x[key] == y[key]
    assert question(a) == question(visible(a))
    assert set(visible(a)) == {"notes", "target"}
    assert all(set(note) == {"text", "id", "kind"} for note in visible(a)["notes"])
    assert fingerprint([a, b]) != fingerprint([b, a])
    assert fingerprint([a, b]) != fingerprint([{**a, "answer": b["answer"]}, b])


@pytest.mark.parametrize(
    "change",
    [
        {"b": [0, 0, 3, 4]},
        {"a": [1, 1, 3, 4]},
        {"a": [1, 2, 3, -1]},
        {"a": [1, 2, 3, True]},
        {"edit": [0, "No such note {x}"]},
        {"edit": [1, "Missing reading"]},
        {"edit": [3, "Unknown name {h} beside {x}"]},
        {"edit": [2, "Keep the period {x} for {t}"]},
    ],
)
def test_invalid_annotations(change):
    with pytest.raises(ValueError):
        pair({**_example(), **change})


@pytest.mark.parametrize("data", [[0, 1, "d"], [8, 8, "h"], [float("inf"), 1, "d"], [9, 0.1, "m/s"]])
def test_bad_input_units_and_uncertainties(data):
    item = _example()
    item["notes"][1][1] = data
    with pytest.raises(ValueError):
        pair(item)


def test_locked_data_checks_both_files_and_rendered_rows(tmp_path, monkeypatch):
    for subject in ("north", "south"):
        (tmp_path / f"{subject}.json").write_text("[]\n")
    freeze = {"files": file_hashes(tmp_path), "control_seed": CONTROL_SEED, "fingerprints": {}}
    (tmp_path / "inputs.json").write_text(json.dumps(freeze))
    monkeypatch.setattr(audit, "DIRECTORY", tmp_path)
    monkeypatch.setattr(audit, "cohorts", lambda path: {"fixture": pair(_example())})
    with pytest.raises(ValueError, match="Rendered"):
        audit.locked(tmp_path)
    (tmp_path / "south.json").write_text("[{}]\n")
    with pytest.raises(ValueError, match="Changed inputs"):
        audit.locked(tmp_path)


def test_pinned_input_download_uses_no_credentials(tmp_path, monkeypatch):
    seen = set()

    def fake(repo_id, filename, repo_type, revision, token):
        assert repo_id == "mat092011/planet-hunter-evidence" and repo_type == "dataset"
        assert revision == "e274dd4eeb922a1f2ba9ed4b13fc13de4f7f454e" and token is False
        seen.add(filename)
        return tmp_path / filename

    monkeypatch.setattr(audit, "hf_hub_download", fake)
    assert audit.source_path() == tmp_path / "order"
    assert seen == {"order/north.json", "order/south.json"}


def test_independent_greedy_answers_and_shared_prefix_uses_no_metadata(monkeypatch):
    prompts = [visible(row) for row in pair(_example())]
    calls = []

    def fixture(model, tokenizer, rows, batch_size, both_orders=False):
        calls.append((rows, batch_size, both_orders))
        return [[slot[0] for slot in choices(row)] for row in rows]

    monkeypatch.setattr(evaluate, "predict", fixture)
    output = evaluate.answers(None, None, prompts)
    assert calls == [(prompts + [reverse_log(r) for r in prompts], 8, False), (prompts, 4, True)]
    for direct, reverse, mean in output:
        assert direct == mean
        assert agree(direct.split(), reverse.split())[1] == "-"


def test_requiring_agreement_can_trade_a_recovery_for_an_unsupported_estimate():
    logs = pair(_example())
    full = next(r["answer"] for r in logs if "-" not in r["answer"])
    absent = next(r["answer"] for r in logs if "-" in r["answer"])
    scored = [attach(r, _output(r, full, absent)) for r in logs]
    assert difference(tuple(scored)) == (1, 1, 0, 0)
    scores = describe(scored)
    assert scores["order_disagreements"]["tuned"] == {"rows": 2, "slots": 2}
    assert scores["scores"]["tuned_single"]["recovered"] == 3
    assert scores["scores"]["tuned_agreement"]["recovered"] == 2
    assert scores["scores"]["tuned_agreement"]["by_quantity"]["radius"]["recovered"] == 2
    assert scores["scores"]["abstain"]["returned"] == 0
    assert scores["scores"]["abstain"]["missed"] == 3
    with pytest.raises(ValueError, match="prediction"):
        attach(logs[0], _output(logs[1], full, full))


def test_matched_resampling_preserves_strata_and_counts_both_host_effects():
    item = _example()
    item["b"] = [0, 2, 3, 4]
    item["edit"] = [1, "Withdrawn star {x}"]
    logs = pair(item)
    full = next(r["answer"] for r in logs if "-" not in r["answer"])
    gain = [attach(r, _output(r, full, r["answer"])) for r in logs]
    loss = [attach(r, _output(r, r["answer"], ["-"] * 4)) for r in logs]
    assert difference(tuple(gain)) == (2, 0, 2, 1)
    assert difference(tuple(loss)) == (0, 2, -2, -1)
    summary = tradeoff([gain, loss])
    assert summary["stratum_sizes"] == [1, 1]
    assert summary["lost_per_avoided"] == 1
    assert summary["pair_wins"] == summary["pair_losses"] == 1
    assert summary["bootstrap_95"] == {
        "unsupported_avoided": [2, 2],
        "recoveries_lost": [2, 2],
        "net": [0, 0],
        "pair_change": [0, 0],
    }
    assert tradeoff([loss])["lost_per_avoided"] is None
