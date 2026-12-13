# Can we distinguish a shallow transit from an eclipse in a neighboring star?

A repeating dip is a useful first step. In the 3,000-star faint pilot the first
three forecasts repeated. The first two were displaced by tens of arcseconds.
The third matched TOI-1749.01 on another star. We therefore want to prioritize
transit-like signals with stable depth across apertures. This is a new task,
separate from the original evidence test, Scout and Forecast. All earlier
results stand, including the tree classifiers that beat the language model.

## Protocol before the new experiment

Use the first 120,000 non-cool-list CTL targets with short-window results.
Exclude previously shortlisted systems and known targets in the exclusion
lists. Take stars with radii from 0.38 to 1.4 solar, TESS magnitudes from
7.5 to 13.5 and at least six visits. Use the existing discovery, reserve
and additional partition, retaining all prior observations on the discovery
side. Using earlier windows to select stars is a source of bias. The search
cannot be used to estimate occurrence rates.

Before training choose 6,000 stars at random for training and 2,000 for
validation. Exclude positions within 120 arcseconds of the training stars
from validation, and within 120 arcseconds of both sets from the search.
Exclude training positions for prior adapters from this new survey.
Retain the remaining stars in descending expected transit sensitivity.
The detector will work on adjacent batches of this roster. A model comparison
on the first batch is followed by further exploratory follow-up. No retraining
on reserved real examples or validation results.

In both simulated sets use 50% planet injections, 25% diluted eclipses and
25% unmodified visits. Draw log-uniform periods from 0.8 to 14.5 days,
random phase and log-uniform planet sizes from 1.8 to 5 Earth radii. Use
finite integrations, a limb-darkened primary, a range of grazing distances,
and a spread in the orbital timescale at given radius. Give blends similar
apparent depths by dilution. Permit a different depth and duration at the
opposite phase, and some almost achromatic blends that do not change much
with aperture. Use a range of offsets, modeled as aperture response ratios.
Inject before our detrending, after QLP reduction. This simulation does not
model the full imaging and extraction process, the actual population prior,
or correlations with stellar activity. Natural signals can occur even in
the control light curves.

Apply the same detector, screening cuts and one-peak choice in every case.
Pass only anonymous measurements to the model. Include aperture and
brightening diagnostics. A positive means the selected signal matches a
planted planetary clock to within 0.1% and half a planted duration at the
reference epoch near the median observation. All other returned peaks are
negative for this recovery task, including unrelated real signals.
Use all eligible training rows. Post-train GPT-OSS-20B in Halo with a separate
three-epoch LoRA, seed 3217. Use the P vs F token margin as a score.
Compare to the untuned model, an ExtraTrees classifier and signal strength.
Record adapter and input hashes before scoring validation. Report AUROC,
average precision and the first 100 picks on the selected validation peaks.
Also report all 2,000 input cases, losses in detection and each control type.
This is a test of recovery under the chosen simulation.

Before measuring the real reserved visits, freeze the selected clocks and
rankings. Evaluate fixed repeats and raw support exactly as for the cool stars.
Show precision among the top 20 and 100 and results across the full list.
Report source offsets and prior reports separately from these mechanical
tests. For selected actual signals, test additional visits at fixed timing.
No claim of a planet based on a neural score, a single data product, an empty
catalog match, or the absence of an obvious competing explanation.

## Results on real visits

The [simulation and transfer comparison](TRANSFER.md) describes the training
and test labels. The survey below has a different endpoint. It asks whether
the proposed dip returns at the same time. It does not label planets.

Each cell in the last four columns gives fixed recoveries in the first
20 / first 100. Unusable coverage still counts toward both budgets.

| Study | Ranked | Usable | Fixed | Aperture | Filter | Base | Trees | Strength |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Sky 1](sky1.lock.json) | 3,309 | 3,183 | 29 | 28 | 2 / 3 | 0 / 1 | 7 / 8 | 1 / 3 |
| [Sky 2](sky2.lock.json) | 6,947 | 6,709 | 85 | 84 | 5 / 7 | 0 / 0 | 11 / 17 | 7 / 14 |
| [Sky 3](sky3.lock.json) | 6,783 | 6,528 | 108 | 107 | 1 / 3 | 0 / 2 | 9 / 19 | 8 / 19 |
| [Sky 4](sky4.lock.json) | 6,777 | 6,529 | 129 | 127 | 1 / 3 | 0 / 2 | 9 / 17 | 13 / 23 |
| [Sky 5](sky5.lock.json) | 5,945 | 5,810 | 171 | 166 | 4 / 8 | 2 / 4 | 12 / 33 | 12 / 39 |
| Combined | 29,761 | 28,759 | 522 | 512 | 13 / 24 | 2 / 9 | 48 / 94 | 41 / 98 |

Across 500 slots, Filter placed 24 repeaters, ahead of the base prompt's
nine. Strength and trees both placed many more. Among all 522 repeaters,
335 had catalog period matches or aliases, 137 had a displaced location,
372 had an inconclusive position, 12 had a consistent position and one
position was unavailable. The catalog matches can overlap the position
groups. After [seven exploratory checks](AUDIT.md), 34 supported signals
had no listed warning. Five of these were among Filter's 500 selections,
six among the tree selections, zero among the base or strength selections.
Those are small, selected counts and offer no direct estimate of planet yield.

Filter's first pick in Sky 2, TIC 372911691, ranked 4,353rd under base GPT-OSS
and second under trees. Its 1.32563-day timing returned in the reserved visits.
The [MIT threshold records](https://tev.mit.edu/api/delivered-signals/?tic_id=372911691&page_size=80)
already contain it. In Sky 3, the 0.5755-day clock of TIC 300707748 hides
five dips per proposed period. A strong repetition is compatible with
stellar variability.

The stored choices of extra visits are [Sky 1](sky1extra.lock.json),
[Sky 2](sky2extra.lock.json), [Sky 3](sky3extra.lock.json),
[Sky 4](sky4extra.lock.json) and [Sky 5](sky5extra.lock.json). In the
last group the original 2.04253-day candidate at TIC 41030988 ranked
fifth. Twenty additional visits support the timing, but the measured
position remains uncertain. See the [subsequent cool-star study](EXTENSION.md)
for the use of both models on separate proposals.
