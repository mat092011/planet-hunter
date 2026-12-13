# Can the same transit shape explain new observations?

[The targeted fit](transit_fit.py) compares a repeated dip with a local baseline
and smooth periodic variability. Run it on a proposed signal after the wider
period search. A positive result can justify inspecting the pixels. Eclipsing
binaries, light from another star and systematic errors can also pass.

## Use

Run `python -m unittest competition.planet.search.test_transit_fit` from the
repository root. The tests include an independently integrated circular disk
transit, variable event depths, a missing repeat and smooth variability.
The fitter uses NumPy and SciPy alongside the existing photometry code.

```python
from competition.planet.search import hosts, rediscover, transit_fit

series = rediscover.collection(item, None, cache, offline=True)
mass, dm, radius, dr = hosts.values(tic_row) or [None] * 4
peak = item["signal"]
report = transit_fit.assess(
    series,
    peak["period"],
    peak["epoch"],
    peak["duration"],
    mass,
    radius,
    mass_error=dm,
    radius_error=dr,
)
```

All input times and durations are in days on the same mission clock. Host mass
and radius use solar units. Use QLP or SPOC exposures from one product per epoch.
The fitter raises `ValueError` on overlapping data, mixed TICs, an input duration
outside `0 < D < 0.2 P` or fewer than three usable events. Keep such failures in
the denominator when reporting coverage.

* **Comparison.** With designated search and check groups, fit only search events,
  then freeze the shape, epoch and depth for the check events. Both fits keep the
  supplied period fixed. A single search group uses alternating available events
  in time order. At least three training and two test events are needed. Missing
  requested checks stay unavailable. `gain_flat` and `gain_harmonic` equal one
  minus the ratio of summed transit loss to comparator loss. Positive values
  favor the dip. The win counts show how many individual events favored it.
  Gains are conditional on all supplied timing information. If the check group
  helped pick the period or select this target, it cannot independently verify
  the search. Gains have no calibrated false-alarm interpretation.
* **Fit.** A separate joint estimate uses all available events. `epoch` is the
  fitted time at the supplied cycle zero. Use `pivot_epoch` for a time near the
  data when the reference epoch is distant. `duration` estimates first to fourth
  contact and `ingress_fraction` is the fraction spent in one ramp. Both precede
  exposure averaging. Treat bounds, rank deficiencies and large errors as signs
  that the inferred shape or timing is unreliable.
* **Recurrence.** Refit one signed depth per event with the joint shape fixed.
  `depth_ppm` here gives each event equal weight. Its error is the larger of
  propagated white noise and the empirical standard error across events. Compare
  the result with `without_deepest_ppm` and with the individual sector summaries.
  Shared shape estimates and neighboring events can introduce dependence.
* **Geometry.** Compare `24 * fit["duration"]` to `shortest_full_hours` through
  `central_hours`. These bracket the total duration for a fully transiting dark
  disk on a circular orbit. The one-error envelopes use opposite corners of the
  stated stellar mass, radius and fitted depth ranges at fixed fitted period.
  Missing errors leave the corresponding bounds unavailable. A discrepancy can
  reflect eccentricity, grazing geometry, dilution, limb darkening or an incorrect
  host estimate. This check provides neither mass nor planet confirmation.

## Model and uncertainty

Use the quality-masked product flux before any extra running-median filter.
The mission product itself has already been processed. Keep samples within the
smaller of three input durations and 0.46 periods of each predicted center.
Require a sample within 0.55 durations and two samples on each side beyond
1.25 durations. Scale flux by the median of these outer samples. The per-point
error floor is the sector's median absolute deviation of first differences,
scaled by `1.4826 / sqrt(2)`.

Project an independent weighted straight line out of both data and predictions
in each window. Even check windows estimate their own nuisance baseline. Minimize
soft-L1 loss on the standardized projected residuals with transition scale 2.5.
Outliers can still affect the projection. Compare a flat residual and a smooth
sum of sine and cosine at the given frequency and twice that frequency. Integrate
both the harmonics and [empirical trapezoid](https://arxiv.org/abs/0808.0176)
over a centered rectangular exposure. Set `meta["exposure_days"]` when known.
The fallback uses median cadence as an approximation. [Kipping](https://arxiv.org/abs/1004.3741)
describes the resulting sensitivity to integration time.

Two initial shapes are tried. The duration ranges from 0.45 to 2.4 input
durations with an additional cap at 0.36 periods. One ramp spans 2–50% of the
fitted duration. At the mean cycle rounded to an integer, the center can shift
by half an input duration. The joint fit also permits one duration of cumulative
drift across the observed cycles. No aliases are searched in this step.

Local errors take the larger of residual-scaled inverse curvature and a sandwich
estimate grouping the transformed residual scores by event. With four or more
sectors, also take the sector-clustered estimate into account. Propagate epoch
and period together. This allows for [correlated residuals](https://arxiv.org/abs/astro-ph/0608597)
within groups. Few groups, bounds, unresolved ingress, stellar activity, alias
selection and long-term timing variations can still make errors misleading.
The reported scales and the three-error warnings are diagnostics.

Using [NASA's depth approximation](https://exoplanetarchive.ipac.caltech.edu/docs/transit/transit_algorithms.html)
gives `k = sqrt(depth_ppm / 1e6)`. Neglecting companion mass gives
`A = a/Rstar = (G Mstar (P/2π)^2)^(1/3) / Rstar` in consistent units.
[Winn, equation 14](https://arxiv.org/pdf/1001.2010), gives the duration
`P/π × asin(sqrt(((1+k)^2 − b^2)/(A^2 − b^2)))` for impact parameter `b`.
Evaluate at `b = 0` and `b = 1 − k`. If `A ≤ 1+k`, this assumed detached
circular orbit is impossible. The fitted radius uses a uniform, undiluted disk.

## Controls outside the blinded benchmark

These are deliberately chosen examples with known outcomes. Values below
are reductions in check loss. The final column counts events beating the flat
baseline. The TESS timings come from the [pixel controls](PIXELS.md).

| Case | Check | Gain vs flat | Gain vs smooth | Wins |
| --- | --- | ---: | ---: | ---: |
| Kepler-6 b, Q5 timing | Q12 | +94.1% | +91.3% | 22/22 |
| Kepler-1658, Q5 timing | Q12 | −78.1% | −29.6% | 0/17 |
| Kepler-1658, period using both quarters | Q12, conditional | +71.1% | +59.0% | 18/18 |
| WASP-126 b, QLP sector 96 | Sector 97 | +79.2% | +72.2% | 10/10 |
| WASP-126 b, SPOC sector 1 | Alternating | +69.4% | +60.1% | 4/4 |
| TOI 273.01, QLP sector 97 | Alternating | −0.40% | +0.13% | 1/4 |

Kepler-6 b gives a joint period of 3.23469927 days. The Q5 period estimate for
Kepler-1658 accumulates enough error to miss the signal and hit the fitted drift
limit. Reusing the Q12 epoch to estimate the period changes which windows meet
the coverage cuts. The dip then beats both alternatives even though later
[spectroscopy identified a blended eclipsing pair](https://doi.org/10.3847/PSJ/ae21db).
TOI 273.01 has an [independently displaced source](FFI.md). In the QLP
products, sector 96 has zero usable samples after quality and finite-positive
cuts. Sector 97 has 3,111. Its inferred depth and timing are poorly constrained.

To replay the first three rows after [Kepler data preparation](KEPLER.md), use
the following Q5 search epochs and durations in BKJD and days. The last call
uses the difference in independently recovered epochs divided by the nearest
integer cycle count. These demonstrations have no role in the blinded ranking.

```python
import json
from pathlib import Path
import numpy as np
from competition.planet.search import photometry as ph, transit_fit

root = Path("/tmp/kepler")
stars = json.loads((root / "targets.json").read_text())


def replay(name, period, epoch, duration):
    series = []
    for group, q, folder in [("search", 5, root), ("check", 12, root / "validation")]:
        with np.load(folder / f"{name}.npz") as f:
            raw = {k: f[k] for k in ("time", "flux", "err")}
        lc = ph.flatten(raw["time"], raw["flux"], raw["err"])
        series.append((group, {"sector": q}, raw, lc))
    m, dm, r, dr = next(row["host"] for row in stars if row["id"] == name)
    return transit_fit.assess(series, period, epoch, duration, m, r, mass_error=dm, radius_error=dr)


planet = replay("demo6", 3.234673497963681, 444.95794558033646, 0.12395833333333336)
binary = replay("demo1658", 3.8487339890961683, 446.24121753506444, 0.08750000000000002)
conditional = replay("demo1658", 3.8492968305513293, 446.24121753506444, 0.08750000000000002)
```

For the TESS rows use `qlp.photometry` on the [QLP products](https://archive.stsci.edu/hlsp/qlp)
from `qlp.pattern(sector).format(tic=tic)` or `tess.read_lc` on
`tess2018206045859-s0001-0000000025155310-0120-s_lc.fits`. Use the same
`ph.flatten` call, retain the returned metadata and pass no stellar constraints.
Only WASP-126 b has a usable second QLP sector in this comparison.
