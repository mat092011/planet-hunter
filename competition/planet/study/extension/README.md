# Is a second reading worth it?

Requiring the selected adapter to agree under both note orders prevented one unsupported
estimate and cost ten correct ones. We observed the same tradeoff on 60 newly authored
pairs and separately on a fresh synthetic control. The ordinary decoder remains the primary
method. We keep the original [7 of 20 field result](../README.md) separate.

## A new set of observing notes

Two Codex authors each supplied 30 pairs. The [plan](PLAN.md) was fixed at `84338103`
before the investigator read their logs. We locked the [data and scoring code](LOCK.md)
at `5e0c2283` before inference. All four models stayed fixed. The same [H200 job](results/run.txt)
scored the two authors and the control. Every call saw one log without its answer or the
other version.

A correct pair requires all eight choices to match. A quantity counts as correct only when
the calculator gets both the reference value and its uncertainty. Among quantities that had
enough evidence, the final two columns distinguish an incorrect estimate from a missing one.

| Method | Pairs of 60 | Unsupported of 50 | Correct of 190 | Wrong | Withheld |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base, once | 2 | 13 | 48 | 27 | 115 |
| Earlier D, once | 37 | 9 | 166 | 1 | 23 |
| Varied, once | 56 | 1 | 187 | 0 | 3 |
| Varied, reversed | 49 | 3 | 177 | 3 | 10 |
| Varied, agreement | 52 | 0 | 177 | 0 | 13 |
| Varied, average | 53 | 1 | 182 | 0 | 8 |
| Repeat, once | 50 | 1 | 178 | 1 | 11 |
| Repeat, agreement | 48 | 0 | 172 | 0 | 18 |
| Keyword rule | 2 | 2 | 31 | 2 | 157 |
| Withhold all | 0 | 0 | 0 | 0 | 190 |

On these 60 pairs, reading once recovered 89 of 90 supported masses and 98 of 100 supported
radii. It also supplied one unsupported mass. Agreement prevented that error but withheld
five correct masses and five correct radii. It reduced coverage from 188 to 177 estimates
out of 240. The two orders differed in 16 of 480 evidence choices across 14 logs.

After scoring, we checked how the two field sets differed. All 60 changed groups in this
study had at least two candidates. In 96 of the 180 unchanged groups there was only one
candidate. Only six edits appeared in a different group from the changed choice.
The first field challenge used two candidates in every group and tested conditional
decisions, competing rulings and ambiguous attribution. The authors also differ in style.
We cannot isolate the cause of the gap or combine these scores into an estimate of
performance on actual observing logs.

### Which evidence was lost?

| Group | Pairs once | Pairs with agreement | Unsupported prevented | Correct estimates lost |
| --- | ---: | ---: | ---: | ---: |
| North, 30 pairs | 29 | 29 | 1 | 1 |
| South, 30 pairs | 27 | 23 | 0 | 9 |
| Change to or from abstention, 40 pairs | 37 | 37 | 1 | 3 |
| Replacement, 20 pairs | 19 | 15 | 0 | 7 |

The two authors and the two types of edit give different views of the same 60 pairs.
All 80 quantities in the replacement group were supported. Requiring agreement could only
withhold an estimate there. The ordinary decoder got 78 right and withheld the other two.

The replay opens the only unsupported estimate this check prevented and shows all
other records through its filter. These are the first examples of each effect in file order.

- **North-029 B.** The stellar note says the chair deferred approval of Ren's period.
  In original order Varied accepted that period and the calculator returned
  23.90 ± 2.36 Earth masses. The reversed reading withheld it. Agreement dropped the
  unsupported mass and preserved the radius.
- **North-020 B.** The two orders selected different transit depths, W and L. The first
  was correct. Withholding both lost a supported estimate of 9.37 ± 0.26 Earth radii.

## How to weigh the two errors

At equal cost, the first reading made four errors on the 240 quantities. Agreement made
thirteen. Giving the unsupported estimate a cost of ten missed correct estimates makes the
methods tie. Only one case sets this threshold. A zero count of unsupported estimates
does not establish that the check can prevent such mistakes in general.

The [registered comparison](PLAN.md) used 10,000 matched resamples, holding the number of
pairs per author fixed. These are counts, with a central 95% resampling interval in brackets.
For the net, positive counts favor agreement. The complete-pair comparison gained one pair,
lost five and tied on the other 54.

| Change with agreement | Both authors | Survey control |
| --- | ---: | ---: |
| Unsupported prevented | 1 [0, 3] | 1 [0, 3] |
| Correct estimates lost | 10 [3, 17] | 10 [3, 20] |
| Net errors avoided at equal cost | −9 [−17, −2] | −9 [−19, −1] |
| Change in complete pairs | −4 [−9, 0] | −5 [−10, 0] |

## Separate survey control

We drew the control from the original survey generator at seed 583079, with
the same design and test vocabulary. Agreement still returned three unsupported
estimates. The secondary method that averages scores solved 110 pairs on this draw,
but it solved fewer of the newly authored pairs than reading once.

| Method | Pairs of 120 | Unsupported of 218 | Correct of 262 | Wrong | Withheld |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base, once | 0 | 52 | 41 | 37 | 184 |
| Earlier D, once | 31 | 38 | 171 | 4 | 87 |
| Varied, once | 109 | 4 | 249 | 0 | 13 |
| Varied, reversed | 108 | 6 | 250 | 0 | 12 |
| Varied, agreement | 104 | 3 | 239 | 0 | 23 |
| Varied, average | 110 | 3 | 251 | 0 | 11 |
| Repeat, once | 102 | 7 | 243 | 2 | 17 |
| Repeat, agreement | 96 | 1 | 234 | 0 | 28 |
| Keyword rule | 4 | 34 | 95 | 0 | 167 |
| Withhold all | 0 | 0 | 0 | 0 | 262 |

## Reproduce the comparison

The [input audit and commands](LOCK.md) explain the frozen snapshots. [Full results](results/scores.json)
include both quantities, each author, each type of change and all decoding methods.
The [logged choices](results/answers.jsonl) let reviewers recalculate every score without
a GPU. The [run guide](../RUN.md) also explains how to build the interactive comparison.

```bash
python -m competition.planet.study.extension.evaluate --replay competition/planet/study/extension/results
```
