# How to read the runs

The text files contain selected trainer and evaluator log lines. The JSON files preserve the full metrics by cohort and scenario. The training clock comes from Halo. The final line of each text file includes setup and any evaluation in the same process group.

## Model selection

Each completed candidate used the same training seed, 800 pairs, one epoch and 100 steps. The development survey used seed 123. We chose the candidate with the most complete pairs on development data.

| Run | Status vocabulary | Peak learning rate | Training seconds | Development pairs solved |
| --- | --- | ---: | ---: | ---: |
| A | Original | 0.00015 | 43.80 | No checkpoint |
| B | Original | 0.00015 | 62.75 | 17/30 |
| C | Varied | 0.00015 | 39.38 | 10/30 |
| D | Varied | 0.00004 | 50.98 | 19/30 |

A finished training but skipped the adapter save. B saved at the end of the epoch and kept the pretrained attention sinks. The [original](https://huggingface.co/datasets/mat092011/halo-planet-hunter/tree/d79c02da990c13747714b47e7567cbaa101b53e2) and [varied](https://huggingface.co/datasets/mat092011/halo-planet-hunter/tree/92f25385f1f0babdd38fa001b81c8c7dcf70236b) training sets have the same answers. Development, test and field files match byte for byte. The base solved 4 of 30 development pairs. The status rule knew the development vocabulary and solved all 30.

## Evaluation

We fixed the recipe, prompt, test cohorts and scoring code at commit `8b854900` before scoring D on the test sets. [confirm.json](confirm.json) records the first test. [replay.json](replay.json) comes from a second evaluation with the downloaded [adapter](https://huggingface.co/mat092011/halo-planet-hunter/tree/9139de40cb1a3df6f7c5c2ac7c930cac990801d3). Both runs produced byte-identical predictions on all 392 records. The repeat checks reproducibility and adds no independent samples.

| Survey seed | Base | D | Status rule |
| --- | ---: | ---: | ---: |
| 1907 | 3/60 | 50/60 | 3/60 |
| 2273 | 3/60 | 54/60 | 4/60 |
| 3121 | 2/60 | 48/60 | 4/60 |

Across the survey, D solved 144 pairs the base missed and lost none of the base's eight successes. The gain was 80 percentage points. The paired bootstrap interval runs from 73.9 to 85.6 points at 95% confidence. This measures variation over generated pairs at one training seed.

The individual field notes provide a harder test. D solved 8 of 16 pairs and missed all four that required resolving a replacement. Nacre-614 is an example in the [replay](https://huggingface.co/spaces/mat092011/halo-planet-hunter). The base solved none. The status rule solved two. These notes are fictional too.

## Reproduction checks

The [packaging log](package.txt) records two more checks on the same H200. The audit used the original Halo tree with the project directory added. The package used a clean archive of the submission. Both used the same cached snapshot and ran `python -m competition.planet.reproduce` without any Hub token. Each success line follows a byte comparison of all four output files against the first test. The complete command took 55.470 and 39.307 seconds respectively, including interpreter startup. The total process time also includes the diagnostic below.

## Unrelated tasks

After freezing the model we checked 100 short questions on addition, score lookup, medians, weekdays and uppercase conversion. Run `python -m competition.planet.controls` to repeat the [check](controls.json). We used the same chat template, greedy decoding without the menu, a 16-token limit and exact answers after trimming whitespace. The base answered 91 correctly and D answered 94. D gained four medians and lost one. These five small question sets cannot establish general capability or rule out other regressions.
