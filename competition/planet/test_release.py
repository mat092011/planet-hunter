"""Checks for the fixed adapter and the unrelated task diagnostic."""

import hashlib

import pytest

from competition.planet import reproduce
from competition.planet.control_questions import examples

pytestmark = pytest.mark.cpu


def test_controls_are_unique():
    rows = list(examples())
    assert len({prompt for _, prompt, _ in rows}) == len(rows) == 100
    assert len({group for group, _, _ in rows}) == 5


def test_pinned_download_checks_files(tmp_path, monkeypatch):
    def resolve(name, filename, revision, token):
        assert name == reproduce.ADAPTER and revision == reproduce.REVISION and token is False
        return tmp_path / filename

    monkeypatch.setattr(reproduce, "hf_hub_download", resolve)
    monkeypatch.setattr(reproduce, "SHA256", {"weights": hashlib.sha256(b"example").hexdigest()})
    file = tmp_path / "weights"
    file.write_bytes(b"example")
    assert reproduce.snapshot() == tmp_path
    file.write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest"):
        reproduce.snapshot()
