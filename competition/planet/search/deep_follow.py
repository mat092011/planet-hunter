"""Follow-up of every fixed repeat. Refit on opened data and preserve extra visits."""

import argparse
import concurrent.futures
import json
import sys
from pathlib import Path

from competition.planet.search import deep, hosts, prospect, qlp, residual, tess, transit_fit

HERE = Path(__file__).parent


def read(path):
    return json.loads(path.read_bytes())


def model_rank(record):
    ranks = record["ranks"]
    return ranks["forecast"] if "forecast" in ranks else ranks["e3s3217"]


def subset(dest):
    lock = read(HERE / (dest.name + ".lock.json"))
    if any(prospect.digest(dest / k) != v for k, v in lock["hashes"].items()):
        raise ValueError("Check prior")
    leads = prospect.unique(read(dest / "leads.json"))
    results = [x for x in read(dest / "results.json") if x["fixed"]]
    results.sort(key=model_rank)
    signals = {r["tic"]: {**leads[r["tic"]], "ranks": r["ranks"]} for r in results}
    with (dest / "repeats.jsonl").open() as stream:
        for line in stream:
            q = json.loads(line)
            if q["tic"] in signals:
                signals[q["tic"]]["repeat_meta"] = q["observed"]
    return signals


def series(cache, star, field="flux", client=None):
    data = []
    for group, obs in [("search", star["observed"]), ("check", star["repeat_meta"])]:
        for original in obs:
            download = tess.download if original.get("product") == "SPOC2" else qlp.download
            meta, raw = download(original["name"], client, cache)
            if meta["sha256"] != original["sha256"] or meta["tic"] != star["tic"] or meta["sector"] in star["unused"]:
                raise ValueError("Wrong provenance or reused visit")
            c = deep.series(raw, key=field)
            data.append((group, meta, raw, c))
    return data


def prepare(dest, jobs):
    from_cache = dest.parent.parent
    signals = subset(dest)
    folder = dest / "follow"
    folder.mkdir(exist_ok=True)
    file = folder / "hosts.json"
    if not file.exists():
        props = hosts.properties(list(signals), from_cache / "hosts")
        prospect.write_once(file, prospect.encode(props))
    props = read(file)

    def analyze(tic):
        out = folder / f"{tic}.json"
        if out.exists():
            return read(out)
        s = signals[tic]
        p = s["signal"]
        with tess.session() as cli:
            data = series(from_cache / "photometry", s, client=cli)
        odds = residual.details([r[-1] for r in data], p["period"], p["epoch"], p["duration"], full=True)
        theta = hosts.values(props.get(str(tic))) or [None] * 4
        m, dm, r, dr = theta
        try:
            fit = transit_fit.assess(
                data, p["period"], p["epoch"], p["duration"], m, r, mass_error=dm, radius_error=dr
            )
        except (ValueError, RuntimeError, FloatingPointError) as err:
            fit = {"warnings": [str(err)[:110]]}
        info = {
            "tic": tic,
            "host": theta,
            "ranks": s["ranks"],
            "unused": s["unused"],
            "original": odds,
            "trapezoid": fit,
        }
        prospect.write_once(out, prospect.encode(info))
        return info

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for x in pool.map(analyze, signals):
            a = x["trapezoid"]
            f = a.get("fit", {})
            sys.stdout.write(
                f"{x['tic']} {model_rank(x)} {len(x['unused'])} {f.get('period', 0):.7f} {f.get('depth_ppm', 0):.0f} {f.get('ingress_fraction', 0):.3f} {a['warnings']}\n"
            )
            sys.stdout.flush()


def forecast(dest):
    forecasts = []
    if (dest / "extra.jsonl").exists():
        raise ValueError("Fresh visits already opened")
    for tic, s in subset(dest).items():
        if not s["unused"]:
            continue
        file = dest / f"follow/{tic}.json"
        fit = read(file)["trapezoid"].get("fit")
        if fit is None:
            continue
        timing = {k: fit[k] for k in ("period", "duration", "ingress_fraction", "depth_ppm")}
        timing["epoch"] = fit["pivot_epoch"]
        forecasts.append(
            {
                "tic": tic,
                "prior": s["discovery"] + s["held"],
                "extra": s["unused"],
                "timing": timing,
                "fit_sha256": prospect.digest(file),
                **({"product": "SPOC2"} if s["meta"].get("product") == "SPOC2" else {}),
            }
        )
    return {
        "part": dest.name,
        "report": prospect.digest(dest / "results.json"),
        "forecasts": forecasts,
        "method": "All fitted fixed repeats with available extra visits. Apply the saved template and a linear baseline on extra visits. Report all, including weak and failed cases. No timing adjustments.",
    }


def measure(item, cache, session):
    from competition.planet.search import visits  # noqa: PLC0415

    i = item["tic"]
    if set(item["extra"]) & set(item["prior"]):
        raise ValueError("Reused observations")
    if item.get("product") == "SPOC2":
        from competition.planet.search import cadence  # noqa: PLC0415

        src = cache.parent / "cadence" / "patterns.json"
        if prospect.digest(src) != read(HERE / "cadence.lock.json")["hashes"]["patterns.json"]:
            raise ValueError("Unexpected SPOC filenames")
        data, errors = cadence.get(i, item["extra"], read(src), session, cache)
    else:
        data, errors = deep.get(i, item["extra"], session, cache)
    bands = {}
    for field in ("flux", "sap", "small", "large"):
        records = [(m["sector"], r) for m, r, _ in data if field in r]
        if not records:
            continue
        try:
            summary = visits.summary(records, field, item["timing"])
            json.dumps(summary, allow_nan=False)
            bands[field] = summary
        except (ValueError, RuntimeError, FloatingPointError) as err:
            errors.append([field, str(err)[:110]])
    return {
        "tic": i,
        "request": deep.digest(item),
        "errors": errors,
        "observed": [m for m, _, _ in data],
        "bands": bands,
    }


def verify(dest, lock):
    record = read(lock)
    if record["part"] != dest.name or record["report"] != prospect.digest(dest / "results.json"):
        raise ValueError("Wrong measurements")
    out = dest / "extra.jsonl"
    seen = {}
    if out.exists():
        seen = prospect.unique([json.loads(x) for x in out.read_text().splitlines()])
    signals = subset(dest)
    with tess.session() as session, out.open("a", encoding="utf-8") as file:
        for item in record["forecasts"]:
            i = item["tic"]
            if item["extra"] != signals[i]["unused"] or item["fit_sha256"] != prospect.digest(
                dest / f"follow/{i}.json"
            ):
                raise ValueError("Reserve changed")
            if i in seen:
                if seen[i]["request"] != deep.digest(item):
                    raise ValueError("Wrong request")
                continue
            r = measure(item, dest.parent.parent / "photometry", session)
            file.write(json.dumps(r, allow_nan=False, separators=(",", ":")) + "\n")
            file.flush()
            obs = r["bands"].get("flux", {})
            sys.stdout.write(
                f"{i} {len(r['observed'])} visits, {len(obs.get('events', []))} events, depth {obs.get('depth_ppm')} ppm\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=4)
    p.add_argument("step", choices=("refit", "plan", "test"))
    a = p.parse_args()
    file = HERE / (a.root.name + "extra.lock.json")
    if a.step == "refit":
        prepare(a.root, a.jobs)
    elif a.step == "plan":
        record = forecast(a.root)
        prospect.write_once(file, (json.dumps(record, indent=2) + "\n").encode())
        sys.stdout.write(f"{len(record['forecasts'])} additional checks\n")
    else:
        verify(a.root, file)
