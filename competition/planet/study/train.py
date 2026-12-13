"""Train an attention adapter on the single or paired observations in the study plan."""

import argparse
from pathlib import Path

from competition.planet.study.logbook import CANDIDATES, TRAIN_SEED, training_rows
from competition.planet.train import prepare_rows, train


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--candidate", choices=CANDIDATES, required=True)
    parser.add_argument(
        "--seed", type=int, default=TRAIN_SEED, help="Change initialization and sampling, keep records"
    )
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    recipe = prepare_rows(args.out, training_rows(args.candidate), args.seed)
    if not args.prepare_only:
        train(recipe)


if __name__ == "__main__":
    main()
