# Two-minute search

We have seen numerous blended QLP repeats and very few plausible
small transits among the faintest hosts. Test the same two trained
readers on the TESS SPOC two-minute light curves instead. Use
[the MIT sector target lists](https://tess.mit.edu/observations/target-lists/)
through sector 109 and the corresponding public SPOC light curve
filenames from MAST. There is no new fitting of model weights.

## Choices made before retrieving the sample

* Draw from TIC IDs observed at least four times, with the last listed
  TESS magnitude between 7.5 and 13.5. Remove targets in the preceding
  warm, cool, southern, recent-image, additional-companion, Scout, Forecast
  and injection study cohorts, and in the catalog and literature exclusion
  snapshots. Require a separation greater than 120 arcseconds from the
  training and evaluation inputs for Scout, Forecast training pool and
  the two injection cohorts. That does not exclude other catalog objects
  in an aperture or make these observations blind to the wider community.
* Hash all inputs. Randomize the order using seed 198103. Retain the newest
  one or two sectors untouched for records with eight or twelve visits
  respectively. Select an evenly spaced 32% (rounded, bounded to 1–5)
  from the remaining interior visits as the main test. Spread at most ten
  discovery visits over the rest. Reserve other available visits.
* In discovery, use the median positive header radius from the available
  visits. Require 0.1–1.65 solar radii and at least two usable visits.
  PDCSAP, quality zero, same short-window filter, period grid, native
  cadence refinement, 40-feature profiles and one-peak choice as in
  the multi-year search. Keep signed upward peaks for diagnostics.
* Lock the predictions of Scout, Forecast, their untuned controls,
  tree and strength baselines and the combined rank before opening
  the main test visits in each batch. Use the same fixed-clock definition
  and a raw SAP check as in [the multi-year search](DEEP.md). The QLP
  small/large aperture channels are absent here. A clock with fewer than
  three covered events in the test is unevaluable. Report counts for
  each method at 20, 100 and the entire list, including missing visits.
  This disadvantages long periods in short records.
* For every fixed repeat, fit the joint evidence, screen against known
  periods and aliases, and inspect difference images where available.
  Lock a second forecast before any unused visits. Assess stellar
  variability, strong secondary eclipses, alternating depths, pixel
  offsets, nearby binaries and the shape of the dip before promoting
  any source. A match in a previously withheld visit tests a timing
  prediction. It cannot itself establish the cause or novelty.

The release numbers, file hashes, score lists and offline replay are
designed to expose losses in the pipeline. Candidate selection and
subsequent detailed checks are exploratory. Some targets are likely to
be variable stars selected for dedicated observations. Even very high
ranks are unsuitable as estimates of planet occurrence.
