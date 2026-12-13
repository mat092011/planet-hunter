# Measure transits in recent TESS full-frame images

The [cube reader](cube.py) measures a star directly in calibrated SPOC images.
It uses the [public MAST TESS archive in AWS us-east-1](https://registry.opendata.aws/mast-tess/).
On December 13, 2026 the public bucket had [QLP light curves](https://archive.stsci.edu/hlsp/qlp)
through sector 98 and detector cubes through sector 111. [TICA](https://archive.stsci.edu/hlsp/tica)
is a separate calibration pipeline. This reader uses the SPOC products.

## Extract a known control

Run this example from the branch root in the survey environment. The two
coordinates give the sky position of WASP-121 in decimal degrees. The code
projects the position onto the detector and measures a 7 by 7 pixel cutout.

```python
from pathlib import Path
import requests
from competition.planet.search.cube import get_pointing, open_cube

ra, dec = 107.6002312, -39.0972705
cache = Path("../cube-headers")
with requests.Session() as session:
    pointing = get_pointing(109, 3, 3, session=session, cache=cache)
    if pointing.pointing_quality or not pointing.inside(*pointing.project(ra, dec)):
        raise ValueError("Check detector coverage")
    detector = open_cube(109, 3, 3, session=session, cache=cache)
    result = detector.extract(ra, dec, session=session)

use = result["good"]
times, flux = result["time"][use], result["flux"][use]
print(result["coverage"], result["x"], result["y"], len(times))
```

For a batch, call `project` and `inside` on arrays of coordinates before
requesting any pixels. Reuse an open detector for all its stars. The shape
is time, row, column. The zero-based science area spans columns 44 through
2091 and rows 0 through 2047. The margin `half` must fit on every side.
Use a new metadata cache for a fresh archive snapshot. A change to the
object's ETag stops subsequent pixel reads from combining versions.

The archive places both flux and its uncertainty next to each other for
every cadence of a pixel. Each horizontal row takes one range request.
The [sector 109 control cube](https://stpubdata.s3.amazonaws.com/?list-type=2&prefix=tess%2Fpublic%2Fmast%2Ftess-s0109-3-3-cube.fits&max-keys=1)
contains 11,270 cadences. Its first two FITS headers and the shared cadence
table cost 14.26 MB. Each 7 by 7 cutout then takes seven requests totaling
4.42 MB. Avoid downloading the entire 400 GB cube. The reader checks HTTP
206, byte offsets, lengths, ETags, FITS dimensions and units. It hashes cached
metadata. Pixel data stay in memory.

## Interpret the measurements

The [SPOC data product description](https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf)
defines the time and coordinate fields. `detector.time` gives exposure
midpoints at the barycentric reference pixel, in BJD TDB minus 2,457,000.
`result["time"]` retains that spacecraft correction and adds the difference
in light time between the reference and target directions. The calculation
uses the Earth's barycentric position from Astropy's built-in ephemeris.
It approximates the difference due to the spacecraft's displacement from
Earth. The residual against the two-minute SPOC timing correction ranged
from −0.123 to +0.043 seconds for WASP-121. Other fields can differ.

- Use `good` to mask every array before analysis. The reader requires
  `DQUALITY == 0`, a usable sky solution, finite measurements and positive
  uncertainties. It rejects centroid excursions of at least 0.65 pixel
  from the median position. Coverage is the fraction of supplied cadences
  that survive. It says nothing about unpublished times or downlink gaps.
- The default aperture radii are 1.5 and 2.1 pixels. `fluxes` has one row per
  radius. `flux` and `error` refer to the final radius, in electrons per second.
  The error combines reported pixel errors and an approximate median-sky
  uncertainty. Correlated noise and crowding can dominate this estimate.
- The aperture stays fixed. `recenter=True` allows one initial adjustment of
  at most half a pixel. The sky estimate uses an outer mask that excludes
  persistent bright neighbors when possible. Check `background`, `motion`,
  `centroid_x` and `centroid_y` for correlations with dips.
- A 70,000 electron per second pixel triggers a conservative brightness
  veto. A persistent bright pixel invalidates the whole stamp. This heuristic
  can miss [bleeding from a saturated neighbor](https://heasarc.gsfc.nasa.gov/docs/tess/telescope_information.html).
- To compare nearby sources, retain `stamp = detector.cutout(x, y, half=6)`.
  Call `detector.photometry(stamp, x, y)` at each source's projected
  coordinates. Blend checks still require [pixel inspection](PIXELS.md).

## Validation and limits

We checked 112 detector pointings in sectors 105 through 111. A short
header probe found 108 with usable quality-zero frames after trying later
cadences where needed. Sector 111 camera 1 had four flagged pointings.
An astrometric solution with `pointing_quality == 2048` can place a target
on the detector. Photometry still requires clean frames. In sector 111,
camera 1, CCD 1, all 2,945 available cadences carried this bit.

For [WASP-121 b](https://exoplanetarchive.ipac.caltech.edu/overview/WASP-121%20b)
the default aperture retained 11,173 samples in sector 109. After dividing
by a 0.79-day running median, we searched periods from 0.5 to 8 days with
box least squares and refined the strongest peak. The resulting 1.274966
days differs by 3.55 seconds from the archive's 1.27492504 days. All 20
covered events dimmed relative to nearby samples. The fitted box depth
was 1.335%, compared with 1.506% in the same sector's [two-minute light curve](https://stpubdata.s3.amazonaws.com/tess/public/tid/s0109/0000/0000/2252/9346/tess2026277215959-s0109-0000000022529346-0311-s_lc.fits).
These products share observations. The depth difference cautions against
inferring a planet radius from this aperture alone.

We also projected 4,096 stars onto three calibrated frames from early,
middle and late in sector 109. Every one of the 243 pixels checked in
WASP-121's three 9 by 9 stamps matched the corresponding full-frame image
value exactly. This verifies the layout on those frames. One bright control
does not establish sensitivity to shallow signals or a false alarm rate.
Consult [catalogs](CATALOGS.md) and [other surveys](LITERATURE.md) before
describing any signal as a potential discovery.

Run the network-free checks with `python -m unittest competition.planet.search.test_cube`.
