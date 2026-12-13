# Which TESS times can we compare?

The [MAST Quick-Look Pipeline release note](https://archive.stsci.edu/hlsp/qlp)
reports a timing error from orbit 210 to 220. In sector 99 the issue starts halfway
through the sector. The ephemeris ran out of samples, then the pipeline used
velocities in place of positions from orbit 215. The effect depends on direction
and observing date. In the 16 files checked here, the largest shift was 474.71 s.

[This opt-in reader](qlp_timing.py) works on QLP v01 data for new checks only.
It leaves sectors 95–98 and orbit 209 unchanged, replaces the timestamps in orbits
210–220, and rejects other sectors. It never writes to the input FITS files.
Existing surveys continue to read their original files. Prefer an official
corrected data release when available.

## Replay

Run from the checkout root. The first command works offline with cached headers.
To build a fresh cache, append `--fetch` once. It requests 144 header ranges of
11,520 bytes each, serially. Keep the table, inputs and new results outside the
checkout. Both the combined header set and the derived table have pinned SHA-256
digests. A mismatch requires investigation.

```bash
python -m competition.planet.search.qlp_timing --cache ../discovery/timing --build ../discovery/timing/calibration.json
python -m unittest competition.planet.search.test_qlp_timing
```

Load the 52 kB table once per worker. On the local CPU that took about 22 ms.
Reading a cached file, checking its header and converting all selected rows took
roughly 10 ms. The caller supplies the original file and its archive filename.

```python
from pathlib import Path
from astropy.io import fits
from competition.planet.search import qlp_timing as timing

base = Path("../discovery/timing")
cal = timing.load_calibration(base / "calibration.json")
path = base / "hlsp_qlp_tess_ffi_s0100-0000000102691227_tess_v01_llc.fits"
meta, raw = timing.photometry(path.read_bytes(), path.name, cal)
with fits.open(path) as hdus:
    all_btjd, audit = timing.corrected_times(hdus[0].header, hdus[1], cal)
```

The `photometry` wrapper retains [the survey reader's](qlp.py) quality, flux and
uncertainty masks. Some files have no positive `DET_FLUX_ERR` values and return
zero usable light-curve points. Never invent error bars to fill that gap.
The lower-level function expects the original QLP primary header and full table
HDU. Verify the TIC, sector and v01 filename before calling it directly. It
provides times for every input row, including flagged rows, for independent
checks on pixel data. In `audit`, the three offsets per orbit give minimum,
median and maximum reconstructed time minus file time in seconds.

For a matching [SPOC TESScut](https://mast.stsci.edu/tesscut/docs/getting_started.html)
FITS file, call `rows, btjd, audit = timing.match_cutout(hdus[0].header, hdus[1], cutout, cal)`
with both HDU lists open. Index `cutout["PIXELS"].data` with `rows`. Use the
returned target times for those rows. This step checks the detector, pointing,
time scale and cadence. It requires at least 100 eligible rows and unique matches
for at least 95% of them. TESScut may store zero in the cadence column. Anchor
the first image to `FFIINDEX`, then recover indices from elapsed spacecraft time
using the 200 s cadence. Subtract the cutout's `TIMECORR` before comparing clocks
because FFI times refer to the CCD center. The timing check says nothing about
the source of a dip. Inspect the [pixel evidence](FFI.md) separately.

## Reconstruction and checks

We took [TICA](https://archive.stsci.edu/hlsp/tica) exposures near the start,
middle and end of each of 48 observing intervals. Each interval stays inside
one QLP orbit and stops at a long data gap. The code checks the full orbit ID
and cadence. Half-orbit letter labels can disagree with the actual gaps.
Four boundary samples use other detectors for coverage. No extrapolation.

1. Account for [camera readout order](https://heasarc.gsfc.nasa.gov/docs/tess/data_release_notes.html).
   Normalize TICA `MIDTJD` to camera 1, interpolate by cadence and restore the
   target camera offset. Cameras 1, 3, 4 and 2 have offsets of 0, 0.5, 1 and
   1.5 s respectively. The largest error when withholding the middle clock
   sample and interpolating from the endpoints was 0.00082 s.
2. Interpolate barycentric spacecraft positions in km using cubic Hermite
   interpolation with the header velocities in km/s. Project the vector onto
   the target's ICRS J2000 direction, divide by the speed of light and add the
   light time to the spacecraft midpoint. Results are in BJD(TDB) minus 2,457,000.
3. Reject mismatched or duplicate cadences, unknown gaps, invalid metadata and
   incompatible file clocks. The v01 checks use the observed cutoff near
   TJD 4071.5 for orbits 210–214 and the small apparent correction in 215–220.
   These empirical checks can reject an unfamiliar product. They never enter
   the new time calculation. Never fall back to uncorrected times on error.

## Public controls

The largest disagreement against the delivered QLP times for control sectors
95–98 was 0.081 s. Across all ten sectors the largest position difference from
hourly [JPL Horizons](https://ssd-api.jpl.nasa.gov/doc/horizons.html) vectors,
expressed as light time, was 0.143 s. Horizons used TESS body −95, center
`500@0`, ICRF frame, geometric states and km/s from 2025-07-01 to 2026-07-31.

All 120,302 eligible SPOC cutout rows matched, including 57,804 in sectors
99–104. In these six sectors the TICA midpoint was 1.937–1.959 s later than the
SPOC midpoint. We retain the TICA convention to match older QLP data and allow
3 s for clock differences during screening. This is a working tolerance.
It excludes uncertainty in transit shape, finite exposures, ephemeris drift,
proper motion and astrophysical timing variations. For 55,301 timings bracketed
by two quality-zero SPOC samples less than 125 s apart, the projected
barycentric correction agreed with SPOC `TIMECORR` to within 0.092 s.

For a separate photometric check we chose the largest model signal-to-noise
[TESS threshold crossing event](https://archive.stsci.edu/missions-and-data/tess/data-products)
per sector with a period of 0.3–3 days, depth of 1–50%, duration of 0.8–3.2 hours
and more than six events. The [test](test_qlp_timing.py) compares quality-zero
QLP and two-minute SPOC aperture photometry in identical windows around each
event. It fits an offset, slope and amplitude while allowing up to 600 s of
lag. The calibration uses no eclipse timings.

| Sector | Clock TIC | Eclipse TIC | Windows | Median absolute lag before | After |
| --- | ---: | ---: | ---: | ---: | ---: |
| 95 | 8194658 | — | — | — | — |
| 96 | 2733070 | — | — | — | — |
| 97 | 1024892 | — | — | — | — |
| 98 | 589355 | — | — | — | — |
| 99 | 779172 | 102691227 | 13 | 7.94 s | 7.94 s |
| 100 | 975816 | 102691227 | 15 | 39.18 s | 4.09 s |
| 101 | 1627624 | 301956407 | 9 | 215.79 s | 11.38 s |
| 102 | 46 | 350213888 | 35 | 148.06 s | 7.10 s |
| 103 | 1451331 | 301956407 | 11 | 263.47 s | 12.00 s |
| 104 | 6253917 | 49615683 | 16 | 215.72 s | 7.86 s |

Across 99 windows, median absolute lag fell from 154.59 to 7.56 s.
The worst remaining lag was 29.47 s. Most sector 99 windows preceded the
clock error. All 86 covered windows in sectors 100–104 improved. These
development controls share a telescope and some repeat the same star.
They test timing consistency only. A candidate still needs independent
events, source localization, false-positive checks and a catalog search.

To reproduce the four additional cached tests, set `HALO_TIMING_CACHE` to the
folder containing the header samples, calibration, Horizons vectors and control
files before running the unit tests. The local `controls.json` lists source URLs,
digests and per-event lags. Clock files use `anchor-{sector}.fits` and
`cut-{sector}.zip`, the latter a 3 by 3 pixel TESScut at the QLP position.
Eclipse stars use original QLP and SPOC archive names. The Horizons response
is `horizons-2025-07-01-2026-07-31.txt` in CSV vector table 2 format.
