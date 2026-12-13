# Has another survey already found this signal?

Run this check alongside the [main catalog search](CATALOGS.md) for new TESS
proposals. Keep both out of the historical model evaluation. The December 13,
2026 snapshot adds 30,922 distinct TESS Input Catalog IDs to the original
174,813 exclusions. A star can have a published transit signal without a TESS
Object of Interest designation.

## Reproduce the search

Run from the branch root in the survey environment. The first command downloads
about 107 MB of public tables to a separate directory. Use a fresh directory
for an update. A repeat build checks the existing input hashes. Add `--offline`
to rebuild from cached inputs only. Queries are local.

```bash
python -m competition.planet.search.catalogs_literature ../catalogs/literature --build
python -m competition.planet.search.catalogs_literature ../catalogs/literature --audit --query 17361 219.33623 -24.95852 3.60653
python -m competition.planet.search.catalogs_literature ../catalogs/literature --targets proposals.csv
python -m unittest competition.planet.search.test_literature
```

Give the CSV a header of `tic,ra,dec,period`. Use decimal degrees for right
ascension and declination, and days for the period. Each result in the JSON
array corresponds to one input row in order. With `--audit`, the reader checks
input hashes as well as the compiled table and exclusion list.

```python
from pathlib import Path
from competition.planet.search.catalogs import load_catalog
from competition.planet.search.catalogs_literature import load_literature

root = Path("../catalogs")
primary = load_catalog(root)
other = load_literature(root / "literature", audit=True)
excluded = primary.excluded | other.excluded
proposal = (17361, 219.33623, -24.95852, 3.60653)
reports = [index.match(*proposal) for index in (primary, other)]
```

## What the snapshot covers

| Survey | Rows with positions | What the check includes |
|---|---:|---|
| [RAVEN](https://zenodo.org/records/19661443) | 14,815 | All initial high-scoring events, including 2,170 in the vetted subset. The [poster](https://zenodo.org/records/21263373) points to the study. |
| [T16](https://doi.org/10.3847/1538-4365/ae5b6c) | 11,554 | Tables 1 and 2 cover 11,143 periodic and 411 single-transit candidates from TESS Cycle 1. |
| [DTARPS](https://doi.org/10.3847/1538-3881/ad29f1) | 772 | The 462 southern catalog entries and 310 entries from the Galactic plane list. |
| [ULTRASAT fields](https://zenodo.org/records/23504163) | 1,376 | The full set of classified signals, including the 181 entries on the candidate list. |
| [Awasthi](https://zenodo.org/records/20481440) | 983 | The downloadable table of candidate eclipsing binaries. |
| [Gaia DR3](https://gea.esac.esa.int/archive/documentation/GDR3/Gaia_archive/chap_datamodel/sec_dm_variability_tables/ssec_dm_vari_planetary_transit.html) and [DR4](https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_variability/ssec_dm_vari_planetary_transit.html) | 214 and 1,007 | Each release's planetary transit table joined to its own source positions. Both enter by sky location only. |
| [Kepler KOI](https://exoplanetarchive.ipac.caltech.edu/docs/API_kepcandidate_columns.html) and [K2](https://exoplanetarchive.ipac.caltech.edu/docs/API_k2pandc_columns.html) | 9,564 and 1,806 | Cumulative Kepler objects of interest and default K2 records, including false positives. A Kepler ID is a separate identifier from a TIC. |
| [Eumemic](https://github.com/eumemic/exoplanets/tree/e2eee928fd621f75c1621f6b4206d34bb222ae59/results_public) | 20,982 | Seven public lists of candidates and earlier assessments, plus seven tables of screened signals. Lists overlap and include rejected cases. |

These are 63,073 records across overlapping lists. The [builder](catalogs_literature.py)
uses [MAST](https://mast.stsci.edu/) to obtain positions for 629 T16 entries
and 17,206 Eumemic hosts by exact TIC. It requires one source for every ID.
The output `excluded.txt` contains 45,216 distinct IDs. The input receipt
`manifest.json` records 114 source URLs, dates and SHA-256 values. The compressed
snapshot has SHA-256 `87f827515aee2ba0d069e70745ac0c6ce52dcb1411da6c7dd83fa155b94b5ee3`.

## Read a flag

The sky check uses the [same cone and period ratios](CATALOGS.md#interpret-a-match)
as the main index. For example, TIC 17361 at 3.60653 days matches RAVEN, T16
and DTARPS. TIC 231725883 has two initial RAVEN peaks near 9.0985 and 3.0329
days. Checking only the RAVEN validated planets would miss both.

The reader also checks 264,468 raw Eumemic peaks and 225,111 peaks from
[Planodia's TESS sector 25 candidate file](https://zenodo.org/records/23680658)
by TIC only. A compatible period on the same TIC appears in `peak_aliases`
and sets `blocked` for review. Other raw peaks contribute to
`same_tic_peak_count` without excluding the star. Noise and stellar variability
can generate matching periods. A peak alone does not establish a planet or a
previous planet claim.

A miss applies only to these files and matching rules. The search compares
periods without epochs and uses catalog positions without propagating proper
motions. Search the TIC, Gaia IDs and other aliases in recent papers and
preprints. Check [nearby stars in the pixels](PIXELS.md) before attributing
a dip to a host. Discovery priority and planetary nature both remain open.
