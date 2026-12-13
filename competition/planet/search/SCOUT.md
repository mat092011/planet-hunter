# Scout • Can a reader of numerical observations help rank a signal?

This second study starts from the original GPT-OSS-20B checkpoint. Keep the existing Varied
adapter fixed for the evidence test. The new adapter has a different task. It ranks detected
signals using summaries computed from public TESS light curves. Both tasks use the same
base revision, template, attention LoRA targets and Halo trainer.

## Design locked before training

- Use the captured ExoFOP TOI list, one TOI per TIC with period from 0.35 to 10 days. Require
  a resolved CP or KP (planet), or FP (false positive). Exclude ambiguity, unpublished
  candidates, false alarms, the Kepler field, our named controls, and close pairs in this sample.
  The prospective search excludes every TOI, independently of class.
- Try public MIT Quick-Look Pipeline FITS in descending sector order through sector 98. Search
  the first usable sector. Neither a catalog period nor an epoch enters the detector. Accept
  a detected signal for this **conditional** study only if its independently measured period
  agrees to 1% with the archived one. Day aliases and missed signals still count in the coverage
  report. Require three measurable events, positive depth, and a valid stellar radius.
  This is a classifier of detected candidates, with no negative class of empty light curves.
- Hash each TIC with a fixed study salt. Reserve 20% for test, 15% for development and 65%
  for training. Check exact overlap, nearby targets, and repeated or nearly identical
  measurement signatures. Keep names, sector numbers, catalog parameters from the TOI list,
  texts, dates and truth labels out of the features. Magnitudes and stellar properties from
  the FITS headers can reflect selection effects. The association of a peak with its catalog
  source remains approximate.
- Compare quoted detection signal to noise, a tree classifier, GPT-OSS-20B and a LoRA trained
  in Halo. Primary metric is test AUROC for ranking CP/KP above FP. Also report average
  precision, top ten, all errors at a fixed zero logit margin and class balance. Use the same
  physical features and normalized binned flux samples for trees and both language models.
  Resolve ties in average precision as a group. Class scores do not estimate the probability
  that an arbitrary transit search lead is a planet.
- Compare one and three epochs of the same training data, seed 3217. Select by development
  AUROC, earlier on a tie. Repeat the selected duration at seed 5437 to measure variability.
  Check the frozen model on the test group once, with paired bootstrap uncertainty at fixed
  weights. Never optimize on the test or promote a model using its prospective list.
- Retain the strongest practical control alongside the trained reader in any follow-up.
  Require independent recurrence and source checks even for a top score. Low native cadence,
  photometric blending, sampling aliases, eclipsing stars and spot modulation can all
  mimic events. Human review always precedes a nomination. No submission of candidates.

## Frozen selection • 13 December 2026

The measurements use one of the latest eight listed visits through sector 98. Older QLP
files store detrended photometry as KSPSAP_FLUX. A first pass missed these files. We
fixed the reader and remeasured **all** 1,900 selected stars before any reader training.
Of these, 65 lacked usable data, 259 failed the event and physical inputs check and 253
had a period mismatch. This left 1,323. No two share a TIC, coordinates within 120 arcsec
or the same feature vector. No pair also matched within 0.01% in detected period, 5% in
depth and 10% in width. Missing stellar radius, including negative sentinel values, is
an exclusion. See [the recipe](../recipe.yaml) and [input builder](scout_fit.py).

Train on 869 records, including 418 planets. On the 199 development stars (98 positive)
AUROC was 0.5595 for the base model, 0.7130 after one epoch and 0.8211 after three.
**Choose three epochs with seed 3217.** Repeat with seed 5437 independently. Development
AUROC was 0.8876 for 600 extremely randomized trees, 0.7424 for detection S/N and 0.4295
for an additional size heuristic (smaller favored). Retain trees in the field workflow.
This tests ranking of matched signals, many on bright stars. Training has no empty-sky class.
The [evaluation code](scout_eval.py) pairs resamples within class by star, 5,000 draws.
The two labels and the decision threshold have no calibration on arbitrary candidates.
The development and test observations come from distinct targets but may share instrumental
artifacts, for example camera and sector effects. See [SHA-256 commitments](scout.lock.json).

## Held-out archive result

Of the 255 test objects, 124 have a CP or KP label and 131 have an FP label.
AP is average precision. The interval is the middle 95% of the paired resamples.

| Ranking method | AUROC | Interval | AP | CP or KP among first ten |
| --- | ---: | --- | ---: | ---: |
| GPT-OSS-20B | 0.593 | 0.523–0.662 | 0.581 | 7 |
| Scout, selected seed 3217 | 0.824 | 0.772–0.872 | 0.816 | 10 |
| Scout, repeat seed 5437 | 0.817 | 0.764–0.865 | 0.804 | 10 |
| ExtraTrees | 0.887 | 0.846–0.925 | 0.865 | 10 |
| Signal to noise | 0.715 | 0.649–0.780 | 0.728 | 9 |
| Smaller size first | 0.450 | 0.377–0.520 | 0.512 | 10 |

Scout gained 0.232 AUROC over its base (paired interval 0.162–0.301).
ExtraTrees led Scout by 0.063 (0.027–0.100). At the single-token decision
boundary the base missed every positive. Scout made 33 errors in each
direction. A ranking and a classification rule answer different questions.

In the first two [field batches](PROSPECT.md), Scout had only two fixed
repeats among 40 reviews. Signal strength found 13. That failure prompted
the separate [Forecast experiment](REPEATS.md). The full held-out scores
are in the search dataset under `scout2/test.metrics.json`.
