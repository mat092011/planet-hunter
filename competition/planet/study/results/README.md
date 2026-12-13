# Measurement records

The [run guide](../RUN.md) gives the commands. The source data, questions and checkpoints
live on Hugging Face. The files here preserve training log excerpts, scores, file digests
and source references. The earlier adapter D has its own [training records](../../results/README.md).

## Training and model selection

The three [initial fits](training.txt), three [additional fits](augmentation.txt)
and [training repeat](repeat.txt) ran on one Modal H200 per job. Halo reported these
trainer times in seconds. They exclude loading, setup, evaluation and package verification.

| Method | Training seed | Rows | Trainer seconds |
| --- | ---: | ---: | ---: |
| Single | 8219 | 3,840 | 101.8 |
| Paired | 8219 | 3,840 | 97.98 |
| Double | 8219 | 7,680 | 191.7 |
| Mirror | 8219 | 15,360 | 398.2 |
| Expanded | 8219 | 15,360 | 381.1 |
| Varied | 8219 | 15,360 | 397.8 |
| Varied repeat | 14557 | 15,360 | 425.5 |

A first launch stopped in the GPU telemetry parser before training. In the first
development evaluation, the label `pair` collided with the pair identifier and
prevented scoring. We changed the label to `paired` and reran that evaluation.
The original training excerpt retains its old label. No held-out scores entered
either correction.

The [initial development scores](development.json) motivated [three additional
comparisons](../EXTENSION.md). The [complete development comparison](selection.json)
selects the winning adapter. The [locked decision](../LOCK.md) predates the three
held-out survey draws. The [split audit](audit.json) and [input file digests](dataset-checksums.txt)
refer to the [first data snapshot](hub.json).

## Evaluation

- [Confirmation](confirmation.json) covers all 360 survey pairs and both reading orders.
  The six file digests include every prediction and resulting quantity. The [first
  packaging check](timing.json) repeats this entire evaluation four times from the cached
  snapshots in base, branch, branch, base order. On the base we added the submitted
  evaluator files from commit `16e2e6eb`. The branch used that commit directly.
  All six prediction files matched in every pass.
- The [second check](pristine.json) left each checkout untouched. The base used the
  scorer from `c57bc9ae` on a separate Python path. The branch ran from that commit.
  We verified the import locations and hashed each directory before and after each run.
  All six runs gave the same predictions and scores. The [command log](pristine.txt)
  records GPU conditions and individual model times from the start of each comparison.
- [Additional checks](challenges.json) cover 20 separately authored pairs,
  two-order averaging and the fictional review of 80 archive systems.
- [General questions](general.json) include 100 unrelated short tasks, 299 ARC questions
  and an unrestricted decoding check on one of the held-out survey draws. The
  [additional ARC rule](echo.json) only accepts exact option lines after the strict check.
- [Catalogue comparison](numerical.json), [residuals](residuals.json) and
  [archive sources](sources.json) concern the independent calculator check.
  See [the methods and source caveats](../ARCHIVE.md).

The recorded packaging times are wall times from starting the Python command to its
completion with all weights cached. The internal timer covers only the comparison.
A repeat of a fixed survey tests reproducibility. It supplies no additional independent
examples. The effect size uses the three draws alone.

| Checkout | Elapsed seconds including imports |
| --- | ---: |
| Base with external scorer | 209.248 |
| Branch | 195.767 |
| Branch | 196.594 |
| Base with external scorer | 199.171 |
| Base with external scorer | 196.669 |
| Branch | 197.642 |

The six commands ran in one job lasting 1,210.408 seconds. The slowest invocation
sets the reported duration, rounded up to 3.4875 minutes. The primary metric measures
performance on the observing task. These timings describe the cost of reproducing it.
