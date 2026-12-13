# Can training teach a model to follow a decision in another note?

All four new fits solved more independently written pairs than Varied.
Each also solved fewer pairs on the survey. The deciding sentence's
location had a smaller effect. Putting it in a different group solved
four more pairs at one seed and two fewer at the other. The mean advantage
was one pair out of 64. The paired 95% interval runs from a loss of four
pairs to a gain of six.

This is a follow-up to the [main comparison](../README.md) and
[reading order check](../extension/README.md). The selected model is still Varied.
All results below use new tests. The main score remains 306 of 360 survey pairs.

## The first case

Lumen-001 has two transit depths. The field desk gives 0.367% and the camera
desk gives 3,412 parts per million. A note about the host star gives
authority to the desk that signed the log. The velocity notes name that desk.

All the numbers stay fixed when the signature changes. The field desk signed A.
The camera desk signed B. The calculator should change the planet radius from
5.36 ± 0.16 to 5.17 ± 0.15 Earth radii. Its mass should stay fixed.

All four new adapters chose the same depth in A. Three then withheld
the depth in B. Only Same at seed 14557 switched to the other measurement.
The four models agreed on the remaining three choices in both versions.

## How the test works

We followed the [registered plan](PLAN.md). Four Codex sessions each wrote
16 pairs without seeing the training examples or earlier results. Each log
has two candidates for each of four measurements. These are the stellar
parameters, orbital period, transit depth and velocity amplitude. A sentence
in a different group settles a dispute. A change of authority or condition
switches the winner in 32 pairs. In the other 32, the
revision changes whether there is a unique answer. A dash means withhold.

We trained four adapters from the same GPT-OSS-20B weights in Halo. Half of
each training file repeats 7,680 conversations from Varied. In the other
half we moved a ruling between notes. **Same** puts it in the affected
group. **Other** puts it in a different group. The observations, words in
each prompt, labels and training order match. We fit both versions at seeds
8219 and 14557. Both have 153,600 tokens in the loss. Total token counts
differ by 64 in about six million. Comparisons with Varied also change the
examples and total length.

Every model gets the same menus of records. It must choose an ID or a dash
for each group. A pair counts only if all eight choices are right. The original
order sets the score. For the stricter test the same pair must also pass
with the notes and menus reversed. We scored the unmodified model before
attaching an adapter. We then activated one adapter at a time. The keyword
rule checks names and rejects a fixed list of negative phrases.

## What changed on 64 independently written pairs?

Same averaged 28.5 pairs across the two fits. Other averaged 29.5. Varied
and its repeat averaged 10. We compare the same 64 systems under both
training seeds.

| Selector | Pairs | Both orders | Exact / 216 | Missed | Wrong | Unsupported / 40 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Base | 0 | 0 | 47 | 128 | 41 | 22 |
| D | 1 | 0 | 99 | 105 | 12 | 14 |
| Varied | 12 | 4 | 141 | 68 | 7 | 10 |
| Varied repeat | 8 | 2 | 123 | 81 | 12 | 10 |
| Same 8219 | 24 | 10 | 163 | 46 | 7 | 14 |
| Other 8219 | 28 | 12 | 185 | 23 | 8 | 14 |
| Same 14557 | 33 | 19 | 179 | 32 | 5 | 9 |
| Other 14557 | 31 | 19 | 164 | 45 | 7 | 4 |
| Keyword | 0 | 0 | 0 | 215 | 1 | 1 |
| Abstain | 0 | 0 | 0 | 216 | 0 | 0 |

The 128 logs support 216 numerical estimates. Exact means the selected
observations recover the reference value and its uncertainty. Missed means
the model withheld a supported value. Wrong means it returned a different
value or uncertainty. The other 40 estimates lack support. Returning any
number there counts as unsupported.

At seed 8219, Other recovered 185 estimates against 141 for Varied.
It also returned 14 unsupported values against 10. At seed 14557 the
counts went the other way for unsupported returns, with 4 for Other
and 10 for Varied.

### Matched results

Each row splits the 64 pairs by which methods solved them.
The reference in each row is Same or Varied.

| Comparison | Seed | Only Other | Only reference | Both or neither |
| --- | ---: | ---: | ---: | ---: |
| Other vs Same | 8219 | 9 | 5 | 50 |
| Other vs Same | 14557 | 9 | 11 | 44 |
| Other vs Varied | 8219 | 21 | 5 | 38 |
| Other vs Varied | 14557 | 26 | 3 | 35 |

The main comparison gives Other minus Same in percentage points. The first
row is the registered primary result. Positive values favor Other. Both
tables below use one decimal place. The [full scores](results/scores.json)
preserve the unrounded differences.

| Test | 8219 | 14557 | Mean | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Independent notes | +6.3 | −3.1 | +1.6 | −6.3 to +9.4 |
| Same group in test | −7.8 | 0.0 | −3.9 | −7.4 to 0.0 |
| Other group in test | −2.3 | +1.6 | −0.4 | −4.7 to +4.3 |
| Survey | −3.3 | +4.2 | +0.4 | −2.5 to +3.8 |
| Change across placements | +5.5 | +1.6 | +3.5 | −1.2 to +8.2 |

The next table compares Other against Varied, using its repeat for seed
14557. This comparison also changes the amount of practice with two
plausible candidates.

| Test | 8219 | 14557 | Mean | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Independent notes | +25.0 | +35.9 | +30.5 | +18.8 to +41.4 |
| Same group in test | +64.1 | +68.8 | +66.4 | +59.4 to +73.4 |
| Other group in test | +70.3 | +69.5 | +69.9 | +62.9 to +76.6 |
| Survey | −13.3 | −9.2 | −11.3 | −17.1 to −6.3 |
| Change across placements | +6.3 | +0.8 | +3.5 | −4.7 to +11.7 |

Intervals use 10,000 paired resamples of complete systems. We kept both
seeds together and preserved 16 pairs per author in every draw. On the
synthetic tests we kept both placements of each system together. The
intervals describe variation over the sampled systems at fixed weights.
They cannot capture uncertainty from additional authors or training runs.

## Did the models follow the decision?

We specified this [separate diagnostic](DIAGNOSTIC.md) after checking the keys
and before inference. Both disputed counts pairs with both answers right
in the group that changes. Other six requires all six other answers. A solved pair
must pass both tests. Repeated answer counts an unchanged ID or dash in the
disputed group. Unrelated change counts pairs with a different choice in
any other group. These two failure counts can overlap.

| Selector | Both disputed | Other six | All eight | Repeated answer | Unrelated change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base | 1 | 9 | 0 | 55 | 14 |
| D | 1 | 39 | 1 | 52 | 14 |
| Varied | 13 | 52 | 12 | 37 | 5 |
| Varied repeat | 8 | 47 | 8 | 43 | 6 |
| Same 8219 | 30 | 50 | 24 | 23 | 11 |
| Other 8219 | 29 | 59 | 28 | 20 | 5 |
| Same 14557 | 41 | 52 | 33 | 15 | 9 |
| Other 14557 | 34 | 54 | 31 | 20 | 7 |
| Keyword | 0 | 0 | 0 | 64 | 1 |
| Abstain | 0 | 0 | 0 | 64 | 0 |

Same followed the dispute more often at both seeds. It got both changed
answers right in 30 and 41 pairs. Other managed 29 and 34. On the six
choices outside the dispute, Other led 59 to 50 at the first seed and
54 to 52 at the second. In the first fit, only one of the 29 disputes
that Other resolved lost credit to an error elsewhere. Same lost six
of 30.

Each column below counts complete pairs out of 16. These comparisons are
descriptive. The four authors are independent sessions of the same model
and can share biases.

| Selector | Lumen | Mica | Opal | Vale |
| --- | ---: | ---: | ---: | ---: |
| Base | 0 | 0 | 0 | 0 |
| D | 0 | 1 | 0 | 0 |
| Varied | 5 | 3 | 2 | 2 |
| Varied repeat | 2 | 2 | 1 | 3 |
| Same 8219 | 7 | 7 | 8 | 2 |
| Other 8219 | 8 | 6 | 9 | 5 |
| Same 14557 | 11 | 8 | 10 | 4 |
| Other 14557 | 7 | 8 | 8 | 8 |
| Keyword | 0 | 0 | 0 | 0 |
| Abstain | 0 | 0 | 0 | 0 |

| Selector | Condition | Authority | Conflict | Unavailable |
| --- | ---: | ---: | ---: | ---: |
| Base | 0 | 0 | 0 | 0 |
| D | 0 | 0 | 0 | 1 |
| Varied | 2 | 0 | 7 | 3 |
| Varied repeat | 1 | 0 | 5 | 2 |
| Same 8219 | 8 | 8 | 4 | 4 |
| Other 8219 | 7 | 8 | 8 | 5 |
| Same 14557 | 9 | 8 | 7 | 9 |
| Other 14557 | 7 | 5 | 8 | 11 |
| Keyword | 0 | 0 | 0 | 0 |
| Abstain | 0 | 0 | 0 | 0 |

Both Varied fits scored zero out of 16 on changes of authority.
The four new fits solved between five and eight. For changes of
condition they solved seven to nine, against one or two for Varied.
On conflicts, Same at seed 8219 fell to four from seven for Varied.

## What happened on the controls?

The first two columns show the same 128 generated systems with a different
placement of the deciding sentence. Vocabulary differs from training.
The third uses a new draw from the original survey generator. Each cell
counts complete pairs.

| Selector | Own group / 128 | Other group / 128 | Survey / 120 |
| --- | ---: | ---: | ---: |
| Base | 1 | 0 | 1 |
| D | 6 | 6 | 45 |
| Varied | 29 | 24 | 108 |
| Varied repeat | 32 | 30 | 104 |
| Same 8219 | 121 | 117 | 96 |
| Other 8219 | 111 | 114 | 92 |
| Same 14557 | 120 | 117 | 88 |
| Other 14557 | 120 | 119 | 93 |
| Keyword | 0 | 0 | 3 |
| Abstain | 0 | 0 | 0 |

The final row in each matched comparison table gives the change in the
training effect when we move the ruling in the test log from its own group
to another group. A positive change means that moving the ruling in the
test favors Other relative to the reference.

Both placements did well on generated cases with unfamiliar wording.
That advantage did not extend to the original survey task. Other solved
16 fewer survey pairs at the first seed and 11 fewer at the second than
Varied. Its average loss was 11.25 percentage points. Unsupported returns
went from 4 to 19 and from 10 to 13. Same also lost survey pairs at both
seeds. The original decision to keep Varied stands.

## Limits and record

A different group can be close on the page. In 39 of 64 authored pairs the
edited note is adjacent to a candidate it governs. In 126 of 192 unchanged
groups the first listed choice is correct. The four-token decoder limits
what we can conclude about unconstrained reasoning. All the disputes are
fictional. No professional observer reviewed them. This comparison does
not measure accuracy on actual observing logs.

- The [initial checks](PREFLIGHT.md), [key review](DATA.md) and
  [data checks](QUALITY.md) cover training, overlap and key reconstruction.
- [Inputs](inputs.json), [fit records](fits.json) and
  [fixed snapshots](lock.json) identify the exact comparison.
- [All replies](results/answers.jsonl), [scores and intervals](results/scores.json),
  [diagnostic counts](results/diagnostic.json) and the [run record](results/run.txt)
  cover all eight models. The replies preserve both orders. The diagnostic
  uses the original order.
- [Reproduction instructions](RUN.md) cover the model run and CPU replay.
  Modal provided one H200 at a time. Hugging Face hosts the
  [adapters](https://huggingface.co/mat092011/planet-hunter-evidence/tree/c52a48d5630aebe8cec6dc16add3841ada9e9a4e/distance)
  and [data](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/6d4e39ae4722ad7e4d606ab83bfd6473f8d17b53/distance).
