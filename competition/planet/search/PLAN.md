# Which signal deserves another observation?

Private extension to Planet Hunter, started from the unchanged V2 submission at d3a21530.
Team lead: @mat092011. The 360-pair experiment stays frozen. This supplementary experiment
uses its selected GPT-OSS adapter, with no fitting on observational data.

## Two demonstrations

Recover a periodic dip in Kepler-6 and in Kepler-1658 without giving the detector any catalog
period. Use the latter to test what happens when later spectroscopy changes the interpretation.
The demonstrations are public examples selected with knowledge of the answers. Keep them out
of the comparison. Distinguish the observed photometry, our reconstructed notes and published
conclusions. The model selects records. It does not interpret spectra.

## Historical comparison

Use one target per star from the Kepler cumulative KOI list, balanced between positives
also in the NASA Planetary Systems table and false positives. Select 40 of each with periods
0.8–10 days and depths 500–30,000 ppm, observed in Q5 and Q12. Require revised stellar radii
from DR24 to DR25 and balance broad depth bins within class. The data collector can see
the sample labels. The detector, menu writer and reader cannot. The sample is enriched
for short, deep events. Its precision does not apply to a random field. Q5 establishes
a period and depth. Q12 checks their recurrence. Compare stellar fits from DR24 and DR25.
Keep all cases, including no detections, and report missing data.

Before joining to the labels, commit the detection and ranking code and save a hash of the
predictions. Compare signal strength, explicit rules, the original text heuristic, GPT-OSS
and the selected adapter with the same numerical tests. Report exact relative period
recovery within 1% on positives and separately count half/double aliases. Primary ranking
measure is confirmed systems in the first ten. Report the top ten as counts and fractions of
all positives. Also report full-list average precision, false-positive examples, evidence
choice accuracy and unsupported estimates. A method that supplies fewer than ten eligible
candidates cannot fill open places with rejected candidates. Break ties by anonymous ID.
Report any losses. Do not select thresholds on the 80 outcomes. No claim of independent
planet confirmation or model discovery from the archive comparison.

## Prospective search

Separately examine real TESS time series, beginning with recently released sectors.
Search for repeatable dips over a short-period range. Retain the target list, detection
settings, input file names and failed downloads. This is exploratory. For each lead,
designate other sectors before checking the prediction. Record any period refinement,
alternative harmonics and timing adjustments separately from a fixed-ephemeris check.
Compare corrected and raw aperture flux, test for alternating or secondary eclipses,
check spatial origin and nearby stars where data allow. Inspect folded and individual
events. Review positive controls and false alarms. Check for known targets and already
reported signals, including nearby contaminants. Record the catalogs, their coverage
and any missing checks. A catalog miss means only that a search found no match.

Rank follow-up priority, never assign an uncalibrated planet probability. Use the same
base and adapter on observation notes and report disagreements. Missing radial velocities
leave the RV mass unavailable. Withhold planetary properties when the source or physical
interpretation is unresolved. An unlisted dip is a lead. Confirmation and priority require
additional observations and independent review. No external reports are authorized.
