"""Freeze a single timing prediction per star across independent survey batches."""

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

from competition.planet.search import deep, deep_controls, forecast, prospect, scout_eval, triage
from competition.planet.search.prospect import digest, encode, unique, write_once

HERE = Path(__file__).parent
KEYS = ("period", "epoch", "duration")
NAME = forecast.MODEL
SPOC_SIGNATURE = "0bc3c89864c032ab0b4c939017764de2f7f07cf09fb9efb2ab45ce522954f919"


def preferred(peaks, radius):
    eligible = []
    for i, p in enumerate(peaks):
        if not p["vector"] or p["positive_sectors"] < 2:
            continue
        score = triage.priority(p, radius)
        if score is not None and math.isfinite(score):
            eligible.append((score, -i))
    if not eligible:
        return None
    return -max(eligible)[1]


def choose(root, group, start, end, part):
    if group not in ("faint", "bright", "spoc") or not part.isalnum():
        raise ValueError("Invalid group")
    if group == "spoc":
        prior = forecast.read(HERE / "cadence.lock.json")["hashes"]
        if any(digest(root / k) != h for k, h in prior.items()):
            raise ValueError("Two-minute cohort changed")
        sample = forecast.read(root / "stars.json")
    else:
        sample = deep_controls.read_locked(root, group)
    if group == "faint":
        _, sample = deep.samples(sample)
    if not 0 <= start < end <= len(sample):
        raise ValueError("Invalid range")
    tasks = unique(sample[start:end])
    seen = set()
    counts = Counter()
    leads = []
    path = root / f"{group}-{start}-{end}.jsonl"
    with path.open() as stream:
        for line in stream:
            d = json.loads(line)
            tic = d["tic"]
            if tic in seen or tic not in tasks:
                raise ValueError("Duplicate or unknown star")
            seen.add(tic)
            star = tasks[tic]
            if group == "spoc":
                deep_controls.check(d, {"tic": tic, "discovery": star["discovery"]}, (SPOC_SIGNATURE,))
                if any(m.get("product") != "SPOC2" for m in d["observed"]):
                    raise ValueError("Expected two-minute data")
                star = {**star, "radius": d.get("radius")}
            else:
                deep_controls.check(d, deep.request(star))
            if set(star["discovery"]) & set(star["held"] + star["unused"]) or set(star["held"]) & set(star["unused"]):
                raise ValueError("Visits reused")
            counts[d["status"]] += 1
            if d["status"] != "searched":
                if d["peaks"]:
                    raise ValueError("Unexpected peak")
                continue
            index = preferred(d["peaks"], star["radius"])
            if index is None:
                continue
            leads.append(
                {
                    **star,
                    "index": index,
                    "signal": d["peaks"][index],
                    "inverse": d["inverse"],
                    "brightening_period": d["brightening_period"],
                    "observed": d["observed"],
                    "meta": d["observed"][0],
                    "trials": d["trials"],
                    "errors": d["errors"],
                }
            )
    if seen != tasks.keys():
        raise ValueError("Incomplete discovery")
    counts.update(requested=len(tasks), eligible=len(leads))
    record = {"source": path.name, "source_sha256": digest(path), "part": part, "counts": dict(counts)}
    return record, sorted(leads, key=lambda x: x["tic"])


def examples(part, leads):
    return [{"tic": x["tic"], "survey": part, "vector": x["signal"]["vector"]} for x in leads]


def build(root, group, start, end, part):
    dest = root / part
    result, leads = choose(root, group, start, end, part)
    if dest.exists():
        raise ValueError("Already prepared")
    dest.mkdir()
    write_once(dest / "source.json", encode(result))
    write_once(dest / "leads.json", encode(leads))
    rows = examples(part, leads)
    for folder in ("scout2", "forecast"):
        forecast.save_inputs(root.parent / folder, part, rows)
    sys.stdout.write(f"{result}\n")


def combine(signals, scout, repeat):
    s, f = unique(scout), unique(repeat)
    if not s.keys() == f.keys() == unique(signals).keys():
        raise ValueError("Input and predictions differ")
    joint = []
    for x in signals:
        i = x["tic"]
        a, b = s[i], f[i]
        if a["scores"]["snr"] != b["scores"]["snr"]:
            raise ValueError("Signal mismatch")
        scores = {
            "scout": a["scores"][NAME],
            "forecast": b["scores"][NAME],
            "scout_base": a["scores"]["base"],
            "forecast_base": b["scores"]["base"],
            "scout_trees": a["scores"]["trees"],
            "forecast_trees": b["scores"]["trees"],
            "snr": a["scores"]["snr"],
            "joint": -0.5 * (a["ranks"][NAME] + b["ranks"][NAME]),
        }
        joint.append({"tic": i, "scores": scores, "ranks": {}})
    for key in joint[0]["scores"]:
        for rank, r in enumerate(sorted(joint, key=lambda a: (-a["scores"][key], a["tic"])), 1):
            r["ranks"][key] = rank
    return sorted(joint, key=lambda a: a["ranks"]["joint"])


def request(lead):
    return {"tic": lead["tic"], "held": lead["held"], "timing": {k: lead["signal"][k] for k in KEYS}}


def freeze(root, part):
    dest = root / part
    if (dest / "repeats.jsonl").exists():
        raise ValueError("Reserve already opened")
    meta = forecast.read(dest / "source.json")
    group, a, b = Path(meta["source"]).stem.split("-")
    record, leads = choose(root, group, int(a), int(b), part)
    if record != meta or leads != forecast.read(dest / "leads.json"):
        raise ValueError("Detection or sample changed")
    signals = examples(part, leads)
    scout, repeat = (root.parent / key for key in ("scout2", "forecast"))
    for d in (scout, repeat):
        if forecast.read(d / f"{part}.json") != signals:
            raise ValueError("Profile mismatch")
    raw = f"{part}.raw.json"
    hashes = forecast.read(HERE / "scout.lock.json")["sha256"]
    expected = hashes[f"{NAME}/adapter_model.safetensors"]
    if expected not in forecast.read(scout / raw)["adapters"][NAME].values():
        raise ValueError("Wrong Scout adapter")
    first = prospect.assign(signals, scout_eval.comparisons(scout, part))
    second = forecast.compare(repeat, part)
    joint = combine(signals, first, second)
    stars = unique(leads)
    checks = [request(stars[x["tic"]]) for x in joint]
    write_once(dest / "predictions.json", encode(joint))
    write_once(dest / "checks.json", encode(checks))
    seal = {
        **record,
        "hashes": {f: digest(dest / f) for f in ("leads.json", "predictions.json", "checks.json", "source.json")},
        "scout_output": digest(scout / raw),
        "forecast_output": digest(repeat / raw),
        "first_twenty": [x["tic"] for x in joint[:20]],
    }
    write_once(root / (part + ".lock.json"), (json.dumps(seal, indent=2) + "\n").encode())
    sys.stdout.write(f"{part} frozen with {len(checks)} requests.\n")


def mark(first, fit, sap):
    fixed = bool(fit and fit["n"] >= 3 and fit["snr"] >= 4 and fit["weakest_drop_snr"] >= 2.5)
    ratio = fit["depth_ppm"] / first["depth_ppm"] if fit else None
    raw = bool(sap and sap["n"] >= 3 and sap["snr"] >= 3)
    return {
        "available": bool(fit and fit["n"] >= 3),
        "fixed": fixed,
        "depth_ratio": ratio,
        "raw": raw,
        "supported": bool(fixed and raw and 0.35 <= ratio <= 2.5),
    }


def score(root, part):
    dest = root / part
    lock = forecast.read(HERE / (part + ".lock.json"))
    if digest(root / lock["source"]) != lock["source_sha256"] or any(
        digest(dest / k) != v for k, v in lock["hashes"].items()
    ):
        raise ValueError("Sealed inputs differ")
    leads = unique(forecast.read(dest / "leads.json"))
    tasks = unique(forecast.read(dest / "checks.json"))
    ranked = forecast.read(dest / "predictions.json")
    details = {}
    with (dest / "repeats.jsonl").open() as records:
        for line in records:
            r = json.loads(line)
            i = r["tic"]
            task = tasks[i]
            if lock["source"].startswith("spoc-") and (
                r.get("code") != SPOC_SIGNATURE or any(m.get("product") != "SPOC2" for m in r["observed"])
            ):
                raise ValueError("Unexpected SPOC test receipt")
            if i in details or request(leads[i]) != task or r["request"] != deep.digest(task):
                raise ValueError("Wrong or repeated request")
            visits = [m["sector"] for m in r["observed"]]
            if (
                not set(visits) <= set(task["held"])
                or len(set(visits)) != len(visits)
                or any(m["tic"] != i for m in r["observed"])
            ):
                raise ValueError("Wrong photometry")
            data = {}
            for key, fit in r["channels"].items():
                if any(fit[k] != task["timing"][k] for k in KEYS):
                    raise ValueError("Refit")
                data[key] = {k: v for k, v in fit.items() if k != "events"}
            details[i] = data
    if not details.keys() == tasks.keys() == leads.keys() == unique(ranked).keys():
        raise ValueError("Cohort mismatch")
    for x in ranked:
        tic = x["tic"]
        chan = details[tic]
        first = leads[tic]["signal"]
        x.update(
            **mark(first, chan.get("flux"), chan.get("sap")),
            channels=chan,
            period=first["period"],
            depth=first["depth_ppm"],
            discovery_snr=first["snr"],
        )
    scores = {}
    for key in ranked[0]["ranks"]:
        ordered = sorted(ranked, key=lambda x: x["ranks"][key])
        scores[key] = {}
        for n in (20, 100, len(ordered)):
            chunk = ordered[:n]
            scores[key][len(chunk)] = {k: sum(r[k] for r in chunk) for k in ("available", "fixed", "supported")}
    (dest / "metrics.json").write_bytes(encode(scores))
    (dest / "results.json").write_bytes(encode(ranked))
    first = "joint" if "joint" in scores else NAME
    sys.stdout.write(f"{part} {scores[first]}\n")
    for key, s in scores.items():
        sys.stdout.write(f"{key} {[(i, x['fixed'], x['supported']) for i, x in s.items() if i <= 100]}\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--part", required=True)
    p.add_argument("--group", choices=("faint", "bright", "spoc"))
    p.add_argument("--start", type=int)
    p.add_argument("--end", type=int)
    p.add_argument("step", choices=("build", "freeze", "score"))
    a = p.parse_args()
    if a.step == "build":
        build(a.root, a.group, a.start, a.end, a.part)
    elif a.step == "freeze":
        freeze(a.root, a.part)
    else:
        score(a.root, a.part)
