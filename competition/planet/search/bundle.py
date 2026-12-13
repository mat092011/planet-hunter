"""Assemble the private Hub review material from an allowlist of recorded measurements."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from competition.planet.search import scout_text

HERE = Path(__file__).parent
FILES = ("adapter_config.json", "adapter_model.safetensors", "training_provenance.json")
MODELS = {
    "forecast/e3s3217": (".", "3d53a855a68e4ab2737cc8200ff71636a17772586a01cc7858b94866b6d0bb6d"),
    "scout2/e1s3217": ("scout/e1s3217", "75c7e83e414f7e966d890b47c1c36337df4607d26ba0c0f143eb18094c13d071"),
    "scout2/e3s3217": ("scout/e3s3217", "1a09a4e0c3ab32315df3a8f237e4e7cd49126066155727a55eb13725ef69d729"),
    "scout2/e3s5437": ("scout/e3s5437", "69a079a3e34a6a19fd23b55cd6b0a49603c9b0a07a5f57d53b2dec53186c0d72"),
    "screen/e3s3217": ("filter/e3s3217", "3dccf2d0f77302d7435ded40e24f3fddbf62b1064ab53f777c4e0bb301fda7c6"),
}
TRAINING = {
    "scout2/train": ("scout", "12efb8908bf0299a96c452c450f9a443fe0211742e3fc67b9688e915a0694822"),
    "forecast/train": ("forecast", "e2a41acb1e70f80f76e81a578d4cc33cf2023fc2cfbf3e1286e08310eb7db0bf"),
    "screen/learn": ("filter", "d455d4868e8475d294740bc7942e4d7c4508383a95f7c7f7eafbc3f0e4384c7f"),
}
TASKS = ["external", *(f"mission{n}" for n in range(1, 10))]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(dest, content):
    if dest.is_symlink():
        raise ValueError(f"Unexpected link {dest.name}")
    if dest.suffix != ".safetensors":
        # Only plain research artifacts. Fail on credentials, user directories and local file URLs.
        suspect = rb"(?i)(?:hf_[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{24,}|sk-[A-Za-z0-9_-]{20,}|file:///|[a-z]:[\\/]+Users[\\/]|Bearer [A-Za-z0-9.]{16,}|credit-coupon=)"
        if re.search(suspect, content):
            raise ValueError(f"Review {dest.name} before release")
        if dest.suffix == ".json":
            json.loads(content)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)


def copy(src, dest):
    if src.is_symlink() or not src.is_file():
        raise ValueError(f"Unexpected source {src}")
    write(dest, src.read_bytes())


def model(root, out):
    copy(HERE / "cards/model.md", out / "README.md")
    for folder, (name, digest) in MODELS.items():
        path = root / folder
        if sha((path / FILES[1]).read_bytes()) != digest:
            raise ValueError(f"Wrong adapter for {folder}")
        for f in FILES:
            copy(path / f, out / name / f)
        copy(path / "trainer_state.json", out / name / "trainer_state.json")


def messages(root, out):
    for stem, (name, digest) in TRAINING.items():
        rows = json.loads((root / (stem + ".json")).read_bytes())
        payload = []
        for r in rows:
            text = scout_text.prompt(r["vector"], forecast=name == "forecast", screen=name == "filter")
            msgs = [{"role": "user", "content": text}, {"role": "assistant", "content": r["label"]}]
            payload.append(json.dumps({"messages": msgs}, allow_nan=False) + "\n")
        content = "".join(payload).encode()
        if sha(content) != digest:
            raise ValueError(f"Supervised examples differ for {name}")
        write(out / "messages" / (name + ".jsonl"), content)


def release_inputs(root, out):
    """Provide anonymous feature matrices alongside the measured outcomes, never inside the prompts."""
    copy(HERE / "cards/dataset.md", out / "README.md")
    messages(root, out)
    sources = {
        "scout2": [
            "roster.json",
            "observed.jsonl",
            "train.json",
            "dev.json",
            "test.json",
            "test.raw.json",
            "test.metrics.json",
            "test.vectors.json",
            "dev.vectors.json",
            "dev.raw.json",
            "dev.metrics.json",
        ],
        "forecast": [
            "train.json",
            "internal.json",
            "pool.json",
            "training.lock.json",
            "uncertainty.json",
            "internal.vectors.json",
            "internal.raw.json",
            "internal.outcomes.json",
        ],
        "screen": [
            "learn.json",
            "learn.source.json",
            "train.json",
            "train.jobs.json",
            "train-0-6000.jsonl",
            "validation.json",
            "validation.jobs.json",
            "validation-0-2000.jsonl",
            "archive.json",
            "archive.jobs.json",
            "archive-0-1271.jsonl",
            "archive.raw.json",
            "archive.metrics.json",
            "archive.predictions.json",
            "archive.vectors.json",
            "simtest.raw.json",
            "simtest.vectors.json",
            "simtest/metrics.json",
            "simtest/source.json",
            "simtest/predictions.json",
        ],
        "display/reader": [
            "cards.json",
            "sample.json",
            "prompts.json",
            "predictions.json",
            "metrics.json",
            "field_reader.lock.json",
        ],
        "blind": ["cards.json", "photometry.json", "prompts.json", "predictions.json", "summary.json", "locked.json"],
        "kepler": ["labels.json"],
        "additional": ["results.json", "metrics.json", "additional.lock.json", "predictions.json", "reserve.jsonl"],
    }
    preview = []
    for key in TASKS:
        for ext in (".json", ".raw.json", ".vectors.json", ".ranked.json", ".outcomes.json", ".lock.json"):
            sources["forecast"].append(key + ext)
        for r in json.loads((root / "forecast" / f"{key}.outcomes.json").read_bytes())["rows"]:
            preview.append(
                {
                    "cohort": key,
                    "tic": r["tic"],
                    "outcome": r["repeat"],
                    **{"rank_" + ("forecast" if k == "e3s3217" else k): v for k, v in r["ranks"].items()},
                }
            )
    write(out / "surveys.jsonl", "".join(json.dumps(r, sort_keys=True) + "\n" for r in preview).encode())
    for directory, files in sources.items():
        for f in files:
            copy(root / directory / f, out / directory / f)


def space(root, out):
    """Include just the viewer assets, its data and the preserved study."""
    assets = HERE / "site"
    original = {
        "index.html",
        "demo.js",
        "distance.css",
        "distance.html",
        "distance.js",
        "order.css",
        "order.html",
        "order.js",
        "results.js",
        "study.js",
        "style.css",
    }
    for file in sorted(assets.glob("*")):
        if file.suffix in (".html", ".js", ".css", ".svg"):
            if (root / "site" / file.name).read_bytes() != file.read_bytes():
                raise ValueError(f"Stale viewer asset {file.name}")
            copy(file, out / file.name)
    copy(root / "site/observations.js", out / "observations.js")
    for name in sorted(original):
        source = root / "site/original" / name
        if b"halo-private" in source.read_bytes():
            raise ValueError("Check staging links")
        copy(source, out / "original" / name)
    copy(HERE / "cards/space.md", out / "README.md")


def finish(folder):
    files = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            files[path.relative_to(folder).as_posix()] = sha(path.read_bytes())
    write(folder / "SHA256SUMS", "".join(f"{h}  {k}\n" for k, h in files.items()).encode())
    sys.stdout.write(f"{len(files)} verified source files in {folder.name}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("kind", choices=("model", "dataset", "space"))
    args = p.parse_args()
    if args.out.exists():
        raise FileExistsError("Use a new empty destination")
    {"model": model, "dataset": release_inputs, "space": space}[args.kind](args.root, args.out)
    finish(args.out)
