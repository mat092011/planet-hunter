# Can an order check prevent unsupported estimates?

This test follows the 20 hand-authored pairs in the earlier report. Those
examples suggested a problem with unfamiliar phrasing. They will contribute
no observations to this comparison. The four models, their training data,
the selection rule and the first report stay fixed.

## Data

Two separate Codex authors will each write 30 new fictional log pairs, North
and South. They have the same task and schema and no access to the other
author's work, past examples, fitted models or results. They may share model
biases. No independent human adjudication is implied.

Each pair changes the prose of one note while holding its numbers and all
other notes fixed. Only one of four decisions changes. The other three stay
supported. Each author supplies five switches to or from abstention for each
of host, period, depth and velocity. Each also supplies ten replacements of
one valid choice with another. North assigns those 3, 2, 3 and 2 times to the
four groups respectively. South assigns them 2, 3, 2 and 3 times. This gives
15 changes per group across the 60 pairs. Of 240 possible estimates, 30
masses and 20 radii should be unsupported and 190 quantities recoverable.

Render numbers with the original measurement function, with no numerical
claims to check on the authored cases. Keep the written note order. Assign
distinct letters with Python's Random seeded by the string
"planet:independent:" followed by the target name, sampling from uppercase
ASCII letters. Then draw randrange(2) to choose which twin appears first.
Keep these letters when reversing both notes and their menus.

Run a separate control of 120 new pairs from the original survey generator
with test seed 583079. It shares the survey vocabulary and assumptions.
Never pool this control with the authored records.

Before any new prediction, audit both sets against all training and
selection data, prior surveys and the previous 20 pairs. Verify prompt,
target and note text separation and reject repeated measurement sets.
Inspect task clarity, units, paired decisions and answer keys without
model outputs. Correct input defects before scoring, record corrections
and commit all 60 pairs, control seed, checksums and scoring code before
running inference. Do not select or remove examples by performance.

## Methods

The primary comparison uses the selected Varied adapter with and without
an agreement requirement. Report the same methods for unmodified GPT-OSS,
the earlier D adapter and the independent repeat of Varied. Resolve all
adapters through the existing pinned snapshot and hashes. Use the same
four-token greedy menu, no new training and no new demonstrations.

1. For the ordinary answer decode once in original order.
2. Independently decode the reversed log. For each slot keep the original ID
   if both answers match and abstain otherwise. This agreement check requires
   two passes. It cannot resolve a mistake shared by both orders.
3. As a secondary comparison, average the two orders' logits at each step
   with a shared generated prefix, as in the earlier challenge.

Use batches of eight prompts, or four logs with both orders when averaging.
Also score the existing target and status rule and an always-abstain baseline.
Use the same estimator for all methods. It needs host, period and velocity for
mass, and host and depth for radius.

## Outcomes

Count estimates returned despite missing evidence (U), exact recoveries (R)
including the propagated uncertainty, wrong estimates on supported cases,
and withheld supported estimates. Report mass and radius separately and
together, coverage and exact pairs with all eight decisions right. Include
each author and the two types of changes separately. Record disagreements
between orders. No claim-flag comparison is planned in this extension.

The primary tradeoff on all 60 authored pairs is U avoided minus R lost by
requiring agreement. Positive values mean fewer errors at equal cost for an
unsupported estimate and a missed or wrong supported estimate. Both U and R
can only stay fixed or fall under this rule. Report both component changes
even if the net score improves. Also give R lost per U avoided if the latter
is positive. The relative cost of these errors depends on the application.

For changes in U, R, the net tradeoff and complete pairs, resample matched
pairs with replacement within each author, 30 from each, 10,000 times using
seed 823771. Report central 95% percentile intervals in counts. Apply the
same procedure separately to the control as one stratum of 120 pairs.
These intervals describe sensitivity to the sampled pairs, conditional on
these authors or this generator. No further method selection or tuning
uses either result.
