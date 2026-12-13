---
base_model: openai/gpt-oss-20b
library_name: peft
language:
- en
tags:
- lora
- astronomy
- time-series
- white-circle-halo
datasets:
- mat092011/planet-hunter-search
---

# Planet Hunter | Ranking TESS signals

White Circle Halo Competition · Team lead: @mat092011 · ft-gpt-oss

[Interactive investigation](https://huggingface.co/spaces/mat092011/planet-hunter-search) · [Data and recorded predictions](https://huggingface.co/datasets/mat092011/planet-hunter-search) · [Code](https://github.com/mat092011/halo/tree/planet-hunter/competition/planet/search) · [Original evidence adapter](https://huggingface.co/mat092011/planet-hunter-evidence)

The default adapter is **Forecast**. A period search proposes a dip in a TESS light curve. Can a separate observing window recover it? Forecast receives 40 anonymous measurements, including a binned profile. The score is the model’s next-token logit for R minus its logit for U. Large positive values place a signal earlier in the review queue. Eclipsing stars, detector artifacts and other variables can also recur. The score has no probability calibration.

## Adapters in this repository

| Folder | Training task | Examples | Epochs | Seed |
| --- | --- | ---: | ---: | ---: |
| Root | Forecast, recover versus fail to recover | 684 | 3 | 3217 |
| `scout/e3s3217` | Scout, known planet host versus false positive at a matching period | 869 | 3 | 3217 |
| `scout/e1s3217` | Shorter Scout development run | 869 | 1 | 3217 |
| `scout/e3s5437` | Scout training repeat | 869 | 3 | 5437 |
| `filter/e3s3217` | Filter, recover an injected planetary transit versus other outcomes | 4,861 | 3 | 3217 |

Each run starts independently from [GPT-OSS-20B](https://huggingface.co/openai/gpt-oss-20b/tree/6cee5e81ee83917806bbde320786a8fb61efebee) on one Modal NVIDIA H200. Halo trains a rank-16 LoRA on attention projections with alpha 32, BF16, effective batch 16, maximum length 768 and learning rate 0.00004. The five successful trainer runtimes total 689.4 seconds. Data collection, inference, setup and the original evidence study are separate.

Scout uses the same feature order as Forecast, with labels P and F. Filter adds twelve measurements of inverse peaks, repeated dips and aperture behavior, also using P and F. All three require their own [prompt](https://github.com/mat092011/halo/blob/planet-hunter/competition/planet/search/scout_text.py). Using free-form instructions or passing unprocessed flux arrays changes the task.

## What changed

Across ten separate field batches, the first 100 Forecast selections per batch recovered 364 repeats out of 1,000 reviews. Base GPT-OSS recovered 46, signal strength 249 and ExtraTrees 356. For exact timing alone, Forecast recovered 222 and trees recovered 239. On the first external set, the paired resampling interval for the difference between Forecast and trees includes zero.

Scout achieved AUROC 0.824 on 255 matched-period archive profiles, versus 0.593 for its base and 0.887 for trees. Filter scored 0.985 on 1,640 selected profiles from a simulated test. On a separate transfer to 1,051 real matched-period archive cases, its AUROC was 0.796, versus 0.603 for the base and 0.807 for trees. The archive comparison uses catalog labels and a period-match selection. It cannot estimate a blind discovery rate.

## Running the model

Use the Halo competition checkout on an H200. Download the matching model and dataset snapshots to `models` and `discovery` respectively. The path passed to `--adapter` identifies the folder containing the two PEFT files. The base model and tokenizer must be available to the loader.

```bash
python -m competition.planet.search.scout_predict --forecast --adapter models --data discovery/forecast/external.vectors.json --out my-forecast.json
python -m competition.planet.search.scout_predict --adapter models/scout/e3s3217 --data discovery/scout2/test.vectors.json --out my-scout.json
python -m competition.planet.search.scout_predict --screen --adapter models/filter/e3s3217 --data discovery/screen/simtest.vectors.json --out my-filter.json
```

The scorer also runs the base. Each output file must be new. For root Forecast the adapter key follows the local folder name. The recorded keys use `e3s3217`. The [data card](https://huggingface.co/datasets/mat092011/planet-hunter-search) explains how to train again.

The competition’s primary synthetic task remains the separate evidence reader. Its job is to follow updates to measurements and withhold unsupported estimates. No adapter validates a planet, identifies the true host, or assigns discovery priority. Use calibrated follow-up and independent astrophysical review.
