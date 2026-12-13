# What repeated in the telescope data?

[Project home](README.md) · [Interactive study](https://mat092011-planet-hunter-search.static.hf.space/study.html) · [Measurement files](competition/planet/search/results/)

## A clock near TIC 294671640

The initial search found a dip every 3.993046 days. Before inspecting additional images, we recorded [when and where to look](competition/planet/search/exterior.lock.json). The first check measured 92 events in 20 more sectors. At 61 of those times the star appeared dimmer than the local baseline. The average dip in that aperture was 2,189 ± 598 parts per million.

A second analysis used different pixel weights across all 43 available sectors. It measured a drop at **252 of 270** usable events. The average drop was positive in every sector. These reductions reuse images, so their counts cannot be added together. The refined period under a circular transit fit was 3.993057 days. In a separate check, we left out one season at a time. The mean dip in each omitted season fell within five minutes of its prediction.

**What could cause it?** A planet crossing the target would have an estimated radius near 2.7 Earth radii under one set of stellar assumptions. An unresolved eclipsing binary could produce a similar curve. The observations establish neither a planet mass nor a discovery.

[Candidate measurements](competition/planet/search/CANDIDATE.md) · [Season predictions](competition/planet/search/ARRIVAL.md) · [Catalog coverage](competition/planet/search/CATALOGS.md)

## How close could a second star hide?

![Gaia scan directions and simulated comparison for the field near TIC 294671640](screenshots/companion.png)

*Response map based on ESA/Gaia/DPAC data. [Credits and reuse](SOURCES.md).*

The target showed no distinct companion in 53 usable Gaia scans. Nineteen of 64 comparison stars produced peaks at least as high. In 96 challenging simulations, a companion with one tenth the primary’s light stood out every time, but the analysis located it within 0.060 arcseconds only 78 times. A closer or fainter source may still escape detection.

The next useful observation would separate the light of nearby sources during a predicted dip. Another timing match alone would leave the eclipse explanation open.

[Gaia methods and controls](competition/planet/search/GAIA.md) · [Simulated companions](competition/planet/search/results/scan_stress.json)

## What did fine-tuning buy?

![Interactive review of fixed-time repeat counts for eight batches of TESS targets](screenshots/rankings.png)

**Ten initial batches.** Each method picked 100 profiles per batch from 25,345 distinct TESS identifiers. The first scoring rule allowed a new period search in later observations. Forecast recovered 364 repeats, the base model 46 and ExtraTrees 356. Requiring the originally predicted timing changed the comparison to 222, 22 and 239. The scoring rule changed which ranking came first.

**Eight later batches.** Among 800 selections per method, Forecast recovered 486 fixed repeats versus 479 for the matching tree model. Resampling whole batches gave a 95% range from 14 fewer to 25 more for Forecast. Combining two tree rankings recovered 509. The evidence supports improvement over the base language model and leaves the comparison with trees open.

**Survey scale.** Across 22 survey batches, 98,209 of 107,561 profiles had enough follow-up data. Of these, 2,164 met the fixed-repeat rule. These include eclipses and other variable sources. The batches overlap with analyses above, so the totals must be interpreted separately.

[First ten batches](competition/planet/search/SURVEYS.md) · [Later eight](competition/planet/search/EXTENSION.md) · [Repeat audit](competition/planet/search/AUDIT.md)

## Does the model follow revised evidence?

In a separate experiment, an observing log revises which measurements should count. The reader chooses the records, and a fixed calculator handles the physics. Both versions of each pair must be correct. The selected reader solved 306 of 360 synthetic pairs. A second training seed produced 289. On the 20 harder field pairs, both the selected and previous readers solved seven.

On 257 pairs of constructed TESS notes, the reader solved 252 and the base model solved 16. A program following the supplied rules solved all 257. These notes test instruction following under controlled conditions. Performance on free-form notes written by astronomers remains unknown.

[Training and evaluation](competition/planet/study/RUN.md) · [Results](competition/planet/study/results/) · [TESS note controls](competition/planet/search/FIELD_READER.md)
