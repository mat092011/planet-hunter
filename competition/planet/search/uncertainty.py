"""Paired uncertainty estimates for the first external repeat survey, plus a batch ledger.

Reuse the measured samples and fixed rankings. No search, training, or outcome changes.
Averages across batches are descriptive. A repeated dip need not be planetary.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
MODEL = "e3s3217"
KEYS = (MODEL, "base", "trees", "snr")
STATS = ("top20", "top100", "fixed100", "ap", "auroc")


def read(f):
    return json.loads(f.read_bytes())


def scoring(rows, method):
    """Reuse the original TIC tie-break for rank counts. Threshold metrics group exact ties."""
    ordered = sorted(range(len(rows)), key=lambda j: rows[j]["ranks"][method])
    scores = np.asarray([rows[j]["scores"][method] for j in ordered])
    tics = np.array([rows[j]["tic"] for j in ordered])
    if not np.array_equal(np.lexsort((tics, -scores)), np.arange(len(rows))):
        raise ValueError(f"{method} order mismatch")
    y = np.array([rows[j]["repeat"] in ("fixed", "independent") for j in ordered])
    fixed = np.array([rows[j]["repeat"] == "fixed" for j in ordered])
    ends = np.r_[scores[:-1] != scores[1:], True]

    def score(weight):
        w = weight[:, ordered]
        count = np.cumsum(w, axis=1)
        if np.min(count[:, -1]) < 100:
            raise ValueError("Not enough rows")

        def review(k, label):
            return np.sum((np.minimum(count, k) - np.minimum(count - w, k)) * label, axis=1)

        tp = np.cumsum(w * y, axis=1)[:, ends]
        at = count[:, ends]
        fp = at - tp
        if not (np.all(tp[:, -1] > 0) and np.all(fp[:, -1] > 0)):
            raise ValueError("One-class sample")
        pos = np.diff(tp, prepend=0, axis=1)
        neg = np.diff(fp, prepend=0, axis=1)
        ap = np.sum(tp / np.maximum(at, 1) * pos, axis=1) / tp[:, -1]
        auc = np.sum((tp - 0.5 * pos) * neg, axis=1) / (tp[:, -1] * fp[:, -1])
        return np.stack((review(20, y), review(100, y), review(100, fixed), ap, auc), axis=1)

    return score


def summary(samples):
    ci = np.quantile(samples, [0.025, 0.975], axis=0)
    return {k: [float(x) for x in ci[:, j]] for j, k in enumerate(STATS)}


def paired(rows, groups, n, seed):
    score = {k: scoring(rows, k) for k in KEYS}
    unit = np.ones((1, len(rows)), dtype=np.int64)
    measured = {k: dict(zip(STATS, fn(unit)[0].tolist(), strict=True)) for k, fn in score.items()}
    clusters, idx = np.unique(groups, return_inverse=True)
    total = len(clusters)
    rng = np.random.default_rng(seed)
    chunks = {k: [] for k in KEYS}
    for lo in range(0, n, 48):
        freq = rng.multinomial(total, np.ones(total) / total, size=min(48, n - lo))[:, idx]
        for k, fn in score.items():
            chunks[k].append(fn(freq))
    sims = {k: np.concatenate(seq) for k, seq in chunks.items()}
    return {
        "draws": n,
        "seed": seed,
        "units": total,
        "point": measured,
        "intervals": {k: summary(a) for k, a in sims.items()},
        "forecast_minus": {k: summary(sims[MODEL] - sims[k]) for k in KEYS[1:]},
    }


def verify(root, key):
    saved = read(HERE / f"{key}.lock.json")
    for path in (f"{key}.json", f"{key}.ranked.json", f"{key}.raw.json"):
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != saved["hashes"][path]:
            raise ValueError("Wrong saved results")
    ranked = {r["tic"]: r for r in read(root / f"{key}.ranked.json")}
    report = read(root / f"{key}.outcomes.json")
    rows = report["rows"]
    if len(rows) != len(ranked) or len({r["tic"] for r in rows}) != len(rows):
        raise ValueError("Incomplete outcome list")
    for r in rows:
        a = ranked[r["tic"]]
        if any(a[k] != r[k] for k in ("scores", "ranks", "survey")):
            raise ValueError("Post-reveal change")
    return report


def calc(root, draws):
    group = {}
    all_ids = []
    for key in ["external"] + [f"mission{j}" for j in range(1, 10)]:
        data = verify(root, key)
        group[key] = data["rates"]["all"]
        all_ids.extend(r["tic"] for r in data["rows"])
    rows = verify(root, "external")["rows"]
    positions = {r["tic"]: (r["ra"], r["dec"]) for r in read(root / "external.json")}
    sky = []
    for r in rows:
        ra, dec = positions[r["tic"]]
        band = int(np.floor((np.sin(np.radians(dec)) + 1) * 5))
        sky.append(int(ra // 10) + 36 * min(9, band))
    result = {
        "cohorts": group,
        "n_profiles": len(all_ids),
        "n_unique": len(set(all_ids)),
        "star": paired(rows, np.arange(len(rows)), draws, 80584),
        "region": paired(rows, sky, draws, 13164),
    }
    for k in KEYS:
        expected = group["external"]["methods"][k]
        values = [
            expected["top20"]["recovered"],
            expected["top100"]["recovered"],
            expected["top100"]["fixed"],
            expected["ap"],
            expected["auroc"],
        ]
        np.testing.assert_allclose(list(result["star"]["point"][k].values()), values, atol=1.0e-12, rtol=0)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--draws", type=int, default=3000)
    args = p.parse_args()
    base = args.root / "forecast"
    report = calc(base, args.draws)
    (base / "uncertainty.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    sys.stdout.write(f"{report['n_unique']}/{report['n_profiles']} distinct targets\n")
