"""Add an interactive analysis to the reading-order Space without changing published inputs."""

import argparse
import html
import json
import re
import shutil
from decimal import ROUND_HALF_UP, Decimal
from itertools import batched
from pathlib import Path

from competition.planet.evidence import GROUPS, question
from competition.planet.observations import KINDS
from competition.planet.study.distance.audit import locked, source_path
from competition.planet.study.distance.evaluate import replay
from competition.planet.study.distance.inputs import AUTHORS, DIRECTORY
from competition.planet.study.distance.measure import METHODS, attach
from competition.planet.study.extension.space import ORIGINAL, _insert, _values
from competition.planet.study.reproduce import MODEL

ORIGINAL_SITE = ORIGINAL | {"order.css", "order.js", "order.html"}
PAGES = DIRECTORY / "site"


def project(row: dict, reversed_row: dict, index: int, fact: str) -> dict:
    """Keep one numerical result per distinct four-ID answer, including every saved choice."""
    values = {}
    for view in (row, reversed_row):
        for method in ("truth", *METHODS):
            answer = view[method]
            key = " ".join(answer["ids"])
            data = _values(answer)
            if key in values and values[key] != data:
                raise ValueError(f"Different calculations for the same IDs in {row['id']}")
            values[key] = data
    return {
        "idx": index,
        "fact": fact,
        "truth": " ".join(row["answer"]),
        "rule": " ".join(row["rule"]["ids"]),
        "values": values,
    }


def pack(name: str, pair: tuple[dict, dict], outputs: list[dict], offset: int, facts: dict) -> dict:
    """Present A before B even when the fixed inference order places version B first."""
    versions = {}
    for idx, row in enumerate(pair, offset):
        side = int(row["id"].rsplit("-", 1)[-1])
        scored, reverse = attach(name, row, outputs[idx])
        fact = facts[row["target"]][side] if name in AUTHORS else ""
        versions[side] = row, project(scored, reverse, idx, fact)
    a, left = versions[0]
    b, right = versions[1]
    [focus] = [i for i, (x, y) in enumerate(zip(a["answer"], b["answer"], strict=True)) if x != y]
    notes = []
    for x, y in zip(a["notes"], b["notes"], strict=True):
        if any(x[key] != y[key] for key in ("id", "kind", "data")):
            raise ValueError(f"Different measurements in the pair {a['pair']}")
        line = [x["id"], KINDS.index(x["kind"]), x["text"]]
        if x["text"] != y["text"]:
            line.append(y["text"])
        notes.append(line)
    changes = 2 if name == "survey" and a["scenario"] == "revision" else 1
    if sum(len(n) == 4 for n in notes) != changes:
        raise ValueError(f"Expected {changes} changed notes in {a['pair']}")
    return {
        "group": "authored" if name in AUTHORS else name,
        "source": name,
        "target": a["target"],
        "id": a["pair"],
        "event": a["scenario"],
        "focus": focus,
        "notes": notes,
        "sides": [left, right],
    }


def cases(groups: dict, outputs: list[dict], facts: dict) -> list:
    result = []
    offset = 0
    for name, rows in groups.items():
        for pair in batched(rows, 2):
            result.append(pack(name, pair, outputs, offset, facts))
            offset += 2
    if offset != len(outputs):
        raise ValueError("Unmatched predictions")
    return result


def instruction() -> str:
    return question({"target": "{target}", "notes": []}).split("\n\n")[0]


def payload(results: Path, source: Path) -> dict:
    replay(results, source)
    groups = locked(source)
    raw = json.loads((results / "scores.json").read_text())
    published = json.loads((DIRECTORY / "results/scores.json").read_text())
    if raw["prediction_sha256"] != published["prediction_sha256"]:
        raise ValueError("The fixed example text and scores require the original recorded choices")
    facts = {}
    for name in AUTHORS:
        items = json.loads((source / f"{name}.json").read_text(encoding="utf-8-sig"))
        for item in items:
            facts[item["target"]] = item["facts"]
    outputs = [json.loads(line) for line in (results / "answers.jsonl").read_text().splitlines()]
    packed = cases(groups, outputs, facts)
    if len(packed) != 440:
        raise ValueError("The seven cohorts should produce 440 views of pairs")
    return {"report": raw, "cases": packed, "labels": GROUPS, "instruction": instruction()}


def _sign(n: float) -> str:
    """Keep the static label consistent with the browser's toFixed(1), including exact ties."""
    points = Decimal.from_float(n * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return f"{points:+.1f}".replace("-", "−") if n else "0.0"


def render(data: dict, code: str, text: str, finding: str) -> str:
    """Inline both the interactive projection and the exact downloadable prediction file."""
    report = data["report"]
    effect = report["authored"]["contrasts"]["distant_minus_same"]
    low, high = map(_sign, effect["bootstrap_95"])
    links = {
        "@@DATA@@": f"https://huggingface.co/datasets/{MODEL}/tree/{report['dataset_revision']}/distance",
        "@@MODEL@@": f"https://huggingface.co/{MODEL}/tree/{report['new_revision']}/distance",
        "@@DELTA@@": _sign(effect["mean_rate_difference"]),
        "@@LIMITS@@": f"The 95% interval runs from {low} to {high} points.",
        "@@FINDING@@": finding,
    }
    page = (PAGES / "distance.html").read_text()
    for marker, value in links.items():
        page = _insert(page, marker, html.escape(value))
    if page.count("@@CODE@@") != 2 or "<" in text:
        raise ValueError("Unexpected code references or unsafe raw predictions")
    page = page.replace("@@CODE@@", html.escape(code, quote=True))
    encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    page = _insert(page, "@@OBSERVATIONS@@", encoded)
    return _insert(page, "@@CHOICES@@", text)


def platform_text(runs: list[dict]) -> str:
    """Keep the original figures intact and give the two follow-ups their own accounting."""
    if len(runs) != 4 or any(r["optimizer_steps"] != 960 or r["examples"] != 15360 for r in runs):
        raise ValueError("Check all four training records before reporting usage")
    seconds = sum(Decimal(str(r["reported_train_runtime"])) for r in runs)
    return (
        "The reading order check used one Modal H200 for 60 authored and 120 survey pairs. "
        f"The placement experiment added four fits on one H200 at a time, with {seconds:,.1f} "
        "trainer seconds in total, excluding setup and evaluation. On one H200, eight models "
        "each read 64 authored pairs, two placements of 128 synthetic pairs and 120 survey pairs "
        "in both orders. That produced 14,080 four-choice replies."
    )


def build(site: Path, results: Path, out: Path, source: Path | None = None):
    if {p.name for p in site.iterdir()} != ORIGINAL_SITE:
        raise ValueError("Expected the nine-file reading order replay")
    data = payload(results, source or source_path())
    index = (site / "index.html").read_text()
    [code] = re.findall(r'<a id="code-link" href="([^"]+)">', index)
    text = (results / "answers.jsonl").read_text()
    addition = (DIRECTORY / "SPACE.md").read_text().strip()
    finding = addition.split("\n\n")[1]
    page = render(data, code + "/distance", text, finding)
    old = '<p><a href="order.html">Follow-up · What if the model reads the log twice? →</a></p>'
    new = '<p><a href="distance.html">Follow-up · Where does the ruling belong? →</a></p>'
    index = _insert(index, old, old + "\n            " + new)
    platforms = platform_text(json.loads((DIRECTORY / "fits.json").read_text())["runs"])
    compute = '<p id="compute"></p>'
    index = _insert(index, compute, compute + "\n            <p>" + html.escape(platforms) + "</p>")
    order = (site / "order.html").read_text()
    anchor = '<section id="design">'
    pointer = '<p><a href="distance.html">Next experiment · Where does the ruling belong? →</a></p>'
    order = _insert(order, anchor, anchor + "\n      " + pointer)
    out.mkdir(exist_ok=False, parents=True)
    for name in ORIGINAL_SITE - {"index.html", "README.md", "order.html"}:
        shutil.copyfile(site / name, out / name)
    for name in ("distance.css", "distance.js"):
        shutil.copyfile(PAGES / name, out / name)
    (out / "distance.html").write_text(page)
    (out / "index.html").write_text(index)
    (out / "order.html").write_text(order)
    card = (site / "README.md").read_text().rstrip()
    card = _insert(card, "## Platforms used", "## Platforms used\n\n" + platforms)
    (out / "README.md").write_text(card + "\n\n" + addition + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True, help="The reading order replay directory")
    parser.add_argument("--results", type=Path, required=True, help="Saved raw predictions and scores")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="Local copy of the four files under distance/")
    args = parser.parse_args()
    build(args.site, args.results, args.out, args.source)


if __name__ == "__main__":
    main()
