"""Freeze a ranked list before joining the blinded Kepler reference outcomes."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from competition.planet.search import review


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_predictions(folder, predictions):
    raw = json.loads(predictions.read_bytes())
    if raw["input_sha256"] != digest(folder / "prompts.json"):
        raise ValueError("Wrong prompts")
    deck = json.loads((folder / "cards.json").read_bytes())
    inputs = json.loads((folder / "prompts.json").read_bytes())
    if len(deck) != len(inputs) or len(inputs) != raw["records"]:
        raise ValueError("Incomplete records")
    cards = {}
    for i, card in enumerate(deck):
        prompt = inputs[i]
        if card["target"] != prompt["target"] or len(card["notes"]) != len(prompt["notes"]):
            raise ValueError("Unexpected target")
        for note, shown in zip(card["notes"], prompt["notes"], strict=True):
            if {k: note[k] for k in ("kind", "id", "text")} != shown:
                raise ValueError("Different text")
        if card["id"] in cards:
            raise ValueError("Duplicate record")
        outputs = review.read_card(card, {key: raw[key][i] for key in ("base", "tuned")})
        reverse = review.read_card(card, {key: raw[key + "_reverse"][i] for key in ("base", "tuned")})
        cards[card["id"]] = {**card, "outputs": outputs, "reverse": {k: reverse[k]["ids"] for k in ("base", "tuned")}}
    return cards


def lock(folder, predictions):
    """Build the complete pre-reveal list without loading any labels."""
    observed = json.loads((folder / "photometry.json").read_bytes())
    cards = read_predictions(folder, predictions)
    rows = []
    for star in observed:
        token = star["id"]
        signal = star["first"]
        before = cards.get(f"{token}-initial")
        after = cards.get(f"{token}-review")
        scores = dict.fromkeys(review.METHODS)
        if signal is not None:
            scores["signal"] = review.score(signal, None)
        if after is not None:
            for method, result in after["outputs"].items():
                scores[method] = review.score(signal, result)
        rows.append(
            {
                "id": token,
                "group": star["group"],
                "signal": signal,
                "issues": star["issues"],
                "before": before,
                "after": after,
                "scores": scores,
            }
        )
    ids = {r["id"] for r in rows if r["group"] == "blind"}
    if len(ids) != 80 or len(rows) != 82 or len(ids.intersection({"demo6", "demo1658"})):
        raise ValueError("Wrong cohort")
    output = {
        "inputs": {name: digest(folder / name) for name in ("photometry.json", "cards.json", "prompts.json")},
        "prediction_hash": digest(predictions),
        "rows": rows,
    }
    content = json.dumps(output, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    with (folder / "locked.json").open("xb") as file:
        file.write(content)
    return hashlib.sha256(content).hexdigest()


def ranking(rows, method, positive):
    """Average precision sums precision at every retrieved positive divided by all 40 positives."""
    ranked = [r["id"] for r in review.rank(rows, method)]
    hits, total = 0, 0.0
    for i, token in enumerate(ranked, 1):
        if token in positive:
            hits += 1
            total += hits / i
    top = sum(t in positive for t in ranked[:10])
    return {
        "eligible": len(ranked),
        "top10": top,
        "positives": hits,
        "precision10": top / 10,
        "recall10": top / len(positive),
        "average_precision": total / len(positive),
        "order": ranked,
    }


def choices(rows, method):
    pairs, corrected, withheld, unsupported, dropped, reversals = 0, 0, 0, 0, 0, 0
    for row in rows:
        first, last = row["before"], row["after"]
        if not first or not last:
            continue
        initial = first["outputs"][method]["ids"] == first["answer"]
        final = last["outputs"][method]["ids"] == last["answer"]
        pairs += int(initial and final)
        corrected += int(final)
        rejected = last["answer"][2] == "-"
        withheld += int(rejected)
        reported = last["outputs"][method]["result"]["radius"]["value"] is not None
        unsupported += int(reported and rejected)
        dropped += int(not reported and not rejected)
        if method in last["reverse"]:
            reversals += int(last["reverse"][method] != last["outputs"][method]["ids"])
    return {
        "correct_pairs": pairs,
        "correct_reviews": corrected,
        "withhold_cases": withheld,
        "unsupported_radii": unsupported,
        "missed_radii": dropped,
        "changed_order": reversals if method in ("base", "tuned") else None,
    }


def period_check(detected, expected):
    if not detected:
        return "miss"
    for multiple, key in ((1, "recovered"), (0.5, "half"), (2, "double")):
        if abs(detected / (expected * multiple) - 1) <= 0.01:
            return key
    return "miss"


def reveal(folder, label_file, seal):
    path = folder / "locked.json"
    if digest(path) != seal:
        raise ValueError("Lock digest mismatch")
    rows = [r for r in json.loads(path.read_bytes())["rows"] if r["group"] == "blind"]
    labels = json.loads(label_file.read_bytes())
    positive = {r["id"] for r in rows if labels[r["id"]]["label"] == "confirmed"}
    if len(positive) != 40:
        raise ValueError("Unexpected class balance")
    periods = {
        r["id"]: period_check(r["signal"]["period"] if r["signal"] else None, labels[r["id"]]["period"]) for r in rows
    }
    summary = {
        "lock": seal,
        "labels": digest(label_file),
        "n": len(rows),
        "positives": len(positive),
        "recovery": {key: sum(periods[t] == key for t in positive) for key in ("recovered", "half", "double", "miss")},
        "periods": periods,
        "ranking": {m: ranking(rows, m, positive) for m in review.METHODS},
        "evidence": {m: choices(rows, m) for m in review.METHODS[1:]},
    }
    (folder / "summary.json").write_bytes((json.dumps(summary, indent=2, allow_nan=False) + "\n").encode())
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--predictions", type=Path)
    parser.add_argument("--labels", type=Path)
    parser.add_argument("--seal")
    args = parser.parse_args()
    if args.predictions and not (args.labels or args.seal):
        sys.stdout.write(lock(args.folder, args.predictions) + "\n")
    elif args.labels and args.seal and not args.predictions:
        sys.stdout.write(str(reveal(args.folder, args.labels, args.seal)["recovery"]) + "\n")
    else:
        parser.error("Use --predictions to lock, then --labels and --seal to reveal")
