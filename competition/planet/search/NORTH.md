# When a promising transit fails a second test

Two signals in the first [cool-star extension](EXTENSION.md) ranked third and seventh in Filter's list of 6,755. One could be a grazing eclipse. The other recurs at three times the period the model saw. Later batches provided direct tests of whether the right star had been selected.

## How we checked

The period search and the rankers used only discovery measurements. Even when a signal returned on the reserved dates, we checked the sky position, alternate intervals, catalogs and event shape before choosing further follow-up. We recorded the [first two additional timing tests](more1north.lock.json) before opening other full-frame observations. Later lists are [batch four](more4-427388960.lock.json), [five](more5-195726418.lock.json), [six](more6-446156758.lock.json) and [seven](more7-400338615.lock.json). Additional visits can fall earlier in calendar time. Not every field is in the north.

The first test uses a fixed 2.25-pixel aperture. The numbers in the two middle measurement columns below use only those additional visits. Loss is in electrons per second. Positive means dimmer than the surrounding baseline. The last column uses a separate extraction trained on pixels outside the event windows, across **all** available visits, including the first observations. Both methods share photons. The clock stays fixed in each of these tests. The last extraction for TIC 468296051 widened the covariance-training interval by 2.5% so that the 90-minute frame separation was usable at 30-minute cadence. We left the event times and widths unchanged.

| TIC | Tested days | Usable visits | Extra positive | Extra loss | All positive, second extraction |
| --- | ---: | ---: | ---: | ---: | ---: |
| 258875279 | 4.673322 | 39 | 46/65 | 1.48 ± 0.41 | 203/209 |
| 275578357 | 8.685067 | 33 | 18/24 | 4.84 ± 1.41 | 63/93 |
| 427388960 | 0.716875 | 9 | 50/63 | 4.86 ± 0.60 | 244/247 |
| 195726418 | 10.367049 | 7 | 2/2 | 8.06 ± 5.02 | 18/18 |
| 459904865 | 1.394966 | 12 | 53/53 | 10.10 ± 0.48 | 209/209 |
| 468406500 | 3.180543 | 7 | 6/6 | 12.15 ± 2.97 | 54/54 |
| 121546063 | 7.782804 | 6 | 2/3 | 7.80 ± 4.40 | 19/19 |
| 446156758 | 1.062120 | 11 | 51/65 | 2.88 ± 0.48 | 238/242 |
| 90288035 | 9.738688 | 10 | 4/5 | 4.23 ± 2.22 | 17/23 |
| 238730542 | 1.008187 | 9 | 44/65 | 2.57 ± 0.76 | 205/209 |
| 400338615 | 2.171557 | 9 | 26/34 | 3.27 ± 0.84 | 92/92 |
| 395691612 | 0.590629 | 10 | 74/119 | 7.62 ± 1.14 | 248/372 |
| 468296051 | 0.462851 | 12 | 169/207 | 5.74 ± 0.46 | 600/600 |
| 416773716 | 8.605218 | 7 | 3/3 | 21.44 ± 2.26 | 17/17 |
| 138538550 | 0.811710 | 8 | 19/44 | −0.76 ± 0.77 | 145/230 |

## Ground observations

For cases in [the first](ztf.lock.json), [second](ztf2.lock.json) and [third](ztf3.lock.json) ground plans we used [ZTF DR24 photometry](https://irsa.ipac.caltech.edu/Missions/ztf.html). The source code [retrieves](ztf_fetch.py) the relevant public archive ranges, [compares](ztf_review.py) the saved events with the opposite phase and shifted controls, and [pairs](independent.py) sources by filter and time within two seconds. We normalize each series to the median outside both windows and weight observing nights equally. The night grouping uses the integer part of BTJD. The ground tests were chosen after TESS inspection. A night near ingress can be much shallower than the eclipse peak.

### Where did the dip occur?

- **TIC 468406500.** The combined rank was 17 of 5,433. All 54 predicted windows darkened. After seeing Gaia and the original ZTF target series, we also checked the resolved neighbor TIC 468406514. In 55 paired exposures over 41 nights the neighbor lost 1.32 ± 0.19% on average. The target lost 0.03 ± 0.20%. The paired difference was 1.29 ± 0.20 percentage points. The neighbor dimmed more on 35 nights. Both stars fit inside a single TESS pixel.
- **TIC 400338615.** The two trained rankings combined gave 10th of 5,067. One Gaia G point suggested the brighter neighboring star TIC 400338632. This time we registered both neighbors before opening the ground curves. On 68 matched nights with 134 paired exposures the brighter neighbor dimmed by 1.22 ± 0.20%, compared with 0.21 ± 0.15% for the target. It dimmed more on 56 nights. The paired difference was 1.01 ± 0.18 percentage points. Half a cycle away the paired difference was only 0.05 ± 0.17. The third star gave no clear decrease. The TIC radii of the two brightest stars are 0.62 and 2.10 solar radii. A radius assigned to the wrong host can be badly misleading.
- **TIC 238730542.** The neighbor Gaia 5515888135882868224 has three broad-band losses of about 25%, 34% and 35% near TESS times. The nominal target stays near its baseline. All three of the neighbor's readings fail the strict quality subset. The TESS odd and even losses differ. This is a blend warning, pending better resolved data.

### What is the correct interval?

- **TIC 275578357.** At the reported 8.685-day interval, 29 of 93 windows carry nearly all the light loss. In the 3× grouping of the viewer, group 2 has 29/29 positive events averaging 12.75 electrons per second. The other 64 average 0.09. A refit gives 26.0553 days. The calibrated dip is about 7%. A red ZTF exposure near the revised time gives 6.8 ± 1.1%. Four nights average 3.27 ± 1.34%. An eccentric pair of stars can explain the profile. A possible secondary feature near phase 0.952 was found after searching many phases. It remains uncertain.
- **TIC 395691612.** The original 0.59063-day timing passed both reserve tests. In the third group of three, 125/125 events dim by 24.55 electrons per second on average. The other 247 average −0.13. The refitted interval is 1.77189 days. At six times the original timing the two deep groups lose 26.58 and 22.62 electrons per second. The 135 ZTF measurements in the deep group average about 6% loss. A pair of alternating eclipses over 3.54 days is plausible.

### Which systems remain unresolved?

**TIC 258875279.** An independent image fit gives a 1.51 ± 0.06% peak and no clear half-period dip. The refined interval is 4.67335 days. ZTF has 38 in-window measurements on 25 nights with mean loss 0.73 ± 0.30%. A neighbor gives −0.12 ± 0.23%. A 0.575 and 0.090 solar-mass binary with eccentricity 0.066 can produce a 1.545% primary eclipse and a 0.038% secondary. Spectroscopy would test its predicted primary velocity semiamplitude of about 15 km/s. Published rotation measurements and nearby period peaks make an assertion of novelty premature.

**TIC 195726418.** The two other events are individually noisy. After using all 18 TESS dips the circular fit gives 10.36698 days, about 1.83 hours and a conditional radius of 6.3 Earth radii. Only two ZTF nights cover the original window and give no independent detection. A single Gaia measurement moves to the event edge under the refined timing. The host and companion are still uncertain.

**Other cautions.** For TIC 427388960 the mean loss in the blue ZTF filter reaches 12.9%, compared with 4.5% in red. The rotation period in Gaia is close to the observed interval. TIC 459904865 and 446156758 have longer-period Gaia astrometric solutions around 193 and 913 days respectively. These do not identify the causes of the shorter dips. TIC 416773716 has a close neighbor and a possible secondary at half phase. The particularly short and deep signal near TIC 468296051 remains compatible with stellar eclipses despite 600 positive windows. The other cases are retained even where the extra measurements were weak.

## Recheck

Open `exterior/cubes/TIC/report.json` and `north-fit.json` in the [research snapshot](https://huggingface.co/datasets/mat092011/planet-hunter-search), replacing TIC with the identifier. The files `multiples.json` store the cycle tests for the two timing corrections. The independent location checks for the first two fields run offline from `evidence/pixels`. The nightly measurements, source identities and input receipts sit under `exterior/ztf`. Gaia comparisons preserve the stricter quality selections. No event in this table constitutes a validated planet.
