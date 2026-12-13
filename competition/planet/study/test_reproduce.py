"""Check the published paths and recipe with offline fixtures."""

import hashlib
from pathlib import Path

import pytest
import yaml

from competition.planet.study import reproduce
from competition.planet.study.logbook import TRAIN_SEED, log_pairs
from competition.planet.train import prepare_rows

pytestmark = pytest.mark.cpu


def test_recipe_matches_halo_launch(tmp_path):
    recipe = prepare_rows(tmp_path, log_pairs("dev", 97, 40), TRAIN_SEED)
    recorded = yaml.safe_load(Path(__file__).with_name("recipe.yaml").read_text())
    actual = yaml.safe_load(recipe.read_text())
    assert recorded["dataset"] == [Path(actual["dataset"][0]).name]
    assert recorded["output_dir"] == Path(actual["output_dir"]).name
    assert actual == {**recorded, "dataset": [str(tmp_path / "train.jsonl")], "output_dir": str(tmp_path / "output")}


@pytest.mark.parametrize(("name", "subfolder"), [("legacy", "previous"), ("tuned", ""), ("repeat", "repeat")])
def test_one_snapshot_per_adapter(name, subfolder, tmp_path, monkeypatch):
    commit = "b" * 40
    folder = tmp_path / subfolder
    folder.mkdir(exist_ok=True)
    hashes = {}
    for filename in reproduce.SHA256:
        payload = (name + filename).encode()
        (folder / filename).write_bytes(payload)
        hashes[filename] = hashlib.sha256(payload).hexdigest()

    def resolve(repo_id, filename, revision, token):
        assert repo_id == reproduce.MODEL and revision == commit and token is False
        return tmp_path / filename

    monkeypatch.setattr(reproduce, "hf_hub_download", resolve)
    with pytest.raises(ValueError, match="pinned revision"):
        reproduce.snapshot(name, "main", hashes)
    with pytest.raises(ValueError, match="both files"):
        reproduce.snapshot(name, commit, {})
    assert reproduce.snapshot(name, commit, hashes) == folder
    (folder / "adapter_config.json").write_bytes(b"edited")
    with pytest.raises(ValueError, match="digest"):
        reproduce.snapshot(name, commit, hashes)
