# Which decisions changed?

This is a supplementary description of the saved answers. We specified it
after checking the authored keys and before running inference on any new
comparison case. It does not change the [registered contrast](PLAN.md) or
select an adapter.

Every pair changes exactly one correct choice. For each method report the
following counts over the original order of notes.

- Both answers in the disputed group are correct.
- All six answers outside the dispute are correct.
- Both conditions hold. This must equal the registered count of correct pairs.
- The model gave exactly the same ID or dash in the disputed group both times.
- At least one answer outside the dispute changed between versions.

The last two counts can overlap. A changed answer can still be wrong.
The counts describe the predictions. They cannot establish how the model
reached a conclusion.

Show all 64 authored pairs, each type of authored intervention, both placements
of the 128 synthetic controls and the 120 survey controls. Use the same frozen
answers for all counts. Report the two training seeds separately.

```bash
python -m competition.planet.study.distance.diagnostic
```
