# Additional ARC formatting check

The [supplementary plan](SUPPLEMENTS.md) uses the single option label as its primary ARC score.
The response may include a final period. The scorer removes whitespace around the response
and ignores case for the label.

A related Halo entry observed that a model can copy the full answer line even when asked
to give the label alone. We added an exploratory check for that behavior after training, while
the original fixed-weight evaluation was running. The check never affects model selection.

We replay the same 299 prompts on the same weights. We require every strict aggregate to
match the original, including invalid replies, paired wins and paired losses. A valid label
keeps its original score. For an invalid reply we additionally check for an exact match to
one of the original lines such as `D. blue`. The match includes the label, period, single
space, exact text, capitalization and any punctuation present in the option. We do not trim
or normalize the string for this secondary comparison. A bare answer text, paraphrase or
explanation still fails. We retain only counts.

We use the [AllenAI ARC-Challenge validation set](https://huggingface.co/datasets/allenai/ai2_arc/tree/210d026faf9955653af8916fad021475a3f00453)
under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
