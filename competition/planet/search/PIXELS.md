# Which star lost light?

A dip in a TESS light curve can belong to another star in the same aperture.
Measure the location of the missing light in the two-minute SPOC target pixels.
Keep the period, epoch and full duration fixed before opening the comparison sectors.

## Run

From the checkout root in the survey environment, use days for all three time arguments.
The epoch is BJD(TDB) minus 2,457,000. The cache holds FITS files of about 50 MB each
and optional Gaia query results. Keep it outside the checkout.

```bash
python -m competition.planet.search.pixels 25155310 1 3.28878982693448 1327.519958 0.1431988221 --cache ../pixels --gaia
python -m competition.planet.search.pixels_stack 279740441 0.741859449402693 1386.095087 0.06261232419 --sectors 1 3 --cache ../pixels --gaia
python -m unittest competition.planet.search.test_pixels
```

[Single sector](pixels.py) accepts a local file with `--tpf` or downloads a
[MAST SPOC target pixel file](https://archive.stsci.edu/missions-and-data/tess/data-products)
from the public STScI S3 mirror. The TIC, sector, time system and cadence must agree.
The JSON output records the file name and SHA-256. Arrays use row then column. A point
uses zero-based column then row. Image values are in electrons per second.

## Reading the result

- **consistent** means the image fit lies close to the target. An unresolved eclipse,
  stellar variation or an instrumental signal could do this too.
- **offset** means a stable displacement warrants checking a different source.
- **inconclusive** means the quality checks do not support either reading.
  Look at the flags and image before interpreting a fitted position.

Check the Gaia flags separately. `--gaia` requests a cone of at least two arcminutes
from [Gaia DR3 at GAVO](https://dc.g-vo.org/tableinfo/gaia.dr3lite). We move each star
from epoch 2016 to the sector midpoint with its available proper motion. A missing
component contributes zero and the entry gets `motion_known=false`. We report up to
ten closest sources and the target match. A match within 0.25 pixel of the target
is provisional. A difference peak within the larger of half a pixel or three
estimated errors of several stars triggers `unresolved_sources`. No magnitude
cut can establish that a neighbor caused the dip. Gaia G and TESS have different
passbands. Faint or close companions may be missing from the catalog.

## Measurement

[Photometry](pixels_measure.py) uses quality zero and finite fluxes and uncertainties
in the SPOC aperture. It subtracts the mean during the inner 80% of each dip from a
baseline interpolated between two flanks, 0.7 to 1.7 durations from mid-event, capped
at 0.4 period. Each window needs at least half the expected coverage and three cadences.
The quoted depths are uncorrected aperture drops. Compare the SPOC aperture, the target
core and wider aperture (1.35 and 2.8 pixel radii), and the fitted source core. The last
uses a position chosen from the same data. The error on the mean keeps the larger of
propagated pixel noise and event scatter divided by the square root of the event count.

A circular Gaussian plus constant sky approximates the difference image. The error
scale adds the fit covariance and leave-one-event-out covariance and uses the largest
axis with a 0.15 pixel floor in quadrature. A sector needs at least three events, a
SPOC depth at least five times its estimated error and a stable, compact fit. Offsets
above 0.75 pixel and three error scales qualify as displaced. A clean fit within
half a pixel with error below 0.3 pixel qualifies as consistent.

[Combined fit](pixels_stack.py) projects east and north offsets through each sector's
local WCS matrix. A grid from −70 to +70 arcseconds every two arcseconds fits a
positive source and a flat sky independently per sector. It sums the improvements
in weighted squared residuals. The sensitivity scale takes the largest of the
following shifts and adds 3.2 arcseconds in quadrature.

- Drop each sector once.
- Change the Gaussian width from 0.8 pixel to 0.65 and 1.05 pixels.
- Take one third of the maximum radius within nine score units of the peak.

The combined screen needs at least two sectors and four usable events. It tests
recurrence by sign and strength across sectors. Changing apertures can capture
different fractions of the same eclipse, so heterogeneous depths block a consistent
reading but can coexist with a stable displacement. Offsets must exceed 16 arcseconds
and three sensitivity scales, with a score advantage over the target above nine.
Agreement requires a position within ten arcseconds and sensitivity below seven.
These screening thresholds and error estimates are heuristic. Correlated motion,
variable backgrounds and the asymmetric TESS pixel response can bias both fits.
The method cannot establish a planet probability or localize every subpixel blend.
See [TESS data products, difference imaging](https://ntrs.nasa.gov/citations/20205008729)
and [LEO-Vetter](https://doi.org/10.3847/1538-3881/ae070a) for related methods.

## Development checks

We chose these controls with prior knowledge of their [ExoFOP dispositions and
ephemerides](https://exofop.ipac.caltech.edu/tess/download_toi.php?sort=toi&output=csv)
on December 13, 2026. They illustrate behavior and failure modes. None contributes
to a blind score. The source CSV had SHA-256
`5be485da08dec7b78828c26281430bc9a299f9e53ad1b1f5eab924f5a21ddce6`.

| TIC | Period, days | Epoch, BTJD | Duration, days |
| --- | ---: | ---: | ---: |
| 25155310 | 3.28878982693448 | 1327.519958 | 0.1431988220927521 |
| 52368076 | 4.6517186 | 3206.744249 | 0.112875 |
| 279740441 | 0.741859449402693 | 1386.095087 | 0.06261232419144667 |
| 316937670 | 0.62425 | 1325.342966 | 0.032262 |

| TIC | TOI | Sectors | Events | Offset, arcsec | Sensitivity, arcsec | Image result |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 25155310 | 114.01 | 1, 2 | 15 | 2.0 | 4.3 | Consistent, WASP-126 b |
| 52368076 | 125.01 | 1, 2 | 12 | 5.7 | 6.5 | Consistent, Gaia sources unresolved |
| 279740441 | 273.01 | 1, 3 | 57 | 44.0 | 4.3 | Offset toward a Gaia neighbor |
| 316937670 | 221.01 | 1, 2 | 82 | 12.2 | 19.1 | Inconclusive, close neighbor |

For TOI 273.01 in sector 1 the target core lost 15 ± 91 ppm, the SPOC aperture
388 ± 64 ppm and the displaced core 10,383 ± 173 ppm. The apparent depth changed
across sectors as the aperture changed. For the close blend TOI 221.01, dropping
a sector moved the fit by 18.9 arcseconds. The two sectors did not resolve its origin.
