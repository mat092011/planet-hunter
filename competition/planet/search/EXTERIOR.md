# Following the dimming away from its original address

Three selected multi-year repeats have localized folds with little
evidence of a second dip at half phase. Selection was exploratory,
after looking at the original search, main check, extra visits,
aperture dependence, source maps and available catalogs. All three
are uncertain.

* TIC 279573816, combined model rank 52. The difference image points
  about 25 arcseconds away. Follow the fainter TIC 279573822. The
  original target's radius cannot be used to size this object.
* TIC 294671640, combined rank 68. The position is poorly constrained
  with other sources within six arcseconds. The extra-visit check
  is weak. Keep the original center.
* TIC 352303345, combined rank 1691. The duration is long for the
  original star. Follow TIC 421372404 near the offset maximum. There
  are only two additional visits in the coverage metadata.

The [fixed clocks and visits](exterior.lock.json) come from the joint
light curve fits before any new extraction. Keep the epoch, period,
duration and center unchanged. Use all additional sectors from the
coverage lookup except those already assigned to discovery, test or
extra in this experiment. A camera may miss an edge. Log failures.
Use the same SPOC full-frame 11 × 11 cutout extraction,
2.25 pixel aperture, event and difference-image method as
`pixels_cube.evaluate` and `pixels_stack.combine_pixels`. Report
the number of visits and events, mean loss corrected for between-visit
scatter, signed recurrence, location and flags. These measurements
can establish persistence in other observations even if a different
source is responsible. They do not measure a planet radius, and there
is no calibrated probability for a planet or a false alarm.

Any changes to the period or template, narrow-aperture deblending,
subsets or off-phase diagnostics after this test are follow-up only.
