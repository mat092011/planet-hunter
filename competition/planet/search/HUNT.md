# Search a star from the light curves

The detector searches public MIT Quick-Look Pipeline photometry from NASA TESS.
It receives a TESS Input Catalog ID, a stellar radius and visit numbers. There
is no period, transit time or catalog verdict in a search request.

Run the commands from the repository root in the [research environment](README.md).
The first download and first numerical compilation take longer than a cached run.
The browser observatory is a replay. These commands do the actual measurements.

## Try the named case on CPU

Download the [survey dataset](README.md) to `discovery`. A smaller download of
just `batches/deep2.zip` at the same revision and relative path also works.
Use an empty output path. Internet access is required for the initial FITS files.

```bash
python -m competition.planet.search.hunt example --root discovery --out first-star
```

1. Read 13 discovery visits for TIC 294671640. Search the light curves and select
   a peak using the [original detector](deep.py) and [priority rule](deep_rank.py).
2. Match all input file digests and all 40 model features to the original experiment.
   Retrieve recorded GPU scores from that exact row in the archived batch. An
   altered vector is rejected. This step performs no fresh inference.
3. Save a SHA-256 digest of the proposed timing and the inputs before loading
   the seven reserved visits. Measure only the predicted times in those visits.

The initial result is 3.993046 days, 2,815 ppm, duration 1.63 hours. In the
reserved visits 30 of 39 usable events lost light. The mean was 2,545 ± 621 ppm.
The input undetrended aperture also supported the timing. The later
[43-visit image fit](CANDIDATE.md) uses additional photons, a different
extraction and a circular-orbit model. Its 3.993057-day estimate does not enter
the original seven-visit test.

The example contains one target. Its rank within the example is trivial. Check
the `archive_` columns for the original cohort of 6,132. Forecast placed it 440th,
base GPT-OSS 2,687th, and the original combined ranking 68th. We selected it for
this demonstration after inspecting its results.

## Search your own sample

**1. Select the visits.** Choose stars with enough [QLP coverage](https://archive.stsci.edu/hlsp/qlp).
Make a JSON file such as `stars.json`. The following is the example star for testing.
Replace it with one or more targets for a new search.

```json
[
  {
    "tic": 294671640,
    "radius": 0.453786,
    "discovery": [31, 36, 61, 62, 64, 66, 69, 87, 90, 95, 96, 97, 98],
    "held": [35, 37, 63, 65, 67, 89, 93]
  }
]
```

Use positive stellar radii in solar units. Choose distinct targets, at least
two discovery sectors and at least one separate reserve sector per star.
Use sectors 1–98. The restriction avoids a [documented timing issue](TIMING.md)
in later files. Record your visit plan before examining the held photometry.

```bash
python -m competition.planet.search.hunt detect --targets stars.json --out survey --cache qlp-cache
```

See `detections.json` for peaks, missing visits and skipped stars. A detected
signal needs two sectors with positive depth, a valid 40-number profile and
the original physical screen. If no star qualifies, the empty proposal file is
a real outcome. There is nothing to score. Keep the failed observations in the
coverage report.

**2. Run the model.** Use the [search weights](README.md) at `models` in the
original Halo Hopper 1.3.1 image on one H200. Transfer only `vectors.json` to the
GPU if using a separate machine. Bring `scores.json` back into `survey`. No target
IDs, reserve data or answer labels enter the model prompt.

```bash
python -m competition.planet.search.scout_predict --forecast --adapter models --data survey/vectors.json --out survey/scores.json
```

**3. Freeze and test.** Back in the CPU environment, rank by Forecast's R minus U
logit margin. The same file includes the base model and signal-strength ranks.
Keep an independent record of the printed digest before the next command. Use it
in place of `YOUR_DIGEST`.

```bash
python -m competition.planet.search.hunt rank --out survey
python -m competition.planet.search.hunt verify --out survey --cache qlp-cache --seal YOUR_DIGEST
```

The ranking covers all eligible targets. The verification command checks every
one to preserve the denominator. The hash detects changes between stages. It does
not independently prove when an observation was first seen.

## What to read next

- `review.csv` gives rank, period in days, epoch in BTJD, duration in hours,
  depths in parts per million, coverage and repeat flags. Scores are margins.
  They have no calibrated mapping to a planet probability.
- `reserve.json` contains the wider and narrower aperture tests, measurements,
  file metadata and errors. The test uses the discovery period, epoch and duration
  unchanged. A `fixed` repeat requires at least three events, signal to noise of
  four overall and 2.5 after dropping the largest positive contribution to
  the inverse-variance weighted sum of depths. `supported`
  additionally requires three events and signal to noise of three in the raw
  aperture, and a reserve-to-discovery depth ratio between 0.35 and 2.5.
- `available=false` means too little usable reserve data. The field cannot rule
  out a transit. A repeat still requires [catalog checks](CATALOGS.md), [prior
  searches](LITERATURE.md), [alternative periods](AUDIT.md) and [source
  localization](EXTERIOR.md). The CSV deliberately withholds a planet radius.
  Use the [worked example](CANDIDATE.md) to see how to test competing explanations.

## Check the full path with eight stars

Use [these eight inputs](results/try-eight.json) as `stars.json` in the
three steps above. They include the named case, a neighbor mix-up, the two
highest combined ranks and four stars spaced through the list of target IDs
in the original batch. This is a software check on previously seen examples.

In the check run, the detector used 75 of 76 requested discovery visits.
All eight 40-number inputs and all 16 base and trained margins matched the
original measurements with fresh H200 inference. The verifier used all 41
reserved visits. The four aperture summaries and the decisions matched the
saved results for each star. Four signals met the fixed-repeat rule. Use the
[complete surveys](SURVEYS.md) for a performance estimate.
