# Reproducing the decision placement comparison

Use the repository root on branch `planet-v2` inside
`public.ecr.aws/whitecircle/halo:hopper-1.3.1`. The comparison uses one H200.
The main submission still runs the [original evaluator](../RUN.md). This
comparison is an additional experiment. It does not choose a checkpoint.

## Evaluate the eight models

```bash
python -m competition.planet.study.distance.evaluate --out "$HALO_DATA_ROOT/placement-eval"
```

Choose a new output directory. The command checks [the pinned snapshots](lock.json)
and [the inputs](inputs.json) before loading a model. It reads the unmodified
base first, then D, Varied, the repeat and each of the four new adapters in turn.
All models receive the same 880 logs and 880 reversed views, in batches of eight.
Each response contains four choices. This gives 14,080 responses. The keyword
and always-abstain controls use the same calculator.

The Hub downloads use no account credentials. Until release, the pinned files
must be available in the local cache. The verified run used a prepopulated
cache offline. A cold download of GPT-OSS takes extra time.

## Check the scores without a GPU

```bash
python -m competition.planet.study.distance.evaluate --replay competition/planet/study/distance/results
```

This command reads the four small authored files from the pinned dataset.
Use `--source /path/to/distance` for a local copy. No model is downloaded.
It verifies the prediction digest, both renderings of each log, all scores and
intervals. Each line in [answers.jsonl](results/answers.jsonl) is one log.
A line contains the cohort, log ID and two answers per model in original and
reversed order. Use the cohort and ID together. Two views of the same synthetic
log deliberately share an ID.

| Output key | Weights |
| --- | --- |
| `base` | Unmodified GPT-OSS-20B |
| `legacy` | Earlier adapter D |
| `tuned` | Original selected Varied, seed 8219 |
| `repeat` | Varied training repeat, seed 14557 |
| `same_8219`, `same_14557` | Ruling on a note in the affected group |
| `distant_8219`, `distant_14557` | Ruling on a note in another group |

## Recreate the data and fit the adapters

```bash
set -eu
run=$(mktemp -d "$HALO_DATA_ROOT/placement.XXXXXX")
python -m competition.planet.study.distance.audit --out "$run/inputs.json"
cmp "$run/inputs.json" competition/planet/study/distance/inputs.json
for fit in same_8219 distant_8219 distant_14557 same_14557
do
  python -m competition.planet.study.distance.train \
    --placement "${fit%_*}" --seed "${fit#*_}" --out "$run/$fit"
done
```

The audit reconstructs the earlier splits, so it also needs the prior order
files. For local data pass `--previous /path/to/order` as well as `--source`
to the audit. It checks the complete training messages, token boundaries,
label reader, disjointness and prompt lengths. To regenerate the JSONL
and YAML without training, add `--prepare-only` to each training command.

The four fits use independent one-epoch runs. For each placement, the
training data stay byte-identical across seeds. The seed affects model
initialization and the trainer. The final adapter appears under
`$run/$fit/adapter`. Check [the original training record](fits.json)
for measured times and digests. Computation on other hardware or software
can change the weights. The evaluation command checks exact saved weights
to protect the registered comparison from substitutions.

## Build the interactive analysis

Use the nine-file reading order build from the
[original run guide](../RUN.md#add-the-separate-study-of-reading-order).
Keep the same scratch directory for the following step.

```bash
python -m competition.planet.study.distance.space \
  --site "$run/complete" \
  --results competition/planet/study/distance/results \
  --out "$run/placement-site"
```

The builder verifies the saved choices and metrics before embedding them.
It adds an inspector and two navigation links. The original prediction files
are left intact. The browser replays recorded decisions. It performs no
inference and sends no text to another service.

## Checks and corrections

We rebuilt the audit file and all four training commands with
`--prepare-only` from the locked comparison commit `1e681fcd`. The inputs
matched byte for byte. The generated recipes matched the original recipe
with the specified seed, scratch dataset and output paths. We also checked
the decompressed training files from the pinned dataset.

The [preflight](PREFLIGHT.md) describes the training launcher check. A
separate check of a clean Halo checkout also needed to resolve both paths
before comparing them. All 62 imported Halo modules then resolved to the
unmodified checkout, with the evaluator outside it.

With artificial test replies, an early page builder assumed every pair
edited a single note. A revision in the survey control edits two notes
to change one choice. The page now shows both. The static and interactive
percentages also use the same rounding rule at a half tenth of a point.
These display changes leave the prompts, answers and scoring unchanged.
