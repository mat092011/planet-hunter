# Does the location of a ruling matter during training?

On the [first field test](../README.md), neither adapter solved a conditional pair.
In the [next test](../extension/README.md), only six of 60 interventions moved
information across groups. Most unchanged groups had a single candidate. These
observations motivate a new comparison with two candidates in every group and a
decision that requires linking several notes. No case from those tests enters
training, model selection or this comparison.

## Hypothesis and controls

We ask whether placing a decisive sentence in a different measurement group
during training helps a selector resolve new disputes between two plausible
measurements. The competing training arm places the same sentence next to a
candidate in the affected group. We fix the experiment before fitting either
arm or reading the independent test logs. We will report all four new fits,
including failures or regressions. The selected Varied adapter and the announced
primary result stay fixed. These fits are a diagnostic experiment.

Use the same pinned GPT-OSS base and Halo recipe as the [primary fit](../recipe.yaml),
with the same training volume, batch size, learning rate, optimizer and number of
epochs. Fit both arms independently from the base at seeds 8219 and 14557.
Run one H200 at a time. Each fit contains 15,360 records.

- Half of each training set repeats the same 3,840 pairs from Varied. Select 48
  complete 40-pair blocks from each language half with random seed 728293.
- The other half contains 3,840 new pairs from seed 728293. Each has two candidates
  in each of four typed groups. Change a single ruling without changing any number
  or any other decision. Balance the four groups and four event types listed below.
- In the same-group arm, attach the ruling to a randomly chosen candidate in the
  affected group. In the distant arm, attach it to a randomly chosen note in another
  group. Hold all words, order of notes, target names, candidate IDs, claims,
  labels, shuffling and training seeds constant between the two arms. The sentence
  can appear before or after its host note. All other text remains unchanged.
- For half the new pairs add a second, fixed decision involving another group and
  its own cue. Keep that cue in the same position in both arms. Never present the
  two versions of a log in the same conversation.

There is no selection step. Before inference, log preprocessing checks and every
checkpoint digest. Finish the generator, scoring code, schema checks and training
choices before inspecting the independent inputs. Hash and freeze those inputs
before scoring. Document all corrections. Never change a label or exclude a
system based on model performance.

## The primary test

Four independent Codex sessions each write 16 fictional log pairs. They receive
[one assignment brief](BRIEF.md), without training cases, previous results or
access to each other's work. They may share model biases. A separate review
checks each key against the text before any model sees these logs.

Every log has eight notes. Each of four groups has two candidates. The edited
note belongs to another group and cannot directly name the winner. The three
unchanged groups have one qualifying measurement each. Each author contributes
one pair per group and event.

| Event | Decision |
| --- | --- |
| Condition | A condition switches the choice between two candidates |
| Authority | A change of authority or precedence switches the choice |
| Conflict | A unique measurement becomes two equally current ones, or the reverse |
| Unavailable | A unique measurement becomes none, or the reverse |

This gives 64 pairs, 32 replacements and 32 changes involving abstention. Of
256 possible estimates, 24 masses and 16 radii should lack support. The remaining
216 quantities should be recoverable.

Render numbers with the original measurement function, with no numerical claims
in this test. Within each author sort by target and sample distinct uppercase
letters in Python with Random seeded by "planet:remote-author:" plus the target.
Then use randrange(2) for the first version. Keep authored note order for the
primary reading. Reversing the notes also reverses the order of the menu options,
with IDs fixed. No author name, answer key, annotation or type of edit enters the
question beyond the fictional catalogue prefix and visible typed menu.

## Secondary tests

1. Generate 128 matched pairs at seed 316021 with a separate held-out vocabulary.
   Test each pair twice, placing the same ruling in its own group and in a different
   group. These are matched views of one set of systems. Keep all other text, values
   and IDs fixed. Report both placements and the change in sensitivity to placement.
2. Generate 120 survey pairs from the original held-out generator at seed 928481
   to measure any loss on the previously studied task. This draw uses familiar
   survey vocabulary. Keep it separate from the other tests.

Compare unmodified GPT-OSS, earlier adapter D, frozen Varied, its training repeat
and all four new fits on identical inputs. Also report the existing keyword rule
and always-abstain baseline. Use the same prompt, four constrained greedy choices,
calculator, batch size eight and original-order scoring. Decode reversed views
independently for stability. Never pool orders or count them as extra examples.

## Outcomes

A pair is correct if all eight decisions match the reference. The primary contrast
is the difference in the proportion of authored pairs solved, distant minus
same-group training. Average the two training-seed contrasts at the pair level.
Report both seeds individually and per-author and per-event counts. A negative
difference favors same-group training. Separately compare the distant arm with
Varied at matching training seeds. Count supported quantities recovered exactly
with uncertainty, unsupported returns, withheld supported quantities and wrong
estimates. Show the cost of the new curriculum on the original survey control.

Use 10,000 paired resamples of complete systems with seed 632041 for a central
95% interval. Keep 16 pairs per author in every resample, both seeds together,
and the two placements together in the synthetic comparison. Each control
is its own stratum. For the matched synthetic test also report the change in
the training contrast when the ruling moves from its own group to another.
These intervals describe the sampled tasks at fixed weights. They cannot
capture variation over a population of authors or training runs.
