"""Check the frozen injection classifier on a disjoint, previously classified real sample."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from competition.planet.search import deep_controls, forecast, prospect
from competition.planet.search import screen_rank as sr
from competition.planet.search.prospect import digest, encode, unique, write_once

HERE = Path(__file__).parent
LOCK = HERE / "archive.lock.json"
PART = "archive"


def sample(root):
    sr.locked(root)
    scout = root.parent / "scout2"
    earlier = forecast.read(HERE / "scout.lock.json")["sha256"]
    for k in ("observed.jsonl", "roster.json"):
        if digest(scout / k) != earlier[k]:
            raise ValueError("Check prior records")
    stars = forecast.read(scout / "roster.json")
    with (scout / "observed.jsonl").open() as stream:
        obs = unique(list(map(json.loads, stream)))
    prohibited = sr.load(root, "train") + sr.load(root, "validation")
    excluded = forecast.nearby(prohibited, stars) | set(unique(prohibited))
    reasons = Counter()
    study = []
    for s in stars:
        i = s["tic"]
        radius = (obs[i].get("meta") or {}).get("radius")
        visits = sorted(set(s["visits"]), reverse=True)[:8]
        if i in excluded:
            reasons["overlap"] += 1
        elif len(visits) < 2:
            reasons["single_visit"] += 1
        elif not radius or not 0.1 <= radius <= 2.5:
            reasons["radius"] += 1
        else:
            study.append({**s, "radius": radius, "discovery": visits})
    if len(stars) != 1900 or len(study) + sum(reasons.values()) != 1900:
        raise ValueError("Incomplete roster")
    jobs = [{k: s[k] for k in ("tic", "radius", "discovery")} for s in study]
    info = {
        "excluded": dict(reasons),
        "retained": len(jobs),
        "parent": len(stars),
        "prior": digest(HERE / "scout.lock.json"),
        "model": digest(root / sr.WEIGHTS),
    }
    return info, study, jobs


def prepare(root):
    meta, stars, jobs = sample(root)
    for name, obj in (("archive.json", stars), ("archive.jobs.json", jobs)):
        path = root / name
        write_once(path, encode(obj))
        meta[name] = digest(path)
    write_once(LOCK, (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode())
    sys.stdout.write(f"{meta}\n")


def profiles(root):
    meta, stars, jobs = sample(root)
    lock = forecast.read(LOCK)
    if any(lock[k] != v for k, v in meta.items()):
        raise ValueError("Check frozen sample")
    for name, rows in (("archive.json", stars), ("archive.jobs.json", jobs)):
        if lock[name] != digest(root / name) or forecast.read(root / name) != rows:
            raise ValueError("Changed cohort")
    roster = unique(stars)
    tasks = unique(jobs)
    seen = set()
    counts = Counter()
    rates = {"P": Counter(), "F": Counter()}
    signals = []
    with (root / f"archive-0-{len(jobs)}.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            i = row["tic"]
            if i in seen or i not in tasks:
                raise ValueError("Unknown observation")
            seen.add(i)
            deep_controls.check(row, tasks[i], accepted=(sr.SIGNATURE,))
            star = roster[i]
            code = star["code"]
            if code not in ("CP", "KP", "FP"):
                raise ValueError("Unknown class")
            label = "F" if code == "FP" else "P"
            count = rates[label]
            counts[row["status"]] += 1
            count["input"] += 1
            count[row["status"]] += 1
            peak = row["peak"]
            if peak:
                sr.check_profile(row)
                matched = abs(peak["period"] / star["reference"] - 1) < 0.01
                count["eligible"] += 1
                count["matched"] += int(matched)
                signals.append(
                    {
                        "tic": i,
                        "vector": row["vector"],
                        "label": label,
                        "matched": matched,
                        "radius": star["radius"],
                        "survey": PART,
                    }
                )
    if seen != roster.keys():
        raise ValueError("Missing results")
    return {**meta, "detections": dict(counts), "rates": rates}, sorted(signals, key=lambda r: r["tic"])


def metrics(truth, predictions):
    chosen = [p for p in predictions if p["tic"] in truth]
    if set(unique(chosen)) != set(truth):
        raise ValueError("Join mismatch")
    y = [truth[p["tic"]]["label"] == "P" for p in chosen]
    report = {"n": len(y), "planets": sum(y), "methods": {}}
    if not y or len(set(y)) != 2:
        return report
    for key in chosen[0]["scores"]:
        scores = [p["scores"][key] for p in chosen]
        order = sorted(chosen, key=lambda r: r["ranks"][key])
        report["methods"][key] = {
            "auroc": float(roc_auc_score(y, scores)),
            "ap": float(average_precision_score(y, scores)),
            **{f"top{n}": sum(truth[p["tic"]]["label"] == "P" for p in order[:n]) for n in (20, 100) if n <= len(y)},
        }
    return report


def evaluate(root):
    meta, signals = profiles(root)
    vectors = sr.vectors(signals)
    raw = forecast.read(root / "archive.raw.json")
    if (
        vectors != (root / "archive.vectors.json").read_bytes()
        or hashlib.sha256(vectors).hexdigest() != raw["input_sha256"]
    ):
        raise ValueError("Scores reference other profiles")
    if raw.get("task") != "screen" or any(
        digest(root / k) not in raw["adapters"][sr.MODEL].values() for k in (sr.WEIGHTS, sr.CONFIG)
    ):
        raise ValueError("Invalid adapter")
    scores = raw["scores"].copy()
    if (
        set(scores) != {sr.MODEL, "base"}
        or np.shape(list(scores.values())) != (2, len(signals))
        or not np.isfinite(list(scores.values())).all()
    ):
        raise ValueError("Missing or non-finite score")
    rows = forecast.read(root / "learn.json")
    model = ExtraTreesClassifier(
        n_estimators=600, min_samples_leaf=2, class_weight="balanced", random_state=3217, n_jobs=1
    )
    model.fit([r["vector"] for r in rows], [r["label"] == "P" for r in rows])
    features = json.loads(vectors)
    scores["trees"] = model.predict_proba(features)[:, 1]
    scores["snr"] = [r[4] for r in features]
    rank = prospect.assign(signals, scores)
    matched = [r for r in signals if r["matched"]]
    report = {
        **meta,
        "all": metrics(unique(matched), rank),
        "in_range": metrics(unique([r for r in matched if 0.38 <= r["radius"] <= 1.40]), rank),
    }
    write_once(root / "archive.predictions.json", encode(rank))
    write_once(root / "archive.metrics.json", encode(report))
    sys.stdout.write(json.dumps(report) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("step", choices=("prepare", "build", "score"))
    a = p.parse_args()
    if a.step == "prepare":
        prepare(a.root)
    elif a.step == "build":
        meta, signals = profiles(a.root)
        write_once(a.root / "archive.vectors.json", sr.vectors(signals))
        sys.stdout.write(f"{len(signals)} profiles\n")
    else:
        evaluate(a.root)
