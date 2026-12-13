# nastya_sunnygirl

**Project nickname for a 3.993-day dimming near TIC 294671640.** The nickname has no official astronomical status. We use the catalog identifier and period for scientific cross-checks.

**Hypothesis.** A planet roughly 2.7 times Earth's radius crossing a red dwarf could explain the light curve. A faint eclipsing binary along the same line of sight can reproduce it too. We have no mass measurement or planet confirmation.

The source is at approximately RA 70.63383°, Dec −69.80227°. It corresponds to Gaia source 4655020799648691328 and [TIC 294671640](https://exofop.ipac.caltech.edu/tess/target.php?id=294671640). A second catalog star sits 5.47 arcseconds away. A TESS pixel covers about 21 arcseconds.

## How this signal reached the shortlist

A numerical period search measured the signal. Two post-trained GPT-OSS-20B adapters helped prioritize it for inspection. Scout scores resemblance to historically vetted signals. Forecast estimates whether a later measurement will recover the timing. Neither model received a star name, catalog disposition, or a proposed planet interpretation.

The [cool-star batch](deep2.lock.json) had 9,000 targets. Of 6,132 eligible profiles, 66 met the fixed repeat rule. This case was among those 66. The two models gave it the 68th best average rank. Selection for deeper imaging also used measured recurrence, apparent position, shape, and catalog checks. This case was selected after seeing those outcomes.

| Sort key, lower is better | Scout | Forecast |
| --- | ---: | ---: |
| Original GPT-OSS | 2,573 | 2,687 |
| Trained GPT-OSS | 283 | 440 |
| ExtraTrees | 5,868 | 81 |

Signal strength alone placed it 816th. This is one example. The model comparison must include all stars.

## Which evidence was new?

1. The initial signal reappeared in [the first reserve](DEEP.md). The fit across the available survey measurements gave a 3.993046-day period, a 1.67-hour duration, and a 2,925 ± 306 ppm dip. The fitted ingress reached the lower bound. The shape here is approximate.
2. Before opening any further images, we recorded [the times, visits and source](exterior.lock.json) and [aperture test](EXTERIOR.md). We requested 23 additional sectors, obtained 21 full cutouts and measured 92 events in 20 sectors under the initial masks. The 2.25-pixel aperture found 61 positive events and a mean dip of 2,189 ± 598 parts per million (ppm) of blended light. This is the original additional-visit result.
3. Everything below reuses those TESS exposures or adds less sensitive checks from other surveys. Alternative methods are useful robustness checks. Counting them as new independent detections would overstate the evidence.

## What survives a different reduction?

We extracted all 43 available 11 × 11 pixel time series from the [MAST](https://archive.stsci.edu/missions-and-data/tess) full-frame products. The methods have different apertures, normalization, quality cuts and minimum baseline requirements.

| Measurement at the saved timing | Earlier visits | Additional visits | All |
| --- | ---: | ---: | ---: |
| Detector response fit, target loss in ppm | 3,028 ± 158 | 3,013 ± 195 | 3,022 ± 123 |
| Positive events with that fit | 139/147 | 112/121 | 251/268 |
| Positive events with sky-canceling weights | 141/147 | 111/123 | 252/270 |

The first method compares the expected image of a dimming star with the observed change on the detector. It favors the target over the known neighbor, with the strongest response about half an arcsecond west of the target. Neighboring pixels and fitted sky positions are correlated. The location does not resolve stars closer to the target.

The [second extraction](precise.py) learned linear pixel weights from the background outside both possible eclipse windows. Of 282,243 usable exposures, the local fit uses 20,563 samples. All 43 sectors lost light on average at the original times. The loss of 1.317 ± 0.064 electrons per second stays at 1.300 when we omit the deepest event. Odd and even events give 1.297 ± 0.122 and 1.337 ± 0.089. Half an orbit later the loss is 0.051 ± 0.062. None of the 273 usable time shifts was as deep. These controls overlap, reuse a selected period and follow a large search. They do not measure a false-alarm probability.

A circular dark-object fit after these checks [refined the clock](ground294.lock.json). Epoch 3676.115633 BTJD, period 3.993057444 days, total duration 1.79 hours. BTJD means BJD in TDB minus 2,457,000. The middle 95% of [384 conditional resamples](clock294.py) span 3.9930502–3.9930678 days and 2.55–2.93 Earth radii. Using a different stellar radius moves the fit to about 3.1 Earth radii. These ranges depend on host, dilution, orbit and extraction.

We also [omitted each observing season in turn](ARRIVAL.md) and predicted the dip from the other three. All four season averages arrived within five minutes of prediction. The difference in timing between odd and even events was 0.25 minutes, with a resampled interval of −3.40 to +3.80 minutes. A repeating stellar eclipse could pass both checks.

## Can eclipsing stars do this?

Yes. Consider two hypothetical stars of 0.55 and 0.085 solar masses together supplying 7.11% of the observed light. Their eclipse can remove 3,491 ppm and the other eclipse just 190 ppm. At the second eclipse the measured loss is 134 ± 110 ppm for that template. Zero and 190 ppm both fit within the uncertainty. The main event profiles of that pair and a dark object differ most during ingress and egress. Their difference in weighted fit score was about 1.8 compared with about six units of scatter in the shifted-time test. No such pair was identified. A numerical counterexample shows why a planet declaration would be premature.

[Infrared images](contrast294.py) from VISTA resolve the known neighbor. When a simulated source had 2.4% of the central star's Ks light, the main contrast test recovered 48/48 directions at 1.7″ and 7/48 at 1.4″. [Using reference stars](field294.py) improved recovery to 48/48 at 1.2″ and 15/48 at 1.0″. These trials share the same frames. Infrared contrast cannot be applied directly to TESS light. A closer source remains possible. None of the inspected VISTA images caught a transit.

We looked closer with [Gaia DR4 detector scans](GAIA.md). The target's peak response ranked below 19 of 64 comparison stars. All six known pairs in the same patch stood out, but two gave misleading positions. Simulated stars as bright as one example eclipsing pair usually left a detectable excess at the tested separations of 0.10″ to 0.45″. Closer alignments, fainter stars and pairs outside this grid remain open. The Gaia scan during one predicted dip showed no clear shift along its single measured direction.

Independent [NEOWISE and optical measurements](ground294.py) were too noisy. The [Gaia velocities](rv294.py) have low signal and large outliers. [Photometric Doppler modulation](BEAM.md) for a possible alternating stellar eclipse was also inconclusive.

## Is this already known?

No matching period was found in the records examined, including nearby sources, the combined survey registry, and a snapshot of 2,550,252 [MIT TESS event records](https://tev.mit.edu/help). The [two delivered signals at this TIC](https://tev.mit.edu/api/delivered-signals/?tic_id=294671640&page_size=80) have different periods. We also checked the [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/) and the [Eumemic release](https://doi.org/10.5281/zenodo.24033273). Coverage and alias matching are incomplete, particularly for faint stars and signals attributed to nearby apertures. This is a candidate for follow-up. Neither priority nor a new planet has been established.

A further [TARS](https://doi.org/10.17909/2sff-fn29) rotation check examined 205 reported peaks in 41 sectors. The nearest to the trial period was 3.9730902 days in sector 6, about 28.75 minutes per cycle away. Two other peaks lay within 1% of half the trial period. These are secondary sinusoidal peaks with no individual times of minimum in the headers. We cannot establish matching transit times from them. Variability and crowding are reasons to continue checking the signal.

## A test that could change the conclusion

The next predicted event centers are 16 December 2026 at 08:56 UTC, 20 December at 08:46 UTC, and 24 December at 08:36 UTC. These are geocentric estimates. The resampled timing varies by roughly five minutes assuming a constant period. The viewer exports exact times, events and both model profiles.

Measure the target and the 5.47″ neighbor separately, ideally in two colors, with baseline on both sides of the event. An eclipse on the neighbor or a pronounced difference in depth between colors would undermine a simple planet interpretation. A repeat on the primary in both colors would justify high-resolution imaging and spectroscopy. It would still leave other false positives to test.

The [visibility calculator](visibility.py) covers 46 dates through 14 June 2027. On 16 December, for example, near 27.1° S, 109.35° W on Rapa Nui, the 07:11–10:41 UTC interval keeps the star above 33° and the Sun below −18°. The map samples every 15 minutes. A comparison with site-specific [Astropy AltAz](https://docs.astropy.org/en/stable/api/astropy.coordinates.AltAz.html) calculations at four locations on three dates agreed to 0.001° for the star and 0.004° for the Sun. These are geometric planning estimates. No telescope time is arranged.

The viewer combines geocentric [terrestrial directions](https://docs.astropy.org/en/stable/api/astropy.coordinates.ITRS.html) with the local vertical. It ignores terrain and refraction. Its coastlines use the public-domain [Natural Earth 1:110m land polygons, version 4.0.0](https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/). Example observatory coordinates come from [Las Cumbres](https://lco.global/education/activities/preparing-an-observation-request-on-lco/) and [Canterbury](https://www.canterbury.ac.nz/research/infrastructure/field-stations/mt-john-observatory/research-at-the-observatory).
