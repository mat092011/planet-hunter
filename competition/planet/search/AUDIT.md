# Which repeaters deserve another look?

Use **Model tests → Repeat audit** in the [viewer](https://huggingface.co/spaces/mat092011/planet-hunter-search) to search by TIC or project nickname. The table shows the original box-search period, depth, rank and first follow-up checks. Each linked case explains what happened later. The export includes all available rankers, with empty cells for methods that were never used in that batch.

### Counting the original tests

| Separate search | Batches | Ranked profiles | ≥3 reserve windows | Fixed repeats | Also supported by aperture |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Cool stars](DEEP.md) | 4 | 19,108 | 18,285 | 257 | 255 |
| [Bright stars](DEEP.md) | 2 | 10,703 | 9,418 | 57 | 56 |
| [Two-minute cadence](CADENCE.md) | 3 | 3,075 | 2,220 | 13 | 13 |
| [Transit screen](TRANSIT_SCREEN.md) | 5 | 29,761 | 28,759 | 522 | 512 |
| [Cool extension](EXTENSION.md) | 8 | 44,914 | 39,527 | 1,315 | 1,306 |
| Total | 22 | 107,561 | 98,209 | 2,164 | 2,142 |

Each stored prediction gave a period, epoch and duration before the historical reserve was read. The [fixed rule](deep_rank.py) requires three windows, a loss with signal-to-noise at least four, and at least 2.5 after dropping the largest contributor. Aperture support additionally requires at least three simple-aperture events, signal-to-noise at least three, and a fitted repeat depth between 0.35 and 2.5 times the initial depth. The reserve never changes the ranking.

The 2,164 fixed signals have distinct TIC identifiers. Different stars can share a source of variable light. The counts above describe profiles, without any estimate of the number of unique astrophysical systems. The [25,345-star study](SURVEYS.md) had different cohorts and recovery rules. Its counts are kept separate.

### Seven post-selection warnings

The [audit script](ledger.py) joins the fixed signals to the original follow-up diagnostics. A single event can have several warnings. The counts in this table overlap.

| Flag | Count | Trigger |
| --- | ---: | --- |
| Long duration | 1,347 | The duration exceeds the adopted circular-orbit envelope for the catalog star. Stellar parameters and orbital eccentricity matter. |
| Extra dips | 975 | A [shorter interval](divisors.py) also describes the data, with intervening dips recurring in both the discovery and reserve visits. |
| Displaced | 794 | A [difference-image test](bulk_position.py) puts the lost light away from the nominal target. |
| Catalog match | 731 | The initial period or an alias matched the target or a nearby source in [the lists searched](CATALOGS.md) or MIT threshold signals. |
| Alternating or secondary | 561 | A difference between alternating events or a half-cycle dimming exceeds four estimated standard errors. |
| Smooth variation | 508 | Smooth periodic variability predicts the held observations at least as well under the [profile test](transit_fit.py). |
| Missing cycles | 75 | A [longer interval](multiples.py) gives a gain over equal depths above 25, with positive gains in both time halves. |

The initial position screen classed 94 as consistent, 1,275 as inconclusive and 794 as displaced. One, TIC 141152697, had no usable result. A consistent position does not guarantee a unique source within a TESS pixel. The first screen was inconclusive on [TIC 294671640](CANDIDATE.md). A more sensitive measurement with more visits later favored the target.

The shorter-interval test tries integer divisors two through ten provided the new events are at least 3.9 box widths apart. Each group needs three usable measurements. The intervening groups must have 30% to 200% of the original depth, a combined signal-to-noise of at least six and at least two both per group and per observing split. The longer-interval test tries two through eight and requires a strongly favored cycle group. Four signals triggered both checks. Neither check is a calibrated probability. Variability, sampling and overlapping trials all matter.

Of 121 supported signals with no listed warning, only 13 had a consistent source position. The other 108 were inconclusive. The 13 include [an example where a different star actually dimmed](NORTH.md). Some stellar parameters are missing, in which case a duration warning may be impossible. Both caution and additional observations are warranted.

### Beyond the first reserved observations

For stars with previously unused visits and a fitted clock, we saved the predicted timing again before checking those visits. They preferentially sample stars with more data. Of 778 recorded extra-visit tests, 758 gave positive mean loss and 334 gave a loss at least three times its estimated error. These are exploratory checks after selection.

| Group | Tested | Positive | At least 3 times the quoted error |
| --- | ---: | ---: | ---: |
| Cool stars | 182 | 179 | 70 |
| Bright stars | 12 | 12 | 4 |
| Two-minute cadence | 1 | 1 | 0 |
| Transit screen | 452 | 442 | 208 |
| Cool extension | 131 | 124 | 52 |

The separate detector-cutout checks in [the main case](EXTERIOR.md), [grazing case](GRAZING.md) and [other follow-up](NORTH.md) are outside this table. Never count multiple extractions from one set of photons as independent observations.

### Recheck the counts

After [downloading the research data](README.md), run the following in the CPU analysis environment.

```bash
python -m competition.planet.search.packets --root discovery
python -m competition.planet.search.ledger --root discovery
```

The first command verifies the pre-test hashes and replays all 22 batches from the exact inputs and reserve measurements. The second matches every fixed ID, period, initial depth, rank and aperture verdict to the case inventory. It rechecks the aggregate counts and the paired resampling comparison. These commands start from measured data. A full scientific reproduction of the pixel and catalog decisions requires the original observations and snapshots. The dataset includes the initial catalog match counts and source summaries without the full raw catalogs.
