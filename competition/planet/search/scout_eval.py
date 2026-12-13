"""Run frozen controls on the identical numerical vectors. Evaluate conditional rankings."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

TRAIN_HASH = "82205b1a1582c914f3fc690d8a3c10d1e9c6d320ba29a882b816189eb067f7c6"
HASHES = {
    "dev": "56d9f024c79f10ab4b99383bd6e6528af7b04ef7b8d95a4a39d00ffca6efec85",
    "test": "85a9cdca1575d9b79019670b332db0ad02669b917fd27c7d5465c60d50cefc13",
}


def records(file, expected=None):
    raw = file.read_bytes()
    if expected and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Data have changed in {file}")
    return json.loads(raw)


def prepare(root, part):
    data = records(root / (part + ".json"), HASHES.get(part))
    vectors = [r["vector"] for r in data]
    if not vectors or np.shape(vectors) != (len(vectors), 40) or not np.isfinite(vectors).all():
        raise ValueError("Invalid input shape or values")
    payload = json.dumps(vectors, allow_nan=False).encode()
    return payload


def forest(root):
    train = records(root / "train.json", TRAIN_HASH)
    features = np.asarray([r["vector"] for r in train])
    labels = np.asarray([r["label"] == "P" for r in train])
    model = ExtraTreesClassifier(
        n_estimators=600, min_samples_leaf=2, class_weight="balanced", random_state=3217, n_jobs=1
    ).fit(features, labels)
    return model


def comparisons(root, part):
    inputs = prepare(root, part)
    report = records(root / (part + ".raw.json"))
    if report["input_sha256"] != hashlib.sha256(inputs).hexdigest():
        raise ValueError("Input and predictions differ")
    features = np.asarray(json.loads(inputs))
    scores = {name: np.asarray(values) for name, values in report["scores"].items()}
    if not all(s.shape == (len(features),) and np.isfinite(s).all() for s in scores.values()):
        raise ValueError("Wrong number of predictions or nonfinite values")
    scores["trees"] = forest(root).predict_proba(features)[:, 1]
    scores["snr"] = features[:, 4]
    scores["size"] = -features[:, 6]
    return scores


def bootstrap(labels, scores, draws=5000, seed=9495):
    """Fixed weights. Resample stars by class with paired indices for all methods."""
    i = np.flatnonzero(labels)
    j = np.flatnonzero(~labels)
    rng = np.random.default_rng(seed)
    left = rng.integers(len(i), size=(draws, len(i)))
    right = rng.integers(len(j), size=(draws, len(j)))
    results = {}
    for name, score in scores.items():
        cmp = score[i, None] - score[None, j]
        correct = (cmp > 0).astype(float) + 0.5 * (cmp == 0)
        # Repeated stars are weighted by their bootstrap multiplicity on each side.
        li = np.stack([np.bincount(r, minlength=len(i)) for r in left])
        ri = np.stack([np.bincount(r, minlength=len(j)) for r in right])
        results[name] = np.sum((li @ correct) * ri, axis=1) / (len(i) * len(j))
    return results


def interval(samples):
    return np.percentile(samples, [2.5, 97.5]).tolist()


def summarize(labels, ids, score, method):
    predicted = None
    if method not in ("snr", "size"):
        predicted = score >= (0.5 if method == "trees" else 0)
    order = np.lexsort((ids, -score))
    row = {
        "auroc": float(roc_auc_score(labels, score)),
        "ap": float(average_precision_score(labels, score)),
        "top10_planets": int(labels[order[:10]].sum()),
        "top10": ids[order[:10]].tolist(),
    }
    if predicted is not None:
        row.update(
            n_false_positive=int((~labels & predicted).sum()),
            n_missed=int((labels & ~predicted).sum()),
            errors=ids[predicted != labels].tolist(),
        )
    return row


def evaluate(root, part, selected=None):
    methods = comparisons(root, part)
    records_with_labels = records(root / (part + ".json"), HASHES[part])
    refs = {r["tic"] for r in records(root / "train.json", TRAIN_HASH)}
    ids = np.asarray([r["tic"] for r in records_with_labels])
    if len(set(ids)) != len(ids) or set(ids) & refs:
        raise ValueError("Duplicate or leaked target")
    labels = np.array([r["label"] == "P" for r in records_with_labels])
    results = {name: summarize(labels, ids, score, name) for name, score in methods.items()}
    if part == "dev":
        selected = max(("e1s3217", "e3s3217"), key=lambda k: results[k]["auroc"])
    elif selected not in ("e1s3217", "e3s3217") or selected not in results:
        raise ValueError("Pass frozen selection")
    report = {"selection": selected, "part": part, "count": len(ids), "planets": int(labels.sum()), "results": results}
    if part == "test":
        draws = bootstrap(labels, methods)
        for key, row in results.items():
            row["auroc_ci"] = interval(draws[key])
            row["delta_selected"] = results[selected]["auroc"] - row["auroc"]
            row["delta_ci"] = interval(draws[selected] - draws[key])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("part")
    parser.add_argument("--selected")
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        with (args.folder / (args.part + ".vectors.json")).open("xb") as file:
            file.write(prepare(args.folder, args.part))
    else:
        result = evaluate(args.folder, args.part, args.selected)
        with (args.folder / (args.part + ".metrics.json")).open("x") as file:
            json.dump(result, file, allow_nan=False, indent=2)
        for name, row in result["results"].items():
            sys.stdout.write(
                f"{name} AUROC {row['auroc']:.4f}, AP {row['ap']:.4f}, top ten {row['top10_planets']}, 95% CI {row.get('auroc_ci')}\n"
            )
        sys.stdout.write(f"Chosen {result['selection']}, {result['count']} stars, {result['planets']} planets\n")
