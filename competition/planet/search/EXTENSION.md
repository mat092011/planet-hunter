# Looking for signals with both repeatability and a transit profile

Two different questions worked best on their own tests. The Forecast adapter
predicts whether a dimming recurs. The Filter adapter distinguishes simulated
planet transits from blended eclipses and quiet stars. A repeating eclipse
alone is easy to prioritize. Can we get more useful targets if we ask both
questions before checking whether the dimming holds up?

## Protocol

Retain previous results, including the 3.993-day lead. This field is for a
new search. Take the pre-existing CTL cool-dwarf list with a QLP product
between sectors 80 and 98 and at least five listed sectors in total. Remove
every TIC in the previous 120,000 cool and 240,000 warm selections, the
two-minute and recent imaging selections, model fitting, comparison and
control sets, and the original exclusion lists. Sky neighbors can remain.
Rank by the CTL priority with a preference for longer coverage. Stop at
72,000 stars or the end of the eligible list, whichever comes first.
Use consecutive published batches. Keep any fainter sample limitations.
Use the first successfully loaded header for the radius and retain
0.1–0.75 solar radii and 7–15.2 TESS magnitude. Do not fetch any reserved
sectors in discovery. Use the same QLP recovery and aperture features as
the injection screen. No retraining.

Use one eligible proposal per star as before. Rank the original 40 inputs by
Forecast and its controls and the 52 inputs by Filter and its controls. Use the
product of the two integer ranks, smaller first, to prioritize combined
inspections. Ties use ascending TIC. Use the same combination for the two
untuned prompts and the two ExtraTrees models. Report each component,
the combination and signal strength. Freeze all scores before directly
testing the historical reserve with the same fixed and SAP-supported rules.
Count missing visits. Report first 20, first 100 and total for each batch.
Secondary analysis checks the fraction of these repeaters that survive
catalog, sky-position and shape checks. None of these are labeled planets.
No estimate of a discovery probability from these counts.

Preserve a separate leader board for each batch. Later inspection can
change the follow-up order, never the numerical predictions or the
original outcomes. Check catalog matches and sky displacements even when
a model picked a signal first.

## What happened

The extension requested 72,000 targets. Of these, 71,723 reached the period
search and 44,914 produced an eligible profile. We measured three or more
events in the reserved light curves for 39,527 profiles. The fixed rule
retained 1,315 signals. Of those, 1,306 also passed the aperture check.
Missing coverage still consumes a review slot.

Each cell after the counts gives **fixed timing recoveries in the first
20 / first 100**, separately per batch. The links preserve all the original
scores and data hashes. The combined column uses the product of ranks. This
differs from [the earlier cool-star study](DEEP.md), which used the average
of the Forecast and Scout ranks.

| Batch | Ranked | Usable | Fixed | Supported | Forecast | Filter | Combined | Strength |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [1](more1.lock.json) | 6,755 | 6,564 | 103 | 102 | 20 / 52 | 8 / 16 | 16 / 37 | 17 / 37 |
| [2](more2.lock.json) | 6,077 | 5,501 | 142 | 140 | 17 / 60 | 14 / 27 | 17 / 51 | 14 / 45 |
| [3](more3.lock.json) | 5,797 | 5,073 | 151 | 151 | 19 / 67 | 13 / 26 | 16 / 48 | 17 / 52 |
| [4](more4.lock.json) | 5,628 | 4,840 | 182 | 179 | 16 / 62 | 11 / 25 | 19 / 49 | 19 / 58 |
| [5](more5.lock.json) | 5,433 | 4,675 | 190 | 189 | 15 / 67 | 18 / 38 | 19 / 59 | 18 / 63 |
| [6](more6.lock.json) | 5,278 | 4,459 | 176 | 174 | 15 / 62 | 18 / 37 | 18 / 54 | 17 / 69 |
| [7](more7.lock.json) | 5,067 | 4,289 | 191 | 191 | 16 / 55 | 10 / 31 | 14 / 52 | 17 / 66 |
| [8](more8.lock.json) | 4,879 | 4,126 | 180 | 180 | 19 / 61 | 11 / 27 | 17 / 51 | 19 / 58 |

| Batch | Base Forecast | Base Filter | Base combined | Trees Forecast | Trees Filter | Trees combined |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 / 5 | 2 / 2 | 2 / 4 | 18 / 58 | 16 / 33 | 18 / 55 |
| 2 | 2 / 5 | 0 / 3 | 1 / 5 | 17 / 54 | 16 / 50 | 18 / 62 |
| 3 | 1 / 1 | 2 / 7 | 2 / 4 | 20 / 66 | 16 / 51 | 19 / 65 |
| 4 | 2 / 4 | 2 / 9 | 4 / 12 | 18 / 60 | 16 / 54 | 19 / 64 |
| 5 | 0 / 6 | 2 / 8 | 2 / 8 | 16 / 63 | 18 / 61 | 18 / 70 |
| 6 | 0 / 7 | 1 / 8 | 0 / 9 | 17 / 61 | 17 / 52 | 18 / 69 |
| 7 | 0 / 3 | 0 / 7 | 0 / 4 | 14 / 53 | 13 / 57 | 13 / 62 |
| 8 | 0 / 3 | 2 / 7 | 0 / 2 | 19 / 64 | 14 / 51 | 17 / 62 |

## Do the rankings help?

The first two columns of results below refer to 20 reviews per batch. The
others use 100. The last column also excludes any of the seven initial
[follow-up warnings](AUDIT.md). That column is exploratory and depends on
the chosen cuts.

| Ranker | Slots | Fixed | Slots | Usable | Fixed | Supported | Supported, no warning |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Forecast | 160 | 137 | 800 | 796 | 486 | 481 | 11 |
| Forecast base | 160 | 6 | 800 | 684 | 34 | 34 | 0 |
| Forecast trees | 160 | 139 | 800 | 800 | 479 | 474 | 7 |
| Filter | 160 | 103 | 800 | 761 | 227 | 227 | 20 |
| Filter base | 160 | 11 | 800 | 687 | 51 | 51 | 1 |
| Filter trees | 160 | 126 | 800 | 792 | 409 | 409 | 26 |
| Combined | 160 | 136 | 800 | 789 | 401 | 399 | 23 |
| Combined base | 160 | 11 | 800 | 674 | 48 | 48 | 1 |
| Combined trees | 160 | 140 | 800 | 798 | 509 | 508 | 23 |
| Signal strength | 160 | 138 | 800 | 729 | 448 | 444 | 8 |

Forecast gained 452 fixed repeats over its base. The trained combination
lost 85 relative to Forecast. Its larger count in the final column suggests
a different composition. The most effective method for raw recurrence here
was the combination of tree rankings. We have no measure of planet yield.

For a sensitivity check, [resample](ledger.py) eight paired batches with
replacement 20,000 times at seed 74621. The middle 95% of the Forecast
differences spanned +422 to +482 vs base, −14 to +25 vs Forecast trees,
+60 to +111 vs the trained combination and −14 to +87 vs strength.
The eight batches have different selection priorities and can share
observing fields. The ranges describe variation across these batches.

Among the 1,315 repeats, 547 had an offset, 702 an inconclusive position
and 66 a consistent position. The initial registries and MIT threshold
list returned a matching period or alias for 227 signals. Shorter-period
warnings affected 598, longer-period warnings 55. After all seven checks,
74 supported signals had no listed warning. Some are blends or eclipses
when examined closely. See [the northern follow-up](NORTH.md).
