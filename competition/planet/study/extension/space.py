"""Add the follow-up to an existing replay without touching its primary data or scripts."""

import argparse
import html
import json
import re
import shutil
from itertools import batched
from pathlib import Path

from competition.planet.observations import KINDS
from competition.planet.study.extension.audit import locked
from competition.planet.study.extension.evaluate import replay
from competition.planet.study.extension.logs import DIRECTORY
from competition.planet.study.extension.measure import MODELS, attach

ORIGINAL = {"README.md", "demo.js", "index.html", "results.js", "study.js", "style.css"}
PAGES = DIRECTORY / "site"


def structure(rows: list[dict]) -> dict:
    """Audit the background candidates and edit location after scoring, without reading predictions."""
    sole_changed = sole_unchanged = other_group = 0
    for a, b in batched(rows, 2):
        [focus] = [kind for kind, x, y in zip(KINDS, a["answer"], b["answer"], strict=True) if x != y]
        [edited] = [n["kind"] for n, m in zip(a["notes"], b["notes"], strict=True) if n["text"] != m["text"]]
        other_group += edited != focus
        for kind in KINDS:
            count = sum(note["kind"] == kind for note in a["notes"])
            sole_changed += count == 1 and kind == focus
            sole_unchanged += count == 1 and kind != focus
    return {"sole_changed": sole_changed, "sole_unchanged": sole_unchanged, "edit_elsewhere": other_group}


def _values(item: dict) -> list:
    estimates = [item["result"][key] for key in ("mass", "radius")]
    return [None if x["value"] is None else [x["value"], x["sigma"]] for x in estimates]


def _projection(row: dict, model: str) -> dict:
    one = row[f"{model}_single"]
    reverse = row[f"{model}_reverse"]
    both = row[f"{model}_agreement"]
    return {
        "one": one["ids"],
        "reverse": reverse["ids"],
        "both": both["ids"],
        "values": _values(one),
        "checked": _values(both),
    }


def _package(rows: list[dict], report: dict) -> dict:
    scores = report["scores"]
    names = ("correct_pairs", "unsupported", "missing", "recovered", "available", "missed", "wrong", "returned")
    summary = {k: {name: score[name] for name in names} for k, score in scores.items()}
    if report["pairs"] * 2 != len(rows):
        raise ValueError("Incomplete observation pairs in the follow-up")
    return {"pairs": report["pairs"], "scores": summary, "tradeoff": report.get("tradeoff")}


def payload(results: Path, source: Path | None = None) -> dict:
    replay(results, source)
    sets = locked(source)
    raw = json.loads((results / "scores.json").read_text())
    published = json.loads((DIRECTORY / "results/scores.json").read_text())
    if raw["prediction_sha256"] != published["prediction_sha256"]:
        raise ValueError("The fixed example text and scores require the original recorded choices")
    if structure(sets["north"] + sets["south"]) != {"sole_changed": 0, "sole_unchanged": 96, "edit_elsewhere": 6}:
        raise ValueError("Recheck the comparison with the earlier field cases")
    predictions = iter(json.loads(line) for line in (results / "answers.jsonl").read_text().splitlines())
    records = []
    summary = {}
    for group, rows in sets.items():
        report = raw["control"] if group == "control" else raw["authored"][group]
        summary[group] = _package(rows, report)
        for first, second in batched(rows, 2):
            changed = [a["id"] for a, b in zip(first["notes"], second["notes"], strict=True) if a["text"] != b["text"]]
            for side, row in zip("AB", (first, second), strict=True):
                scored = attach(row, next(predictions))
                records.append(
                    {
                        "group": group,
                        "target": row["target"],
                        "side": side,
                        "notes": [[n["id"], n["text"]] for n in row["notes"]],
                        "changed": changed,
                        "answer": row["answer"],
                        "reference": _values(scored["truth"]),
                        "models": {name: _projection(scored, name) for name in MODELS},
                    }
                )
    summary["authored"] = _package(sets["north"] + sets["south"], raw["authored"])
    return {"logs": records, "groups": summary}


def _insert(text: str, marker: str, value: str) -> str:
    if text.count(marker) != 1:
        raise ValueError(f"Expected exactly one occurrence of {marker!r}")
    return text.replace(marker, value)


def build(site: Path, results: Path, out: Path, source: Path | None = None):
    if {p.name for p in site.iterdir()} != ORIGINAL:
        raise ValueError("Expected the six original replay files")
    bundle = payload(results, source)
    index = (site / "index.html").read_text()
    [code] = re.findall(r'<a id="code-link" href="([^"]+)">', index)
    results_link = code + "/extension"
    data = json.dumps(bundle, separators=(",", ":"), ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    page = (PAGES / "order.html").read_text()
    page = _insert(page, "@@CODE@@", html.escape(results_link, quote=True))
    page = _insert(page, "@@LOGS@@", data)
    anchor = '<p id="field-result"></p>'
    link = '<p><a href="order.html">Follow-up · What if the model reads the log twice? →</a></p>'
    index = _insert(index, anchor, anchor + "\n            " + link)
    masthead = '<div class="headline" id="headline" hidden>'
    hub = '<a class="small" href="order.html">New test · One unsupported estimate avoided, ten correct ones lost →</a>'
    end = "          </div>\n        </div>\n      </div>\n    </div>"
    before, after = index.split(masthead)
    if not after.startswith("\n") or end not in after:
        raise ValueError("Expected the main survey score")
    after = after.replace(end, end.replace("</div>", "</div>\n          " + hub, 1), 1)
    index = before + masthead + after
    card = (site / "README.md").read_text().rstrip()
    addition = (DIRECTORY / "SPACE.md").read_text().strip()
    out.mkdir(exist_ok=False, parents=True)
    for name in ORIGINAL - {"index.html", "README.md"}:
        shutil.copyfile(site / name, out / name)
    for name in ("order.css", "order.js"):
        shutil.copyfile(PAGES / name, out / name)
    (out / "order.html").write_text(page)
    (out / "index.html").write_text(index)
    (out / "README.md").write_text(card + "\n\n" + addition + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True, help="Primary six-file Space")
    parser.add_argument("--results", type=Path, required=True, help="Scored follow-up and recorded choices")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="Local copy of the order/ dataset folder")
    args = parser.parse_args()
    build(args.site, args.results, args.out, args.source)


if __name__ == "__main__":
    main()
