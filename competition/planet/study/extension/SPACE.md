## Follow-up on reading order

Select **New test** under the main score to inspect what happened when each model
read the same log forwards and backwards. The new page replays saved choices.
Use **Try 10×** to compare the cost of returning an unsupported number with the
cost of missing a correct estimate, then filter the logs by the effect of the check.
The first example, North-029 B, blocks a mass estimate while a period awaits review.
Select **Correct estimate lost** to see how agreement can also discard a usable radius.

After the 20 field cases, we fixed the models and comparison before reading 60 new
pairs from two separate Codex authors. The changed group always had at least two
candidates. In 96 of the 180 unchanged groups there was only one. Read once, the base
solved 2, the earlier adapter 37 and Varied 56. The first challenge had two candidates
in every group and both adapters solved 7 of 20 pairs.

Varied returned a number for 1 of 50 unsupported quantities and recovered 187 of
190 supported ones. Requiring agreement prevented that one unsupported estimate
and withheld ten correct estimates. Seven losses came from replacement pairs with
no missing evidence. The equal-cost comparison favors reading once. A single avoided
error determines the observed 10× threshold, so it cannot set a real observing policy.

The follow-up used one Modal H200 to evaluate four frozen selectors on 60 additional
authored pairs and a separate control of 120 new survey pairs. It used the same
weights and [additional notes](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/e274dd4eeb922a1f2ba9ed4b13fc13de4f7f454e/order).
Run from the same checkout and image.

```bash
python -m competition.planet.study.extension.evaluate --out /tmp/planet-order
```
