# Supplementary checks

The comparisons below are separate from the [main experiment](PLAN.md) and never affect selection.
The catalogue count query informed the sample design. We lock the adapter before collecting the
catalogue measurements or running the checks.

## Catalogue consistency

We use the [NASA Exoplanet Archive Planetary Systems table](https://doi.org/10.26133/NEA12).
A count query on December 12, 2026 returned 80 eligible default solutions.
We include every matching row in the measurement query. We require both the transit and radial
velocity flags, a mass marked as Mass, eccentricity from 0 to 0.05, inclination from 87 to 93 degrees
and a transit depth no greater than one percent. The stellar mass, stellar radius, period,
transit depth, velocity semi-amplitude, planet mass and planet radius must each be positive with
two-sided errors. We exclude limits on all seven values, eccentricity and inclination.

We pass the first five quantities to the original calculator. For asymmetric errors we use the
larger magnitude on each variable. We report the median absolute fractional difference between
each calculated value and the corresponding published estimate. We retain all discrepancies.
Published estimates can share observations and assumptions with our inputs. The comparison checks
numerical consistency under the simplified orbit and transit equations. It cannot independently
establish measurement accuracy, calibrate the errors or validate a discovery.

## Simulated record changes

We give every qualifying system a pseudonym. The model picks IDs from records that contain measured
values. We invent the review annotations and add one measurement from another system as a distractor.
For each system one version admits all four entries. In the other a single slot lacks an admissible
record. We balance these interventions across measurement types and vary where the review appears.
We score both versions together and count unsupported estimates. These annotations say nothing about
the reliability or status of any publication. This test does not measure extraction from papers.

## Additional transfer and general questions

We score a separate set of twenty fictional pairs written by Codex outside the log generator.
It crosses four types of measurement with five sources of disagreement. The text and annotations
are written before scoring any case. We report this small challenge separately.

We remove the token menu on the first forty pairs of each main test draw. The prompt still lists
the available choices. We count replies with missing or invalid IDs as errors.
We also repeat the original synthetic control and use all 299 [AllenAI ARC-Challenge validation
questions](https://huggingface.co/datasets/allenai/ai2_arc/tree/210d026faf9955653af8916fad021475a3f00453)
under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The questions and option labels
keep their original order. An answer must be a single valid label with an optional period, ignoring
case and surrounding whitespace. We retain aggregate counts. We use Halo's GPT-OSS final-answer
template, greedy decoding and at most 32 generated tokens, or 16 for the original synthetic control.
The checks cannot exclude broader regressions or prior exposure of the base model to science questions.
