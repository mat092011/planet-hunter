# Two signals with different histories

Kepler-6 b and Kepler-1658 b both produce periodic dips. [Dunham et al.](https://doi.org/10.1088/2041-8205/713/2/L136)
reported Kepler-6 b as a transiting planet. [Chontos et al.](https://arxiv.org/abs/1903.01591)
interpreted Kepler-1658 b as another hot Jupiter. Later spectroscopy and photometry led
[Winn and Stefánsson](https://doi.org/10.3847/PSJ/ae21db) to attribute the latter dimming to a
pair of eclipsing stars. The [NASA Exoplanet Archive update on January 8, 2026](https://exoplanetarchive.ipac.caltech.edu/docs/exonews_archive.html)
supersedes the older cumulative table in our demonstration.

| Case | Kepler ID | KOI | Reference period in days | Cumulative label | Review label |
| --- | ---: | --- | ---: | --- | --- |
| Kepler-6 b | 10874614 | K00017.01 | 3.234699282 | Confirmed | Confirmed |
| Kepler-1658 b | 3861595 | K00004.01 | 3.849371737 | Confirmed | False positive |

We chose these examples knowing their histories. Both stay outside the 80-star evaluation.
The reference periods come from the cumulative table. Detecting either period only establishes
a recurring signal. Any notes that summarize the papers are reconstructions.

## Reproduce the sample

Run this separate data preparation step from the repository root with Python 3.12,
NumPy 2.5.5, Astropy 8.0.3 and requests 2.34.2. The command needs about 125 MB of free space.
It never loads model weights. The primary Halo score has no dependency on this download.

```bash
python -m competition.planet.search.kepler /tmp/kepler
python -m unittest competition.planet.search.test_kepler
```

[The sampler](kepler.py) requests five tables from the [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/)
and 164 long-cadence FITS files from the Mikulski Archive for Space Telescopes (MAST).
For an exact replay, put the five December 13, 2026 CSV snapshots in the output directory first.
The code reuses local inputs. The default checks the selected records and both quarter manifests.
If a server changes them, use the original inputs. To study a new catalog version, pass
`--fresh` with a separate empty directory and report that run separately.

| Input | Archive product | Rows | SHA-256 |
| --- | --- | ---: | --- |
| `cumulative.csv` | [Cumulative KOI](https://doi.org/10.26133/NEA4) | 9,564 | `80f409d3d8094301a9b3876238b4cec20a793ec7e3ff86daaf8129a13d9e8559` |
| `ps.csv` | [Planetary Systems](https://doi.org/10.26133/NEA12) default rows | 6,477 | `aa07de930e074baa8d389c2b60b8dfe75d3de33140f125d7e60bb81897c9c75c` |
| `dr24.csv` | [Kepler Stellar](https://doi.org/10.26133/NEA6) Q1–Q17 DR24 for KOI hosts | 8,214 | `98fc49d6059c39804ddc18a3965b24006c9b298df548fe693e11052a5264e32a` |
| `dr25.csv` | Kepler Stellar Q1–Q17 DR25 for KOI hosts | 8,214 | `69b0e7ab3fc7fe6c88735279eeaa0f808f89a21df7362825c28c68fd5703c3a7` |
| `tce.csv` | [Threshold-crossing events](https://exoplanetarchive.ipac.caltech.edu/docs/API_tce_columns.html) DR25 for KOI hosts | 12,089 | `175ba5ab1e6200db58ebea4e18a7aedf8bfc33ac08b9f197e291ee2d22e4989f` |

`catalogs.json` records the queries. Each quarter has a `fits.json` with product URLs, raw
SHA-256 digests, detector channels and cadence counts. The program checks each FITS unit's
32-bit one's-complement checksum over the original padded bytes. DR25 files include
`CHECKSUM` but can omit `DATASUM`. We also check the target ID, quarter, release and time origin.

| File | SHA-256 |
| --- | --- |
| `catalogs.json` | `be5064f92e5552abc5b80d326615677510f448906d542232c3a77d1916312b15` |
| `targets.json` | `eac6b8ff17f6f1dcf16e0db10d56696b301a9f85479e2be06e99a34a9ee93331` |
| `validation/targets.json` | `685605a537c34ac4f5f2d2e2af0aa2e7755134a21303b849cc60925922458606` |
| `stellar.json` | `2d58ae001955c51b0527369136551bf00719c95934af1b3f483c7b667a860576` |
| `dr25_offsets.json` | `e3e14283b10916f558c1b210d729bea174d4c4f55c83b1ace2c17cb69238e909` |
| `labels.json` | `35535c9bff81b1c03e57cd2b3eba04efe57c84c407313bb3bb22b45e76593177` |

## Who enters the comparison

1. Start with one cumulative KOI per star. Exclude both examples. Require periods from
   0.8 through 10 days, depths from 500 up to 30,000 ppm (upper bound excluded), and Q5
   and Q12 coverage in both stellar catalogs.
2. Require positive mass, radius and two-sided uncertainties in each release. The reported
   radius must change between the DR24 and DR25 stellar tables. The stellar table dates
   are January 15, 2015 and March 23, 2017. A change does not establish that the newer
   estimate is more accurate.
3. Accept confirmed KOIs only when the exact planet name also occurs in the default Planetary
   Systems table. Require a cumulative false-positive disposition and an empty Kepler name
   for the other class. This excludes some planets with alternative names. There were 82
   eligible confirmed and 180 eligible false-positive systems.
4. Sort by SHA-256 of `draw:` followed by the unpadded decimal Kepler ID. In each depth
   interval take the first ten confirmed hosts. Take the first false-positive hosts in the
   same hash order until the period counts match. We set these intervals after checking
   sample availability, before signal extraction.
5. Present stars in a separate order using SHA-256 of `id:` followed by the unpadded ID.
   The short identifiers are for blinding the algorithms. The files retain the KIC and
   source URL for audit. The detector sees photometry and the reader sees evidence records.
   Keep the source tables, identifiers, reference ephemerides and `labels.json` out of the
   prediction path. [The study plan](PLAN.md) specifies how to score a frozen ranking.

| Depth in ppm, lower bound included | Eligible | Below 4.5 days per class | 4.5–10 days per class |
| --- | ---: | ---: | ---: |
| 500–1,000 | 94 | 5 | 5 |
| 1,000–2,500 | 61 | 6 | 4 |
| 2,500–7,500 | 52 | 4 | 6 |
| 7,500–30,000 | 55 | 9 | 1 |

The sample deliberately favors short periods, substantial dips, revised host estimates and
single-KOI systems. Class proportions and depth distributions differ from those in a sky
survey. Ranking precision here cannot estimate a real search's planet yield.

## Measurements available before scoring

Each quarter's `targets.json` points to one NumPy file per target. The `time` array uses BKJD,
days in TDB relative to BJD 2454833. The `flux`, `err` and `sap` arrays give corrected aperture
flux, its uncertainty and raw aperture flux in electrons per second. The `x` and `y` arrays
give first-moment centroids in pixels. Keep cadences with `SAP_QUALITY == 0`, finite times
and positive finite corrected fluxes and uncertainties. No duration, depth, time of transit
or period from the catalog enters the photometry arrays.

| Kepler DR25 long cadence | Stars | Kept samples | Per star | Observed span in days |
| --- | ---: | ---: | ---: | ---: |
| [Q5](https://doi.org/10.17909/T9730T) | 82 | 325,856 | 838–4,318 | 83.1–93.7 |
| [Q12](https://doi.org/10.17909/T99W24) | 82 | 259,872 | 916–3,329 | 80.8–82.6 |

All stars used different detector channels in the two quarters. An initial count check flagged
a Q5 star with 838 clean samples. We retained the star and the strict quality filter, checking
for at least 30 days of coverage. A separate audit used the reference periods, epochs and
durations to count windows with at least one valid sample. The minimum per star was six in Q5
and seven in Q12. That count measures coverage alone.

`stellar.json` records both estimates as mass, mass uncertainty, radius and radius uncertainty
in solar units. We use the larger absolute error on either side. The two examples keep their
central radii across these releases. Their uncertainties change.

### Optional difference-image cross-check

`dr25_offsets.json` contains 121 events for 81 of the 82 stars. For 78 stars at least one event
has both offsets. The `oot` and `kic` pairs are angular offset and quoted uncertainty in arcseconds
relative to the out-of-transit centroid or input catalog position. The archive measures them
from the difference images. `match_offsets` joins a Q5 detection to a unique event within 1% in
period. At the predicted event nearest BKJD 491 the phase mismatch must be within one reported
event duration, with a floor of 1.5 hours and a cap of 10% of the period. Missing or ambiguous
matches return no evidence. These full-mission measurements overlap the two quarters and can
correlate with the archive's classifications. Keep them separate from a blind two-quarter test.

The NASA Exoplanet Archive operates at Caltech under contract with NASA's Exoplanet Exploration
Program. The Kepler mission received funding from NASA's Science Mission Directorate.
We obtained the light curves from MAST at the Space Telescope Science Institute.
