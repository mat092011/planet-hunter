# Small stars across TESS observing seasons

The model's first pick in the companion search turned out to be a real,
previously listed periodic signal. A deeper search prioritizes faint dwarfs,
where missing small planets is plausible. This is a new application of the
already frozen models. Keep all earlier results, including the misses.

## Sample

Use the full 120,000 CTL cool-star first pass to get the telescope headers.
Exclude previously shortlisted stars across these batches, the catalog and
literature exclusions, and all prior trained or scored leads. Include stars
with TESS magnitude above 13.5, radius between 0.1 and 0.65 solar, and at
least five reported visits. Prefer high expected sensitivity to small transits
and areas away from the Galactic plane. Also form a separately identified brighter
comparison list. Prior viewing of short discovery windows is part of the selection.
Many earlier short-window peaks failed the original selection. No test score
from a previous benchmark can be revised using these light curves.

Reserve around 30 percent of visits spaced through the historical epochs for
a strict repeat test. Never place previously processed visits in this reserve.
Use at most 14 evenly distributed discovery visits and up to eight reserved.
Keep any others available for later verification. Hold the list and the
magnitude cut fixed during each batch. Discovery workers receive no held flux.
Because long-baseline sampling can create period aliases, publish the timestamps,
signal and all follow-up evidence for selected leads.

## Detection and test

Search periodic dimmings over 0.45–16 days. In each sector use relative flux,
a local baseline, robust noise estimates and finite errors. Detect shallow dips in
many seasons by adding phase-binned weighted fluxes across the full span.
Use both signs and multiple widths. Record the brightest competing peak.
Refine the best period candidates using Astropy box least squares on unbinned data.
Measure each event against adjacent samples. Test known systems and injected
examples first. Disclose harmonic recoveries, missed injections and false alarms.

Controls use the 72 multi-candidate systems with a reference from the earlier
control list inside this period range. This time use QLP alone, without any
masking. Also use a random 144 of the faint stars (seed 27061) for a separate
injection test. Omit these from the new search. Inject one trapezoid per star
in the archived, already aperture-reduced data before our baseline removal.
Use 1, 1.5 and 2 Earth radii equally often, random log periods from 0.6 to 10 d,
uniform phase, 80 percent of the approximate central duration and a 15 percent
ingress fraction. Compare first place and the first six periods within 1 percent.
Show a stricter 0.1 percent check and the unmodified-light control at the same
periods. This tests searches on noisy real light curves. It omits dilution
uncertainty and signal loss in stages earlier than the public flux products.

Keep the physics screen permissive enough for a noisy, faint star, but require a
measured dip in at least two discovery sectors. For the main queue use the same
anonymous vector, the same Scout and the separate repeat model. Compare with
the unmodified GPT-OSS-20B and a signal-strength queue. Seal the rankings
before looking at the reserved samples. The main measure is fixed recurrence
(three events, S/N ≥ 4, S/N ≥ 2.5 after removing the strongest). Also count
those with consistent depth in the 0.35–2.5 interval and support in raw flux.
A rank describes priority for inspection. Dimming can come from instrument
effects or stellar systems, with or without a planet.

The search tests an extremely large number of clocks. A nominal depth error
ignores this trials factor. Before reporting leads, check prior work at period
and harmonic level, nearby sources, the position of missing light, other
phases, possible blends, rotation and the influence of single visits. Name any
unavailable tests. Discovery or validation would require stronger independent
evidence than consistency with a transit model.

## Frozen inspection order

Per star retain the peak with the highest finite `triage.priority` among those
with a complete vector and positive depth in two or more discovery visits. Break
ties by the original BLS order. Within each consecutive batch, compare the two
trained models, their respective untuned prompts and tree classifiers, the
discovery S/N feature and the arithmetic mean of the two tuned ranks. Break
ties by TIC. Use all requested stars in that queue as the denominator, record
missing checks, and show first 20, first 100 and overall totals. No change to
epochs, periods or durations in these tests. The stricter flag requires the
fixed repeat, the depth ratio above and at least three measured events with
combined S/N ≥ 3 in SAP. SAP and alternative apertures use the same exposures.
Secondary peaks and later refits may inform inspection only.

After the original small-planet injections, run two supplementary sensitivity
checks with the detector unchanged. Double the injected radius on the same
144 faint stars with the same clocks. Apply the original injection recipe
and seed to a random 144 comparison stars with magnitude ≤ 13.5, using only
discovery visits. No injected data enter the search or the model rankings.
In addition to the predeclared period metrics, check phase at the median
exposure time, using the nearest fitted event, to help identify accidental matches.
