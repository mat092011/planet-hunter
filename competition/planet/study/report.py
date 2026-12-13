"""Build an offline replay from the scored synthetic records, with aggregate-only external checks."""

import argparse
import hashlib
import html
import json
import re
from itertools import batched
from pathlib import Path

from competition.planet.evidence import estimate
from competition.planet.report import interventions, write_replay
from competition.planet.scoring import metrics
from competition.planet.study.logbook import CANDIDATES, DIRECT, LINKED
from competition.planet.study.science import select, study_summary

MODEL = "mat092011/planet-hunter-evidence"


def _update_guide(destination: Path, study: dict):
    """Keep the text and links accurate even before a browser loads the replay."""
    file = destination / "index.html"
    text = file.read_text()
    for key, entry in (("model", "model"), ("data", "dataset"), ("code", "code")):
        url = html.escape(study[entry], quote=True)
        text, changes = re.subn(f'<a id="{key}-link" href="[^"]+">', f'<a id="{key}-link" href="{url}">', text)
        if changes != 1:
            raise ValueError(f"Expected one link for {key}")
    candidate = study["development"]["winner"]
    for key, command in (
        ("reproduce", "python -m competition.planet.study.reproduce"),
        ("train-command", f"python -m competition.planet.study.train --candidate {candidate} --out /tmp/planet"),
    ):
        tag = f'<code id="{key}">'
        text, changes = re.subn(tag + "[^<]+</code>", tag + command + "</code>", text)
        if changes != 1:
            raise ValueError(f"Expected one command for {key}")
    file.write_text(text)


def _rows(folder: Path, name: str, report: dict) -> list[dict]:
    file = folder / f"{name}.jsonl"
    if hashlib.sha256(file.read_bytes()).hexdigest() != report["predictions"][file.name]:
        raise ValueError(f"{name} no longer matches the original prediction digest")
    return [json.loads(line) for line in file.read_text().splitlines()]


def _projection(record: dict, secondary: dict, methods: tuple[str, ...], *, reverse: bool = False) -> dict:
    for key in ("id", "pair", "answer", "target", "claims", "scenario"):
        if record[key] != secondary[key]:
            raise ValueError(f"Different {key} across views")
    if record["notes"] != (secondary["notes"][::-1] if reverse else secondary["notes"]):
        raise ValueError("Unexpected change to the observing log")
    return {method: secondary[method]["ids"] for method in methods}


def _verify_rows(rows: list[dict], report: dict):
    """Check all plotted scores and recompute each estimate from its selected IDs."""
    if len(rows) != report["pairs"] * 2 or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Incomplete or duplicated observation records")
    for name, result in report["scores"].items():
        if metrics(rows, name) != result:
            raise ValueError(f"The {name} report differs from the records")
    for row in rows:
        for name in (*report["scores"], "truth"):
            if estimate(row, row[name]["ids"]) != row[name] or row["truth"]["ids"] != row["answer"]:
                raise ValueError(f"Evidence and estimates disagree for {name} on {row['id']}")


def _records(scores, checks, primary, supplementary):
    filed = []
    reversed_rows = []
    for seed in primary["seeds"]:
        filed.extend(_rows(scores, f"test-{seed}", primary))
        reversed_rows.extend(_rows(scores, f"test-{seed}-reverse", primary))
    average = _rows(checks, "average", supplementary)
    field = _rows(checks, "field", supplementary)
    _verify_rows(_rows(checks, "catalogue", supplementary), supplementary["catalogue"])
    _verify_rows(filed, primary["survey"])
    _verify_rows(average, supplementary["average"])
    _verify_rows(field, supplementary["field"])
    methods = tuple(primary["survey"]["scores"])
    if study_summary(filed, reversed_rows, list(methods)) != primary["survey"]:
        raise ValueError("The study summary differs from the original and reversed predictions")
    for row, reverse, joined in zip(filed, reversed_rows, average, strict=True):
        row["reverse"] = _projection(row, reverse, methods, reverse=True)
        row["average"] = _projection(row, joined, tuple(supplementary["average"]["scores"]))
    pairs = []
    for rows, source in ((filed, "survey"), (field, "field")):
        for a, b in batched(rows, 2):
            options = interventions(a)
            if options != interventions(b) or a["pair"] != b["pair"]:
                raise ValueError("The pair changed one or more measured quantities")
            pairs.append({"scenario": a["scenario"], "field": source == "field", "rows": [a, b], "options": options})
    return pairs


def build(args):
    if not all(re.fullmatch(r"main|[a-f0-9]{40}", s) for s in (args.model_revision, args.data_revision)):
        raise ValueError("Use main or the full Hub revision")
    primary = json.loads((args.scores / "scores.json").read_text())
    supplementary = json.loads((args.checks / "scores.json").read_text())
    general = json.loads(args.general.read_text())
    echo = json.loads(args.echo.read_text())
    for key in ("adapters", "arc_sha256", "arc_revision"):
        if echo[key] != general[key]:
            raise ValueError(f"The ARC check differs in {key}")
    for name in ("base", "legacy", "tuned"):
        if general[name]["arc"] != echo[name]["strict"]:
            raise ValueError(f"Different strict ARC scores for {name}")
    numerical = json.loads(args.numerical.read_text())
    differences = json.loads(args.numerical.with_name("residuals.json").read_text())
    development = json.loads(args.development.read_text())
    winner = select(development)
    if primary["split"] != "test" or development["adapters"][winner] != primary["adapters"]["tuned"]:
        raise ValueError("Expected the development winner on test data")
    for key in ("legacy", "tuned"):
        if not primary["adapters"][key] == supplementary["adapters"][key] == general["adapters"][key]:
            raise ValueError(f"The {key} files differ between checks")
    if numerical["planets"] != supplementary["catalogue"]["pairs"]:
        raise ValueError("Mismatched archive samples")
    if differences["absolute_bin_lower_bounds"] != [0.0, 0.01, 0.05, 0.2]:
        raise ValueError("Unexpected residual bin edges")
    if any(sum(values) != numerical["planets"] for values in differences["counts"].values()):
        raise ValueError("Missing or repeated archive differences")
    survey = primary["survey"]
    delta = survey["paired"]["bootstrap_95"]
    data = {
        "pairs": _records(args.scores, args.checks, primary, supplementary),
        "total_pairs": survey["pairs"],
        "scores": survey["scores"],
        "transfer": supplementary["field"],
        "platform": args.platform,
        "summary": (
            "The main score covers three independent draws and one locked training seed. "
            f"The paired 95% bootstrap interval for the gain over the base runs from {100 * delta[0]:.1f} "
            f"to {100 * delta[1]:.1f} percentage points. It measures variation over synthetic pairs."
        ),
        "rule": (
            "The original keyword rule matches the target and rejects a short vocabulary of negative statuses. "
            "It cannot follow cross-references. The earlier adapter used 1,600 records with mostly local decisions."
        ),
        "study": {
            "development": {
                "models": CANDIDATES,
                "counts": development["training_rows"],
                "results": development["survey"]["robustness"],
                "winner": winner,
                "pairs": development["survey"]["pairs"],
            },
            "survey": survey,
            "direct": DIRECT,
            "linked": LINKED,
            "average": supplementary["average"]["scores"],
            "catalogue": supplementary["catalogue"]["scores"],
            "numerical": numerical,
            "bins": differences["counts"],
            "general": general,
            "echo": {k: echo[k]["label_or_exact_line"] for k in ("base", "legacy", "tuned")},
            "model": f"https://huggingface.co/{MODEL}/tree/{args.model_revision}",
            "dataset": f"https://huggingface.co/datasets/{MODEL}/tree/{args.data_revision}",
            "code": f"https://github.com/mat092011/{'halo-private' if args.private_review else 'halo'}/tree/planet-v2/competition/planet/study",
        },
    }
    write_replay(args.out, data)
    _update_guide(args.out, data["study"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("scores", "checks", "general", "echo", "numerical", "development", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--platform", required=True, help="Verified platform usage")
    parser.add_argument("--model-revision", default="main")
    parser.add_argument("--data-revision", default="main")
    parser.add_argument("--private-review", action="store_true")
    build(parser.parse_args())


if __name__ == "__main__":
    main()
