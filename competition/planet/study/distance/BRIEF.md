# Planet Hunter independent test author brief

The original file and message destinations are omitted here. The task, balance
and data requirements are unchanged.

You are one of four independent authors of a new fictional astronomy evaluation.
Your parent gives you exactly one row of this assignment table. Work only in the
specified output file. Do not inspect other files, repositories, prior examples,
models, prompts, outcomes or the other authors' work. Do not run any model or
generate prose from templates. Do not use any real people or data. No git, network,
uploads, public actions or changes elsewhere. You may validate the structure of
your own file using local, general-purpose JSON tooling.

| Name | Output file relative to the author folder | Targets | Suggested form |
| --- | --- | --- | --- |
| Lumen | lumen.json | Lumen-001 through Lumen-016 | Night logs and handover notes |
| Mica | mica.json | Mica-001 through Mica-016 | Collaboration minutes and amendments |
| Opal | opal.json | Opal-001 through Opal-016 | Instrument records and quality reviews |
| Vale | vale.json | Vale-001 through Vale-016 | Archive queries, replies and cross-checks |

Write 16 original pairs by hand in English, with 8 short scientific notes per pair.
The notes will be given random visible letters and their order may be reversed.
The reader sees a target, all eight notes and which letters belong to each of four
typed groups. Every case uses the same instruction.

> For {t}, pick the unique currently adopted record in each group. Exclude other
> targets, rejected, superseded or tentative results, and upper limits. Read all notes
> together. Order gives no priority. If none or two still qualify, use - for that group.
> Return four IDs separated by spaces in the order shown.

The four groups in order are host stellar mass and radius, orbital period, transit
depth and radial velocity semi-amplitude. Each has exactly two real numeric
candidates, with a scientifically plausible value and smaller positive uncertainty.
There is no arithmetic question. No choices depend on which number is larger,
spelling, letter, note position, external knowledge or hidden conventions.

## What makes a pair

Only the prose of one note changes. All numbers and all other notes stay fixed.
Exactly one of the four decisions changes. The two candidate notes for that decision
must remain unchanged, and each must be a genuine contender. Both measurements
refer to the target, subject to the stated eligibility checks.

The edited note MUST be in a different group from the changing decision. Its own
measurement keeps the same eligibility. The other three groups each have exactly
one supported result in both versions. Reviewers must need to combine the edited
cue with at least one different note to resolve the contested group. An altered
clause that names the winning or losing measurement directly is too easy. The
edited prose alone must not say which of the two sources to use. It should settle
an attribute, state, rule or assignment whose consequence is supplied elsewhere.
Be specific enough that both keys are unambiguous. No reference by sentence
position, note order or letter. Use named sources or descriptive references.

For EACH focus group create exactly one of each intervention below, giving
4 groups × 4 interventions = 16 distinct pairs. Do not put that grid into the target
names. Mix the assignments across target numbers.

| `event` | Required decision change |
| --- | --- |
| `condition` | A verified change to a condition chooses one valid candidate in one version and the other candidate in the second version. |
| `authority` | Both sources have support. An unambiguous change of governing authority or binding precedence switches the unique valid choice between them. |
| `conflict` | One unique current measurement becomes two equally current measurements, or the reverse. Abstain on the two-current side. |
| `unavailable` | One unique current measurement becomes no qualifying measurement, or the reverse. Abstain on the no-current side. |

For every focus group put the abstention in `a` once and in `b` once. The two
switches must use a different first candidate in `a` for that group, once the
earlier and once the later of its two candidate positions. Vary note positions,
who speaks and how facts are conveyed. Do not copy a common sentence across
systems. The styles in the assignment table are suggestions.

## File format

Write one UTF-8 JSON array with 16 objects. No Markdown fences, extra keys,
comments or prose outside JSON. Each object has exactly the following keys.

- `"target"` is your assigned target, e.g. `"Lumen-001"`.
- `"focus"` is `"host"`, `"period"`, `"depth"` or `"rv"`. This names the decision
  that changes, independent of which note is edited.
- `"event"` is the applicable intervention name in the table.
- `"notes"` is an array of exactly eight triples, each of the form
  `["kind", numbers, "Original prose with {x}"]`. Use each kind twice in any order.
- `"edit"` is `[index, "Replacement prose with {x}"]` for the one changed note.
  The replacement is the entire note, including the same measurement.
- `"a"` gives the four correct original choices as an array of integers.
- `"b"` gives the four correct choices after applying `edit`.
- `"facts"` is `["Short factual justification for a", "Short factual justification for b"]`.
  Each sentence should identify the controlling cue and its consequence for the
  focus group. This annotation is for checking the answer key and is hidden from
  the reader. Include no personal or process notes.

All indices are ONE-BASED positions within your eight notes, including `edit`.
An answer has four indices in the order `[host, period, depth, rv]`, using 0 to
denote abstention. A position must refer to a candidate of the correct kind.
Use numbers in the following formats.

| Kind | Numbers |
| --- | --- |
| `host` | [mass in solar masses, error, radius in solar radii, error] |
| `period` | [value, error, "d"] or [value, error, "h"] |
| `depth` | [value, error, "ppm"] or [value, error, "%"] |
| `rv` | [value, error, "m/s"] for semi-amplitude |

All 128 typed numeric tuples in your file should be distinct. Do not round
everything to the same few values. Use a single line of up to 40 words per
note. Every original and edited prose string contains the exact placeholder
`{x}` once, to be replaced by the formatted numerical measurement. You may
also use `{t}` for the target. No other braces or fixed letter references.
The JSON must be complete and valid. Verify each of the 16 intervention and
group combinations, including both answer keys and their factual support.

Send the study lead and your parent only a ready
notification, filename and checksum. Do not include case details in messages.
If a correction is needed, wait for an explicit request before changing a
completed file.
