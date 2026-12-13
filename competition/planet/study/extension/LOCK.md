# Inputs fixed before inference

The [design](PLAN.md) was recorded at `84338103` after the results on the
first 20 field cases and before the investigator read these new logs.
The agreement check and two-order average do not change the weights.
All four models use the same test questions and visible choices.

## Data

Two separate Codex authors wrote 30 pairs each with no examples, training
data or model results. Both had the question wording, a common format
and the planned balance of interventions. Each file was staged unchanged.
A separate Codex review read the original and modified notes with their
keys hidden, then compared the four selected slots for each log to the
supplied indices. They agreed for all 120 logs. This checks internal clarity
and is not an expert review of the astronomy.

[Input hashes](inputs.json) pin the [new revision](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/e274dd4eeb922a1f2ba9ed4b13fc13de4f7f454e/order)
of the dataset. The [first revision](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/08452927d7112e8b2d22bceda5c751c90c4dfea6)
remains the source for training, selection and the primary survey. The only
changes are an appended data card and the two new files. The [data card
addition](DATA.md) explains the annotations. The input hashes also cover
the ordered records, answers and prompts in both directions for each cohort.

| Cohort | Pairs | Distinct full notes | Prompt tokens in either order |
| --- | ---: | ---: | ---: |
| North | 30 | 229 | 269 to 429 |
| South | 30 | 232 | 258 to 415 |
| Synthetic control | 120 | 843 | 255 to 445 |

The two authors supplied 401 distinct measurements. The paired edits leave
30 masses and 20 radii unsupported. The other 190 quantities are recoverable.
The control uses seed 583079 and the original test language. Its vocabulary
is shared with earlier surveys. It measures the effect of this decoding
change under the familiar survey design.

The [audit](audit.json) covers the original training systems, both larger
versions of the training curriculum, development and test surveys in both
experiments, and the previous two sets of separately written cases.
No named target, full prompt, complete note or set of measured values was
shared across splits. One individual numerical reading in South also occurs
in the training systems used by Expanded and Varied. One control reading
occurs in development. Neither new authored set shares an individual reading
with development. We retained every pair.

## How to check

Run in the [same public image](../RUN.md). The optional `--source` points
to a local copy of the exact `order/` directory. The evaluator checks the
file hashes and rendered inputs before loading any weights.

```bash
python -m competition.planet.study.extension.audit
run=$(mktemp -d)
python -m competition.planet.study.extension.evaluate --out "$run/order"
python -m competition.planet.study.extension.evaluate --replay "$run/order"
```

The last command needs no GPU. Each entry in `answers.jsonl` contains a
record ID and the three answers for each model, in original, reversed and
averaged order. Replay derives agreement and applies both simple baselines
before comparing all results, including the paired intervals.
