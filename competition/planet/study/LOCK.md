# Model selection before confirmation

Varied won the [development comparison](results/selection.json). Its PEFT weights have SHA-256
`6d380b558e2a20b3bf711e36a61d94c1875e6bf19291a0e9bf4a26ef6bd9d5f6`.
The settings in [the plan](PLAN.md) and [the extension](EXTENSION.md) remain fixed.

| Model | Training rows | Pairs solved | Both orders | Unsupported estimates |
| --- | ---: | ---: | ---: | ---: |
| Earlier D | 1,600 | 75 | 58 | 15 |
| Single | 3,840 | 129 | 108 | 4 |
| Paired | 3,840 | 136 | 121 | 4 |
| Double | 7,680 | 144 | 127 | 4 |
| Mirror | 15,360 | 150 | 144 | 1 |
| Expanded | 15,360 | 154 | 145 | 1 |
| Varied | 15,360 | 156 | 154 | 2 |

All models saw the same 160 development pairs. A success in both orders requires all four IDs
to be correct on both sides of the edit, first as filed and again after reversing the notes
and menu entries. The last column counts estimates among 270 quantities without support
in the original order. Lower is better on that column.

[Training log excerpts](results/augmentation.txt) include all recorded losses for the three
new candidates at `94ac1f03`. The held-out draws, the archive measurements, the separate
field cases and the unrelated questions have supplied no scores for this choice.
The original training seed 8219 supplies the selected weights. Seed 14557 is a separate repeat.
