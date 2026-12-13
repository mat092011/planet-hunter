# Planet Hunter

White Circle Halo Competition · Team lead: @mat092011 · Track `ft-gpt-oss` · Branch `planet-v2`

[Interactive writeup](https://huggingface.co/spaces/mat092011/planet-hunter-evidence) ·
[Adapters](https://huggingface.co/mat092011/planet-hunter-evidence/tree/9315b7a5b0e3ca31d5be738cb9d1efc4b8e548be) ·
[Data](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/08452927d7112e8b2d22bceda5c751c90c4dfea6) ·
[Run the experiment](RUN.md)

An observatory replaces a velocity fit. The transit still tells us how large the planet is.
Can a model find the new velocity measurement without losing the evidence for the radius?

The [first experiment](../README.md) exposed a weakness. Its adapter missed all four pairs about
replacements in a small set of independently written cases. Here we trained on logs that split the
decision from the measurement. On a new survey with 72 replacement pairs, the earlier adapter
solved 2. The selected model solved 61. This comparison uses the same new examples for both models.

## What counts as a success

A pair shows the same observing log twice. Names, numerical measurements and candidate IDs stay
fixed. A change to the wording alters which measurement qualifies in exactly one of four groups.
Every method gets one version at a time. A selector that ignores the edit must fail at least one
version. To pass the pair the model must make eight correct choices, including abstentions.

The model sees the target, notes and menus for a stellar fit, orbital period, transit depth and
radial velocity semi-amplitude. It returns one ID per group or a dash if no unique current
measurement qualifies. The prompt omits catalogue claims, labels, scenario names and pair IDs.
A [fixed calculator](../physics.py) retrieves typed values from the chosen records, estimates
mass and radius, propagates uncertainties and checks the hidden claims. The calculator supplies
the arithmetic for every method.

## What happened on the held-out survey

We compared GPT-OSS 20B before attaching an adapter, the earlier adapter D, our selected adapter
Varied, and a fresh training run of Varied. A simple rule matches the target name and drops
records containing one of several negative phrases from the earlier experiment.
The models used Halo's GPT-OSS final-answer template, one H200, BF16, batches of eight and
greedy decoding restricted to four menu choices.

| Survey result | Base | Earlier D | Varied | Repeat | Rule |
| --- | ---: | ---: | ---: | ---: | ---: |
| Correct pairs of 360 | 2 | 117 | 306 | 289 | 13 |
| Correct pairs in both orders of 360 | 0 | 65 | 280 | 257 | 13 |
| Correct records of 720 | 35 | 351 | 631 | 603 | 103 |
| Both claim flags correct of 720 | 198 | 429 | 652 | 630 | 236 |
| Unsupported estimates of 682, lower is better | 192 | 118 | 29 | 47 | 131 |
| Exact estimates of 758 supported values | 150 | 498 | 708 | 696 | 246 |

The [confirmation report](results/confirmation.json) contains every measurement by draw and by
scenario, plus the hashes for all six prediction files. The [training repeat log](results/repeat.txt)
records the independent fit at seed 14557 on the same examples. The main weights use seed 8219.

| Draw | Pairs | Base | Earlier D | Varied | Repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| 18731 | 120 | 1 | 38 | 99 | 92 |
| 25609 | 120 | 0 | 37 | 106 | 98 |
| 34963 | 120 | 1 | 42 | 101 | 99 |

Varied solved 85.0% of the survey pairs. It gained 304 pairs and lost none against the base.
Against D it gained 194 and lost 5. We resampled whole pairs 4,000 times at fixed weights.
The paired 95% interval for the gain over the base runs from 80.6 to 88.1 percentage points.
Against D the interval runs from 47.2 to 58.1 points. These intervals describe variation among
fictional logs. The repeat solved 80.3%, showing that a different training seed matters.

### What drove the gain?

| Where the ruling appears | Pairs | Base | Earlier D | Varied | Repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| Beside the number | 180 | 2 | 105 | 153 | 147 |
| In another note | 180 | 0 | 12 | 153 | 142 |

The largest difference came when the ruling appeared elsewhere. For replacements by ID,
Varied solved 29 of 36 pairs and D solved none. For replacements by source the counts were
32 and 2. The hardest survey category for Varied was withdrawal, with 25 of 36 pairs correct.
The new training set changed the amount of data and the mix of decisions. This comparison
cannot isolate a single cause of the improvement.

### Two records to inspect

Open the replay and search the pair selector for these targets. They are the first corrected
replacement and the first regression in survey order.

- **Meru-413955**, pair 6. The velocity note tells the reader which stellar fit to use.
  When the observer changes the ruling from Y to J, the expected radius changes from
  2.99 to 3.86 Earth radii. The mass changes from 12.72 to 14.60 Earth masses.
  Varied follows the ruling in both versions. D misses Y in the first.
- **Meru-178831**, pair 121. The stellar fit becomes usable in record B. Varied accepts
  the fit but drops the velocity measurement Q, losing a supported mass estimate.
  D keeps the velocity measurement and recovers the mass.

### Did it keep the measurements it could use?

Among 327 supported masses, Varied recovered 300 and withheld 27. Among 431 supported radii,
it recovered 408 and withheld 23. Recovery requires exact agreement with the calculator,
including the uncertainty and claim flag. On supported quantities the remaining errors all
came from abstaining. On unsupported quantities Varied still gave numbers for 18 of 393 masses
and 11 of 289 radii. It also missed 26 of 391 inconsistent claims and raised 18 false alarms.
A matching flag alone can conceal a wrong evidence choice.

## How we chose the model

The [plan](PLAN.md) fixed the selection rule before training. Each eligible candidate trained
from the same GPT-OSS revision. On every development pair we reversed the notes and the order
of the menu entries while keeping the ID letters fixed. We counted a stable success only if
all eight answers stayed correct in both orders. We used the original order for the primary test.

| Training inputs | Records | Development pairs of 160 | Both orders of 160 |
| --- | ---: | ---: | ---: |
| Single | 3,840 | 129 | 108 |
| Paired | 3,840 | 136 | 121 |
| Double | 7,680 | 144 | 127 |
| Mirror | 15,360 | 150 | 144 |
| Expanded | 15,360 | 154 | 145 |
| Varied | 15,360 | 156 | 154 |

Single saw one version of each log. Paired saw both versions for half as many systems.
Double saw both versions of every system. It changed answers on 41 of 320 development
records under reversal. We recorded an [extension](EXTENSION.md) before training three
additional adapters at the same larger data volume. Mirror added the same records in reverse.
Expanded added new logs. Varied kept Expanded's measurements, ordering and labels but rephrased
the second half. That change improved the development count for both orders from 145 to 154
at one training seed.

We [locked Varied by digest](LOCK.md) before generating any test draw or collecting the archive
measurements. The main study uses a fresh catalogue, different phrasing, layout and random streams.
The ten decision types still recur across splits. The [split audit](results/audit.json) found
no shared prompt, named target, full note text or complete set of measurements across splits.
Two systems in different splits shared at most one individual measurement. We matched the
[dataset files](results/dataset-checksums.txt) to the corresponding Halo inputs.

## Other checks

### How much carries beyond the generator?

A separate Codex session wrote [20 pairs](transfer.py) outside the training generator. Each pair
has eight candidate notes. The notes test conditional decisions, competing rulings, replacements,
ambiguous attribution and source mapping, with one pair per measurement group and problem type.
The labels and edits were fixed before scoring. The [challenge report](results/challenges.json)
keeps these cases separate from the main survey.

| Field pairs solved, four per row | Base | Earlier D | Varied |
| --- | ---: | ---: | ---: |
| Conditional decision | 0 | 0 | 0 |
| Competing rulings | 0 | 2 | 2 |
| Replacement | 0 | 2 | 3 |
| Ambiguous attribution | 0 | 3 | 0 |
| Source mapping | 0 | 0 | 2 |

D and Varied each solved 7 of 20. Varied gained 3 and lost 3. It recovered 52 of 70 supported
quantities, compared with D's 46, but returned numbers for 5 of the 10 unsupported quantities
against D's 1. Both models failed all four conditional decisions. The large improvement on
templated logs did not transfer to complete pairs in this small challenge.

### Would reading twice prevent unsupported estimates?

After those failures, we [registered a separate check](extension/PLAN.md) on 60 additional
fictional pairs from two new authors, with all weights fixed. The base solved 2, D solved
37 and Varied solved 56. Most unchanged groups had only one candidate, whereas the first
20 pairs had two candidates in every group. The two sets measure different challenges.

Requiring Varied to agree under reversal blocked its one unsupported estimate on the new
set but withheld ten correct estimates. Seven losses came from replacement pairs with
complete evidence. See [the full tradeoff](extension/README.md), including the original
reading order, the two-order average and a separate control of 120 new survey pairs.

### Does order matter?

Reversing the notes also reversed each menu while preserving the ID letters. Varied changed
its choices in 117 of 720 individual records. It solved 304 reversed pairs, compared with 306
as filed. Only 280 were correct both ways.

A separate [two-order test](EXTENSION.md) averaged the next-token scores of both views before
each choice, keeping a single shared prefix. It used twice as many inputs. The base solved 4
pairs, D solved 133, and Varied solved 325 of 360. Varied made 14 unsupported estimates in this
setting, down from 29 with one order. The main result still uses a single pass in the original order.

### How much depends on the token restriction?

We allowed free generation on the first 40 pairs of each draw. The prompt still listed all
the candidates. A valid reply has four IDs from the correct groups. On these same 120 pairs,
the restricted decoder gave 1 success for the base, 40 for D and 103 for Varied. Free generation
gave 0, 40 and 103. The base returned 127 invalid replies out of 240 individual records.
Both adapters returned valid IDs on all 240. Matching aggregate scores do not imply identical
individual answers.

### What else changed?

We checked [unrelated questions](results/general.json) after model selection. Every model used
the same final-answer template and greedy decoding. We allowed up to 32 generated tokens on
the survey and ARC questions and 16 on the separate synthetic control. For ARC we kept option
labels, including numeric labels, and their original order. A valid answer was one offered label
with optional terminal period. We ignored case and surrounding whitespace. Invalid answers count
as errors.

| Check | Base | Earlier D | Varied |
| --- | ---: | ---: | ---: |
| Short tasks, exact answers of 100 | 91 | 94 | 98 |
| ARC-Challenge validation, correct labels of 299 | 250 | 260 | 262 |
| Invalid ARC responses of 299 | 0 | 0 | 1 |

Relative to the base, Varied gained 22 ARC answers and lost 10.
The [additional formatting check](OPTION.md) repeated all strict counts exactly. Accepting an
exact copy of a rendered answer line changed [no score](results/echo.json).
On short tasks Varied gained 7 answers and lost none. These probes cannot exclude broader
regressions or prior exposure to the public questions. We retained aggregate counts only.

### Do the selectors follow simulated reviews on archived measurements?

In a separate mock review we used the numeric inputs of all 80 qualifying archive rows.
Every target received a pseudonym and a distractor from another host. One fictional version
approved all four records. The other withheld exactly one. The base solved 0 pairs, D solved 41
and Varied solved 79. Of 100 quantities missing after a hold, the models returned 30, 13 and 0
unsupported estimates respectively. Some held entries affect two quantities. This test has
simpler choices than the survey and repeats four review patterns. All statuses were invented.
The comparison says nothing about extracting measurements or judging real publications.

## What the archive comparison means

We also checked the calculator against a [query of the NASA Exoplanet Archive](ARCHIVE.md).
For 80 planets around 72 hosts, the median absolute differences relative to the published
values were 0.222% in mass and 0.253% in radius. The largest differences were 67.9% and 62.8%.
The source papers help explain why two measurements with the same units can answer different
questions. A fixed equation and a published analysis can also use different evidence.
These checks used the published inputs directly, with no model selection of measurements.

## Limitations

The main corpus is synthetic. A rule with access to every template could solve it.
This experiment compares short, direct answers. The unmodified model might do better with
a different prompt or more reasoning time. We supply the measurement types and numerical
values. We do not fit raw light curves or infer reliable planetary properties from papers.
The independent field set also uses the same answer format.

The calculator assumes a nearly massless planet, a circular orbit seen edge-on, a uniformly
bright star and no dilution. It propagates independent errors to first order. A claim is
inconsistent when the difference exceeds three combined standard deviations. This threshold
is a study convention. The catalogue comparison cannot calibrate those uncertainties.

## Platforms used

Modal CPU jobs prepared the data, checked split boundaries and tested the calculator. Modal ran each training and evaluation job on one H200 to keep the hardware fixed. The six candidates and one training repeat used 1,994 trainer seconds in total. This excludes the four earlier attempts, evaluation, setup and package checks. The H200 runs scored 160 development pairs, 360 test pairs, 20 field pairs and 80 simulated catalogue reviews.

Hugging Face hosts the base model, our synthetic dataset, three adapters and the static
replay. Codex (GPT-6) wrote the experiment code, reviewed labels and authored the additional
field cases in a separate session. The competition team has one participant, @mat092011.

## Third-party materials

- [OpenAI GPT-OSS 20B](https://huggingface.co/openai/gpt-oss-20b/tree/6cee5e81ee83917806bbde320786a8fb61efebee) supplies the frozen checkpoint.
- [White Circle Halo 1.3.1](https://github.com/whitecircle/halo/tree/f46dfdbb0bd1217101ed308fd449485d0602d01e) supplies SFT, loading and the GPT-OSS template.
- [Archive equations](https://exoplanetarchive.ipac.caltech.edu/docs/poet_calculations.html), [IAU nominal radii and mass parameters](https://doi.org/10.3847/0004-6256/152/2/41) and [NIST guidance](https://physics.nist.gov/cuu/Uncertainty/combination.html) inform the [calculator](../physics.py).
- [AllenAI ARC-Challenge validation](https://huggingface.co/datasets/allenai/ai2_arc/tree/210d026faf9955653af8916fad021475a3f00453) supplied separate science questions under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- The California Institute of Technology operates the [NASA Exoplanet Archive](https://doi.org/10.26133/NEA12) for NASA under the Exoplanet Exploration Program. See [Christiansen et al. (2025)](https://doi.org/10.3847/PSJ/ade3c2) and the [references for each planet](results/sources.json).
