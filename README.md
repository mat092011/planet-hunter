# Planet Hunter

**Which dips in starlight deserve another night on a telescope?**

[Open the observatory](https://huggingface.co/spaces/mat092011/planet-hunter-search) · [Read the findings](FINDINGS.md) · [Run the analysis](competition/planet/search/README.md) · [Explore the data](https://huggingface.co/datasets/mat092011/planet-hunter-search)

Every 3.993 days, about 0.3% of the light near **TIC 294671640** disappears. A planet crossing the star could produce that dip. So could two fainter stars eclipsing each other. Planet Hunter lets you compare the observations behind both explanations.

[![Planet Hunter showing the observed dip near TIC 294671640 and two nearly overlapping model curves](screenshots/transit.png)](https://mat092011-planet-hunter-search.static.hf.space/#observe/294671640)

*The name on the chart is an informal project nickname. The source of the dip remains unresolved.*

## Try three observations

1. **[Check the prediction](https://mat092011-planet-hunter-search.static.hf.space/#observe/294671640).** Switch between the original and additional visits. Does the dip return when predicted?
2. **[Look for a companion](https://mat092011-planet-hunter-search.static.hf.space/#observe/294671640/gaia).** Add a simulated star, vary its brightness and separation, then try the known pairs. A strong response can point to the wrong location.
3. **[Compare the rankings](https://mat092011-planet-hunter-search.static.hf.space/#tests/audit).** Give each method the same number of targets to inspect. Change the review budget and see which method recovers the most repeats.

## What the model learned

A numerical search measures dips in NASA TESS light curves. **Forecast**, a GPT-OSS-20B adapter trained with White Circle Halo, ranks the measured profiles by how likely the dips are to return. Later observations test the prediction. A repeating signal can still be a stellar eclipse.

| Signals recovered | Base GPT-OSS | Forecast | ExtraTrees | Signal strength |
| --- | ---: | ---: | ---: | ---: |
| [1,000 reviews across ten batches](competition/planet/search/SURVEYS.md) | 46 | **364** | 356 | 249 |
| Same picks, requiring the original timing | 22 | 222 | **239** | 128 |
| [800 reviews on eight later batches](competition/planet/search/EXTENSION.md), original timing | 34 | 486 | 479 | 448 |

Forecast improved on the base model. The comparison with trees depended on the test. A combined tree ranking recovered **509 of 800** in the later study. [See the uncertainty estimates and selection limits](FINDINGS.md).

A separate [evidence-reading experiment](competition/planet/study/RUN.md) tests whether a model can follow revised observing instructions. The selected adapter solved **306 of 360** simulated pairs, up from **2** for the base model. On 20 harder pairs it tied the earlier adapter at **7**.

## Run the observatory locally

The browser uses saved measurements and model responses. No GPU, account or model download is needed.

```bash
git clone https://github.com/mat092011/planet-hunter.git
cd planet-hunter
python -m http.server 8000 --bind 127.0.0.1 --directory observatory
```

Open [the observatory](http://127.0.0.1:8000/) or [the illustrated study](http://127.0.0.1:8000/study.html). Stop the server with Ctrl+C.

## Reproduce the research

| Goal | Start here |
| --- | --- |
| Search fresh light curves | [Single-star walkthrough](competition/planet/search/HUNT.md) |
| Replay the survey on CPU | [Python 3.12 setup and pinned downloads](competition/planet/search/README.md#reproduce-the-survey-offline) · [Rankers](https://huggingface.co/mat092011/planet-hunter-search) · [Survey data](https://huggingface.co/datasets/mat092011/planet-hunter-search) |
| Inspect the evidence reader | [Adapter](https://huggingface.co/mat092011/planet-hunter-evidence) · [Training and test data](https://huggingface.co/datasets/mat092011/planet-hunter-evidence) |
| Reproduce the Halo GPU run | [Frozen Halo checkout and run instructions](https://github.com/mat092011/halo/blob/e0986321de0f0f2c09abcf9992fec988bb1ae751/competition/planet/study/RUN.md) |

This standalone edition preserves the original Python import paths under `competition/planet`. The current browser app lives in [observatory](observatory/). Earlier study pages and branch names in the archived research refer to the original experiments. For commands that require Halo itself, use the linked Halo checkout.

## Credits and reuse

Created by [Mykhailo Tereshchenko](https://github.com/mat092011) for the White Circle Halo Competition. Halo training ran on Modal. Hugging Face hosts the public models, datasets and demo. Codex assisted with the code and analysis.

[Source snapshots, astronomical credits and reuse terms](SOURCES.md) · [Apache 2.0 license for the standalone code](LICENSE)
