# Follow-up of a 3.8446-day signal in TIC 148273987

**Previously recorded signal, physical cause unresolved.** The later
[MIT TEV cross-check](https://tev.mit.edu/api/delivered-signals/?tic_id=148273987&page_size=80)
found QLP record 3545013, created 24 February 2025, at 3.84459778 d
with epoch 1469.16378 BTJD. The earlier, narrower catalog search missed it.
This is a rediscovery with additional evidence from sector 109. A
foreground or background eclipse, an unresolved companion, stellar variability
and instrumental effects still matter. The automated reader correctly withheld
a radius on the evidence it was given. No radial-velocity mass was derived.

## Sequence of decisions

1. MIT QLP sectors 87–88 gave 13 of 13 measured events in the expected direction.
   The exploratory box gave P = 3.84648127 d and 374 ppm. That initial timing
   *missed* the older joint fixed test (S/N −0.67). The strongest signal in
   sector 61 was within 1% in period. This admitted the star for further inspection.
2. In wave B the frozen Scout adapter ranked it 64th of 183 profiles. The base
   ranked it 158th, the trees 53rd. Scout and the trees were below threshold.
   Visual inspection and a same-sign dip in sectors 6, 7, 33, 34, 61, 87 and 88
   motivated a forecast. The observer made this choice. The older data had
   influenced selection. They cannot provide an untouched validation set.
3. We committed [the forecast](future.lock.json) and [estimator](future.py)
   before reading sector 109. The seven-sector trapezoid had P = 3.84461111 d,
   midpoint 3664.433308 BTJD, length 2.834 h and amplitude 303 ± 43 ppm.
   The new sector gave **339 ± 133 ppm**, with five of six covered dips positive
   and 270 ppm after removing the deepest. The box gave 230 ± 95 ppm. The
   126 comparison phases are correlated. No stronger comparison in this grid
   cannot assign a search-wide false-alarm probability.
4. Later diagnostics used sector 109 after that result. The ordinary linear
   event estimator on raw flux found 43 of 46 events positive across all eight
   sectors and 310 ± 34 ppm mean loss. Quadratic and cubic local trends
   gave 288 and 291 ppm. Odd minus even was −35 ± 68 ppm and the opposite
   phase was +28 ± 53 ppm. The errors in this paragraph use event scatter.
   Events share stellar and detector systematics. These estimates are correlated.
5. [Rotation analysis](rotation.py) fit the stellar continuum outside event windows.
   Per-sector peaks ran from 8.93 to 9.88 days. A fit with three harmonics
   projects about 10 ppm onto the linear event estimator, leaving 300 ± 32 ppm.
   Synthetic 15,000 ppm semiamplitude sinusoids at the suspected twice-spacecraft-orbit
   sideband period of 8.76 d produce at most 21 ppm mean in this test, maximizing
   their phases independently. This test cannot exclude arbitrary spot evolution.
6. [A conditional coherence check](coherence.py) holds the two discovery sectors
   fixed. It varies the period within 0.2%, samples nine nearby phases and three
   widths, and shifts each of three older observing seasons by one random phase.
   The real fold maximizes this statistic at 3.844606 d. One of 8,192 trials
   scored at least as high. This is exploratory. The result depends on the
   search ranges and the star was selected after examining those same seasons.
7. The seven-sector, 44-event sky stack peaked 6.3″ from the target with
   a 5.5″ sensitivity scale. The standard [pixel checks](PIXELS.md) find
   unresolved neighbors. A fit with instrument response functions favors the
   target over the cataloged alternatives in these sectors. Some variants show
   a displacement to the east. The sector 109 position is unstable, and cannot
   independently assign the signal. A large half-cycle outlier in this sector
   coincides with sudden image changes on four nearby comparison stars. A later
   [comparison-star correction](comparison.py) on 22 other stars yields
   413 ± 111 ppm in the original direct aperture, six of six positive. Keeping
   the same exclusions but omitting the regression gives 390 ± 111 ppm.
   The prespecified 339 ± 133 ppm remains the primary result.

## If the star hosts a transiting planet

The [conditional fit](physical.py) uses a dark circular disk, circular orbit,
unblended target, per-event linear trend, quadratic limb darkening, finite
integrations and one common ephemeris. The [TIC](https://archive.stsci.edu/hlsp/tic)
inputs are 0.92 ± 0.127 solar masses and 0.874 ± 0.049 solar radii.
The [Claret 2017 TESS table](https://vizier.cds.unistra.fr/viz-bin/VizieR?-source=J/A%2BA/600/A30/table25)
gives 0.3891 and 0.2293 for the nearby reference atmosphere. We used
[batman](https://doi.org/10.1086/683602) to integrate each cadence.

The conditional eight-sector best fit gives P = 3.84461737 d, impact parameter
0.46, 2.31 h duration and radius ratio 0.01577. That would imply 1.50 Earth
radii. Changing apertures, trend width, stellar inputs and limb darkening
spans 1.43–1.54 Earth radii among the best fits. Replacing sectors 6 and 7
with two-minute SPOC data gives 1.48. The initial evaluation cap was insufficient
for that sensitivity case. Increasing it from 70 to 350 converged, changing the
radius by less than 0.003 Earth radii. These are alternative reductions of the
same exposures.

An event bootstrap within sectors with independent Gaussian TIC mass and
radius draws gave 751 converged fits out of 768. Their middle 68% spanned
1.42–1.68 Earth radii and 1.97–2.43 h. Including the 17 unfinished optimizations
changed the radius endpoints by under 0.005. This is a sensitivity interval
within an assumed model. It excludes dilution, prior selection, covariance
of stellar inputs and the possibility that the object is stellar. Radius and
mass are withheld from the discovery catalog.

## Public records and next observations

The signed circular primary-transit velocity coefficient in 27
[Gaia RVS epochs](https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_spectroscopy/ssec_dm_rvs_epoch_parameters_single.html)
is −0.612 ± 0.235 km/s at the pre-sector-109 clock. This is opposite
the expected primary-transit sign. The scatter about a constant velocity
is unsurprising at the published errors. Sampling, variable stars,
eccentricity and contamination are important here. No planet mass follows.

- [ExoFOP](https://exofop.ipac.caltech.edu/tess/target.php?id=148273987) and
  [NASA](https://exoplanetarchive.ipac.caltech.edu/docs/TESSMission.html)
  supply public designations. Additional checks include aliases, variable-star
  tables, catalogs around the target, public analyses and [DOI title searches](catalogs_doi.py).
  [Gao et al.](https://vizier.cfa.harvard.edu/viz-bin/VizieR-3?-source=J/ApJS/276/57/table5&TIC=148273987)
  identify the star as a rotator near 9.13 d.
- Planodia already analyzed this star. [Sector 33](https://zenodo.org/records/23680760)
  and [sector 34](https://zenodo.org/records/23680792) show periods near nine days.
  [Sector 6](https://zenodo.org/records/23680662) has a 303 ppm raw peak at
  3.72048 d, 3.23% shorter. Its first center is about 44 hours from the
  nearest predicted primary dip. The separate TEV record above matches.
  Records, unpublished work and other survey coverage are incomplete.
- First obtain high-resolution imaging or pixel-level ground follow-up during
  a predicted event to test neighboring eclipsing sources. Then look for the
  dip in independent time-series photometry, preferably across colors. Spectroscopy
  can test binary motion and refine the stellar parameters. No observations
  were scheduled and no claim was sent externally.

## Replay

From the repository root, use the separate photometry environment. The path
`../discovery` below holds the private rerun files. The primary competition
reproduction command and its training data stay separate.

```bash
python -m competition.planet.search.future --cache ../discovery/photometry --out sector109-replay.json
python -m competition.planet.search.lead --root ../discovery --mode rotation --out rotation-replay.json
python -m competition.planet.search.lead --root ../discovery --mode sensitivity --out sensitivity-replay.json
python -m competition.planet.search.lead --root ../discovery --mode early --seed 5120 --draws 384 --out early-5120.json
python -m competition.planet.search.lead --root ../discovery --mode all --seed 1514 --draws 384 --out all-1514.json
python -m competition.planet.search.lead --root ../discovery --mode all --seed 8042 --draws 384 --out all-8042.json
python -m competition.planet.search.coherence --root ../discovery --out coherence-replay.json
```

All clock values in the analyses are BTJD, i.e. BJD TDB minus 2,457,000 days.
An independent cold replay requires the referenced public products. Check the
snapshot digests before treating a new release as the same input.
