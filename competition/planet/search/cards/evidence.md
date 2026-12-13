# Check a signal from the measurements

**TIC 294671640 · 3.99305744 days · project nickname `nastya_sunnygirl`.** The name is informal. A planet crossing the red dwarf could explain the dip. The binary counterexample below is a pair of hypothetical stars. Neither explanation is established.

## Quick independent checks

Use a local copy of this dataset. Each row gives the directory to enter and the command to run there. Python 3.12 and NumPy suffice. All the commands in this table work offline. The two main folders are independent and self-contained.

| Directory relative to the dataset | Command | What it measures |
| --- | --- | --- |
| [evidence/pixels/294671640](pixels/294671640/README.md) | `python -I -B verify.py --check` | Refit 268 images of the missing light. Check 761 candidate positions, the depth by visit and the localization controls. |
| [evidence/physics/294671640](physics/294671640/README.md) | `python -B verify.py` | Reconstruct the two example profiles and compare them to the measured windows. Run `python -B test_verify.py` for arithmetic checks. |
| [evidence/rotation/294671640](rotation/294671640/README.md) | `python -I -S -B check_tars.py` | Parse 41 TARS product headers and compare their 205 published peaks to the predicted time between dips. |
| [evidence/pixels/269849102](pixels/269849102/BRIEF.md) | `python -B review269.py --check` | Check the source of the 3.36-day dip. |
| [evidence/pixels/258875279](pixels/258875279/GUIDE.md) | `python -B reviewN.py --check` | Check the location and stability of the 4.67-day dip. |
| [evidence/pixels/275578357](pixels/275578357/GUIDE.md) | `python -B reviewN.py --check` | Compare the three phase groups of the 26-day eclipse. |

The calibrated images favor TIC 294671640 over the catalog neighbor 5.47 arcseconds away. A closer blend remains possible. The difference in fit between a dark object and an eclipse of a faint stellar pair changes sign when the pixel weights change. Both results matter.

These packages start with calibrated image differences, measurements or published metadata. They support arithmetic checks on the archived observations. Measuring a different period or starting from raw frames needs the original images. Different extraction methods can select slightly different sets of events from the same exposures.

## From raw images

For a slower, networked check, put this snapshot in `discovery` and use the analysis environment from the competition checkout. Start with a new directory and run

```bash
python -m competition.planet.search.reextract --root discovery --work fresh-frames
```

This requests the original detector pixels from the public TESS image archive. It verifies the recorded inputs and measures 270 usable events from 43 visits. This independent extraction handles the sky differently from the calibrated images above. Two near-edge visits with no complete cutout are excluded. Both methods see a positive average dip in each of the 43 visits. They use many of the same photons.

## Archive contents

The [catalog sources](catalogs/PROVENANCE.md) and [snapshot counts](catalogs/snapshots.json) describe the cross-match, its limitations and the independent private audit. Only the derived counts and references are included here. The full catalog databases and selected raw catalog extracts are excluded. The TARS header packet contains a separate attributed metadata comparison.

The `exterior` folder at the dataset root holds the independent aperture test, detector cutout receipts, event fits, infrared sensitivity tests and supporting summaries. `leads` contains visit lists and selected earlier measurements. `display` holds the numerical inputs to the case viewer. `lead-review` holds derived, keyed ESA Gaia DR4 epoch series and timing comparisons. The catalog DR4 identifiers exceed the exact integer range of many JavaScript readers. Keep their string keys intact.

To replay the Gaia comparison offline from the competition checkout, use the analysis environment and call `competition.planet.search.color_check.evaluate` with the dataset path and TIC 294671640 or 269849102. The source programs under `evidence/gaia` document the byte-range extraction. To retrieve data again, first obtain [the index](https://cdn.gea.esac.esa.int/Gaia/gdr4/Photometry/EpochPhotometry/_data_file_sizes.txt) as `sources/g4-epoch-sizes.txt` and the error coefficients from the URL in `sources/g4-error-renorm.zip.receipt` as `sources/g4-error-renorm.zip`. Use a new directory per target with `gaia_epochs.py --fetch --cache DIR --output DIR/photometry.json` and the source identifiers in the archived photometry file. Run `augment.py --path DIR --fetch` to obtain the colors. Version checks are deliberate.

## Sources

The case studies use [NASA TESS](https://archive.stsci.edu/missions-and-data/tess), [MIT QLP](https://archive.stsci.edu/hlsp/qlp), [TIC](https://archive.stsci.edu/hlsp/tic), [MIT TEV](https://tev.mit.edu/help), the [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/), [TARS](https://doi.org/10.17909/2sff-fn29), and [Gaia](https://www.cosmos.esa.int/web/gaia) data processed by [DPAC](https://www.cosmos.esa.int/web/gaia/dpac/consortium). The rotation comparison includes the survey citation and CC BY 4.0 attribution. Also used were [VISTA Magellanic Clouds survey images at ESO](https://archive.eso.org/), [IRSA NEOWISE](https://irsa.ipac.caltech.edu/Missions/wise.html), [ASAS-SN](https://asas-sn.osu.edu/), [ZTF DR24 at IRSA](https://irsa.ipac.caltech.edu/Missions/ztf.html), and [Doppler beaming coefficients](https://doi.org/10.5281/zenodo.13049419). The geographic outline in the viewer uses public-domain [Natural Earth 1:110m land](https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/). Each source retains its own terms.

There is no claim of novelty, validated planet probability, measured planet mass or independent scientific confirmation.
