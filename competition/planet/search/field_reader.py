"""Replay the preserved evidence adapter on all fixed repeaters in four faint cohorts.

The explicit decision comes from a deliberately conservative screening rule.
Accuracy measures following the decision in the note, not classifying a planet.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from competition.planet.search import benchmark, historical, prospect, review

MODEL = "6d380b558e2a20b3bf711e36a61d94c1875e6bf19291a0e9bf4a26ef6bd9d5f6"


def observations(root):
    for batch in range(1, 5):
        folder = root / "deep" / f"deep{batch}"
        results = json.loads((folder / "results.json").read_bytes())
        fixed = {q["tic"] for q in results if q["fixed"]}
        files = {int(f.stem): f for f in (folder / "follow").glob("*.json") if f.stem.isdigit()}
        if fixed != files.keys():
            raise ValueError("Check follow-up completeness")
        for i in sorted(fixed):
            row = json.loads(files[i].read_bytes())
            if i != row["tic"] or not all(row["host"]) or len(row["host"]) != 4:
                raise ValueError(f"Check host of {i}")
            reasons = [w.replace("_", " ") for w in row["trapezoid"]["warnings"]]
            signal = row["original"]
            if abs(signal["odd_even_sigma"] or 0) >= 3:
                reasons.append("different odd and even events")
            if (signal["secondary_snr"] or 0) >= 3:
                reasons.append("a second possible eclipse")
            yield {
                "tic": i,
                "batch": batch,
                "host": row["host"],
                "issues": reasons,
                "signal": {k: signal[k] for k in ("period", "depth_ppm", "err_ppm")},
                "source": benchmark.digest(files[i]),
            }


def build(root, folder):
    rows = list(observations(root))
    prospect.unique(rows)
    deck = []
    for r in rows:
        token = hashlib.sha256(f"survey-{r['tic']}".encode()).hexdigest()[:10]
        pair = review.cards(
            token, r["signal"], [("TIC", r["host"]), None], r["issues"], context="TESS", revision="Light curve"
        )
        deck.extend(pair)
        r["token"] = token
    folder.mkdir(parents=True, exist_ok=False)
    prospect.write_once(folder / "sample.json", prospect.encode(rows))
    prospect.write_once(folder / "cards.json", prospect.encode(deck))
    historical.save_prompts(deck, folder)
    receipt = {
        "stars": len(rows),
        "records": len(deck),
        "withhold": sum(bool(r["issues"]) for r in rows),
        "hashes": {f.name: benchmark.digest(f) for f in sorted(folder.glob("*.json"))},
        "model_sha256": MODEL,
    }
    prospect.write_once(
        folder / "field_reader.lock.json", (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
    )
    sys.stdout.write(f"{receipt}\n")


def score(folder):
    lock = json.loads(Path(__file__).with_suffix(".lock.json").read_bytes())
    if any(benchmark.digest(folder / k) != v for k, v in lock["hashes"].items()):
        raise ValueError("Study material was modified")
    predictions = folder / "predictions.json"
    raw = json.loads(predictions.read_bytes())
    if raw["adapter"]["adapter_model.safetensors"] != lock["model_sha256"] or raw["records"] != lock["records"]:
        raise ValueError("Wrong model or sample count")
    cards = benchmark.read_predictions(folder, predictions)
    rows = json.loads((folder / "sample.json").read_bytes())
    for r in rows:
        r.update(before=cards[r["token"] + "-initial"], after=cards[r["token"] + "-review"])
    result = {k: benchmark.choices(rows, k) for k in ("tuned", "base", "phrase", "structured")}
    result["stars"] = len(rows)
    result["predictions_sha256"] = benchmark.digest(predictions)
    (folder / "joined.json").write_bytes(prospect.encode(rows))
    (folder / "metrics.json").write_bytes(prospect.encode(result))
    sys.stdout.write(f"{result}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("step", choices=["build", "score"])
    a = p.parse_args()
    dest = a.root / "display/reader"
    if a.step == "build":
        build(a.root, dest)
    else:
        score(dest)
