# Planet Hunter | From signal to evidence

[Observatory and writeup](https://huggingface.co/spaces/mat092011/planet-hunter-search) · [Named candidate](CANDIDATE.md) · [Repeat audit](AUDIT.md) · [Evidence study](../study/README.md)

A star gets dimmer every four days. Would you spend a night on a telescope to find out why?
This part of Planet Hunter measures dips, ranks which ones are likely to repeat, then checks
whether the source and shape support a planet interpretation. The experiments share one
Halo post-training entry, `ft-gpt-oss`, led by @mat092011. The [primary command](../study/RUN.md)
and evidence adapter stay fixed.

**First case to try.** Open TIC 294671640 in the observatory. Switch from the discovery
visits to the extra visits. Compare the curves of a dark object and a faint pair of eclipsing
stars. The dip persisted, but the two shapes are hard to distinguish. For a known source
mix-up, open TIC 468406500 and compare both stars in the ground-based observations.

## Which part does the model handle?

| Step | Inputs and decision | Where to check |
| --- | --- | --- |
| Find a dip | Fold stellar brightness at trial periods, refine a box or transit profile and measure individual events. | [Kepler controls](KEPLER.md), [multi-year search](DEEP.md), [transit fits](TRANSIT_FIT.md) |
| Plan follow-up | Give GPT-OSS-20B anonymous numerical summaries. Rank by the difference in next-token logits. Keep the original, signal strength and tree models as controls. | [Scout](SCOUT.md), [Forecast](REPEATS.md), [Filter](TRANSIT_SCREEN.md), [transfer](TRANSFER.md) |
| Test a prediction | Save the proposed time, period and duration and all scores before opening reserved data. Retain every eligible profile in the comparison. | [Ten field cohorts](SURVEYS.md), [later cool-star extension](EXTENSION.md), [22 score archives](packets.py) |
| Challenge the source | Test other periods, inspect the lost light on the detector, compare stars and check for earlier reports. | [Audit](AUDIT.md), [images](EXTERIOR.md), [ground data](NORTH.md), [catalogs](CATALOGS.md), [literature](LITERATURE.md) |
| Update the estimate | Translate measurements and explicit review decisions into menus. The original evidence adapter selects records or abstains. A calculator handles the arithmetic. | [257 TESS cases](FIELD_READER.md), [limitations](CANDIDATE.md) |

On the separate 25,345-profile survey, Forecast recovered **364 repeats in 1,000 reviews**,
versus 46 for base GPT-OSS, 356 for ExtraTrees and 249 for signal strength. This outcome
allows an independent search to recover the period. Counting only the saved timing gives
222, 22, 239 and 128. On the later eight batches, holding the timing fixed, the combined
trees led with **509 in 800**, followed by Forecast with 486. Different searches have
different selection rules. Avoid pooling the denominators. A repeat can be a stellar eclipse.

The original evidence reader solved both menus on 252 of 257 field cases. These decisions
were supplied by rules. A deterministic implementation that sees the same rules is the
natural reference. The test asks whether the language model follows the notes.

## Reproduce the survey offline

Use the repository root. Download the two search snapshots with the Hugging Face CLI
in a separate environment. A private preview requires access to the repositories.
The downloads total about 0.73 GB. Leave space to unpack one batch at a time.

```bash
hf download mat092011/planet-hunter-search --revision a49ceadf7d0efa7da0bab45aafa44938090a95fe --local-dir models
hf download mat092011/planet-hunter-search --repo-type dataset --revision 2a98b72d492fd2ac78326a62f45549bc43b494cb --local-dir discovery
```

Use CPython 3.12 for the CPU analysis. Keep this environment separate from the Halo image.
Set the two thread limits for small matrix calculations.

```bash
python3.12 -m venv .research
source .research/bin/activate
python -m pip install -r competition/planet/search/requirements-analysis.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest discover -s competition/planet/search -t . -p 'test_*.py'
python -m competition.planet.search.replay --root discovery --models models
python -m competition.planet.search.packets --root discovery deep2
python -m competition.planet.search.packets --root discovery
python -m competition.planet.search.ledger --root discovery
```

- `replay` verifies SHA-256 manifests, regenerates the training examples and rescores
  the saved model outputs, including paired resampling. Use `--quick` for a shorter check.
  The archived [Kepler commitment](historical.lock.json), prompts and model outputs
  must match byte for byte. Windows and Linux differed in the last binary digit of
  three recomputed log scores. The replay counts such differences and accepts at most
  one adjacent floating-point step per derived score. All ranks, choices, quantities
  and signal strengths must still match exactly.
- `deep2` is the batch containing TIC 294671640. Omitting its name replays all 22 batches.
  The [locks](deep2.lock.json) preserve what was known before checking the reserve.
- `ledger` reconciles the 2,164 fixed repeats, measured ranks and repeat counts.
  The [evidence guide](https://huggingface.co/datasets/mat092011/planet-hunter-search/blob/2a98b72d492fd2ac78326a62f45549bc43b494cb/evidence/README.md) explains how to rerun image localization and
  compare the two physical explanations offline from the dataset's `evidence` directory.

The unit suite also has optional [timing checks](TIMING.md) that require the cached
public control files. Set `HALO_TIMING_CACHE` to that cache to include them.
See the [compact result files](results/) for the comparisons used in the manifest.

## Detect and verify a signal from fresh light curves

Follow [Search a star](HUNT.md) to process a new batch or try the example below.
It downloads 13 discovery visits, finds a peak without a supplied period, matches
the 40 inputs to an archived prediction and checks seven different visits. Use a
new path for `first-star`. New targets need fresh GPU scores.

```bash
python -m competition.planet.search.hunt example --root discovery --out first-star
```

For an independent measurement from the original TESS images, allow network access
and use a new scratch folder. This downloads detector pixels for the 43 visits,
checks the recorded inputs and remeasures the 270 selected events with a separate
sky subtraction. It requires no model weights.

```bash
python -m competition.planet.search.reextract --root discovery --work fresh-frames
```

With the same images, [predict the timing of each season](ARRIVAL.md) using
only the other three. The report includes joint uncertainty in the prediction
and the observed dip.

## Re-run or train the rankers

Use the original Halo Hopper 1.3.1 image and one H200. These commands start in the
checkout with the snapshots mounted at the same paths. Use new output paths. The
scorer measures the base model first. The adapter key in the JSON is the local
folder name. For comparison with `forecast/external.raw.json`, match `models` to
`e3s3217`. Compare the input and adapter digests and both score vectors. Timing varies.

```bash
python -m competition.planet.search.scout_predict --forecast --adapter models --data discovery/forecast/external.vectors.json --out scores.json
python -m competition.planet.search.scout_fit --forecast --data discovery/forecast/train.json --out run-forecast --epochs 3 --seed 3217
python -m competition.planet.search.scout_predict --forecast --adapter run-forecast/adapter --data discovery/forecast/external.vectors.json --out refit.json
```

See the [model card](cards/model.md) for all five training runs, the
[training sets](cards/dataset.md) for Scout and Filter commands and the
[feature prompt](scout_text.py) for units and ordering. The training code builds
the messages, checks their token boundaries and invokes Halo's SFT script.
The standalone research utilities need no modifications to Halo.

On 13 December 2026 a fresh [H200 comparison](results/primary-replay.json)
reproduced all six original evidence prediction digests in 206.09 seconds.
We also [rescored and retrained Forecast](results/forecast-replay.json) from
the submitted inputs. The 129-step verification fit took 53.66 trainer seconds
and produced the same adapter SHA-256. Both reruns reproduced all 2,928 base
and 2,928 tuned margins. To verify the score digest, serialize the `scores`
dictionary with Python's `json.dumps(scores, sort_keys=True, separators=(",", ":"))`,
encode as UTF-8 and compute SHA-256. Rerunning the same seed checks the build.
It adds no independent evidence about the sky.

## Evidence and limits

The [source record](CANDIDATE.md) gives the measured period, alternative explanations,
the limits of catalog checks and windows for follow-up. The nickname `nastya_sunnygirl`
applies only to this project. A matching signal on the sky could still come from a
faint unresolved stellar pair. We claim neither confirmation nor priority.
Try the [Gaia companion search](GAIA.md) to see how added stars change the
response. The [11 small-radius proposals](SMALL.md) show how often the next
pointing fails to give usable evidence.
Compare the [resolved neighbor cases](NORTH.md), [grazing fit](GRAZING.md),
[alternate cycles](GAIA269.md), [blended double star](PAIR.md) and
[rediscovery of a previously reported peak](COMPANIONS.md).

The search uses public NASA Kepler and TESS photometry, catalog products and
published measurements. Source links, dates and coverage are recorded alongside
each test and in the [data card](cards/dataset.md). Keep the original survey
credits with derived measurements. Repeating an archive query later can return
different rows. The visualization displays saved measurements and model responses.
No new observations or model calls are made by the browser.
