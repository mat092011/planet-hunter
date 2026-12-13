"""Reproduce the registered pair comparison from the published GPT-OSS adapters."""

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

from huggingface_hub import hf_hub_download

from competition.planet.reproduce import SHA256
from competition.planet.study.evaluate import compare
from competition.planet.study.science import select

MODEL = "mat092011/planet-hunter-evidence"
RESULTS = Path(__file__).with_name("results")
FOLDERS = {"legacy": "previous/", "tuned": "", "repeat": "repeat/"}


def snapshot(name: str, revision: str, hashes: dict[str, str]) -> Path:
    """Resolve each adapter in exactly one pinned snapshot without using account credentials."""
    if not re.fullmatch(r"[a-f0-9]{40}", revision) or set(hashes) != SHA256.keys():
        raise ValueError(f"Expected a pinned revision and both files for {name}")
    folders = set()
    for filename, digest in hashes.items():
        relative = FOLDERS[name] + filename
        path = Path(hf_hub_download(MODEL, relative, revision=revision, token=False))
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected digest for {relative}")
        folders.add(path.parent)
    if len(folders) != 1:
        raise ValueError(f"Files for {name} landed in different directories")
    return folders.pop()


def adapters() -> dict[str, Path]:
    """Fail before inference if the winner, old adapter or repeat has changed."""
    development = json.loads((RESULTS / "selection.json").read_text())
    reference = json.loads((RESULTS / "confirmation.json").read_text())["adapters"]
    winner = select(development)
    if winner != development["winner"] or reference["tuned"] != development["adapters"][winner]:
        raise ValueError("The chosen adapter differs from the development winner")
    if reference["legacy"] != SHA256 or reference["repeat"] == reference["tuned"]:
        raise ValueError("Expected the earlier adapter and a distinct repeat")
    revision = json.loads((RESULTS / "hub.json").read_text())["model"]
    return {name: snapshot(name, revision, reference[name]) for name in FOLDERS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New directory for all predictions and scores")
    args = parser.parse_args()
    out = args.out or Path(tempfile.mkdtemp(prefix="planet-")) / "scores"
    selected = adapters()
    sys.stdout.write(f"Predictions and metrics go to {out}\n")
    sys.stdout.flush()
    compare("test", selected, out)
    observed = json.loads((out / "scores.json").read_text())
    expected = json.loads((RESULTS / "confirmation.json").read_text())
    changed = [name for name, digest in expected["predictions"].items() if observed["predictions"].get(name) != digest]
    sys.stdout.write(f"Prediction files with different bytes {changed}\n")
    for method, counts in observed["survey"]["robustness"].items():
        correct = counts["correct_pairs"]
        total = observed["survey"]["pairs"]
        sys.stdout.write(f"{method} original-order pairs solved {correct}/{total} ({correct / total:.6f})\n")


if __name__ == "__main__":
    main()
