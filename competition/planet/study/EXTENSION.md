# Order sensitivity on development

The first [development comparison](results/development.json) used 160 pairs and the settings in
[the study plan](PLAN.md). These are development results on one Modal H200 with GPT-OSS 20B.

| Adapter | Records | Pairs solved | Pairs solved in both orders |
| --- | ---: | ---: | ---: |
| Original D | 1,600 | 75 | 58 |
| Single | 3,840 | 129 | 108 |
| Paired | 3,840 | 136 | 121 |
| Double | 7,680 | 144 | 127 |

Double changed its answer on 41 of the 320 individual records under reversal. Across its individual
slots, 31 disagreements had a correct ID in one order and a spurious abstention in the other.
Ten had a correct abstention in one order and an unsupported choice in the other. The remaining
disagreement was between two IDs. This warrants a test of order augmentation before freezing weights.

## Additional training

We add three runs at 15,360 records each. Each uses the same seed and single-epoch recipe.
We include all six candidates in a final development comparison. We keep the original ranking
criterion and append the new candidates in the order shown for the final tie breaker.

| Candidate | First half | Second half |
| --- | --- | --- |
| Mirror | Double | Same logs in reverse order |
| Expanded | Double | New logs from the same generator |
| Varied | Double | Same new logs as Expanded, in different language |

We shuffle the halves together before training. Expanded and Varied have the same measured values,
status changes, note order, targets, slot labels and answers. The change in phrasing tests whether
a larger vocabulary helps transfer to unseen decisions. We make no further selection after this
comparison. The original seed supplies the candidate. A repeat at the second seed checks robustness.

## Two views at inference

A separate experiment averages next-token logits from both reading orders before each greedy choice.
The two views share a generated prefix and use the same visible IDs. This costs about twice as much
input processing. We report the pair score and consequences for unsupported estimates for the base
model, the previous adapter and the selected adapter. A reversed input gives the same two views,
so a stability score for this procedure would have little meaning. The main result still uses a
single view.

## First run record

[Selected trainer log lines](results/training.txt) include all logged losses from the three completed
runs at `4ba1b987`. The first development command generated answers, then stopped because the adapter
name `pair` collided with the pair ID field. No scores were saved. The scorer now rejects name
collisions. I renamed the method to `paired`, compared its training file byte for byte with the one
used by Halo and reran all three candidates against the same prompts at `da5821f8`.
