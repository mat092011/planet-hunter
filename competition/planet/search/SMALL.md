# Follow-up of eleven small-radius signals

**Only four of 18 additional pointings yielded usable images. None gave
strong independent support for dimming.** Two targets remain interesting
in their earlier data. [TIC 294671640](CANDIDATE.md) remains our lead.

## Selection and coverage

We had already seen the candidates when choosing these thresholds. Of the
[audited repeats](AUDIT.md), take the supported cases without any of the
seven initial flags, with a trapezoid fit and a period uncertainty, period
over one day, estimated dark radius below 3.5 Earth radii and TESS
magnitude below 12.5. We had already inspected full histories for
41030988 and 418636660. The eleven others all had inconclusive positions.
A dark radius assumes the assigned star is the host. A blended eclipse can
look small under that assumption.

The [plan](small.lock.json) froze coordinates, timing and detector lists
before the extra pixels were checked. It counts every prior QLP assignment
as seen, including visits excluded by earlier quality cuts. Seven stars had
at least one additional detector pointing listed by
[MAST TESSCut](https://mast.stsci.edu/tesscut/api/v0.1/sector). Fourteen of
those pointings touched non-science pixels in the required cutout. Across
all eleven targets we obtained usable cutouts for 318 of 335 pointings.
The reconstructed list for TIC 198420226 did not include its earlier
sector 14 assignment. We did not add it back.

## What was measured

The primary result uses the 2.25-pixel aperture on the **extra images
only**. The two full-history columns reuse the search visits. One sums a
circular aperture. The other weights pixels near the proposed host and
cancels the sky background using the [second extraction](precise.py).
These columns do not share an identical flux scale. Compare signs and
persistence across visits. A positive value means less light at the
predicted time. The unit is electrons per second. The error is the largest
of the propagated error, standard error over events and available
leave-one-visit-out jackknife error. A dash means no usable new evidence.

| TIC | Period, days | Usable / listed | Extra listed | Extra aperture | All aperture | All spatial |
|---|---:|---:|---:|---:|---:|---:|
| 38585614 | 2.40918 | 31/33 | 2 | — | +0.079 ± 0.101 | +0.225 ± 0.086 |
| 198420226 | 13.49142 | 41/41 | 0 | — | −0.384 ± 1.183 | +0.034 ± 0.267 |
| 199681747 | 1.53042 | 30/36 | 5 | — | +0.864 ± 0.134 | −0.648 ± 0.100 |
| 276942855 | 4.62628 | 37/42 | 4 | +1.682 ± 1.946 | +0.830 ± 0.218 | +0.301 ± 0.083 |
| 300033352 | 1.57707 | 43/43 | 1 | +0.356 ± 0.986 | +0.089 ± 0.121 | +0.061 ± 0.070 |
| 308851322 | 2.37468 | 24/24 | 0 | — | +1.191 ± 0.395 | +0.957 ± 0.297 |
| 349479303 | 1.71180 | 44/44 | 1 | +1.227 ± 0.843 | +0.719 ± 0.199 | +0.208 ± 0.107 |
| 357300826 | 6.56638 | 10/11 | 1 | — | +3.331 ± 0.779 | +1.499 ± 0.333 |
| 371190890 | 5.95945 | 9/9 | 0 | — | +4.196 ± 1.499 | −1.087 ± 0.385 |
| 382033278 | 6.68316 | 41/44 | 4 | −1.957 ± 0.591 | +0.299 ± 0.325 | −0.124 ± 0.119 |
| 394729875 | 3.67560 | 8/8 | 0 | — | +2.740 ± 0.649 | +2.490 ± 0.635 |

Of the additional events, 4/5, 8/13, 9/12 and 0/3 showed dimming for
276942855, 300033352, 349479303 and 382033278 respectively. The last
star brightened in the extra aperture. That reversal disappeared under
spatial weighting. Two other stars, 199681747 and 371190890, reversed
sign between the full-history methods. Their host assignments are suspect.

Two priorities for future independent data are **357300826** (27 of 34
spatial events positive in a sample with 9 of 10 visit means positive)
and **394729875** (39 of 55 events and 7 of 8 visits). Their means stayed
positive when each visit was removed in turn and when the local baseline
was quadratic. Neither had an extra usable pointing. Both were selected
after inspecting many signals. These are exploratory priorities without
verified source positions, planet classifications or claims of priority.

## Reproduce

From the repository root, install the [CPU requirements](requirements-analysis.txt).
Allow several GB for the public NASA TESS SPOC products from
[MAST](https://archive.stsci.edu/missions-and-data/tess). Use a new directory.

```sh
python -m competition.planet.search.small --root fresh-small --jobs 4 --fetch
python -m competition.planet.search.small --root fresh-small
```

The second command reuses the downloaded image cubes. Compare
`fresh-small/small/summary.json` with [the saved summary](results/small.json),
including hashes for all retained cutouts and the recorded failure reasons.
The full `small/results.json` also contains opposite-phase, odd/even,
aperture, baseline and seasonal checks. A network failure will change the
coverage. Inspect any difference before interpreting a missing dip.
