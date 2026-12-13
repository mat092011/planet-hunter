---
base_model: openai/gpt-oss-20b
library_name: peft
language:
- en
tags:
- lora
- astronomy
- white-circle-halo
datasets:
- mat092011/planet-hunter-evidence
---

# Planet Hunter | Evidence selection for exoplanet estimates

White Circle Halo Competition · Team lead: @mat092011

An observing team replaces its stellar fit. Which measurements still support a planet's mass and radius? This adapter reads fictional observing notes and returns four record IDs. A dash means it could not identify a unique usable measurement. A fixed physics calculator converts those choices into mass, radius, propagated uncertainties and consistency flags. The model never sees the claims being checked.

## What changed

The earlier adapter learned mostly from decisions written beside each measurement. The new training logs also ask the model to follow instructions in another note, such as a replacement identified by its source. We held the numbers fixed and changed a decision in each pair of logs. We trained six candidates with Halo. The Varied candidate kept 154 of 160 development pairs correct in both reading orders, the highest count. We froze its weights before generating the test survey.

## Held-out evaluation

A pair counts only if both versions of the observing log yield four correct choices. All four models used the same GPT-OSS final-answer template, four-token greedy decoder and menus on a single H200. The repeat used Varied’s settings and training messages with another training seed.

| Check | Base | Earlier D | Varied | Repeat |
| --- | ---: | ---: | ---: | ---: |
| Main survey pairs | 2/360 | 117/360 | 306/360 | 289/360 |
| Decision in another note | 0/180 | 12/180 | 153/180 | 142/180 |
| Correct in both reading orders | 0/360 | 65/360 | 280/360 | 257/360 |
| Unsupported estimates, lower is better | 192/682 | 118/682 | 29/682 | 47/682 |
| Exact estimates among supported quantities | 150/758 | 498/758 | 708/758 | 696/758 |
| Separately written pairs | 0/20 | 7/20 | 7/20 | No run |

The main survey has 360 fictional pairs in three draws. Each draw uses 120 new pairs, with half testing a decision in another note. The improvement over D was 52.5 percentage points. The paired 95% bootstrap interval runs from 47.2 to 58.1 points at fixed weights. A separate two-order decoder combined token scores from both orders at each step. It solved 325 pairs with Varied, using twice the inputs. The main score uses one order.

The gain did not generalize to the 20 cases written outside the generator. Of 10 missing quantities, Varied returned 5 unsupported estimates, compared with 1 from D and 3 from the base. The small set cannot establish performance in an observatory.

Without the token restriction, the base solved 0 of 120 survey pairs and Varied solved 103. The prompt still listed the choices. On 100 unrelated short tasks, exact answers rose from 91 to 98. On 299 ARC-Challenge validation questions, label-only accuracy rose from 250 to 262 correct, with 22 gains and 10 losses. One invalid Varied reply counted as an error. Both models used greedy decoding with the same final-answer template and a 32-token cap, or 16 tokens for the short tasks. These probes cannot exclude broader regressions or prior exposure to the questions.

## Files and training

| Path | Contents |
| --- | --- |
| Root | Selected Varied adapter at training seed 8219 |
| `previous/` | Earlier adapter D at seed 7613 |
| `repeat/` | New fit of Varied at seed 14557 on the same records |

The adapters require [OpenAI GPT-OSS 20B at revision 6cee5e81](https://huggingface.co/openai/gpt-oss-20b/tree/6cee5e81ee83917806bbde320786a8fb61efebee). Halo 1.3.1 loads the experts in BF16. The selected LoRA has 7,962,624 trainable attention parameters. It uses rank 16, alpha 32, dropout 0.05 and the query, key, value and output projections. We trained for one epoch on 15,360 [synthetic conversations](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/08452927d7112e8b2d22bceda5c751c90c4dfea6). Each update used 16 examples, with a peak learning rate of 0.00004. The original attention sinks remain frozen and active.

## How to run

From the root of the competition checkout on branch `planet-v2`, use one H200 and the public Halo Hopper 1.3.1 image. Set `MODEL` to a local copy of this model repository. Use a fresh output directory.

```bash
python -m competition.planet.study.evaluate --split test --out /tmp/planet-survey \
  --adapter legacy="$MODEL/previous" --adapter tuned="$MODEL" --adapter repeat="$MODEL/repeat"
```

The evaluator scores unmodified GPT-OSS before attaching any adapter. It then activates one adapter at a time. It records every selection in both orders. It also evaluates a simple keyword rule that discards several negative status phrases. A program with complete knowledge of the synthetic templates could solve the survey.

## Limits

The experiment measures evidence selection under a short answer format. It cannot establish how the original model would perform with longer reasoning or on real observatory records. The calculator assumes an edge-on circular orbit, a uniformly bright star, negligible planet mass, no dilution and independent measurement errors. The three-sigma flag is a study convention. This system cannot validate discoveries. The separate catalogue calculation in the writeup uses published inputs directly.

## Platforms used

Modal ran CPU checks, training and matched H200 evaluations. Hugging Face hosts these adapters, the dataset and the [interactive writeup](https://huggingface.co/spaces/mat092011/planet-hunter-evidence). Codex (GPT-6) wrote the experiment code and separately authored the extra cases. General science checks used [AllenAI ARC-Challenge validation](https://huggingface.co/datasets/allenai/ai2_arc/tree/210d026faf9955653af8916fad021475a3f00453) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
