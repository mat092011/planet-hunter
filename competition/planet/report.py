"""Build the offline replay from complete scored pairs, including failures."""

import argparse
import json
import shutil
from itertools import batched, product
from pathlib import Path

from competition.planet.evidence import choices
from competition.planet.physics import solve


def interventions(row):
    """Precompute each distinct mass or radius once for the reader's manual choices."""
    host, period, depth, rv = choices(row)
    values = {n["id"]: n["data"] for n in row["notes"]}
    radius = {}
    mass = {}
    for h, d in product(host, depth):
        radius[h + d] = solve(values.get(h), None, values.get(d), None, row["claims"])["radius"]
    for h, p, k in product(host, period, rv):
        mass[h + p + k] = solve(values.get(h), values.get(p), None, values.get(k), row["claims"])["mass"]
    return {"radius": radius, "mass": mass}


def write_replay(destination: Path, payload: dict):
    """Write a static, account-free replay beside the saved numerical results."""
    shutil.copytree(Path(__file__).with_name("site"), destination)
    (destination / "results.js").write_text(
        "window.PLANET = " + json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )


def build(scores: Path, destination: Path, platform: str):
    report = json.loads((scores / "scores.json").read_text())
    summary = report["survey"]
    complete = "tuned" in summary["scores"]
    if not complete and report["split"] != "dev":
        raise ValueError("A preview must use development records")
    pairs = []
    sources = [f"{report['split']}-{seed}" for seed in report["seeds"]]
    if "field" in report:
        sources.append("field")
    for tag in sources:
        records = scores / f"{tag}.jsonl"
        rows = [json.loads(line) for line in records.read_text(encoding="utf-8").splitlines()]
        for a, b in batched(rows, 2):
            if a["pair"] != b["pair"]:
                raise ValueError("Mismatched IDs")
            pairs.append(
                {"scenario": a["scenario"], "rows": [a, b], "options": interventions(a), "field": tag == "field"}
            )
    if len(pairs) != summary["pairs"] + report.get("field", {}).get("pairs", 0):
        raise ValueError("Missing or duplicate results")
    description = "All pairs are available above."
    if len(report["seeds"]) > 1:
        description += f" The survey uses {len(report['seeds'])} independent draws."
    if complete:
        interval = summary["paired"]["bootstrap_95"]
        description += (
            f" Both models use the same four-token menu. The paired 95% bootstrap interval for the gain runs "
            f"from {100 * interval[0]:.1f} to {100 * interval[1]:.1f} percentage points."
        )
    if complete and "field" in report:
        field = report["field"]
        description += (
            f" On {field['pairs']} additional pairs written independently of the generator, pair accuracy was "
            f"{field['scores']['base']['pair']:.2%} before and {field['scores']['tuned']['pair']:.2%} after training."
        )
    payload = {
        "pairs": pairs,
        "total_pairs": summary["pairs"],
        "scores": summary["scores"],
        "summary": description,
        "transfer": report.get("field"),
        "platform": platform,
    }
    write_replay(destination, payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--platform", required=True, help="Verified platform usage for this run")
    args = parser.parse_args()
    build(args.scores, args.out, args.platform)


if __name__ == "__main__":
    main()
