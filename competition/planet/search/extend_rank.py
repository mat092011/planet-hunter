"""Independent CTL reserve. Combine the two different objectives with equal rank weight."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from competition.planet.search import deep_controls, deep_rank, deep_sample, forecast, prospect, screen_rank
from competition.planet.search.prospect import digest, encode, unique, write_once

HERE = Path(__file__).parent
SIGNATURE = "86bd954274ff4e3331f2c219badee803aefc33c2bd0b98fe5e0dcadcc716e99e"
BATCH = 9000


def collect(root, part, start, end):
    locks = forecast.read(HERE / "extension.lock.json")
    if any(digest(root / k) != v for k, v in locks["files"].items()):
        raise ValueError("Check selection lock")
    if (
        not 0 <= start < end <= locks["selected"]
        or end - start != BATCH
        or start % BATCH
        or part != f"more{end // BATCH}"
    ):
        raise ValueError("Check batch")
    stars = unique(forecast.read(root / "extension.json")[start:end])
    jobs = unique(forecast.read(root / "extension.jobs.json")[start:end])
    if stars.keys() != jobs.keys():
        raise ValueError("Check jobs")
    source = root / f"extension-{start}-{end}.jsonl"
    counts = Counter()
    seen = set()
    leads = []
    with source.open() as stream:
        for line in stream:
            row = json.loads(line)
            i = row["tic"]
            if i in seen or i not in jobs:
                raise ValueError("Repeated or unknown star")
            seen.add(i)
            star = stars[i]
            visits = star["discovery"] + star["held"] + star["unused"]
            if len(set(visits)) != len(visits) or jobs[i] != {"tic": i, "discovery": star["discovery"]}:
                raise ValueError("Data reuse")
            deep_controls.check(row, jobs[i], (SIGNATURE,))
            counts[row["status"]] += 1
            counts["visit_errors"] += len(row["errors"])
            if row["peak"] is None:
                continue
            screen_rank.check_profile(row)
            m = row["observed"][0]
            if not (0.1 <= m["radius"] <= 0.75 and 7 <= m["tessmag"] <= 15.2) or any(
                x["product"] != "QLP" for x in row["observed"]
            ):
                raise ValueError("Unexpected product or sample")
            keep = {
                k: row[k]
                for k in ("observed", "errors", "index", "trials", "inverse", "brightening_period", "channels")
            }
            leads.append(
                {
                    **star,
                    **keep,
                    "meta": m,
                    "tmag": m["tessmag"],
                    "radius": m["radius"],
                    "ra": m["ra_obj"],
                    "dec": m["dec_obj"],
                    "b": round(deep_sample.latitude(m["ra_obj"], m["dec_obj"]), 5),
                    "header_sha256": m["sha256"],
                    "profile": row["vector"],
                    "signal": row["peak"],
                }
            )
    if seen != stars.keys():
        raise ValueError("Missing discovery results")
    counts.update(requested=len(jobs), eligible=len(leads))
    record = {"source": source.name, "source_sha256": digest(source), "part": part, "counts": dict(counts)}
    return record, sorted(leads, key=lambda x: x["tic"])


def profile(part, leads):
    return [{"tic": q["tic"], "survey": part, "vector": q["profile"]} for q in leads]


def build(root, part, start, end):
    record, leads = collect(root, part, start, end)
    dest = root / part
    dest.mkdir()
    write_once(dest / "source.json", encode(record))
    write_once(dest / "leads.json", encode(leads))
    forecast.save_inputs(root.parent / "forecast", part, deep_rank.examples(part, leads))
    write_once(root.parent / "screen" / f"{part}.vectors.json", screen_rank.vectors(profile(part, leads)))
    sys.stdout.write(f"{record}\n")


def filter_score(folder, part, rows):
    lock = screen_rank.locked(folder)
    name = screen_rank.MODEL
    if set(unique(rows)) & set(unique(screen_rank.load(folder, "train"))):
        raise ValueError("Overlap with training sample")
    payload = screen_rank.vectors(rows)
    raw = forecast.read(folder / f"{part}.raw.json")
    if (
        payload != (folder / f"{part}.vectors.json").read_bytes()
        or raw["input_sha256"] != hashlib.sha256(payload).hexdigest()
    ):
        raise ValueError("Wrong injection profiles")
    if raw.get("task") != "screen" or any(
        lock["hashes"][key] not in raw["adapters"][name].values() for key in (screen_rank.CONFIG, screen_rank.WEIGHTS)
    ):
        raise ValueError("Wrong adapter")
    scores = raw["scores"].copy()
    if (
        set(scores) != {name, "base"}
        or np.shape(list(scores.values())) != (2, len(rows))
        or not np.isfinite(list(scores.values())).all()
    ):
        raise ValueError("Invalid Filter score matrix")
    train = forecast.read(folder / "learn.json")
    trees = ExtraTreesClassifier(
        n_estimators=600, min_samples_leaf=2, class_weight="balanced", random_state=screen_rank.SEED, n_jobs=1
    )
    trees.fit([q["vector"] for q in train], [q["label"] == "P" for q in train])
    scores["trees"] = trees.predict_proba(json.loads(payload))[:, 1]
    scores["snr"] = [q["vector"][4] for q in rows]
    return prospect.assign(rows, scores)


def fused(first, second):
    a, b = unique(first), unique(second)
    if a.keys() != b.keys() or not a:
        raise ValueError("Mismatch between tasks")
    out = {}
    for i, x in a.items():
        y = b[i]
        if x["survey"] != y["survey"] or x["ranks"]["snr"] != y["ranks"]["snr"]:
            raise ValueError("Check sample and signal ranks")
        row = {"tic": i, "survey": x["survey"], "scores": {}, "ranks": {}}
        for entry in ("scores", "ranks"):
            row[entry]["snr"] = x[entry]["snr"]
            for field, r in [("forecast", x), ("filter", y)]:
                for k, tag in [(screen_rank.MODEL, ""), ("trees", "_trees"), ("base", "_base")]:
                    row[entry][field + tag] = r[entry][k]
        out[i] = row
    for suffix in ("", "_base", "_trees"):
        key = "joint" + suffix
        for row in out.values():
            r = row["ranks"]
            row["scores"][key] = -r["forecast" + suffix] * r["filter" + suffix]
        for j, i in enumerate(sorted(out, key=lambda t: (-out[t]["scores"][key], t)), 1):
            out[i]["ranks"][key] = j
    return sorted(out.values(), key=lambda q: q["ranks"]["joint"])


def freeze(root, part):
    dest = root / part
    if (dest / "repeats.jsonl").exists():
        raise ValueError("Reserve already opened")
    meta = forecast.read(dest / "source.json")
    _, start, end = Path(meta["source"]).stem.split("-")
    record, leads = collect(root, part, int(start), int(end))
    if record != meta or leads != forecast.read(dest / "leads.json"):
        raise ValueError("Changed inputs")
    d, f = root.parent / "forecast", root.parent / "screen"
    if forecast.read(d / f"{part}.json") != deep_rank.examples(part, leads):
        raise ValueError("Unexpected repeat input")
    joint = fused(forecast.compare(d, part), filter_score(f, part, profile(part, leads)))
    stars = unique(leads)
    write_once(dest / "predictions.json", encode(joint))
    write_once(dest / "checks.json", encode([deep_rank.request(stars[q["tic"]]) for q in joint]))
    seal = {
        **record,
        "hashes": {k: digest(dest / k) for k in ("leads.json", "source.json", "predictions.json", "checks.json")},
        "forecast_output": digest(d / f"{part}.raw.json"),
        "filter_output": digest(f / f"{part}.raw.json"),
        "first_twenty": [x["tic"] for x in joint[:20]],
    }
    write_once(root / (part + ".lock.json"), (json.dumps(seal, indent=2, sort_keys=True) + "\n").encode())
    sys.stdout.write(f"{part} frozen with {len(joint)} clocks.\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--part", required=True)
    p.add_argument("--start", type=int)
    p.add_argument("--end", type=int)
    p.add_argument("step", choices=("build", "freeze", "score"))
    a = p.parse_args()
    if a.step == "build":
        build(a.root, a.part, a.start, a.end)
    elif a.step == "freeze":
        freeze(a.root, a.part)
    else:
        deep_rank.score(a.root, a.part)
