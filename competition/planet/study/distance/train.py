"""Train the two placement arms with the fixed one-epoch Halo recipe."""

import argparse
from pathlib import Path

from competition.planet.study.distance.corpus import PLACEMENTS, SEEDS, training
from competition.planet.train import prepare_rows, train


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--placement", choices=PLACEMENTS, required=True)
    parser.add_argument("--seed", type=int, choices=SEEDS, required=True)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    recipe = prepare_rows(args.out, training(args.placement), args.seed)
    if not args.prepare_only:
        train(recipe)


if __name__ == "__main__":
    main()
