---
title: Planet Hunter
emoji: 🪐
colorFrom: gray
colorTo: yellow
sdk: static
app_file: index.html
pinned: false
models:
- mat092011/planet-hunter-evidence
datasets:
- mat092011/planet-hunter-evidence
---

# Planet Hunter

White Circle Halo Competition · Team lead: @mat092011

One observing team replaces a stellar fit, but the decision appears in a note about velocity.
Can GPT-OSS find the change and still estimate the planet's mass and radius?
A Halo adapter selects records. A fixed calculator turns their values into estimates,
uncertainties and consistency checks.

On a new synthetic survey, GPT-OSS solved 2 of 360 paired logs. The earlier adapter solved
117 and the selected Varied adapter solved 306. A second training seed solved 289. The largest
gain came when the decision appeared in another note, with 153 of 180 correct for Varied
against 12 for the earlier adapter.

The survey result did not carry over to 20 separately authored pairs. Both adapters solved 7.
Varied returned a number for 5 of the 10 unsupported quantities there, compared with 1 from
the earlier adapter. These tests cannot establish accuracy on real observing notes.

## Explore the evidence

- Choose **A corrected replacement** to open pair 6. Switch between records A and B.
  The referee's decision changes which stellar fit applies, affecting both estimates.
- Try **A regression** to see how the selected model loses a usable velocity measurement.
- Choose **Your pick** and **Start from LoRA**. Remove the transit depth and see which
  estimate survives. Compare your choices with the reference.
- Read the calculator check against the [NASA Exoplanet Archive](https://doi.org/10.26133/NEA12). The model's simulated archive exercise uses fictional rulings.

## Reproduce the result

From the repository root on branch `planet-v2`, run in the public Halo Hopper 1.3.1 image on
one H200. The command checks the three [adapters](https://huggingface.co/mat092011/planet-hunter-evidence/tree/9315b7a5b0e3ca31d5be738cb9d1efc4b8e548be)
before scoring. The [data](https://huggingface.co/datasets/mat092011/planet-hunter-evidence/tree/08452927d7112e8b2d22bceda5c751c90c4dfea6)
include the synthetic training and evaluation inputs.

```bash
python -m competition.planet.study.reproduce
```

## Platforms used

Modal CPU jobs prepared the data, checked split boundaries and tested the calculator. Modal ran each training and evaluation job on one H200 to keep the hardware fixed. The six candidates and one training repeat used 1,994 trainer seconds in total. This excludes the four earlier attempts, evaluation, setup and package checks. The H200 runs scored 160 development pairs, 360 test pairs, 20 field pairs and 80 simulated catalogue reviews.

Hugging Face hosts these assets. The Space replays saved choices and uses precomputed results
for manual combinations. No inference service runs in the Space.
