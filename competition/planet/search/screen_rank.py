"""Train only on injected development stars and rank previously unmeasured clocks."""

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from competition.planet.search import deep_controls, deep_rank, forecast, prospect, screen, screen_sample
from competition.planet.search.prospect import digest, encode, unique, write_once

HERE = Path(__file__).parent
SIGNATURE = "f97537b7e7ecd0bddea980b359c5d944c40fa3c495b1953ba62a0137acf15ff2"
SEED = 3217
MODEL = "e3s3217"
WEIGHTS = MODEL + "/adapter_model.safetensors"
CONFIG = MODEL + "/adapter_config.json"
STUDY = ("screen.lock.json", "screen_rank.py", "scout_fit.py", "scout_predict.py", "scout_text.py")


def load(root, key):
    path = root / (key + ".json")
    hashes = forecast.read(HERE / "screen.lock.json")
    if digest(path) != hashes[path.name]:
        raise ValueError("Check source")
    return forecast.read(path)


def input_rows(root, group, start, end):
    if group not in ("train", "validation", "survey"):
        raise ValueError("Check sample name")
    sample = load(root, group)
    if not 0 <= start < end <= len(sample) or (group != "survey" and (start, end) != (0, len(sample))):
        raise ValueError("Check bounds")
    stars = unique(sample[start:end])
    jobs = unique(load(root, group + ".jobs")[start:end])
    if set(stars) != set(jobs):
        raise ValueError("Check cohort")
    for tic, star in stars.items():
        if jobs[tic] != screen_sample.request(star):
            raise ValueError("Incorrect request")
        visits = star["discovery"] + star["held"] + star["unused"]
        if len(set(visits)) != len(visits):
            raise ValueError("Visit reused")
    return stars, jobs


def check_profile(row):
    x = row["vector"]
    if (
        np.shape(x) != (52,)
        or not np.isfinite(x).all()
        or x[:40] != row["peak"]["vector"]
        or row["periods"][row["index"]] != row["peak"]["period"]
        or row["status"] != "searched"
    ):
        raise ValueError("Wrong peak or profile")


def collect(root, group, start, end, part):
    stars, jobs = input_rows(root, group, start, end)
    path = root / f"{group}-{start}-{end}.jsonl"
    counts = Counter()
    types = {k: Counter() for k in ("planet", "blend", "quiet", "sky")}
    signals, leads = [], []
    seen = set()
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            tic = row["tic"]
            if tic in seen or tic not in jobs:
                raise ValueError("Unknown or repeated star")
            seen.add(tic)
            deep_controls.check(row, jobs[tic], accepted=(SIGNATURE,))
            star = stars[tic]
            simulation = star.get("simulation", {"type": "sky"})
            name = simulation["type"]
            if (name == "sky") != (group == "survey"):
                raise ValueError("Sample mismatch")
            subset = types[name]
            counts[row["status"]] += 1
            counts["visit_errors"] += len(row["errors"])
            subset["input"] += 1
            subset[row["status"]] += 1
            peak = row["peak"]
            if peak is None:
                continue
            check_profile(row)
            subset["eligible"] += 1
            profile = {"tic": tic, "survey": part, "vector": row["vector"]}
            if group == "survey":
                leads.append(
                    {
                        **star,
                        "index": row["index"],
                        "signal": peak,
                        "inverse": row["inverse"],
                        "brightening_period": row["brightening_period"],
                        "observed": row["observed"],
                        "meta": row["observed"][0],
                        "trials": row["trials"],
                        "errors": row["errors"],
                        "channels": row["channels"],
                        "profile": row["vector"],
                    }
                )
            else:
                matched = screen.match(peak, simulation)
                subset["matched"] += int(matched)
                profile.update(category=name, matched=matched, label="P" if name == "planet" and matched else "F")
            signals.append(profile)
    if seen != jobs.keys():
        raise ValueError("Incomplete collection")
    counts.update(requested=len(jobs), eligible=len(signals))
    info = {
        "source": path.name,
        "source_sha256": digest(path),
        "part": part,
        "counts": dict(counts),
        "controls": {k: dict(v) for k, v in types.items() if v},
    }
    signals.sort(key=lambda s: s["tic"])
    leads.sort(key=lambda s: s["tic"])
    return info, signals, leads


def training(root):
    info, rows, _ = collect(root, "train", 0, 6000, "learn")
    selected = [{k: r[k] for k in ("tic", "vector", "label")} for r in rows]
    random.Random(SEED).shuffle(selected)
    return info, selected


def prepare(root):
    info, rows = training(root)
    write_once(root / "learn.json", encode(rows))
    write_once(root / "learn.source.json", encode(info))
    sys.stdout.write(f"{info}\n{digest(root / 'learn.json')}\n")


def code_hashes():
    return {f: hashlib.sha256((HERE / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in STUDY}


def seal(root):
    info, rows = training(root)
    if forecast.read(root / "learn.json") != rows or forecast.read(root / "learn.source.json") != info:
        raise ValueError("Changed inputs")
    if (root / "simtest.raw.json").exists() or any(root.glob("sky*.raw.json")):
        raise ValueError("Too late to freeze")
    record = {
        **info,
        "epochs": 3,
        "seed": SEED,
        "code": code_hashes(),
        "hashes": {f: digest(root / f) for f in ("learn.json", "learn.source.json", WEIGHTS, CONFIG)},
    }
    write_once(root / "filter.lock.json", (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
    sys.stdout.write(f"{record['hashes']}\n")


def locked(root):
    data = forecast.read(HERE / "filter.lock.json")
    if code_hashes() != data["code"] or digest(root / data["source"]) != data["source_sha256"]:
        raise ValueError("Implementation or inputs changed")
    if any(digest(root / f) != h for f, h in data["hashes"].items()):
        raise ValueError("Model or data changed")
    return data


def vectors(rows):
    unique(rows)
    features = [s["vector"] for s in rows]
    if not rows or np.shape(features) != (len(rows), 52) or not np.isfinite(features).all():
        raise ValueError("Invalid input shape or values")
    return json.dumps(features, allow_nan=False).encode()


def cases(root, part, start, end):
    if part == "simtest" and (start, end) == (0, 2000):
        return collect(root, "validation", start, end, part)
    if not part.startswith("sky") or not part[3:].isdigit():
        raise ValueError("Unexpected group")
    return collect(root, "survey", start, end, part)


def build(root, part, start, end):
    locked(root)
    meta, rows, leads = cases(root, part, start, end)
    dest = root / part
    dest.mkdir()
    write_once(dest / "source.json", encode(meta))
    if leads:
        write_once(dest / "leads.json", encode(leads))
    write_once(root / (part + ".vectors.json"), vectors(rows))
    sys.stdout.write(f"{len(rows)} anonymous profiles in {part}\n")


def rank(root, part):
    lock = locked(root)
    dest = root / part
    if (dest / "repeats.jsonl").exists():
        raise ValueError("Reserved visits already open")
    meta = forecast.read(dest / "source.json")
    _, start, end = Path(meta["source"]).stem.split("-")
    record, rows, leads = cases(root, part, int(start), int(end))
    if record != meta or (leads and forecast.read(dest / "leads.json") != leads):
        raise ValueError("Changed inputs")
    payload = vectors(rows)
    if payload != (root / (part + ".vectors.json")).read_bytes():
        raise ValueError("Wrong profiles")
    train = forecast.read(root / "learn.json")
    if set(unique(load(root, "train"))) & set(unique(rows)):
        raise ValueError("Repeated training star")
    raw = forecast.read(root / (part + ".raw.json"))
    if raw.get("task") != "screen" or raw["input_sha256"] != hashlib.sha256(payload).hexdigest():
        raise ValueError("Wrong task or payload")
    if any(lock["hashes"][key] not in raw["adapters"][MODEL].values() for key in (CONFIG, WEIGHTS)):
        raise ValueError("Wrong adapter")
    scores = raw["scores"].copy()
    if (
        set(scores) != {MODEL, "base"}
        or np.shape(list(scores.values())) != (2, len(rows))
        or not np.isfinite(list(scores.values())).all()
    ):
        raise ValueError("Wrong score matrix")
    model = ExtraTreesClassifier(
        n_estimators=600, min_samples_leaf=2, class_weight="balanced", random_state=SEED, n_jobs=1
    )
    model.fit([r["vector"] for r in train], [r["label"] == "P" for r in train])
    data = json.loads(payload)
    scores["trees"] = model.predict_proba(data)[:, 1]
    scores["snr"] = [r[4] for r in data]
    return record, rows, leads, prospect.assign(rows, scores)


def quality(rows, predictions):
    labels = unique(rows)
    if set(unique(predictions)) != labels.keys():
        raise ValueError("Prediction missing")
    y = [labels[p["tic"]]["label"] == "P" for p in predictions]
    report = {}
    for key in predictions[0]["ranks"]:
        s = [p["scores"][key] for p in predictions]
        scores = {
            "auroc": float(roc_auc_score(y, s)),
            "average_precision": float(average_precision_score(y, s)),
        }
        order = sorted(predictions, key=lambda a: a["ranks"][key])
        for n in (20, 100, len(rows)):
            chunk = [labels[r["tic"]] for r in order[:n]]
            stats = Counter(
                r["category"] if r["category"] != "planet" else ("planet_match" if r["matched"] else "planet_miss")
                for r in chunk
            )
            scores[str(len(chunk))] = dict(stats)
        report[key] = scores
    return report


def evaluate(root):
    part = "simtest"
    record, rows, _, preds = rank(root, part)
    report = {**record, "metrics": quality(rows, preds)}
    write_once(root / part / "predictions.json", encode(preds))
    write_once(root / part / "metrics.json", encode(report))
    sys.stdout.write(f"{report}\n")


def freeze(root, part):
    if part == "simtest":
        raise ValueError("Survey only")
    meta, _, leads, preds = rank(root, part)
    dest = root / part
    stars = unique(leads)
    checks = [deep_rank.request(stars[r["tic"]]) for r in preds]
    write_once(dest / "predictions.json", encode(preds))
    write_once(dest / "checks.json", encode(checks))
    stamp = {
        **meta,
        "hashes": {k: digest(dest / k) for k in ("source.json", "leads.json", "predictions.json", "checks.json")},
        "output": digest(root / (part + ".raw.json")),
        "model": digest(root / WEIGHTS),
        "first_twenty": [r["tic"] for r in preds[:20]],
    }
    write_once(root / (part + ".lock.json"), (json.dumps(stamp, indent=2, sort_keys=True) + "\n").encode())
    sys.stdout.write(f"{part} frozen with {len(checks)} clocks.\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--part")
    p.add_argument("--start", type=int)
    p.add_argument("--end", type=int)
    p.add_argument("step", choices=("prepare", "seal", "build", "evaluate", "freeze", "score"))
    a = p.parse_args()
    if a.step == "build":
        build(a.root, a.part, a.start, a.end)
    elif a.step == "freeze":
        freeze(a.root, a.part)
    elif a.step == "score":
        deep_rank.score(a.root, a.part)
    else:
        {"prepare": prepare, "seal": seal, "evaluate": evaluate}[a.step](a.root)
