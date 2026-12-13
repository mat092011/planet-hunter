# Does the dip arrive on time?

Near TIC 294671640 the mean arrival time for each of four seasons falls within
five minutes of a prediction fitted to the other three. This is a retrospective
check on an already selected signal. A stellar eclipse can also repeat on time.

| TESS sectors | Visits | Events | Observed minus predicted, minutes | Middle 95% of refits, minutes |
| --- | ---: | ---: | ---: | ---: |
| 1–13 | 12 | 70 | −2.37 | −11.39 to +10.78 |
| 27–39 | 13 | 77 | +0.68 | −6.92 to +6.88 |
| 61–69 | 8 | 48 | +1.90 | −1.20 to +8.73 |
| 87–98 | 10 | 75 | −4.99 | −19.38 to +0.43 |

Positive values mean the dip arrived late. Each estimate measures a common shift
of the light curve across a season. Single events are much noisier. All four
intervals include zero after accounting for uncertainty in the predicted time.

## How to measure the shift

1. Use the same 20,563 local samples in 270 events from the [independent pixel
   extraction](CANDIDATE.md). Leave out one season. Fit the circular transit
   shape, epoch and period on the other three.
2. Keep that prediction fixed. Slide the profile by −40 to +40 minutes in
   half-minute steps in the omitted season. Remove an intercept and slope in
   each event window and fit one nonnegative depth for the group. Interpolate
   the best interior shift using its two adjacent points.
3. Resample whole visits with replacement within each season. Refit the
   predictor and measure the held data again for each draw. All 640 refits per
   split converged with interior timing estimates.

Ignoring uncertainty in the prediction would change the interpretation.
Resampling only the test visits gives intervals of +0.69 to +3.21 and −6.95
to −1.31 minutes for the last two seasons. Their predictions use finite noisy
data, and the final one extrapolates beyond the fitted visits. The table
includes both sources of uncertainty. The samples share fitted seasons.
These intervals describe sensitivity to the observed visits under one model.
They cannot exclude small timing variations or predict every future event.

## What if alternate dips come from different eclipses?

With one template fitted to all visits, odd events arrive 0.25 minutes later
than even ones. The middle 95% of 4,000 visit resamples spans −3.40 to +3.80
minutes. Across four alternative pixel weightings, the estimates range from
−0.62 to +1.03 minutes. All four intervals include zero. Similar eclipses
separated by half a stellar orbit remain possible.

## Reproduce

After [downloading and checking the images](README.md#detect-and-verify-a-signal-from-fresh-light-curves),
run this from the checkout root. Use a new output file. Omitting `--refit-draws`
runs the shorter conditional checks only.

```bash
python -m competition.planet.search.arrival --root fresh-frames --out arrival.json --jobs 4 --refit-draws 640
```

[Method](arrival.py) · [Unrounded estimates and counts](results/arrival.json) · [Other explanations](CANDIDATE.md)
