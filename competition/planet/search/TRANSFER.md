# Can training on simulations discriminate real transits?

A ranking that is nearly perfect on simulated signals may be exploiting
an unrealistic noise or dilution model. The real search lacks labels.
To measure this gap, apply the already frozen injection adapter to
stars with earlier public classifications in the Scout roster.
There is no training or selection of a new checkpoint.

The pre-existing classifications are known to the research team.
This is a retrospective test of transfer, independent of the fit for
this adapter. It is not a blind discovery exercise. Exclude any star
within 120 arcseconds of the 6,000 training and 2,000 validation stars
for the injection screen. Require a recorded stellar radius between
0.1 and 2.5 solar radii and at least two catalogued QLP visits. Search at
most the latest eight visits, with no supplied period, status or
modification of the measurements. Use the same one-peak choice,
feature extraction, token margin and trees as in the injection study.

Report the fraction of all 1,900 original targets retained, the fraction
with usable measurements and how often the selected period is within
one percent of the catalog period. Only those period matches have an
applicable classification. Report the classification metrics on this
subset and separately in the 0.38–1.40 solar radius range used in the
simulations. Compare the fixed adapter, untuned model, trees and signal
strength using AUROC, average precision and the number of confirmed or
known planets among the first 20 and 100. Break ties by ascending TIC.
Use the same binary labels as Scout. Some real planets and eclipses are
excluded by the detection and quality cuts. Counting only the matched
signals overstates end-to-end sensitivity. The error tables accompany
the conditional scores for this reason.

The archive contains many larger, stronger signals than the small
injections. Even favorable results would not calibrate planet probabilities
for unreviewed detections. No thresholds for the real search will be fitted
to these results.

## Selection and transfer results

The simulation test used 1,000 planted planetary systems, 500 diluted
eclipsing systems and 500 nominally quiet controls. The detector yielded
894, 408 and 338 eligible profiles respectively. It recovered 701 planted
planet periods and 114 of the eclipsing periods. Only a planet period match
counts as a positive in the simulation. The rank comparison is conditional
on reaching those 1,640 profiles.

Of 1,900 real archive cases we excluded 359 with a single visit and 270
under the radius cut. Of the 1,271 retained, 15 had insufficient coverage.
The detector proposed a signal for 588 of 658 positives and 565 of 613
negatives. It matched 551 and 500 periods respectively. The full archive
evaluation therefore contains 1,051 profiles. The narrower radius range
contains 583, including 368 positives.

| Test | Method | AUROC | Average precision | Correct among 20 | Correct among 100 |
| --- | --- | ---: | ---: | ---: | ---: |
| Simulated | Filter | .985 | .974 | 20 | 100 |
| Simulated | Base | .697 | .618 | 20 | 79 |
| Simulated | Trees | .987 | .982 | 20 | 100 |
| Simulated | Strength | .860 | .817 | 20 | 98 |
| Archive | Filter | .796 | .800 | 19 | 90 |
| Archive | Base | .603 | .609 | 16 | 69 |
| Archive | Trees | .807 | .829 | 20 | 94 |
| Archive | Strength | .711 | .763 | 20 | 93 |
| Narrow | Filter | .791 | .849 | 20 | 87 |
| Narrow | Base | .598 | .704 | 17 | 73 |
| Narrow | Trees | .818 | .885 | 19 | 95 |
| Narrow | Strength | .671 | .796 | 20 | 88 |

Filter improved markedly on the untuned model. Its near-perfect performance
on simulations did not persist on the archive. Trees gave higher average
precision on each evaluation. The [real visit test](TRANSIT_SCREEN.md)
measures a different outcome without using catalog labels for ranking.
