# Which pixels change at the QLP period?

For stars without a two-minute target pixel file, [this tool](pixels_ffi.py) measures
the missing light directly in calibrated full-frame images. It uses the same exposures
as the [MIT Quick-Look Pipeline](https://archive.stsci.edu/hlsp/qlp), with a separate
photometric extraction. Checking another sector adds observations at different times.

## Run

Arguments are TIC, period in days, epoch in BTJD and full duration in days. Keep the
cache outside the checkout. The command writes JSON, one record per sector and a
combined location check. A single sector still has its own result, with
`combined.status` set to `inconclusive`. Optional `--ra` and `--dec` in degrees
check the target against the QLP header. The Gaia check requires `--gaia`.

```bash
python -m competition.planet.search.pixels_ffi 25155310 3.28878982693448 1327.519958 0.1431988220927521 --sectors 96 97 --cache ../pixels --gaia
python -m competition.planet.search.pixels_ffi 279740441 0.741859449402693 1386.095087 0.06261232419144667 --sectors 96 97 --cache ../pixels --gaia
python -m competition.planet.search.pixels_ffi 279740441 0.7422507733591183 3908.903021815917 0.043125 --sectors 95 96 97 --cache ../pixels --gaia
python -m unittest competition.planet.search.test_pixels_ffi
```

## Times and positions

The TIC and sector identify a QLP product. We use its header and `TIME` column only.
For the [MAST TESScut request](https://mast.stsci.edu/tesscut/docs/getting_started.html)
we move the J2000 target position to the sector midpoint with available proper motion.
Missing motion components contribute zero and set `qlp_clock.motion_known` to false.
The 11 by 11 pixel stamp must cover that position within 1.5 pixels of its center.
Sector, camera, CCD, cadence and time convention must agree. Each record includes the
request URL, source file, data release and SHA-256. Save cached files for exact replay.
TESScut can regenerate the FITS headers with a new checksum time.

[FFI times refer to the CCD center](https://outerspace.stsci.edu/spaces/TESS/pages/14563420/2.0%2B-%2BData%2BProduct%2BOverview).
For each quality-zero exposure, subtract `TIMECORR`, then project Earth's barycentric
position onto the target direction using Astropy's built-in ephemeris. Earth is a
timing proxy for the spacecraft. Require at least 95% of eligible exposures to match a
unique QLP midpoint within ten seconds of this estimate. Use only those matched QLP
timestamps, in BJD(TDB) minus 2,457,000. The five control cutouts matched all eligible
exposures within 2.85 seconds. In sector 96 for WASP-126 the raw FFI and QLP midpoints
differed by up to 55.9 seconds.

## Flux and limitations

Subtract a local sky median at each cadence, using the faintest 60% of valid pixels
at least 3.5 pixels from the target ranked by median flux. Require 16 sky pixels.
For each pixel, add a shared sky variance allowance equal to the variance of a
Gaussian sample median times the pixel count in the widest target aperture.
Measure uncorrected depth in a fixed circle of radius 2.25 pixels and compare the
core, wide and source apertures as in [the spatial checks](PIXELS.md).
Those checks also define the image fit, sky grid, status and sensitivity scale.

A crowded stamp, unresolved binary, motion or variable scattered light can bias
localization and depth. The estimates cannot exclude a close blend. Inspect the
Gaia flags, actual stamp, individual event depths and excluded cadences.
The Gaussian profile and sensitivity scale provide screening diagnostics only.

## Public development checks

The commands above use [two controls with known dispositions](PIXELS.md).
These examples do not enter a blind score.

| Input | Sectors | Covered events | Joint displacement | Interpretation |
| --- | --- | ---: | ---: | --- |
| WASP-126 b, published timing | 96, 97 | 23 | 2.0″ | Consistent within a 4.3″ sensitivity scale |
| TOI 273.01, published timing | 96, 97 | 95 | Unstable | No recurrent dip at the predicted phase |
| TOI 273.01, sector 96 timing | 95, 96, 97 | 129 | 42.5″ | Offset, sensitivity 4.3″ |

For the third row we searched the fixed aperture in sector 96 from 0.35 to 2 days.
The strongest box fit was 0.256 day out of phase after more than 3,400 cycles.
We kept the first result and ran a separate check at the new timing. In sector 95,
opened after choosing those parameters, the source was 2.36 pixels from the target.
All three sectors pointed near Gaia DR3 4672194449702801792. This agrees with a nearby
eclipse and with the displacement in the original two-minute data.
