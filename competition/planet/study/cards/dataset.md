---
language:
- en
tags:
- astronomy
- synthetic
- white-circle-halo
configs:
- config_name: messages
  default: true
  data_files:
  - split: train
    path: train.jsonl
- config_name: evidence
  data_files:
  - split: validation
    path: dev-3803.jsonl
  - split: test
    path: "test-*.jsonl"
  - split: field
    path: field.jsonl
---

# Planet Hunter | Evidence logs

White Circle Halo Competition · Team lead: @mat092011

A revised period can change the mass estimate while the radius stays the same. In these fictional logs, the measurements stay fixed and the observer changes a decision about which ones count. Some decisions appear in another note. The [GPT-OSS 20B adapter](https://huggingface.co/mat092011/planet-hunter-evidence) learns to pick the records. A separate calculator estimates mass and radius and checks two reported claims.

## Files

| File | Records | Use |
| --- | ---: | --- |
| `train.jsonl` | 15,360 | Halo training messages for the selected Varied adapter and its training repeat |
| `dev-3803.jsonl` | 320 | Choose among the six training runs on 160 paired logs |
| `test-18731.jsonl` | 240 | First held-out draw of 120 pairs |
| `test-25609.jsonl` | 240 | Second held-out draw of 120 pairs |
| `test-34963.jsonl` | 240 | Third held-out draw of 120 pairs |
| `field.jsonl` | 40 | Twenty additional pairs written separately by Codex |
| `controls/*.jsonl.gz` | See below | Training messages for the other experiments |

Use only `train.jsonl` to fit the selected model. The controls deliberately overlap it. Combining them would change the experiment. Keep adjacent evaluation records together when scoring. A successful pair requires the four choices to be correct in both versions.

## Reading a row

The training file has a `messages` list with one user turn and one assistant turn. The assistant gives four space-separated letters or dashes for the stellar fit, orbital period, transit depth and radial velocity semi-amplitude. A dash means no unique valid measurement remains.

For evaluation, show the model only `user`. The string `answer` contains the target selection. The columns `id`, `pair` and `scenario` identify the example, both versions together and the kind of edit. The remaining fields hold JSON strings. The calculator reads typed observations from `catalogue_json`, compares estimates with `claims_json`, and returns values, propagated uncertainties and consistency flags in `result_json`. The model never sees the claims or the reference results.

## How we made the data

Python generated the main corpus. Each survey draw uses its own seed and the held-out survey uses separate wording, source names and layout. The same ten types of decision occur throughout, from a withdrawn value to a replacement identified by its source. The wording and records change across splits. The underlying decision types remain the same. Five types put the ruling beside the value and five put it elsewhere. Each test draw has 12 pairs of each type.

A separate Codex session wrote the field cases and reference answers outside the generator. These test conditional decisions, disagreements, replacements, ambiguous attribution and mapping a target to the correct source. All observations and claims here are fictional. The NASA Exoplanet Archive comparison and AllenAI ARC checks were separate and supplied no training examples.

| Training version | Records | Design |
| --- | ---: | --- |
| Legacy | 1,600 | Earlier experiment with mostly local status changes |
| Single | 3,840 | One version of each log |
| Paired | 3,840 | Both versions of half as many logs |
| Double | 7,680 | Both versions of every Single log |
| Mirror | 15,360 | Double plus the same records in reverse note order |
| Expanded | 15,360 | Double plus new logs in the same style |
| Varied | 15,360 | Double plus the new logs rephrased |

Each version except Varied has a lowercase file name in `controls/`. For example, `controls/legacy.jsonl.gz` contains the exact earlier training file. We checked the uncompressed bytes against each file used by Halo.

## Checks and limitations

Run `sha256sum --check SHA256SUMS` from the dataset directory. The file `audit.json` compares the two training variants covering all generated systems against the original training file, development, all held-out draws and the separate field cases. It checks full prompts, named targets, note text and sets of typed measurements. No complete prompt, named target, full note text or set of measured values recurred across splits. Two systems from different splits shared at most one individual measurement.

The generator and labels share a design. A program with full knowledge of the templates could solve the survey. The independent field set is small and uses the same answer format. Success here does not establish accuracy on real observing notes or on raw light curves.

## Platforms used

Modal CPU jobs prepared and checked the data. Modal H200 jobs trained the adapters and recorded their answers. Hugging Face hosts these files, the model and the [interactive writeup](https://huggingface.co/spaces/mat092011/planet-hunter-evidence). Codex (GPT-6) wrote the generator, tests and separately authored cases.
