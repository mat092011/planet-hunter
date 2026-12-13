"""Use Scout to rank physical measurements and the V2 reader to interpret observation logs."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from competition.planet.search import benchmark, historical, hosts, review, scout_eval


def encode(data):
    return json.dumps(data, allow_nan=False, separators=(",", ":")).encode()


def packet(root):
    """Offer one record per target with recurrence. No catalog class or identity enters either model."""
    records = json.loads((root / "ranked.json").read_bytes())
    properties = json.loads((root / "hosts.json").read_bytes())
    vectors = {r["tic"]: r.get("vector") for r in json.loads((root / "vectors.json").read_bytes())}
    fits = {r["tic"]: r for r in map(json.loads, (root / "physical.jsonl").read_text().splitlines())}
    bright = json.loads((root / "modulation.json").read_bytes())
    for star in records:
        if star["repeat"] in ("absent", "unavailable"):
            continue
        tic = star["tic"]
        code = hashlib.sha256(f"survey-object-{tic}".encode()).hexdigest()[:9].upper()
        host = hosts.values(properties.get(str(tic)))
        report = fits.get(tic, {})
        flags = list(star["flags"])
        if not report.get("joint"):
            flags.append("unverified local profile")
        else:
            flags.extend(report["warnings"])
        if any(metric["flag"] for metric in bright.get(str(tic), {}).values()):
            flags.append("coherent brightness variation")
        if star["repeat"] == "independent" and "joint" in report and abs(report["joint"]["shift_widths"]) > 1:
            flags.append("timing ambiguity")
        flags = list(dict.fromkeys(flags))
        vec = vectors.get(tic)
        summary = {
            "tic": tic,
            "survey": root.name,
            "code": code,
            "repeat": star["repeat"],
            "snr": star["signal"]["snr"],
            "flags": flags,
            "host": host,
            "measured": vec is not None,
        }
        # These notes are generated from the checks. They are never presented as votes from observers.
        cards = (
            review.cards(code, star["signal"], [("TIC", host), None], flags, context="TESS", revision="Follow-up")
            if host
            else []
        )
        yield summary, vec, cards


def prepare(waves, root, scout, tag):
    folder = root / tag
    if folder.exists() or (scout / f"{tag}.json").exists():
        raise FileExistsError(tag)
    seen = set()
    info, examples, deck = [], [], []
    for path in waves:
        for record, vector, cards in packet(path):
            if record["tic"] in seen:
                raise ValueError(f"Duplicate TIC {record['tic']}")
            seen.add(record["tic"])
            info.append(record)
            if vector is not None:
                examples.append({"tic": record["tic"], "vector": vector})
            deck.extend(cards)
    train_ids = {
        r["tic"] for part in ("train", "dev", "test") for r in json.loads((scout / f"{part}.json").read_bytes())
    }
    if train_ids & seen:
        raise ValueError("Field overlaps known TESS systems")
    folder.mkdir(exist_ok=False, parents=True)
    (folder / "notes.json").write_bytes(encode(info))
    (folder / "cards.json").write_bytes(encode(deck))
    historical.save_prompts(deck, folder)
    (scout / (tag + ".json")).write_bytes(encode(examples))
    (scout / (tag + ".vectors.json")).write_bytes(scout_eval.prepare(scout, tag))
    sys.stdout.write(f"{len(info)} repeats, {len(examples)} profiles, {len(deck) // 2} log pairs\n")


def summarize(root, scout, tag):
    folder = root / tag
    notes = json.loads((folder / "notes.json").read_bytes())
    deck = benchmark.read_predictions(folder, folder / "predictions.json")
    signals = json.loads((scout / (tag + ".json")).read_bytes())
    scores = scout_eval.comparisons(scout, tag)
    raw = json.loads((scout / (tag + ".raw.json")).read_bytes())
    expected = json.loads(Path(__file__).with_name("scout.lock.json").read_bytes())["sha256"][
        "e3s3217/adapter_model.safetensors"
    ]
    if expected not in raw["adapters"]["e3s3217"].values():
        raise ValueError("Unexpected ranking adapter")
    measurement = {r["tic"]: {name: float(s[i]) for name, s in scores.items()} for i, r in enumerate(signals)}
    for record in notes:
        record["scores"] = measurement.get(record["tic"])
        record["evidence"] = None
        if not record["host"]:
            continue
        pair = [deck[record["code"] + "-" + stage] for stage in ("initial", "review")]
        record["evidence"] = {
            method: {
                "both_correct": all(r["outputs"][method]["ids"] == r["answer"] for r in pair),
                "stable": all(r["outputs"][method]["ids"] == r["reverse"][method] for r in pair),
                "review_ids": pair[-1]["outputs"][method]["ids"],
                "review_radius": pair[-1]["outputs"][method]["result"]["radius"]["value"],
            }
            for method in ("base", "tuned")
        }
    filtered = [r for r in notes if r["scores"]]
    for key in ("base", "e3s3217", "trees"):
        order = sorted(filtered, key=lambda r: (-r["scores"][key], r["tic"]))
        for i, row in enumerate(order):
            row.setdefault("ranks", {})[key] = i + 1
    # Shortlists are tagged with their cohort. Do not compare ranks from different waves directly.
    for row in notes:
        if row.get("ranks"):
            row["ranks"]["mean"] = (row["ranks"]["trees"] + row["ranks"]["e3s3217"]) / 2
    (folder / "results.json").write_bytes(encode(notes))
    for method in ("base", "tuned"):
        answers = [r["evidence"][method] for r in notes if r["evidence"]]
        correct = sum(r["both_correct"] for r in answers)
        kept = sum(r["review_radius"] is not None for r in answers)
        sys.stdout.write(
            f"{method} reproduced disposition in {correct}/{len(answers)} pairs. {kept} retained a radius.\n"
        )
    sys.stdout.write(
        f"{len(filtered)} ranked. {sum(not r['flags'] for r in notes)} pass preliminary light curve checks.\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--waves", nargs="+", type=Path)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--scout", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if args.waves:
        prepare(args.waves, args.root, args.scout, args.tag)
    else:
        summarize(args.root, args.scout, args.tag)
