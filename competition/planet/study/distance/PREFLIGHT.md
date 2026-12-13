# Checks before reading the four new case files

The [plan](PLAN.md) and [brief](BRIEF.md) went into commit `2084f22b`.
Commit `45e3163f` fixed the generator, train command and two seeds. We ran
the following checks with the public Halo Hopper image.

| Training file | Examples | Total tokens | Shortest | Longest |
| --- | ---: | ---: | ---: | ---: |
| Same group | 15,360 | 6,031,893 | 230 | 505 |
| Distant | 15,360 | 6,031,829 | 230 | 505 |

The limit was 768 tokens. The final four decisions each occupied one token,
followed by the end token. For every example, the inference prompt matched the
start of the training conversation through the final answer marker. The two
files agree on the answer, word counts within the prompt and order of examples
in every row. The same 7,680 rows from Varied occur in both. Token totals differ
by 64 because moving the sentence can change token boundaries.

A reader with the generator's phrase lists recovered every synthetic label
from the printed notes. It read 3,840 new training pairs and 128 matched control
pairs in two placements and two orders, for 30,720 and 1,024 logs respectively.
We use this reader only to check the generator. It would have privileged knowledge
of the templates in a comparison with the models.

We checked each placement against earlier training, development and test sets.
No name, whole note, prompt or complete measurement set crossed the boundary
between a new split and an earlier one. At most one typed measurement recurred
between any two systems from different splits. The two matched views share
their observations by design. The repeated half of the training file is also
an intentional overlap with earlier training.

## Execution

Run the four fits sequentially in this order.

1. Same group, seed 8219.
2. Distant, seed 8219.
3. Distant, seed 14557.
4. Same group, seed 14557.

An initial launcher assertion compared a mount path to the resolved path
in the training recipe. The check stopped before the trainer ran. We resolved
both paths, checked the full recipe and started the first fit using the same
training file. No change to the trainer, data or settings was necessary.

We fixed the scoring implementation before opening any author file. Tests
covered generated fixtures with known answers, deliberate pairing errors,
unbalanced keys, and analytic contrasts in both directions. The CPU run
passed 105 tests and 40 subtests in the Planet Hunter directory.
We will freeze the four raw files and rendered prompts separately from their
code. We will also record the SHA-256 digests of all four new adapters before
running inference. There is no model selection at this stage.
