# Reproducing Planet Hunter

Use the repository root on branch `planet-hunter` and the public Halo Hopper image
`public.ecr.aws/whitecircle/halo:hopper-1.3.1`. We used one Modal H200 per GPU job.
The image includes all dependencies. Keep the checkout as the working directory.
Use an empty scratch location with room for GPT-OSS and the experiment outputs.

## Score the submitted weights

```bash
python -m competition.planet.study.reproduce
```

The command creates a new output directory and prints its path. It reads the pinned model revision
from [hub.json](results/hub.json). It checks the SHA-256 digests of the config and weights for
each adapter. It checks the winner against the [selection record](results/selection.json).
Each of three draws uses a fresh set of synthetic pairs. The unmodified base runs before any adapter
is attached. The earlier, selected and repeat adapters then run one at a time. The evaluator writes
scores and six JSONL prediction files covering the original and reversed versions of every record.
It prints the names of files whose bytes differ from the original measurement.

The public path uses no account credentials. Until release, the exact private snapshots must
already be present in the Hugging Face cache. Our checks used cached weights with the Hub
offline. A cold download of the base model takes additional time.

### Clean base checkout

The original Halo commit predates this task. Use the scorer from the submitted Git branch
as a separate directory on Python's import path, after the base checkout. This leaves the
base checkout unchanged.

```bash
set -eo pipefail
base=$(mktemp -d)
task=$(mktemp -d)
git archive f46dfdbb0bd1217101ed308fd449485d0602d01e | tar -xf - -C "$base"
git archive HEAD competition/planet | tar -xf - -C "$task"
(cd "$base" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$base:$task" python -m competition.planet.study.reproduce)
```

The submitted branch keeps Halo's trainer and model loading code unchanged. The primary baseline
is the unmodified checkpoint in the same process, on the same inputs and with the same decoder.
The clean-tree runs check that the package is self-contained.

## Train from scratch

```bash
set -eo pipefail
run=$(mktemp -d)
python -m competition.planet.study.train --out "$run/varied" --candidate varied --seed 8219
python -m competition.planet.study.train --out "$run/repeat" --candidate varied --seed 14557
```

The command generates the training messages inside the selected directory. It sets the chosen seed
and resolves the relative data and output paths in the [recipe](recipe.yaml) before launching
`scripts/training/sft.py`. Add `--prepare-only` to generate messages without training.
Both training seeds use the same file with SHA-256
`ff334fa7bcbd3b382e0846d187f57e0ec0671f1ba3f21f18056fa1acc482a4e3`.
Training on a GPU can vary across runs. Reproducing the exact score uses the recorded adapters.

To repeat the full development comparison, run the following in the same shell after training
Varied. Set `MODEL` to the downloaded model repository at the pinned revision below.
The comparison checks the original adapter D against its recorded hash. To retrain D for a
separate experiment, run `python -m competition.planet.train --out "$run/legacy"`.

```bash
old="$MODEL/previous"
for method in single paired double mirror expanded
do
  python -m competition.planet.study.train --candidate "$method" --out "$run/$method"
done
python -m competition.planet.study.evaluate --split dev --out "$run/development" \
  --adapter legacy="$old" --adapter single="$run/single/adapter" \
  --adapter paired="$run/paired/adapter" --adapter double="$run/double/adapter" \
  --adapter mirror="$run/mirror/adapter" --adapter expanded="$run/expanded/adapter" \
  --adapter varied="$run/varied/adapter"
```

## Rebuild the dataset

```bash
python -m competition.planet.study.export --candidate varied \
  --train-file "$run/varied/train.jsonl" --out "$run/dataset"
(cd "$run/dataset" && sha256sum --check SHA256SUMS)
diff -u competition/planet/study/results/dataset-checksums.txt "$run/dataset/SHA256SUMS"
```

The [dataset snapshot](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/08452927d7112e8b2d22bceda5c751c90c4dfea6)
contains all the synthetic training and evaluation inputs. Each compressed control holds one
alternate training file. The exporter checks the selected file against its reconstruction.
The study checked all six controls against their corresponding Halo inputs after decompression.

## Draw fresh questions for review

The optional [review tool](draw.py) produces fresh systems in the same held-out survey style.
Choose an unused integer seed before generating anything. Use a positive multiple of 40 pairs.
The tool rejects study seeds and stops on a split overlap. It never replaces a seed automatically.

```bash
python -m competition.planet.study.draw generate --seed "$SEED" --pairs 120 --out "$run/review"
```

Send only the `user` field of each shuffled `questions.jsonl` row to the model, one record per
conversation. Store the corresponding prompt digest in `id` and the four returned IDs or dashes
as a space-separated string in `reply`. Save one such JSON object per line in `responses.jsonl`.
Keep `key.jsonl` separate until scoring. The calculator and model are unnecessary for scoring
the evidence choices themselves.

```bash
python -m competition.planet.study.draw score \
  --key "$run/review/key.jsonl" --responses "$run/review/responses.jsonl"
```

Missing or invalid responses count as errors. Unknown and duplicate prompt digests stop scoring.
This tool supports independent review. The reported comparisons come from the prespecified
test draws and use a shared constrained decoder.

## Other checks

Set `MODEL` to a local copy of the
[measured adapter repository](https://huggingface.co/mat092011/planet-hunter-evidence/tree/9315b7a5b0e3ca31d5be738cb9d1efc4b8e548be).
Use its root as the tuned adapter and the two subdirectories as controls. Start with a new
scratch location if you only want the evaluation.

```bash
run=$(mktemp -d)
old="$MODEL/previous"
python -m competition.planet.study.evaluate --split test --out "$run/scores" \
  --adapter legacy="$old" --adapter tuned="$MODEL" --adapter repeat="$MODEL/repeat"
python -m competition.planet.study.general --legacy "$old" --tuned "$MODEL" --out "$run/general.json"
python -m competition.planet.study.echo --legacy "$old" --tuned "$MODEL" \
  --original "$run/general.json" --out "$run/echo.json"
python -m competition.planet.study.catalogue --out "$run/archive" \
  --reference competition/planet/study/results/sources.json
python -m competition.planet.study.residuals --csv "$run/archive/archive.csv" \
  --out "$run/archive/residuals.json"
python -m competition.planet.study.challenges --legacy "$old" --tuned "$MODEL" \
  --csv "$run/archive/archive.csv" --sources "$run/archive/sources.json" --out "$run/checks"
```

The general check fetches the pinned ARC file without credentials, validates its hash and stores
aggregate scores only. The catalogue query uses the public archive. If a row has changed, the
reference check stops. Use `--csv /path/to/archived-response.csv` with `catalogue` to supply a
saved copy of the original response. To measure a later catalogue independently, omit
`--reference` and use a separate output directory. Such a query is a new comparison.
The residual diagnostic requires the original row identities and hashes. The transfer and
two-order checks can run without any catalogue by omitting both `--csv` and `--sources` from
`challenges`.

## Build the interactive writeup

The replay needs the original catalogue diagnostics and three sets of predictions from the
preceding section. It verifies all plotted predictions and aggregates. The Space contains only
synthetic cases and summary measurements. Replace the platform text when reporting a different run.

```bash
python -m competition.planet.study.report \
  --scores "$run/scores" --checks "$run/checks" --general "$run/general.json" --echo "$run/echo.json" \
  --numerical "$run/archive/numerical.json" \
  --development competition/planet/study/results/selection.json \
  --model-revision 9315b7a5b0e3ca31d5be738cb9d1efc4b8e548be --data-revision 08452927d7112e8b2d22bceda5c751c90c4dfea6 \
  --platform "Modal CPU jobs prepared the data, checked split boundaries and tested the calculator. Modal ran each training and evaluation job on one H200 to keep the hardware fixed. The six candidates and one training repeat used 1,994 trainer seconds in total. This excludes the four earlier attempts, evaluation, setup and package checks. The H200 runs scored 160 development pairs, 360 test pairs, 20 field pairs and 80 simulated catalogue reviews." --out "$run/site"
cp competition/planet/study/cards/space.md "$run/site/README.md"
```

Open `index.html` in the output directory. The page replays saved answers and recalculates
from precomputed combinations of measurements. It runs without a server or model credentials.

## Add the separate study of reading order

The [registered follow-up](extension/PLAN.md) uses additional fictional notes from the
[second data snapshot](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/e274dd4eeb922a1f2ba9ed4b13fc13de4f7f454e/order).
The following commands check the file hashes and rendered prompts before rescoring the
logged decisions. The replay and site build can both run on CPU. Use the same shell and
the six original Space files prepared in the previous step.

```bash
saved=competition/planet/study/extension/results
python -m competition.planet.study.extension.evaluate --replay "$saved"
python -m competition.planet.study.extension.space --site "$run/site" \
  --results "$saved" --out "$run/complete"
```

Open `index.html` in the new directory to reach both studies. Use
`python -m competition.planet.study.extension.evaluate --out "$run/new-order"` on one
H200 to regenerate the follow-up from the four selectors. Replace `"$saved"` with
`"$run/new-order"` to rescore that run. The Space builder requires the original
prediction digest so that the printed examples and measured counts stay accurate.

## Tests

```bash
ruff check .
ruff format --check competition/planet
python -m pytest -p tests.conftest -m cpu competition/planet/test_*.py competition/planet/study -q
```

These are the Halo image tests of the original evidence experiments. The
[search analysis suite](../search/README.md) runs separately with the astronomy
and data analysis libraries listed there.
