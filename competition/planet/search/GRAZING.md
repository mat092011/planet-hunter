# A repeating dip near TIC 269849102

**A stellar eclipse can reproduce this signal.** The V shape leaves a wide range of possible sizes. An unresolved system can pass the same timing and location tests as a grazing planet.

## Which observations were held back?

[The fourth deep batch](deep4.lock.json) selected a 3.36033-day signal. The combined rank was 2,525 of 4,948. This was an exploratory follow-up of a fixed repeat. An earlier [plan](grazing.lock.json) specifies the independent sectors, timing and aperture.

Seven other visits were requested. Sectors 38 and 62 crossed detector boundaries, leaving five additional visits with 36 measured events. The 2.25-pixel aperture gave 32 positive losses there, averaging 4.89 ± 0.67 electrons per second. It found 89 positive events among 95 across all 13 usable visits. A different [reduction](grazing_fit.py) recovered 95 of 95 in 90,493 usable exposures. The more restrictive independent image analysis retained 83 windows, all positive. These measurements share exposures.

The revised TESS timing is 3.36031241 days, epoch 3162.464736 BTJD. The simple circular fit gives a radius of 8.6 Earth radii at impact parameter 0.885 and a duration of 1.34 hours. The adopted stellar radius, inclination and dilution strongly affect that conversion. A more flexible dark-disk shape can reach a peak of about 18 parts per thousand.

## Independent measurements

We had already seen the G band before [planning the color check](GAIA269.md). With no time adjustment on the [Gaia DR4 data](https://gea.esac.esa.int/archive/), three of 83 usable broad-band observations land in the dip. Losses of about 2.6, 13.6 and 17.1 parts per thousand are compatible with the predicted profile. They correspond to cycles −681, −483 and −439. All three are odd, so Gaia never sampled the other putative eclipse in this test.

Only one passes the stricter G quality cuts. Fitting a scale to the TESS template gave 1.26 ± 0.24 in G, 0.73 ± 1.08 in blue and 1.11 ± 0.44 in red. The red series has two usable samples in the event window. These bands are observations of the same few events. All 36 available epoch velocity measurements failed a validity check. No orbital mass follows.

The independent images favor the catalog star over a neighbor around 14.7 arcseconds away. A [published rotation analysis](https://zenodo.org/records/19917941) lists 7.438 days. Individual [TARS](https://archive.stsci.edu/hlsp/tars) sectors have nearby sinusoidal peaks including 6.7152 days in sector 39. The checked lists did not yield an established matching eclipse timing. The catalogs are incomplete.

## A counterexample

A 0.547 and 0.135 solar-mass binary on an eccentric orbit can present a 17.85 parts-per-thousand dip lasting 1.37 hours. At one conjunction the larger star hides most of the smaller star. At the opposite one the projected disks miss. Its fitted profile and the dark-disk profile differ by less than one unit in weighted squared residuals in each of two reductions. Two comparable eclipses on a 6.72-day orbit are also plausible. These are illustrative fits, without probability weights.

Spectra through several orbital phases and simultaneous optical and infrared light curves would help distinguish these scenarios. The timing alone establishes neither the nature of the companion nor priority.

### Recheck

The research snapshot includes the event records, independent source check in `evidence/pixels/269849102`, and the early and late color comparisons in `lead-review/epochs269849102`. See [the replay guide](README.md) and [the other cases](NORTH.md).
