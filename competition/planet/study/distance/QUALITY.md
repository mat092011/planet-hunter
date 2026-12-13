# Additional data checks

We ran these descriptive checks after locking the authored inputs and before
scoring them. They had no part in choosing a model, changing data or computing
the primary comparison. [The record](quality.json) gives counts and file hashes.

## Repeated phrases

For each evaluation log we looked for the closest match among 32,320 training
rows. This pool combines the 1,600 rows for D, 15,360 for Varied and 7,680 new
rows per placement. The remaining training rows already occur in Varied.
It includes the earlier models because they serve as controls.

We used the text of each note, excluding the common question and the typed
menu. We normalized the words as follows.

```python
import re

def normalize(text):
    text = re.sub(r"\b[a-z][a-z0-9]*-\d+\b", "target", text.casefold())
    text = re.sub(r"\d+(?:\.\d+)?", "number", text)
    return tuple(re.findall("[a-z]+", text))

def encode(row):
    notes = {normalize(note["text"]) for note in row["notes"]}
    return notes, {s[i:i+5] for s in notes for i in range(len(s) - 4)}
```

For each log the second set contains every distinct five-word span, without
crossing note boundaries. We divided the number of spans shared with a training
log by the number in their union, then took the maximum over training logs.
A value of one means identical sets of spans. A short note with fewer than
five words contributes to the whole-note check only.

| Authored set | Whole notes also in training | Highest similarity for any log |
| --- | ---: | ---: |
| Lumen | 0/144 | 0.0541 |
| Mica | 0/144 | 0.0452 |
| Opal | 0/144 | 0.0556 |
| Vale | 0/144 | 0.0440 |

Word overlap alone cannot establish semantic independence. Author names,
vocabulary and the repeated form of the question can carry information.
The families of tasks are deliberately similar across these sets. We report
the figures for the earlier tests in the same file. Those earlier tests
predate the new training rows.

## What contributes to the loss

We used Halo's `select_data_collator` on all 46,080 training conversations
from Varied and the two placement files. We tokenized the full conversation
with the same template, grouped eight rows at a time with right padding, and
passed the pinned GPT-OSS model and generation configs. We checked every
unmasked label against the encoded marker, answer and end token.

The padded completion policy includes five tokens for the assistant marker,
four for the answer and one end token on every row. Each fit therefore uses
153,600 loss tokens. The two placement files differ by 64 attended tokens
out of just over six million. Varied uses 5,023,749 attended tokens. Comparing
the two placements controls for training length much more closely than either
comparison to Varied, which also changes about half the examples.
