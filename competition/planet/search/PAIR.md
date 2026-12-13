# Two plausible hosts for the same dimming

**TIC 178870190 is a follow-up target. Its host and the cause of the dip are unknown.**
At this position there are two bright stars about 1.11 arcsec apart. A TESS pixel
covers roughly 21 arcsec. The resolved pair is much too wide to eclipse each
other every 9.9 days. A closer companion to either star, or an unrelated
unresolved source, remains possible.

## Where the lead came from

The detector proposed 9.893277 days from TESS sector 89 alone. Its exact
forecast failed in the earlier sectors (signal to noise 0.24). A separate
period search in the earlier observations found a 9.884166-day signal.
Combining them produced a common clock near 9.898 days.
This recovery used data already in hand. A successful fixed prediction would
supply stronger evidence.

The learned repeat ranker placed the first signal 1,504th of 3,778 in its
batch. Among 362 measured repeat or refit profiles in the later review,
Scout ranked it 79th, the base model 230th and ExtraTrees 25th. Two survived
the combined screening checks without flags. This system was one of them.
No evidence-reader answer was available for this target. The detector,
filtering rules, model and human reanalysis each had a distinct role.

## Why measure the images again?

The [QLP method](https://arxiv.org/abs/2011.06459) adds the expected target
flux to a difference image measurement. If the catalog magnitude is wrong for
this pair, the apparent depth can change substantially. Dividing the QLP
depth by a second dilution factor would risk correcting twice. Instead,
[Aperture](aperture.py) measures fixed circles directly on 11 by 11 pixel
SPOC full-frame image cutouts. These are **the same exposures**. The different
reductions check sensitivity to analysis choices.

A trapezoid fitted to QLP gives 9.89796058 ± 0.00002784 days, mid-event
BTJD 3722.490959 ± 0.003749 and duration 3.54 ± 0.26 h. All nine covered
events lost light at these times in the independent extraction.

| Measurement | Light lost, parts per million |
| --- | ---: |
| QLP, local estimate using this timing | 1,037 |
| Image aperture of radius 1.35 pixels | 577 |
| Image aperture of radius 2.10 pixels | 591 ± 68 |
| Image aperture of radius 2.85 pixels | 602 |
| 2.10 pixels after omitting the deepest event | 561 |
| Opposite phase, seven covered events | 29 ± 55 |
| Even cycles, seven events | 574 ± 48 |
| Odd cycles, two events | 649 ± 184 |

The 2.10-pixel primary error takes the maximum of the event scatter error,
a residual noise floor and a phase displacement scale. The opposite-phase
and parity errors use the first two. No trial among 289 usable phase shifts
had as large a mean loss. Adjacent shifts overlap. These checks omit
the preceding search over stars and periods and cannot give a false-alarm
probability. The small number of odd cycles makes a double-period binary
difficult to exclude.

A new local fit to the 2.10-pixel signal gives 9.89795736 ± 0.00002260 days,
a depth of 581 ± 45 ppm and duration 3.22 ± 0.20 h. The ingress fraction
reaches the lower fit bound. Do not infer the limb shape from this result.
The separate two-minute SPOC light curve in sector 8 has only one well
covered transit, about 517 ppm in SAP, also from the same observation.

## What size would a planet have?

[Gaia](https://gea.esac.esa.int/archive/) identifies sources
3828574636959239168 and 3828574636958823808 at this position.
Their G magnitudes of 11.09 and 11.53 suggest an approximate 60 to 40 split.
The stars also appear in the [wide-binary catalog](https://arxiv.org/abs/2101.05282).
The observed TESS light shares are uncertain.

| Hypothesis | Assumed mass and radius in solar units | Assumed light share | Conditional radius in Earth units | Grid range |
| --- | --- | ---: | ---: | ---: |
| Transit on A | 0.92 and 0.86 | 60% | 2.82 | 2.43–3.31 |
| Transit on B | 0.81 and 0.79 | 40% | 3.15 | 2.66–3.81 |

[Pair](pair.py) uses the finite-exposure circular model in
[physical.py](physical.py) with a local baseline per event. For both
hosts we vary mass by ±0.10, radius by ±0.08 and flux fraction by ±0.05 in
a 27-point grid. Each fit converged. These inputs are illustrative. The
ranges describe sensitivity to the selected settings. Both nominal models
fit similarly. Neither identifies a host, measures mass, or establishes a planet.

## A future test

The [planned pointing for sector 113](https://tess.mit.edu/observations/sector-113/)
runs January 17 to February 13, 2027. [TESS-Point](https://github.com/tessgi/tess-point)
0.9.5.post1 projects this location onto camera 1 CCD 3. We saved
[a fixed prediction](sector113.lock.json) before these dates. The midpoints
in barycentric dynamical time are BTJD 4425.24616, 4435.14412 and 4445.04208
(January 19, January 29 and February 8). Coverage and spacecraft operations
may change. This future test has no result yet.

Use the 2.10-pixel extraction and the frozen timing. Require two or more
covered events, mean loss at least three times the error above, mean loss
between half and twice the reference, and positive mean loss after dropping
the deepest event. The other radii are diagnostics. Even a repeat would
still require a separate check of the source and nature of the event.

Run the historical analysis in the astronomy environment from the repository
root with the private observations in `$DATA`. Use a fresh output directory
for replay. The future command needs a released sector 113 cube.

```sh
python -m competition.planet.search.pair --root "$DATA" analyze
# Only after the public release of sector 113
python -m competition.planet.search.pair --root "$DATA" next-sector
```
