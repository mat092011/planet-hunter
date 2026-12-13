# Has someone already reported the signal?

Use the local index to exclude known targets and find nearby signals. Check the
shortlist against variable-star catalogs and published work. The December 13,
2026 snapshot contains 174,813 distinct TESS Input Catalog identifiers (TICs).
A miss establishes only that these queries found no match.

## Reproduce the checks

Run the commands from the branch root in the survey environment. The first
command downloads about 1.42 GB into a directory outside the checkout.
Use a new directory to refresh the snapshot. The lookup arguments are TIC,
right ascension and declination in degrees, then period in days. The bibliography
lookup takes only the TIC and coordinates.

```bash
python -m competition.planet.search.catalogs_build ../catalogs
python -m competition.planet.search.catalogs ../catalogs 231663901 318.737012 -55.871863 1.43037
python -m competition.planet.search.catalogs_variables ../catalogs 231663901 318.737012 -55.871863 1.43037
python -m competition.planet.search.catalogs_simbad ../catalogs 457168745 56.3940672881394 2.79797653041554
python -m unittest competition.planet.search.test_catalogs
```

The [builder](catalogs_build.py) writes a compressed table, an exclusion list
and a receipt in `catalog.json` with the URL, file date and SHA-256 for each input.
An offline build uses `--offline` and checks the raw files against an existing
receipt. We rebuilt the snapshot from all 355 cached inputs and reproduced the
same exclusion list and compressed SHA-256
`7f5e0dd58819d9a4ce49ad7353096cf011d93d3b2300b03c1536258b66def876`.
Live source tables can change. Preserve the receipt with the files.

| Source | Rows | Coverage in this snapshot |
|---|---:|---|
| ExoFOP [TOI](https://exofop.ipac.caltech.edu/tess/view_toi.php) and [CTOI](https://exofop.ipac.caltech.edu/tess/view_ctoi.php) | 8,183 and 5,139 | Includes false positives and community reports |
| NASA Exoplanet Archive [TOI](https://exoplanetarchive.ipac.caltech.edu/docs/API_TOI_columns.html) and [PSCompPars](https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html) | 8,183 and 6,477 | The two TOI lists overlap. 311 planet rows lack a TIC and enter only the sky search. |
| [Villanova](https://tessebs.villanova.edu/search) | 17,605 | 4,584 entries carry the catalog flag for eclipsing binaries. We also exclude all 13,021 other listed entries as a precaution. |
| [SPOC two-minute](https://archive.stsci.edu/tess/bulk_downloads/bulk_downloads_tce.html) | 343,215 | 109 single-sector and 25 multi-sector threshold crossing event files. All 68,793 TICs have positions from [MIT target lists](https://tess.mit.edu/public/target_lists/target_lists.html). |
| [TESS-SPOC full-frame](https://archive.stsci.edu/hlsp/tess-spoc) | 220,237 | Validation report IDs from sectors 36 to 86 and the combined 56–69 search. These manifests give no period. |

## Interpret a match

[CatalogIndex.match](catalogs.py) checks the TIC regardless of distance or period.
It also reports every source within 120 arcseconds. The `blocked` field marks a
listed TIC, a source within 21 arcseconds, or a nearby period match. The period
ratio divides the detected period by the catalog period. We allow 1% relative
error for equality, multiples of two, three or four, a factor of 1.5 and their
reciprocals. Inspect all neighbors, including sources without a period.
The screen can exclude an unrelated nearby star or a second planet orbiting
a known host. It does not compare epochs or propagate proper motions.
Use [the pixel checks](PIXELS.md) to investigate where the light was lost.

The [variable-star search](catalogs_variables.py) queries [VSX via VizieR](https://vizier.cfa.harvard.edu/viz-bin/VizieR?-source=B/vsx/vsx)
and both Gaia DR3 and [DR4](https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_variability/ssec_dm_vari_eclipsing_binary.html)
eclipsing binary tables. The [SIMBAD search](catalogs_simbad.py) combines an
exact TIC alias lookup with a sky search. It returns nearby identities, object
types, other names and [paper references](https://simbad.cfa.harvard.edu/simbad/sim-fref).
Check `reference_count_agrees` for incomplete results. A paper that lists a star
in a large survey need not discuss its signal. Both commands cache their queries
and accept `--offline`. Missing files and service errors stop the check.

WASP-46 b (TIC 231663901) matched both the local and VSX periods. TIC 457168745
passed both screens, yet SIMBAD linked it to PG 0342+026 and
[Sahoo et al. (2020)](https://arxiv.org/abs/2006.04126) reported stellar
pulsations. Search the literature using the aliases too. No catalog check can
establish discovery priority or confirm a planet.
