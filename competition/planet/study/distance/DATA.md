# How we checked the independent cases

The [scorer and schema checks](inputs.py) were fixed at `f525b2d8` before
we opened the four files. The [input record](inputs.json) pins the original
file hashes and the exact rendered questions in both orders, together with the
reference choices. None of these 64 systems entered training or selection.

## Key review

Each author received the [same brief](BRIEF.md). A separate Codex session
read the notes and the replacement sentence with measurement values hidden.
It reconstructed both four-slot answers before comparing them to the key or
reading the factual annotations. All 128 answers matched. No edits were needed.
The authors and reviewer may share model biases. There was no human or
professional astronomy review.

Each author supplied 16 pairs, one for each combination of four affected groups
and four decision types. The original and revised versions always differ in one
note and one correct choice. Every pair contains exactly two measurements per
group. Questions only show the target, randomly assigned letters, note text and
typed menu. They hide the change index, answer, event label and explanations.

The authored prompts have 356 to 439 tokens. The matched synthetic controls
have 440 to 540 tokens and the survey control has 253 to 446. All counts include
the final answer marker. The 64 authored pairs require withholding 24 masses
and 16 radii across 128 logs. The other 216 quantities have a unique answer.

## Limits of this comparison

In this experiment `distant` describes the group that carries the ruling.
It can sit next to a competing measurement. In 39 of 64 authored pairs, the
edited note is adjacent to at least one of the two notes it governs. On 46
pairs, its own measurement is usable. Position is a potential shortcut.
Among the 192 unchanged choices, 126 favor the first listed candidate. Among
the 96 supported choices in the changing group, 46 favor the first. The
reverse-order test retains every letter and reverses the order of the menu.

There are 128 distinct measurements per author and 510 across the four files.
Lumen-007 and Mica-007 both have a depth of 0.0512 ± 0.0027 percent.
Opal-008 and Vale-011 both have 0.492 ± 0.018 percent. No pair of systems in
different sets shares two measurements. We preserved both coincidences. They
are single common numbers in different observations, with different notes.
The earlier [preflight](PREFLIGHT.md) describes the two intentional sources of
overlap in the generated files.
