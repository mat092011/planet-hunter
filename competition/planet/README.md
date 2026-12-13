# Planet Hunter · Original survey

The [current entry](study/README.md) measures the newer Varied adapter against this earlier
model and the unmodified checkpoint. Use the [current reproduction guide](study/RUN.md)
to compare them. This page preserves the original study. Its older Hub links may require
access to the private review snapshots. The current model includes the earlier adapter
in `previous/`, and the dataset includes its training messages in `controls/legacy.jsonl.gz`.

A transit gives a planet's radius if the stellar radius is known. A radial velocity measurement contributes to its mass estimate. A retracted velocity fit should therefore change one estimate while leaving the other alone. Planet Hunter asks whether an adapter can learn to make this distinction from the observing log.

Team lead: @mat092011. This project is for the White Circle Halo Competition, track `ft-gpt-oss`. All targets and observations are fictional.

## What the model does

The catalogue supplies a typed record for each measurement, including units and an uncertainty. The text of each note states its status and target. GPT-OSS picks an ID or a dash in each of four slots. A dash means no unique current measurement qualifies. The prompt lists all candidates by type. It omits the planet claims, scenario, pair ID and reference decisions.

The same decoder restricts the base and the adapter to the displayed choices. It generates four tokens greedily, one per slot, with Halo's GPT-OSS multiturn template. A fixed function looks up the chosen values, converts units, propagates errors and flags claims. The adapter only learns to select evidence. The experiment does not fit raw light curves or train a model to do arithmetic.

For an example, suppose a transit blocks 100 ppm of the light of a Sun-sized star. Its radius ratio is 0.01. If the only velocity fit becomes an upper limit, the radius remains about 1.09 Earth radii. The velocity limit alone cannot supply a mass estimate.

## Reproduction

Run from the root of this branch in the public Halo 1.3.1 Hopper image with an H200. To evaluate the selected weights, run

```bash
python -m competition.planet.reproduce
```

This command fetches the two adapter files by revision, verifies both hashes and prints the path to a fresh output directory. It uses no Hub token. During private review, cache the [snapshot](https://huggingface.co/mat092011/halo-planet-hunter/tree/9139de40cb1a3df6f7c5c2ac7c930cac990801d3) under your own account first. See the [run log](results/) for model selection and replay checks.

The original Halo commit predates the evaluator. To repeat the comparison on that library, start from a full clone of the `space` branch. Export the original tree to a temporary directory and add only the evaluator folder. The recorded checks used cached weights.

```bash
set -eo pipefail
base=$(mktemp -d)
git -c core.autocrlf=false archive f46dfdbb0bd1217101ed308fd449485d0602d01e | tar -xf - -C "$base"
git -c core.autocrlf=false archive HEAD competition/planet | tar -xf - -C "$base"
(cd "$base" && python -m competition.planet.reproduce)
```

To retrain, use an empty directory on persistent scratch for outputs. The example uses /tmp.

```bash
python -m competition.planet.train --out /tmp/planet
python -m competition.planet.evaluate --adapter /tmp/planet/adapter --out /tmp/scores
```

The first command prepares the exact training messages, resolves the paths in [recipe.yaml](recipe.yaml), runs Halo SFT and copies the final PEFT adapter. The model revision is pinned. The second command scores the untouched base, the adapter and a target and status rule. To score only the base, replace `--adapter /tmp/planet/adapter` with `--base-only`. The output directory must be new. For development runs add `--split dev --seeds 123 --pairs 30`. A separate command builds the replay from the saved measurements.

```bash
python -m competition.planet.report --scores /tmp/scores --out /tmp/replay --platform "One H200 on Modal"
```

Open the exported index.html locally. The replay contains every survey pair. Select **Your pick**, then **Start from LoRA**. Clear just the depth to see why the radius disappears while the mass stays fixed. The same calculator supplies every combination. Append `?pair=field-Nacre-614&record=B#replay` to the file URL to open a failed replacement. These cases have their own scores in scores.json. To generate only the dataset, use `--prepare-only` on the training command, then run

```bash
python -m competition.planet.dataset --train-file /tmp/planet/train.jsonl --out /tmp/export
```

## How to read the results

The training set has 800 pairs. Each pair holds the measurements fixed and changes one evidence choice. For 160 training pairs and 36 survey pairs, two notes change together to alter that choice. Training, development and test surveys have different catalogues, layouts and wording. The main test contains 60 pairs per seed, using 1907, 2273 and 3121. Codex wrote a separate set of 16 pairs with cross-references across notes. These cases probe transfer beyond the generator. No test cases enter training.

- **Pair accuracy** requires the right four decisions in both versions. One wrong choice fails the pair.
- **Record accuracy** requires all four IDs in a single record. Choice accuracy counts each slot separately.
- **Flag accuracy** requires both mass and radius checks to agree with the reference. A correct flag can mask a wrong estimate.
- **Unsupported estimates** count numeric predictions when the reference lacks enough information. **Recovered estimates** count exact numeric results with matching errors and flags among the measurable quantities.
- **Paired uncertainty** resamples whole pairs 4,000 times at a fixed seed. This interval describes variation over synthetic observations. It excludes training variance and uncertainty about real surveys.

The rule matches the target and removes negative phrases seen in training and development. With complete knowledge of the synthetic vocabulary, a lookup table can solve the regular survey. The rule's performance depends on vocabulary coverage. The reference calculator given the correct IDs is an upper bound by construction. It supplies the answers, so its score cannot establish scientific validity. Independent numerical checks include a Sun and Earth analogue and a two-body orbit.

## Physics and sources

For stellar radius R, depth fraction d and stellar gravitational parameter GM, the planet radius is R times the square root of d. The planet's gravitational parameter is K times the cube root of P(GM)² divided inside the root by 2π. K is the stellar velocity semi-amplitude in metres per second and P the period in seconds. The assumptions are a dark planet, uniform disk, no dilution, an edge-on circular orbit and negligible planet mass. A claim is inconsistent when it differs by more than three combined standard deviations. Unknown means one of the required inputs is missing or ambiguous.

The [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/docs/poet_calculations.html) describes the two relations. The calculator uses [IAU nominal radii and mass parameters](https://doi.org/10.3847/0004-6256/152/2/41) and [first-order propagation of independent errors](https://physics.nist.gov/cuu/Uncertainty/combination.html). The model is [OpenAI GPT-OSS 20B](https://huggingface.co/openai/gpt-oss-20b/tree/6cee5e81ee83917806bbde320786a8fb61efebee). Codex (GPT-6) wrote the generator and challenge cases. The training labels come from code. No real catalogue or external training corpus was used.
