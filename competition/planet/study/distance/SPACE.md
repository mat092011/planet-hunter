## Follow-up on decision placement

Both new training sets helped on difficult notes and lost ground on the survey. Moving the ruling to a different group added four solved pairs at one training seed and cost two at the other. The average difference was one pair out of 64.

Choose **Where does the ruling belong?** in the main report. In Lumen-001,
two desks give different transit depths. A note about stellar parameters
says the signer decides. Change the version to see whose signature appears
in the velocity note and which measurements the model sends to the calculator.
The inspector lets you download all 14,080 saved four-choice replies.

Four independent Codex sessions wrote 64 pairs with two candidates in each
group. Each ruling affects a different group. It sits next to a contender in
39 of 64 cases. A pair needs eight correct choices. The base solved 0,
earlier D solved 1, and Varied solved 12 of 64. The main entry remains
Varied. These new fits test a hypothesis about training data.

On the two seeds, training with the ruling in the same group solved 24
and 33 pairs. Training with it in another group solved 28 and 31. The paired 95% interval
for the difference spans four fewer to six more pairs. The same group
did better at following the dispute itself on both seeds. The other
group did better on the six remaining decisions. Both approaches solved
fewer cases on the new 120-pair survey than the original Varied fits did.
All observations are fictional.

The [four adapters](https://huggingface.co/mat092011/planet-hunter-evidence/tree/c52a48d5630aebe8cec6dc16add3841ada9e9a4e/distance)
and [new files](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/6d4e39ae4722ad7e4d606ab83bfd6473f8d17b53/distance)
belong to this comparison only. Run these commands from the same checkout
and image. The second command replays the saved replies on CPU.

```bash
python -m competition.planet.study.distance.evaluate --out /tmp/planet-placement
python -m competition.planet.study.distance.evaluate --replay competition/planet/study/distance/results
```
