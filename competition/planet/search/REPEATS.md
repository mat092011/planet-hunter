# Which signal will repeat?

Scout learned to distinguish known planets from reported false positives
conditional on a detectable signal. Many field peaks are noise. In the first
two prospective cohorts, ranking by signal strength placed 13 fixed recurrences
in two top twenties, compared with two for Scout. The original task misses
this distinction. Keep Scout unchanged and train a separate small GPT-OSS-20B
adapter to predict **observed recurrence** from the discovery window. It will
never be used to assign a planet probability.

## Prospective design

- Reserve fresh field examples for training. Take the first 20,000 cool3 output
  rows and warm2 output positions 9400–29399, counting from zero. These are
  disjoint from all reported benchmarks, waves A–E, prospect3, the Kepler
  study and the TOI training roster. Output order depends on worker completion.
  Save the TICs and digests. The same QLP quality cuts, detector, triage and
  [follow-up criteria](recurrence.py) apply throughout.
- Use only the original anonymous 40 discovery features. Label a fixed repeat or
  an independent strongest-period recovery R. Label an absent repeat U. Omit
  local-refit-only and unavailable cases from fitting. An eclipse can repeat,
  and a real planet can fail a noisy repeat check. These are operational labels.
- Split stars by sky region for a further internal check. Hold out right
  ascensions [0°, 60°) and [270°, 300°). Require unique TICs, remove training
  stars within 120″ of an internal validation object and report sizes.
  For training only, use all R plus a deterministic three U per R, keeping
  every validation star including all unconfirmed examples. Each star contributes
  at most once. Seed 3217. Use the same architecture and Halo SFT recipe as
  Scout, with three epochs and no hyperparameter search. Compare the base
  R/U margin, the adapter, ExtraTrees on the same features and signal strength.
- Freeze weights before checking any **external** observations. The first
  external set uses the remaining warm2 positions 29400–39999 and cool3
  positions 20000–29999. Retain all measured profiles and check sky overlaps
  with the training data before scoring. Rank each set on discovery features
  alone. Use measured fixed or independent repeats among the first 100 as
  the primary operational outcome. Also report fixed-only, first 20 and
  average precision. For evaluation count refit-only and unavailable positions
  as non-recoveries and enumerate them separately. No fitting on these results.
- Hold out the remaining cool3 targets and future survey batches for actual
  additional searches. Retain the astrophysical companion screen, source
  checks and independent timing tests regardless of model results. Mixing
  campaigns, differing cadences, remaining nearby sources, different amounts
  of follow-up and shared detector artifacts limit generalization.
