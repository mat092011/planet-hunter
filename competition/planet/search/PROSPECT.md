# Scout leads a follow-up queue

The first waves A–C ranked stars **after** a recurrence screen. The seven-sector
photometric lead TIC 148273987 in wave B was inspected because the individual
sectors looked interesting, despite both classifiers falling below their
decision thresholds. It does not count as a model-selected discovery.

In a separate exploratory sample, assign follow-up priority **before** retrieving
reserved observations. First sample (prospect1) uses the next 6,600 cool targets
(cool2 output positions 0–6599) and the next 4,500 warmer ones (warm1 positions
23000–27499), disjoint from A–C. Position is file order, which depends on worker
completion. The TICs in the sealed queue define the sample for replay.
Keep the existing detector, screening and catalog exclusions. Use only the
discovery observations and original profile code. Require every measured TIC
to be absent from the supervised TESS roster, including rejected recoveries.

Rank the entire measurable queue by the frozen e3s3217 margin, breaking ties by
ascending TIC. Save the input, score and ranking digests and the ordered top 20
before opening the other sectors. Check **all** queued stars for comparison,
dispatching in model order within each temperature group, with missing features
last. Report fixed-ephemeris repeats in the top 20, top 100 and full measurable
pool for Scout, base, ExtraTrees, signal strength and apparent size. Separately
count independent same-period hits, local refits, misses and missing data using
[the existing definitions](recurrence.py). The fixed check requires three
events, S/N at least four and at least 2.5 after removing the strongest event.
A clock drift across a long gap can hurt this measure. None of these endpoints
imply a planet. Keep and inspect negative results.

Order of operations: triage, cloud_vectors, prospect build, scout_predict,
prospect freeze, commit the lock, cloud_scan recheck using ordered.json,
recurrence and prospect score. Any further cohorts remain separate and keep
the same rules. No fitting on these targets or use of these outcomes for
adapter selection.
