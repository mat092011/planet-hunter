# Planet Hunter follow-up

When two reductions give different answers, can the model use a decision written in a different record?
The original survey put most decisions beside their measurements. This experiment separates them in half
of the cases. All observations are synthetic. We can test evidence use under controlled changes here.
We cannot measure accuracy on real planets.

## Training and selection

We start each adapter from the same OpenAI GPT-OSS 20B revision as [the original run](../README.md).
We retain its Halo recipe, including a single epoch, attention LoRA, a peak learning rate of 0.00004,
and a batch of 16 examples per update. Each training row is a separate conversation. The loss covers
the assistant turn. No model sees the other version of the log during inference.

| Candidate | Training records | Construction |
| --- | ---: | --- |
| Single | 3,840 | One version from each of 3,840 logs |
| Pair | 3,840 | Both versions from 1,920 logs |
| Double | 7,680 | Both versions from all 3,840 logs |

The first two runs compare equal counts of training records. Pair sees fewer distinct systems, so
the comparison also measures the cost of reduced diversity. Double tests the effect of showing
both versions while retaining all systems. We shuffle training rows. The primary training seed is 8219.

We score each candidate on 160 development pairs from seed 3803. A stable success requires all four IDs
to be correct in both versions, then correct again with the notes and menu entries in reverse order.
We choose the candidate with the most stable successes. Ties go to fewer unsupported estimates
in the original order, then more correct pairs in that order, then fewer training rows, then list order.
We record any additional development experiments and their reasons before running them.
We lock the winner by file digest before drawing the test sets. We repeat its training with seed 14557
on the same training records to check sensitivity to initialization and data order.

## Confirmation

We compare the unmodified model, the original adapter D, the selected adapter and the training repeat
on identical records. We keep the original prompt, four-token constrained decoder, measurement
calculator and scoring rules. A fixed rule based on the original vocabulary remains a diagnostic.
We use greedy decoding in batches of eight on one H200. Neither the rule nor a model reads a claim,
answer, scenario name or pair ID.

The main outcome is the fraction of complete pairs with all eight evidence choices correct in the
original order. We score three draws of 120 pairs from seeds 18731, 25609 and 34963. Each draw
contains twelve pairs of each kind. Five kinds test status changes in the record itself. Five use
cross-references, including replacement by ID and by a named reduction. Each pair changes one choice.
The test survey has its own catalogue, wording, layout and random streams. Each contrast with the
selected adapter uses a paired bootstrap over whole pairs. The intervals describe variation across
these fictional logs at fixed weights.

Secondary outcomes cover stability under reversal, replacement accuracy, incorrect numeric claims
when support is missing, recovery of available estimates, and agreement on both claim flags.
We keep separately written transfer cases and unrelated questions outside the main score.
No test or general question enters model selection. We report regressions alongside gains.
