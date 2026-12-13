# What the largest discrepancies show

The [study plan](SUPPLEMENTS.md) asked how closely a simple calculator could reconstruct entries in
the [NASA Exoplanet Archive Planetary Systems table](https://doi.org/10.26133/NEA12). This was a check
on the equations and inputs. No model chose the observations for this calculation.

On December 12, 2026 the query returned 80 default planet solutions around 72 distinct hosts.
We kept all 80. The [source list](results/sources.json) gives the query, paper references, row
dates and SHA-256 digests. The same star can contribute several planets, so the rows need not be
independent. The [registered summary](results/numerical.json) reports absolute differences divided
by the published values. The median was 0.222% for mass and 0.253% for radius. The largest
differences were 67.9% and 62.8%.

We examined the distribution and the two largest differences **after** seeing that summary.
We used the following ranges for this exploratory check. The count in each column is 80.
The [signed differences](results/residuals.json) retain every planet.

| Absolute relative difference | Mass | Radius |
| --- | ---: | ---: |
| Below 1% | 69 | 63 |
| At least 1% and below 5% | 8 | 8 |
| At least 5% and below 20% | 2 | 8 |
| At least 20% | 1 | 1 |

## Why a mass can differ

For Kepler-18 d the calculation gives 27.5 Earth masses from the velocity semi-amplitude,
period and stellar mass. The archive reports 16.4 Earth masses. The origin of the comparison
matters. [Cochran et al. (2011), Table 8](https://arxiv.org/pdf/1110.0820#page=13) give several
estimates. Their velocity fit using transit timing to constrain the ephemeris gives about
28 Earth masses. They adopt 16.4 from a joint dynamical fit that also uses variations in the
transit times. A calculator using the velocity amplitude alone cannot recover that additional evidence.

## When two signals have the same units

For TOI-4602.01 the archive's `pl_trandep` field is 0.006 ± 0.002 percent, or 60 ± 20 parts per million.
The calculator uses that as the fraction of light blocked by the planet. It gives a radius of
0.91 Earth radii, while the archive gives 2.45.

[Di Maio et al. (2026), Section 5.5](https://arxiv.org/pdf/2604.11728#page=7) use the same
60 ± 20 parts per million for the estimated size of a feature in the planet's transmission
spectrum. That measures how the signal changes with wavelength. Their
[circular fit in Table B.1](https://arxiv.org/pdf/2604.11728#page=15) gives a planet-to-star
radius ratio of 0.02083. Squaring it yields a geometric depth of about 434 parts per million
under our uniform-disk assumption. The match in both value and quoted uncertainty warrants a
check of the field's meaning against the source paper. It does not establish how the catalogue
value was entered. We made no correction and kept this planet in the reported numbers.

## Scope of the comparison

We used positive, two-sided estimates and excluded limits on all required fields. The larger
absolute error on each side supplies the calculator's symmetric input uncertainty. The samples
favor small orbital eccentricity, near-edge-on viewing and shallow transits. Simplified physics,
correlations and the choice of published fit can affect the result. Shared measurements and
assumptions make this a consistency check. It cannot calibrate the uncertainties or validate
planet discoveries.

A separate model exercise puts these values in fictional records with invented review decisions.
Only those invented decisions have labels. They say nothing about the reliability of actual papers.
The source checks on this page came from reading the publications after the calculator comparison.
They are outside the model score.

The California Institute of Technology operates the NASA Exoplanet Archive for NASA under the
Exoplanet Exploration Program. See [Christiansen et al. (2025)](https://doi.org/10.3847/PSJ/ade3c2),
the [archive column definitions](https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html)
and the [original discovery and follow-up references](results/sources.json).
