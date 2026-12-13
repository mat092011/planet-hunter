---
title: Planet Hunter
emoji: 🪐
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
pinned: false
short_description: From telescope signals to evidence with GPT-OSS-20B
models:
- mat092011/planet-hunter-evidence
- mat092011/planet-hunter-search
datasets:
- mat092011/planet-hunter-evidence
- mat092011/planet-hunter-search
tags:
- astronomy
- white-circle-halo
---

# Planet Hunter | From signal to evidence

White Circle Halo Competition · ft-gpt-oss

Team lead: @mat092011

Open **Writeup** in the top navigation for the experiments, measurements, limitations, credits and commands. The observatory displays recorded data. All interactive charts run in the browser.

Try the 3× cycle comparison for TIC 275578357 and the split visit view for TIC 294671640. Each explains how a repeating signal can still mislead. The latter is an unconfirmed candidate. Its project nickname has no official standing.

[Competition code](https://github.com/mat092011/halo/tree/planet-hunter) · [Primary adapter](https://huggingface.co/mat092011/planet-hunter-evidence) · [Signal rankers](https://huggingface.co/mat092011/planet-hunter-search) · [Training and tests](https://huggingface.co/datasets/mat092011/planet-hunter-search)

In the Gaia panel, add a simulated star and compare the result with two real pairs. The [companion test](https://github.com/mat092011/halo/blob/planet-hunter/competition/planet/search/GAIA.md) uses ESA/Gaia/DPAC DR4 observations under [CC BY-NC 3.0 IGO](https://www.cosmos.esa.int/web/gaia-users/license). Response maps show our analysis. See the writeup for full credits.

## Platforms used

Modal ran the CPU searches and single-H200 training and evaluation. The original seven successful fits, four placement study fits and five search fits used 1,994, 2,067.8 and 689.4 trainer seconds respectively. We also verified Forecast with a separate 53.66-second rebuild. These times exclude setup, data collection, evaluation and unsuccessful runs. Hugging Face hosts the model and dataset repositories and this static Space. Codex assisted with research, code and preparation.
