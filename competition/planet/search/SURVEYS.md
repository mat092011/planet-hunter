# Can Forecast predict which dimmings will repeat?

We held the training examples fixed after observing that ranking catalogued planets and predicting reappearance were different tasks. The [training protocol](REPEATS.md) uses 684 profiles. The first independent [prediction list](external.lock.json) and each subsequent list were recorded before looking up the corresponding outcomes. The ten lists have **25,345 distinct TESS identifiers**. Close stars can still share sky positions or a common source.

## One frozen model, ten field tests

Each column counts repeaters among the first 100 profiles for that method. Every method receives its own budget of 100 reviews in each batch. The last row sums these separate budgets. We did not combine or sort scores across batches.

| Batch | Profiles | Repeaters | Forecast | Base GPT-OSS | ExtraTrees | Signal strength |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| external | 2,928 | 121 | 44 | 3 | 39 | 29 |
| mission1 | 3,778 | 173 | 48 | 3 | 42 | 35 |
| mission2 | 1,875 | 59 | 26 | 4 | 32 | 19 |
| mission3 | 2,910 | 126 | 40 | 5 | 43 | 22 |
| mission4 | 2,479 | 91 | 36 | 2 | 32 | 21 |
| mission5 | 2,400 | 95 | 32 | 7 | 35 | 20 |
| mission6 | 2,311 | 100 | 32 | 8 | 32 | 23 |
| mission7 | 2,290 | 107 | 33 | 1 | 35 | 24 |
| mission8 | 2,230 | 94 | 39 | 6 | 37 | 27 |
| mission9 | 2,144 | 100 | 34 | 7 | 29 | 29 |
| **Total** | **25,345** | **1,066** | **364** | **46** | **356** | **249** |

522 signals repeated at the saved timing. A new search in other visits recovered another 544. Under the stricter definition counting only the original timing, the same sets of 1,000 picks recover 222 for Forecast, 22 for base GPT-OSS, 239 for trees and 128 for signal strength. With just 20 reviews per batch, the main repeat definition gives 116, 12, 87 and 85 out of 200. Four unavailable and 1,130 refit-only cases stay in the denominator of the main analysis. A signal can repeat because of an eclipsing binary or a variable star. These counts cannot measure the number of planets.

## How uncertain is the first result?

The first external set contains 2,928 targets. We performed 3,000 paired resamples of targets with replacement and another 3,000 of sky regions. Each draw uses the same resampled observations for all methods, retaining actual score ties and the original TIC tie-break. We recompute counts, AUROC, and average precision. The region test uses 217 occupied cells from 10-degree bins in right ascension and 0.2-wide bins in sine of declination. This provides a rough check for local correlation. It cannot remove contamination across cell boundaries.

| Difference in repeaters within the first 100 | Observed | Middle 95% by target | Middle 95% by region |
| --- | ---: | ---: | ---: |
| Forecast minus base | +41 | +31 to +51 | +29 to +52 |
| Forecast minus trees | +5 | −3 to +13 | −3 to +13 |

Forecast had AUROC 0.830 with a target-resampled interval of 0.786 to 0.872. The difference from the tree model spans −0.018 to +0.033. The extra eight recoveries across ten batches do not establish an advantage over trees. A useful outcome for the Halo model is the improvement over its own base. Selection and training are not repeated inside these intervals.

Recalculate with `python -m competition.planet.search.uncertainty --root discovery`. The [implementation](uncertainty.py) first checks the locked inputs, raw answers and pre-reveal rankings. This is supplementary field evidence. The registered synthetic evidence-reading benchmark remains separate.
