# Could a second star hide near TIC 294671640?

**No distinct companion appeared in 53 usable Gaia scans.** Another
19 of the 64 comparison stars had a peak at least as high as the target.
A simulated second star with about a tenth of the primary's light would
usually have stood out in the regions tested. A fainter star, a much
closer alignment or a blend beyond the search grid remains possible.

[Candidate record](CANDIDATE.md) · [Plan and download hashes](scan.lock.json) ·
[Image fits](results/scan.json) · [Harder trials](results/scan_stress.json) ·
[Motion fits](results/astrometry.json)

## The competing explanation

A faint pair of eclipsing stars along the line of sight can reproduce the
TESS signal. In one illustrative fit the stars have masses of 0.55 and
0.085 times the Sun's mass and contribute 7.11% of the measured TESS
light. With the assumed colors and extinction choices they would supply
roughly 9–10% of the observed Gaia G light. The simulations below express
added flux relative to the primary alone. Ten percent is a nearby test
case. It is an assumption about the spectrum and it does not cover every
possible stellar pair.

The [Gaia DR4 golden sample](https://cdn.gea.esac.esa.int/Gaia/gdr4/Golden_sample/)
contains detector windows for source 4655020799648691328 and other stars
in the field. We picked this target after the TESS and VISTA checks.
Before computing the directional responses we inspected archive flags,
geometry, a few windows and comparison availability, then committed the
image plan. The motion and harder injection tests came later.

## How we looked for extra light

Each Gaia scan projects the separation onto one dimension. A second star
at fixed sky coordinates should move through the samples predictably as
the scan changes direction. The map in the observatory is a score for that
hypothesis at each location. A bright cell need not contain a star.

1. Match [image windows](https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_astrometry/ssec_dm_epoch_image.html)
   and [positions](https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_astrometry/ssec_dm_epoch_astrometry.html)
   by source and transit ID. Keep full, ungated class 2 AF2–9 windows of
   18 samples with a finite central peak. Use the along-scan centroid,
   first sample and sample step near 59 milliarcseconds (mas).
2. In the same image file, require 45 or more class 2 visits with G between
   14.45 and 15.95 and a finite effective wavenumber. Exclude stars with
   blend or multiple-peak flags. Sort by absolute wavenumber difference
   plus 0.01 times the absolute G difference. The first 24 stars determine
   the profile. The next 64 set the comparison level. They may themselves
   have companions.
3. Subtract the median wings beyond 5.5 samples. Normalize each reference
   profile by its flux and spline the medians in 0.1-sample bins. For each
   window fit the background, slope, amplitude and a small centering error
   using the profile derivative. Divide by the square root of the larger of
   the observed counts and 350. Remove these same four components from
   each trial companion profile.
4. Project the east and north displacement on each scan axis. Test radii
   100 to 450 mas at 25 mas intervals and 36 directions measured east from
   north. For each scan with at least three accepted windows, divide the
   residual dot product by the trial profile norm. Require a projected
   distance of 1.2–7.5 samples. Use the median score across at least eight
   scans and at least one fifth of the usable scans.

We retained 412 windows from 53 of 63 visits. The strongest of 540 cells
scored **19.51** at 175 mas, compared with a median peak of **17.04** and a
maximum of **34.47** among the 64 comparison stars. Forty of them also
peaked at 175 mas. Requiring Gaia's astrometric use flag and clear
processing flags left 405 windows and the same peak. Shared optical
residuals matter. Scores have no calibrated significance or probability.

## Can this test find stars that really are there?

All six close pairs identified in advance in this image file exceeded the
highest comparison peak. Four landed within 60 mas of the known companion.
Their position errors were 9, 10, 24 and 25 mas. Two missed by 532 and
590 mas. One field has a third nearby source. The viewer includes one
clear success and one large miss. These bright, resolved examples test the
geometry. Their selection favors pairs Gaia can separate.

For the planned injections we added a displaced copy of the primary
profile to the projected residuals with sampling and noise weights fixed.
We selected the peak across the full grid each time. A recovery required
both a score above 34.47 (using the unrounded control maximum) and a
location within 60 mas of the simulated source.

| Added flux / primary | Fixed profile, located | Harder trial, above threshold | Harder trial, located |
|---:|---:|---:|---:|
| 2% | 445/540 | 83/96 | 75/96 |
| 5% | 539/540 | 96/96 | 95/96 |
| 10% | 540/540 | 96/96 | 78/96 |

The harder trials used 24 other, bluer reference stars, 12 directions
between grid angles and eight off-grid radii from 112.5 to 437.5 mas.
We added Poisson counts before fitting. We assumed a background source
at 600 parsecs with negligible proper motion. Its relative projected
motion ranges from −13.66 to +18.00 mas. We moved the assumed centroid
to the combined light center and repeated the search. At 10% and 437.5 mas
all 12 trials stood out but none were located correctly. Pulling the
assumed center farther from the primary can make the strongest response
appear on the other side. More light can make localization worse.

The trials reuse the same scans. They cannot reconstruct which windows
Gaia would have retained, the true instrument response for a different
spectrum, or arbitrary blends and motion. These counts describe the
simulations. They provide no false-positive probability for the candidate.

## Was there a position shift at the TESS period?

Separately, 469 CCD measurements from 54 scans were used in Gaia's
astrometric solution. We fit sky position, proper motion and parallax by
weighted least squares along the scan axis. Our parallax was 8.406 mas,
close to the archive value of 8.412 mas. The two proper motion components
were −1.911 and +5.124 mas/year. Timing uses the supplied barycentric
correction and a TCB to TDB conversion. One scan fell 0.14 minutes from
the predicted center of an event. Its mean displacement when omitted
from the fit was +0.0285 mas, compared with a scatter of 0.1264 mas across
the 54 omitted scans. This measures only one direction.

We added two coefficients for the orientation and scale of an edge-on
photocenter orbit with the fixed [TESS timing](ground294.lock.json).
The gain is the reduction in the weighted residual sum of squares. Noise
trials reverse residual signs under the baseline fit, with one random
sign for every whole scan. Each case uses 50,000 draws and seed 43335.
The last column counts comparison stars with at least as large a gain.

| Trial | Fitted scale, mas | Gain | Noise draws at least as high | Other stars |
|---|---:|---:|---:|---:|
| Circular, 3.993 days | 0.0937 | 9.66 | 2,984 | 4/64 |
| Circular, twice the period | 0.0407 | 2.94 | 24,196 | 19/64 |
| Twice the period, eccentricity 0.405, first conjunction at apastron | 0.0572 | 4.35 | 16,162 | 11/64 |
| Same model, reversed conjunctions | 0.0278 | 1.18 | 37,975 | 34/64 |

For the first trial, fitting the earlier half improved the later half
by 10.11. Fitting the later half made the earlier half worse by 12.23.
This instability, the other stars and the limited scan coverage leave
no robust orbital detection. We infer no mass from the fitted scales.

## Reproduce

Use the [CPU requirements](requirements-analysis.txt) and a clean working
directory under the repository root. The first command retrieves two
public ESA files totaling 273 MB and verifies both SHA-256 digests.
Choose fresh output paths. The original detector samples stay with ESA.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m competition.planet.search.scan --root gaia --out scan.json --fetch
python -m competition.planet.search.astrometry --root gaia --out astrometry.json
python -m competition.planet.search.scan_stress --root gaia --original scan.json --out scan_stress.json
python -m competition.planet.search.scan_view --root gaia --out scan_view.json
```

Compare the reports with the linked files and the [viewer values](results/scan_view.json).
The viewer script takes its threshold and recovery totals from the checked-in
reports. It recomputes the illustrated pair responses and injections at
60 degrees. The main and harder trials test all listed directions.

## Credits and data terms

This research uses observations from [ESA's Gaia mission](https://www.cosmos.esa.int/gaia)
processed by the [Gaia Data Processing and Analysis Consortium](https://www.cosmos.esa.int/web/gaia/dpac/consortium).
National institutions support DPAC, in particular those participating
in the Gaia Multilateral Agreement. Credit for the observations belongs
to ESA/Gaia/DPAC. The response maps, simulations and fits are our work.
The [Gaia license](https://www.cosmos.esa.int/web/gaia-users/license)
is [CC BY-NC 3.0 IGO](https://creativecommons.org/licenses/by-nc/3.0/igo/).
See also [ESA archive terms](https://www.cosmos.esa.int/web/esdc/terms-and-conditions)
and the [citation guide](https://gea.esac.esa.int/archive/documentation/GDR4/Miscellaneous/sec_credit_and_citation_instructions/).

- Gaia Collaboration et al. (2016), [The Gaia mission](https://doi.org/10.1051/0004-6361/201629272).
- Gaia Collaboration et al. (2026), [Gaia Data Release 4, content and properties](https://arxiv.org/abs/2612.06191).
- Hernandez et al. (2026), [The astrometric solution](https://arxiv.org/abs/2612.03167).
- Fabricius (2026), [Catalogue validation](https://arxiv.org/abs/2612.02792).
