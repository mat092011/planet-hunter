"""Run a TESS search from calibrated QLP light curves through a sealed reserve test."""

import argparse
import csv
import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path

import requests

from competition.planet.search import deep, deep_rank, deep_reserve, packets, prospect

EXAMPLE = {
    "tic": 294671640,
    "radius": 0.453786,
    "discovery": [31, 36, 61, 62, 64, 66, 69, 87, 90, 95, 96, 97, 98],
    "held": [35, 37, 63, 65, 67, 89, 93],
}
EVIDENCE = ("targets.json", "detections.json", "proposals.json", "vectors.json", "scores.json")


def read(path):
    return json.loads(path.read_bytes())


def save(folder, name, data):
    prospect.write_once(folder / name, prospect.encode(data))


def validate(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Provide a nonempty JSON list of stars")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(EXAMPLE):
            raise ValueError("Each target needs only tic, radius, discovery and held")
        tic, radius = row["tic"], row["radius"]
        if type(tic) is not int or not 0 < tic < 10**16 or tic in seen:
            raise ValueError("Expected distinct positive TIC identifiers")
        if type(radius) not in (int, float) or not math.isfinite(radius) or radius <= 0:
            raise ValueError("Expected positive stellar radius in solar units")
        seen.add(tic)
        visits, held = row["discovery"], row["held"]
        if not isinstance(visits, list) or not isinstance(held, list) or len(visits) < 2 or not held:
            raise ValueError("Use at least two discovery visits and one held visit")
        if any(type(s) is not int or not 1 <= s <= 98 for s in visits + held):
            raise ValueError("Use integer QLP sector numbers 1 through 98")
        if len(set(visits + held)) != len(visits + held):
            raise ValueError("Repeated sector or shared discovery and held data")


def observations_match(row, task, expected):
    sectors = [m["sector"] for m in row["observed"]]
    if (
        row["tic"] != task["tic"]
        or row["request"] != deep.digest(task)
        or any(m["tic"] != task["tic"] for m in row["observed"])
        or len(sectors) != len(set(sectors))
        or not set(sectors) <= set(expected)
    ):
        raise ValueError("Unexpected observations")


def select(targets, detections):
    validate(targets)
    proposals = []
    for star, result in zip(sorted(targets, key=lambda x: x["tic"]), detections, strict=True):
        observations_match(result, deep.request(star), star["discovery"])
        if result["status"] != "searched":
            continue
        index = deep_rank.preferred(result["peaks"], star["radius"])
        if index is not None:
            proposals.append({**star, "signal": result["peaks"][index]})
    return proposals


def detect(out, targets, cache, client):
    """The detector sees a radius and discovery visits only. Archive all misses."""
    validate(targets)
    out.mkdir(parents=True, exist_ok=False)
    save(out, "targets.json", targets)
    detections = []
    for star in sorted(targets, key=lambda x: x["tic"]):
        result = deep.scan(deep.request(star), client, cache)
        detections.append(result)
    proposals = select(targets, detections)
    save(out, "detections.json", detections)
    save(out, "proposals.json", proposals)
    vectors = [row["signal"]["vector"] for row in proposals]
    if any(len(v) != 40 or not all(math.isfinite(x) for x in v) for v in vectors):
        raise ValueError("Expected forty finite measurements")
    prospect.write_once(out / "vectors.json", json.dumps(vectors, allow_nan=False).encode())
    sys.stdout.write(
        f"Proposed signals: {len(proposals)}. Targets searched: {len(targets)}. See detections.json for omissions.\n"
    )
    return proposals


def archived(out, root, proposals):
    """Recover the previously committed scores only for an exact match to the worked example."""
    if len(proposals) != 1 or read(out / "targets.json") != [EXAMPLE]:
        raise ValueError("Use the H200 scorer for other inputs")
    with zipfile.ZipFile(root / "batches/deep2.zip") as z:

        def load(name):
            raw = z.read(name)
            packets.validate(name, raw, packets.inventory("deep2")[name])
            return json.loads(raw)

        leads = load("deep/deep2/leads.json")
        scores = load("forecast/deep2.raw.json")
        ranked = load("deep/deep2/predictions.json")
    (i,) = [j for j, r in enumerate(leads) if r["tic"] == EXAMPLE["tic"]]
    original = leads[i]
    vectors = [r["signal"]["vector"] for r in leads]
    if hashlib.sha256(json.dumps(vectors, allow_nan=False).encode()).hexdigest() != scores["input_sha256"]:
        raise ValueError("Historical vectors do not match model input")
    current = read(out / "detections.json")[0]
    if (
        current["observed"] != original["observed"]
        or any(original[key] != value for key, value in EXAMPLE.items())
        or vectors[i] != proposals[0]["signal"]["vector"]
    ):
        raise ValueError("The remeasured light curves or model inputs differ from the original run")
    (reference,) = [r for r in ranked if r["tic"] == EXAMPLE["tic"]]
    fresh = {k: scores[k] for k in ("adapters", "task", "batch_size")}
    fresh.update(
        input_sha256=prospect.digest(out / "vectors.json"),
        cases=1,
        scores={key: [v[i]] for key, v in scores["scores"].items()},
        archived={"batch": "deep2", "cases": len(leads), "ranking": reference},
    )
    if fresh["scores"]["e3s3217"][0] != reference["scores"]["forecast"]:
        raise ValueError("Archived score does not match the ranking")
    save(out, "scores.json", fresh)


def ordered(proposals, vectors, scores):
    """Use only the nominated Forecast adapter. Retain the comparison with the same base."""
    if not proposals or [r["signal"]["vector"] for r in proposals] != json.loads(vectors):
        raise ValueError("Missing or changed input vectors")
    if scores["input_sha256"] != hashlib.sha256(vectors).hexdigest() or scores["cases"] != len(proposals):
        raise ValueError("Wrong scores for this input")
    if scores.get("task") != "forecast" or len(scores["adapters"]) != 1:
        raise ValueError("Use one Forecast adapter")
    (key,) = scores["adapters"]
    expected = read(packets.HERE / "results/forecast-replay.json")["adapters"]["e3s3217"]
    if scores["adapters"][key] != expected or set(scores["scores"]) != {"base", key} or key == "base":
        raise ValueError("Wrong Forecast checkpoint or score keys")
    margins = scores["scores"]
    if any(len(v) != len(proposals) or not all(math.isfinite(x) for x in v) for v in margins.values()):
        raise ValueError("Invalid margins")
    rows = deep_rank.examples("new", proposals)
    order = prospect.assign(
        rows, {"e3s3217": margins[key], "base": margins["base"], "snr": [r["vector"][4] for r in rows]}
    )
    stars = {r["tic"]: r for r in proposals}
    if len(stars) != len(rows):
        raise ValueError("Repeated candidate")
    return [{**r, "request": deep_rank.request(stars[r["tic"]])} for r in order]


def seal(out):
    if (out / "reserve.json").exists():
        raise ValueError("Use a new discovery folder")
    proposals = select(read(out / "targets.json"), read(out / "detections.json"))
    if read(out / "proposals.json") != proposals:
        raise ValueError("Selected signal changed")
    rows = ordered(proposals, (out / "vectors.json").read_bytes(), read(out / "scores.json"))
    save(out, "ranking.json", {"inputs": {name: prospect.digest(out / name) for name in EVIDENCE}, "rows": rows})
    digest = prospect.digest(out / "ranking.json")
    sys.stdout.write(f"Ranking SHA-256 {digest}\n")
    return digest


def verify(out, digest, cache, client):
    """Observe the previously held sectors without changing the predicted clock or selection."""
    if prospect.digest(out / "ranking.json") != digest:
        raise ValueError("Changed ranking")
    ranked = read(out / "ranking.json")
    if ranked["inputs"] != {name: prospect.digest(out / name) for name in EVIDENCE}:
        raise ValueError("Changed evidence")
    if (out / "reserve.json").exists() or (out / "review.csv").exists():
        raise FileExistsError("Results already recorded")
    stars = read(out / "targets.json")
    validate(stars)
    source = {r["tic"]: r for r in stars}
    proposals = read(out / "proposals.json")
    scores = read(out / "scores.json")
    if ranked["rows"] != ordered(proposals, (out / "vectors.json").read_bytes(), scores):
        raise ValueError("Scores or requests changed")
    by_tic = {r["tic"]: r for r in proposals}
    results, table = [], []
    for row in ranked["rows"]:
        tic, task = row["tic"], row["request"]
        if task["held"] != source[tic]["held"]:
            raise ValueError("Held visit mismatch")
        measurement = deep_reserve.observe(task, client, cache)
        observations_match(measurement, task, source[tic]["held"])
        if any(any(fit[k] != v for k, v in task["timing"].items()) for fit in measurement["channels"].values()):
            raise ValueError("The prediction must remain fixed")
        signal = by_tic[tic]["signal"]
        fit, sap = (measurement["channels"].get(name) for name in ("flux", "sap"))
        marks = deep_rank.mark(signal, fit, sap)
        results.append({**measurement, "test": marks})
        table.append(
            {
                "tic": tic,
                "batch_size": len(proposals),
                "forecast_rank": row["ranks"]["e3s3217"],
                "base_rank": row["ranks"]["base"],
                "snr_rank": row["ranks"]["snr"],
                "forecast_margin": row["scores"]["e3s3217"],
                "period_days": signal["period"],
                "epoch_btjd": signal["epoch"],
                "duration_hours": 24 * signal["duration"],
                "discovery_ppm": signal["depth_ppm"],
                "held_ppm": fit["depth_ppm"] if fit else None,
                "held_snr": fit["snr"] if fit else None,
                "held_events": fit["n"] if fit else 0,
                "observed_visits": len(measurement["observed"]),
                "requested_visits": len(task["held"]),
                **marks,
                "host": "unverified",
                "prior_reports": "unchecked",
                "planet_radius": "withheld",
            }
        )
        if "archived" in scores:
            history = scores["archived"]
            original = history["ranking"]
            if original["tic"] != tic:
                raise ValueError("Check archived target")
            table[-1].update(
                archive_size=history["cases"],
                archive_forecast_rank=original["ranks"]["forecast"],
                archive_base_rank=original["ranks"]["forecast_base"],
                archive_joint_rank=original["ranks"]["joint"],
            )
    save(out, "reserve.json", {"ranking_sha256": digest, "results": results})
    with (out / "review.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    sys.stdout.write(f"Fixed repeats: {sum(r['fixed'] for r in table)}/{len(table)}. No planet confirmation.\n")
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)
    for step in ("example", "detect", "rank", "verify"):
        sub = steps.add_parser(step)
        sub.add_argument("--out", type=Path, required=True, help="Working folder for this batch")
        if step != "rank":
            sub.add_argument("--cache", type=Path, help="Reusable cache of QLP FITS files")
        if step == "example":
            sub.add_argument("--root", type=Path, required=True, help="Downloaded survey dataset")
        elif step == "detect":
            sub.add_argument("--targets", type=Path, required=True)
        elif step == "verify":
            sub.add_argument("--seal", required=True, help="SHA-256 printed at ranking")
    args = parser.parse_args()
    out = args.out
    if args.step == "rank":
        seal(out)
        return
    cache = args.cache or out / "cache"
    with requests.Session() as client:
        if args.step == "example":
            proposals = detect(out, [EXAMPLE], cache, client)
            archived(out, args.root, proposals)
            clock = seal(out)
            summary = verify(out, clock, cache, client)
            sys.stdout.write(json.dumps(summary[0], indent=2) + "\n")
        elif args.step == "detect":
            detect(out, read(args.targets), cache, client)
        else:
            verify(out, args.seal, cache, client)


if __name__ == "__main__":
    main()
