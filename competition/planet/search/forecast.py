"""Learn and test the repeatability of a signal in independent observations."""

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from competition.planet.search import prospect, scout_eval
from competition.planet.search.prospect import digest, encode, unique, write_once

CLASSES = {"fixed": "R", "independent": "R", "absent": "U", "refit": None, "unavailable": None}
SEED = 3217
MODEL = "e3s3217"


def read(path):
    return json.loads(path.read_bytes())


def xyz(rows):
    a, d = np.deg2rad([[s["ra"], s["dec"]] for s in rows]).T
    return np.column_stack((np.cos(a) * np.cos(d), np.sin(a) * np.cos(d), np.sin(d)))


def nearby(ref, sample):
    if not ref or not sample:
        return set()
    dist, _ = cKDTree(xyz(ref)).query(xyz(sample))
    return {r["tic"] for r, near in zip(sample, dist <= 2 * np.sin(np.deg2rad(120 / 3600) / 2), strict=True) if near}


def region(ra):
    return 0 <= ra < 60 or 270 <= ra < 300


def collect(paths, known, training):
    measured, missing, hashes = [], [], {}
    seen = set(known)
    for path in paths:
        if not training and (path / "followup.jsonl").exists():
            raise ValueError("Held observations opened")
        queue = unique(read(path / "leads.json"))
        if seen & queue.keys():
            raise ValueError("Cohort overlap")
        seen.update(queue)
        early = unique([json.loads(x) for x in (path / "early.jsonl").read_text().splitlines()])
        if queue.keys() != early.keys():
            raise ValueError("Incomplete feature set")
        names = ["leads.json", "early.jsonl"]
        if training:
            names.append("ranked.json")
            ranked = unique(read(path / "ranked.json"))
            if ranked.keys() != queue.keys():
                raise ValueError("Different training labels")
        hashes[path.name] = {f: digest(path / f) for f in names}
        for tic, lead in queue.items():
            v = early[tic].get("vector")
            if v is None:
                missing.append(tic)
                continue
            if set(lead["discovery"]) & set(lead["held"]):
                raise ValueError("Sector leakage")
            row = {
                "tic": tic,
                "vector": v,
                "survey": path.name,
                "ra": lead["meta"]["ra_obj"],
                "dec": lead["meta"]["dec_obj"],
            }
            if training:
                record = ranked[tic]
                if not set(record.get("checked", [])) <= set(lead["held"]):
                    raise ValueError("Unknown labeled data")
                row["repeat"] = record["repeat"]
            measured.append(row)
    return sorted(measured, key=lambda r: r["tic"]), sorted(missing), hashes


def sample(rows):
    validation = [r for r in rows if region(r["ra"])]
    rest = [r for r in rows if not region(r["ra"])]
    near = nearby(validation, rest)
    usable = [r for r in rest if r["tic"] not in near and CLASSES[r["repeat"]]]
    positives = [r for r in usable if CLASSES[r["repeat"]] == "R"]
    negatives = [r for r in usable if CLASSES[r["repeat"]] == "U"]
    rng = random.Random(SEED)
    balanced = positives + rng.sample(negatives, 3 * len(positives))
    rng.shuffle(balanced)
    train = [{"tic": r["tic"], "vector": r["vector"], "label": CLASSES[r["repeat"]]} for r in balanced]
    return train, validation, sorted(near)


def save_inputs(root, part, rows):
    write_once(root / (part + ".json"), encode(rows))
    write_once(root / (part + ".vectors.json"), scout_eval.prepare(root, part))


def prepare(root, paths, known):
    rows, missing, hashes = collect(paths, known, True)
    train, validation, near = sample(rows)
    root.mkdir(exist_ok=True, parents=True)
    save_inputs(root, "train", train)
    save_inputs(root, "internal", validation)
    write_once(root / "pool.json", encode(rows))
    lock = {
        "training_cohorts": hashes,
        "missing": missing,
        "removed_near_internal": near,
        "measured": len(rows),
        "classes": Counter(r["repeat"] for r in rows),
        "fit": Counter(r["label"] for r in train),
        "internal": Counter(r["repeat"] for r in validation),
        "files": {f: digest(root / f) for f in ("train.json", "internal.json", "pool.json")},
    }
    write_once(root / "training.lock.json", (json.dumps(lock, indent=2, sort_keys=True) + "\n").encode())
    sys.stdout.write(str({k: v for k, v in lock.items() if k not in ("training_cohorts", "missing")}) + "\n")


def verified(root):
    lock = read(root / "training.lock.json")
    for f, sha in lock["files"].items():
        if digest(root / f) != sha:
            raise ValueError(f"Training file changed {f}")
    return lock


def build(root, paths, part, known):
    lock = verified(root)
    pool = read(root / "pool.json")
    reserved = set(known) | set(unique(pool)) | set(lock["missing"])
    rows, missing, hashes = collect(paths, reserved, False)
    close = nearby(pool, rows)
    train_ids = set(unique(read(root / "train.json")))
    close_fit = nearby([r for r in pool if r["tic"] in train_ids], rows)
    info = {"missing": missing, "near_pool": sorted(close), "near_fit": sorted(close_fit), "surveys": hashes}
    save_inputs(root, part, rows)
    write_once(root / (part + ".overlap.json"), encode(info))
    sys.stdout.write(
        f"{len(rows)} profiles, {len(missing)} missing, {len(close)} near pool, {len(close_fit)} near fit\n"
    )


def compare(root, part):
    verified(root)
    rows = read(root / (part + ".json"))
    train = read(root / "train.json")
    if set(unique(rows)) & set(unique(train)):
        raise ValueError("Fit row leaked")
    payload = scout_eval.prepare(root, part)
    report = read(root / (part + ".raw.json"))
    if report["input_sha256"] != hashlib.sha256(payload).hexdigest() or report.get("task") != "forecast":
        raise ValueError("Wrong task or inputs")
    if digest(root / MODEL / "adapter_model.safetensors") not in report["adapters"][MODEL].values():
        raise ValueError("Weights changed")
    scores = report["scores"].copy()
    if (
        set(scores) != {MODEL, "base"}
        or np.shape(list(scores.values())) != (2, len(rows))
        or not np.isfinite(list(scores.values())).all()
    ):
        raise ValueError("Invalid scores")
    model = ExtraTreesClassifier(
        n_estimators=600, min_samples_leaf=2, class_weight="balanced", random_state=SEED, n_jobs=1
    )
    model.fit([r["vector"] for r in train], [r["label"] == "R" for r in train])
    x = json.loads(payload)
    scores["trees"] = model.predict_proba(x)[:, 1]
    scores["snr"] = [v[4] for v in x]
    return prospect.assign(rows, scores)


def freeze(root, paths, part):
    info = read(root / (part + ".overlap.json"))
    ranks = compare(root, part)
    by_tic = unique(ranks)
    if {p.name for p in paths} != set(info["surveys"]):
        raise ValueError("Check cohorts")
    for path in paths:
        if (path / "followup.jsonl").exists():
            raise ValueError("Holdout opened")
        manifest = info["surveys"][path.name]
        if any(digest(path / f) != sha for f, sha in manifest.items()):
            raise ValueError("Features changed")
        jobs = read(path / "checks.json")
        if unique(jobs).keys() != unique(read(path / "leads.json")).keys():
            raise ValueError("Wrong test cohort")
        jobs.sort(key=lambda r: (by_tic.get(r["tic"], {}).get("ranks", {}).get(MODEL, len(ranks) + 1), r["tic"]))
        write_once(path / "ordered.json", encode(jobs))
        manifest["ordered.json"] = digest(path / "ordered.json")
    write_once(root / (part + ".ranked.json"), encode(ranks))
    files = (
        ["training.lock.json", MODEL + "/adapter_model.safetensors"]
        + [part + "." + s + ".json" for s in ("raw", "ranked", "overlap")]
        + [part + ".json"]
    )
    record = {
        "hashes": {f: digest(root / f) for f in files},
        "surveys": info["surveys"],
        "measured": len(ranks),
        "first_twenty": [r["tic"] for r in ranks[:20]],
    }
    write_once(root / (part + ".lock.json"), (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
    sys.stdout.write(str(record["first_twenty"]) + "\n")


def metrics(rows):
    kinds = [r["repeat"] for r in rows]
    labels = np.array([CLASSES[k] == "R" for k in kinds])
    out = {"n": len(rows), "counts": Counter(kinds), "recoveries": int(labels.sum()), "methods": {}}
    for key in rows[0]["scores"]:
        values = [r["scores"][key] for r in rows]
        order = sorted(rows, key=lambda r: r["ranks"][key])
        result = {
            "ap": float(average_precision_score(labels, values)) if any(labels) else None,
            "auroc": float(roc_auc_score(labels, values)) if len(set(labels)) == 2 else None,
        }
        for k in (20, 100):
            top = order[:k]
            result["top" + str(k)] = {
                "n": len(top),
                "fixed": sum(r["repeat"] == "fixed" for r in top),
                "recovered": sum(CLASSES[r["repeat"]] == "R" for r in top),
            }
        out["methods"][key] = result
    return out


def evaluate(root, paths, part):
    nearby_ids = set()
    if part == "internal":
        ranks = compare(root, part)
        outcomes = unique(read(root / "internal.json"))
    else:
        lock = read(root / (part + ".lock.json"))
        if any(digest(root / f) != sha for f, sha in lock["hashes"].items()):
            raise ValueError("Changed ranking")
        if {p.name for p in paths} != set(lock["surveys"]):
            raise ValueError("Missing or unknown survey")
        ranks = read(root / (part + ".ranked.json"))
        nearby_ids = set(read(root / (part + ".overlap.json"))["near_pool"])
        outcomes = {}
        for path in paths:
            if any(digest(path / f) != sha for f, sha in lock["surveys"][path.name].items()):
                raise ValueError("Cohort changed")
            data = unique(read(path / "ranked.json"))
            if data.keys() != unique(read(path / "leads.json")).keys() or data.keys() & outcomes.keys():
                raise ValueError("Follow-up differs")
            outcomes.update(data)
    for r in ranks:
        r["repeat"] = outcomes[r["tic"]]["repeat"]
    result = {"all": metrics(ranks)}
    if nearby_ids:
        result["isolated"] = metrics([r for r in ranks if r["tic"] not in nearby_ids])
    for survey in sorted({r["survey"] for r in ranks}):
        result[survey] = metrics([r for r in ranks if r["survey"] == survey])
    (root / (part + ".outcomes.json")).write_bytes(encode({"rates": result, "rows": ranks}))
    sys.stdout.write(json.dumps(result["all"]) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("prepare", "build", "freeze", "evaluate"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--part", default="internal")
    parser.add_argument("--exclude", type=Path, nargs="+")
    parser.add_argument("paths", type=Path, nargs="*")
    args = parser.parse_intermixed_args()
    if args.step in ("prepare", "build"):
        blocked = {r["tic"] for p in (args.exclude or []) for r in read(p)}
        if args.step == "prepare":
            prepare(args.root, args.paths, blocked)
        else:
            build(args.root, args.paths, args.part, blocked)
    elif args.step == "freeze":
        freeze(args.root, args.paths, args.part)
    else:
        evaluate(args.root, args.paths, args.part)
