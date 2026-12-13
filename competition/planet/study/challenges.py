"""Score the fixed selectors on separately authored logs, hypothetical reviews and a two-order decoder."""

import argparse
import json
import sys
import time
from pathlib import Path

import torch

from competition.planet.inference import load_tokenizer, predict
from competition.planet.reproduce import SHA256
from competition.planet.scoring import paired_interval, record, summarize
from competition.planet.study.catalogue import packets, read_archive
from competition.planet.study.evaluate import digests, groups, predictors, visible, write_predictions
from competition.planet.study.science import science_counts
from competition.planet.study.transfer import transfer_pairs


def compare(adapters: dict[str, Path], out: Path, archive: Path | None, sources: Path | None):
    """Independent cohorts retain their own denominators. A second ordering never adds samples."""
    start = time.monotonic()
    out.mkdir(parents=True, exist_ok=False)
    files = {name: digests(folder) for name, folder in adapters.items()}
    if files["legacy"] != SHA256:
        raise ValueError("Expected the original D adapter")
    datasets = {"field": transfer_pairs(), "average": [r for draw in groups("test").values() for r in draw]}
    if archive:
        systems, meta = read_archive(archive.read_bytes())
        if sources and json.loads(sources.read_text()) != meta:
            raise ValueError("Catalogue sources differ from the reference")
        datasets["catalogue"] = packets(systems)
    report = {"hardware": torch.cuda.get_device_name(), "adapters": files, "predictions": {}}
    outputs = {tag: {} for tag in datasets}
    tokenizer = load_tokenizer()
    for name, model in predictors(adapters):
        for tag, rows in datasets.items():
            averaged = tag == "average"
            prompts = [visible(row) for row in rows]
            outputs[tag][name] = predict(model, tokenizer, prompts, 4 if averaged else 8, both_orders=averaged)
            sys.stdout.write(f"{name} {tag} {len(rows)} rows, {time.monotonic() - start:.1f} s elapsed\n")
            sys.stdout.flush()
    methods = ["base", *adapters, "rule"]
    for tag, rows in datasets.items():
        results = outputs[tag]
        scored = [record(row, **{m: r[i] for m, r in results.items()}) for i, row in enumerate(rows)]
        filename = f"{tag}.jsonl"
        report["predictions"][filename] = write_predictions(out / filename, scored)
        report[tag] = summarize(scored, methods)
        report[tag]["science"] = {name: science_counts(scored, name) for name in methods}
        report[tag]["vs_legacy"] = paired_interval(scored, "tuned", "legacy")
        sys.stdout.write(f"{tag} {json.dumps(report[tag]['scores'])}\n")
    report["seconds"] = time.monotonic() - start
    (out / "scores.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--legacy", type=Path, required=True)
    parser.add_argument("--tuned", type=Path, required=True)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--sources", type=Path)
    args = parser.parse_args()
    if args.sources and not args.csv:
        parser.error("--sources requires --csv")
    compare({"legacy": args.legacy, "tuned": args.tuned}, args.out, args.csv, args.sources)


if __name__ == "__main__":
    main()
