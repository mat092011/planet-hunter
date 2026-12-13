"""Assemble a portable lab notebook from real, previously scored observations."""

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np

from competition.planet.search import aperture, prospect, qlp, rediscover, replay_cube, residual, tess
from competition.planet.search import photometry as ph

HERE = Path(__file__).parent
MODEL = "e3s3217"


def read(path):
    return json.loads(path.read_bytes())


def find(path, tic):
    with path.open() as handle:
        return next(r for r in map(json.loads, handle) if r["tic"] == tic)


def compact(keys, data):
    return {k: data.get(k) for k in keys.split()}


def measurement(d):
    return compact("depth_ppm err_ppm snr positive n", d)


def profile(curves, p, count=37, limit=1.85):
    """Plot estimates only. No rejection, resorting, adjustment of clocks or significance calculation."""
    c = ph.join(curves)
    phase = ph.phase(c.time, p["period"], p["epoch"]) / p["duration"]
    k = np.floor((phase + limit) / limit / 2 * count).astype(int)
    use = (k >= 0) & (k < count)
    i = k[use]
    weights = c.error[use] ** -2
    total = np.bincount(i, weights=weights, minlength=count)
    vals = np.bincount(i, weights=weights * c.flux[use], minlength=count)
    samples = np.bincount(i, minlength=count)
    return [
        [round(float(v * 1e6 / w), 1) if w else None, int(n)] for v, w, n in zip(vals, total, samples, strict=True)
    ]


def short_curve(curve):
    return [[round(float(t), 5), round(float(s) * 1e6, 1)] for t, s in zip(curve.time, curve.flux, strict=True)]


def sensor(images):
    # Compact out-of-transit detector cutout with a marked target, kept in array coordinates.
    k = max((q for q in images if "out_of_transit" in q), key=lambda q: q["sector"])
    return {
        "sector": k["sector"],
        "center": k["target_px"],
        "field": np.round(np.asarray(k["out_of_transit"]), 3).tolist(),
        "diff": np.round(np.asarray(k["difference"]), 4).tolist(),
    }


def snapshot(tic, p, initial, repeat, first, check, images):
    primary = [c for _, _, c in initial]
    reserved = [c for _, _, c in repeat]
    return {
        "id": str(tic),
        "name": f"TIC {tic}",
        "source": "TESS",
        **compact("period epoch duration", p),
        "first": measurement(first),
        "check": measurement(check),
        "search": profile(primary, p),
        "held": profile(reserved, p),
        "extent": 1.85,
        "pixels": sensor(images) if images else None,
        "sectors": [sorted(m["sector"] for m, _, _ in x) for x in (initial, repeat)],
        "cadences": [sum(len(c.time) for c in group) for group in (primary, reserved)],
        "light": short_curve(reserved[-1]),
        "lightTitle": f"Sector {repeat[-1][0]['sector']}",
        "lightUnit": "BTJD",
    }


def open_lead(root):
    tic = 148273987
    src = root / "leads" / str(tic)
    early = read(src / "early.json")
    future = read(src / "S109.json")
    pixels = read(src / "S109_pixels.json")
    choice = next(r for r in rediscover.campaigns(root / "warmB") if r["tic"] == tic)
    cache = root / "photometry"
    data = rediscover.collection(choice, None, cache, offline=True)
    p = early["fit"]
    meta = future["meta"]
    raw = replay_cube.read(meta, cache, offline=True)
    check = ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.75)
    initial = [(m, r, c) for _, m, r, c in data]
    if sorted(m["sector"] for m, _, _ in initial) != [6, 7, 33, 34, 61, 87, 88] or meta["sector"] != 109:
        raise ValueError("Check sectors")
    first = {"depth_ppm": p["depth_ppm"], "err_ppm": p["depth_ppm_err"], "n": early["recurrence"]["n"]}
    summary = future["bands"]["flux"]
    result = snapshot(tic, p, initial, [(meta, raw, check)], first, {**summary, "n": len(summary["events"])}, [pixels])
    result["checks"] = [compact("mid depth floor cycle", e) for e in summary["events"]]
    result["controls"] = summary["controls"]
    return result


def binary_lead(root):
    tic = 178870190
    pair = read(root / "leads/178870190/pair.json")
    receipt = read(HERE / "sector113.lock.json")
    p = receipt["fit"]
    if pair["tic"] != tic or any(pair["qlp_shape"]["fit"][k] != v for k, v in p.items()):
        raise ValueError("Check pair ephemeris")
    cache = root / "photometry"
    initial, repeat = [], []
    images = [read(root / "warmG/pixels/178870190-S89-cube.json")]
    for m in sorted(pair["receipts"]["QLP"], key=lambda a: a["sector"]):
        source, raw = qlp.download(m["name"], None, cache)
        if source["sha256"] != m["sha256"]:
            raise ValueError("Historical observation changed")
        initial.append((m, raw, ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.75)))
        meta, stamp = aperture.remeasure(m, None, cache)
        if receipt["prior_sha256"][str(m["sector"])] != meta["sha256"]:
            raise ValueError("Image changed")
        repeat.append((meta, stamp, ph.flatten(stamp["time"], stamp["flux"], stamp["err"], window=0.75)))
    primary = pair["depths"]["images"]["flux"]
    result = snapshot(tic, p, initial, repeat, pair["depths"]["QLP"]["flux"]["primary"], primary["primary"], images)
    result["checks"] = sorted(
        (compact("mid depth floor cycle sector", e) for e in primary["events"]), key=lambda x: x["mid"]
    )
    result["hosts"] = {
        name: {
            **compact("radius_earth light_share mass_solar radius_solar duration_h", h["nominal"]),
            "range": h["radius_range_earth"],
        }
        for name, h in pair["hosts"].items()
    }
    result["future"] = receipt["cycle_btjd"]
    return result


def companion(root):
    tic = 82452140
    folder = root / "additional"
    choice = read(folder / "results.json")[0]
    if choice["tic"] != tic or choice["ranks"][MODEL] != 1:
        raise ValueError("Unexpected first rank")
    job = next(j for j in read(folder / "residual.json") if j["tic"] == tic)
    first = find(folder / "residual.jsonl", tic)
    second = find(folder / "reserve.jsonl", tic)
    p = first["peaks"][choice["index"]]
    images = read(folder / "pixels/82452140-locked.json")["sectors"]
    groups = []
    for src in first, second:
        data = []
        for m in src["observed"]:
            loader = qlp if m.get("product") == "QLP" else tess
            meta, raw = loader.download(m["name"], None, root / "photometry")
            if m["sha256"] != meta["sha256"]:
                raise ValueError("Changed observation")
            data.append((m, raw, residual.trimmed(raw, job["mask"])[0]))
        groups.append(data)
    return snapshot(tic, p, *groups, p, choice["check"], images)


def variable(root, r):
    tic = r["tic"]
    p = r["ephemeris"]
    folder = root / r["source"]
    images = read(folder / f"pixels/{tic}-joint.json")["sectors"]
    check = read(root / "leads" / str(tic) / "waveE-held.json")
    if check["prediction_sha256"] != prospect.digest(HERE / "waveE.lock.json"):
        raise ValueError("Timing mismatch")
    groups = []
    for sectors in (r["used"], r["new"]):
        data = []
        for s in sorted(sectors):
            meta, raw = qlp.download(qlp.pattern(s).format(tic=tic), None, root / "photometry")
            curve = ph.flatten(raw["time"], raw["flux"], raw["err"], window=0.8)
            data.append((meta, raw, curve))
        groups.append(data)
    return snapshot(tic, p, *groups, {"depth_ppm": r["earlier_depth_ppm"]}, check["measurements"]["flux"], images)


def log(card):
    if not card:
        return None
    outputs = {}
    for model in ("base", "tuned", "structured"):
        r = card["outputs"][model]
        outputs[model] = {"ids": r["ids"], "radius": r["result"]["radius"]["value"]}
    return {
        "outputs": outputs,
        "expected": card["answer"],
        "notes": [compact("id text kind", n) for n in card["notes"]],
    }


def kepler(root):
    raw = read(root / "blind/photometry.json")
    summary = read(root / "blind/summary.json")
    info = read(root / "kepler/labels.json")
    marked = read(root / "blind/locked.json")["rows"]
    if (
        prospect.digest(root / "blind/locked.json") != summary["lock"]
        or prospect.digest(root / "kepler/labels.json") != summary["labels"]
    ):
        raise ValueError("Kepler inputs changed")
    cases = []
    for d, entry in zip(raw, marked, strict=True):
        i = d["id"]
        label = info[i]
        p = d["first"]
        if entry["id"] != i:
            raise ValueError("Wrong note")
        record = {
            "id": i,
            "name": label["name"] or label["koi"],
            "source": "Kepler",
            "koi": label["koi"],
            "label": label["label"],
            "reference": label["period"],
            **compact("period epoch duration", p),
            "issues": entry["issues"],
            "first": measurement(p),
            "check": measurement(d["fixed"]),
            "search": d["primary_fold"],
            "held": d["held_fold"],
            "extent": 3,
            "cadences": d["samples"],
            "sectors": [[5], [12]],
            "before": log(entry["before"]),
            "after": log(entry["after"]),
        }
        if i.startswith("demo"):
            record.update(light=d["light"], lightTitle="Quarter 5", lightUnit="BKJD")
        cases.append(record)
    return cases, summary


def forecast(root, part):
    r = read(root / f"forecast/{part}.outcomes.json")
    names = [MODEL, "base", "trees", "snr"]
    return {
        "summary": r["rates"]["all"],
        "rows": [[a["tic"], a["repeat"], *[a["ranks"][k] for k in names]] for a in r["rows"]],
    }


def audit(folder):
    """Keep the original rankings and initial follow-up warnings in the viewer."""
    data = read(folder / "summary.json")
    data["rows"] = []
    seen = set()
    for batch in data["followup"]:
        signal = read(folder / batch / "signals.json")
        if len(signal) != data["followup"][batch]["n"]:
            raise ValueError(f"Check count for {batch}")
        for r in signal:
            i = r["tic"]
            if i in seen:
                raise ValueError("Repeated TIC in fixed catalog")
            seen.add(i)
            data["rows"].append(
                [
                    str(i),
                    batch,
                    round(r["period"], 9),
                    round(r["depth_ppm"], 2),
                    r["supported"],
                    r["position"],
                    round(r["offset_arcsec"], 2) if r["offset_arcsec"] is not None else None,
                    r["flags"],
                    r["ranks"],
                ]
            )
    return data


def records(root):
    archive, score = kepler(root)
    cases = [binary_lead(root), open_lead(root), companion(root), *archive[:2]]
    for r in read(HERE / "waveE.lock.json")["forecasts"]:
        cases.append(variable(root, r))
    if (root / "display/extra.json").is_file():
        cases = read(root / "display/extra.json") + cases
        for case in cases:
            if case["id"] == "294671640":
                case["gaia"] = read(HERE / "results/scan_view.json")
    if (root / "display/new-cases.json").is_file():
        extra = read(root / "display/new-cases.json")
        cases = cases[:2] + [extra[0], extra[-1], extra[-2], *extra[1:-2]] + cases[2:]
    if len({r["id"] for r in cases}) != len(cases):
        raise ValueError("Repeated featured star")
    data = {
        "cases": cases,
        "archive": archive[2:],
        "kepler": score,
        "forecast": {
            part: forecast(root, part)
            for part in ("external", *(f"mission{n}" for n in range(1, 10)))
            if (root / f"forecast/{part}.outcomes.json").is_file()
        },
        "scout": read(root / "scout2/test.metrics.json"),
        "companions": [
            [
                a["tic"],
                a["index"],
                round(a["period"], 8),
                round(a["depth"]),
                a["fixed"],
                a["approximate"],
                bool(a["check"]),
                *[a["ranks"][k] for k in (MODEL, "base", "trees", "snr")],
            ]
            for a in read(root / "additional/results.json")
        ],
        "sensitivity": {
            q: read(root / f"deep/{q}.controls.json")["summary"]
            for q in ("known", "injected", "injectedlarge", "injectedbright")
        },
        "deep": {p.parent.name: read(p) for p in sorted((root / "deep").glob("*/metrics.json"))},
    }
    if (root / "forecast/uncertainty.json").is_file():
        data["uncertainty"] = read(root / "forecast/uncertainty.json")
    if (root / "display/reader/metrics.json").is_file():
        data["fieldReader"] = read(root / "display/reader/metrics.json")
        for r in read(root / "display/reader/joined.json"):
            for case in cases:
                if str(r["tic"]) == case["id"]:
                    case.update(before=log(r["before"]), after=log(r["after"]))
    if (root / "screen/archive.metrics.json").is_file():
        data["filter"] = {
            "injected": read(root / "screen/simtest/metrics.json"),
            "archive": read(root / "screen/archive.metrics.json"),
            "surveys": {p.parent.name: read(p) for p in sorted((root / "screen").glob("sky*/metrics.json"))},
        }
    if (root / "packets/audit/summary.json").is_file():
        data["audit"] = audit(root / "packets/audit")
    return data


def build(root, dest, original=None):
    dest.mkdir(exist_ok=True, parents=True)
    data = records(root)
    if original is not None:
        if not (original / "index.html").is_file() or original.resolve() == dest.resolve():
            raise ValueError("Check original study directory")
        earlier = dest / "original"
        earlier.mkdir(exist_ok=True)
        for path in original.iterdir():
            if path.is_file() and not path.is_symlink() and path.suffix in (".html", ".css", ".js", ".svg"):
                # Preserve the original experiment. Its staging links now point at
                # the intended public competition branch in the new viewer only.
                body = path.read_bytes().replace(
                    b"https://github.com/mat092011/halo-private/tree/planet-v2/",
                    b"https://github.com/mat092011/halo/tree/planet-hunter/",
                )
                body = body.replace(
                    b"github.com/mat092011/halo/tree/planet-hunter/competition/planet/study/distance/results/answers.jsonl",
                    b"github.com/mat092011/halo/blob/planet-hunter/competition/planet/study/distance/results/answers.jsonl",
                )
                (earlier / path.name).write_bytes(body)
        data["original"] = True
    js = "window.OBSERVATIONS=" + json.dumps(data, allow_nan=False, separators=(",", ":")) + ";\n"
    (dest / "observations.js").write_text(js, encoding="utf-8", newline="\n")
    for path in (HERE / "site").glob("*"):
        if path.is_file() and path.suffix in (".html", ".css", ".svg", ".js"):
            shutil.copyfile(path, dest / path.name)
    sys.stdout.write(f"Rendered {len(js)} bytes of observations\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--dest", type=Path, required=True)
    p.add_argument("--original", type=Path)
    a = p.parse_args()
    build(a.root, a.dest, a.original)
