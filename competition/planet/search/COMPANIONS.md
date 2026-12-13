# Looking for additional signals around TESS targets

A separate experiment looks for a **different period** in stellar systems already
flagged by another search. The earlier field surveys exclude such systems. We keep
the samples and all counts separate. A match to a rotating star, stellar binary,
another TOI or an existing signal is not a new planet.

1. Take the captured ExoFOP list with at least one CP, KP or PC row in a system.
   Exclude all targets in the 1,900-star Scout study. Require at least four
   sectors through 98, T < 13.8, R < 1.6 solar, plus usable position and transit
   information. Mask every tabulated positive period using its epoch and length.
   For an isolated non-periodic event, exclude its neighborhood only. The latest
   sectors are reserved, using up to three or about one quarter of the visits.
   On long runs use at most ten discovery sectors evenly spaced in visit index.
   Other observations remain unused. No optimization on the reserved light curves.
2. First run positive controls on multi-planet hosts. Remove one of their known
   short-period planets from the mask, preferring strongest catalog S/N, then
   count the number of unmasked periods recovered in the top five within 1%.
   Keep the reference period outside the detector. Exclude these stars from
   the new companion search. Controls probe sensitivity on detectable examples.
3. For each host, use public SPOC two-minute light curves if available, else MIT
   QLP, with the same preference regardless of candidate strength. Search the
   residuals over 0.45–18 days using [box least squares](https://docs.astropy.org/en/stable/timeseries/bls.html),
   refining strong peaks at native cadence. Match half, double and related periods
   as potential harmonics. No arithmetic commensurability proves a false alarm.
   Record inversion controls (brightenings) separately from dimmings.
4. Save ranks from the unchanged Scout, base and trees, and physical quality
   criteria. Use anonymous profile measurements for the model. Recheck predictions
   at fixed times on reserved sectors. Report counts and misses even if the
   evidence is inconclusive. Consider alternative phases, catalog matches, nearby
   stars and pixel motion before interpreting any signal as a possible companion.
   Ranking outputs have no calibrated probabilistic meaning on these residuals.

The [TESS Prime Mission TOI catalog paper](https://doi.org/10.3847/1538-4365/abefe1)
describes the iterative search and masking idea. Masked samples can remove a second
transit close in time to the first, particularly in resonant systems. This is a
limited search. Timing variations, crowding and data gaps can all cause misses.

## Frozen measurements for the reserved data

The control search returned all 77 systems. We recovered the hidden period at
rank one in 58 and in the first five in 63. Keep all residual peaks in the new
sample that pass the existing triage, have profiles and positive dips in two
sectors, and do not match a masked harmonic. The unit of ranking is a peak.
More than one peak per system is allowed. Freeze the four main orders (Scout,
base, trees and S/N) before fetching the reserved observations. Report the first
20, first 100 and all peaks at their exact frozen period, epoch and duration.

The primary repeat measure requires at least three events, S/N ≥ 4, and
S/N ≥ 2.5 after dropping the strongest event. Also report an exploratory
measure with two or more events, S/N ≥ 3 and depth 0.35 to 2.5 times the
discovery depth. Report unmeasurable cases as misses. Inspect uncorrected
aperture flux and brightening controls as separate diagnostics.
