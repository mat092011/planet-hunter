"""Convert measured dips and explicit follow-up decisions into anonymized evidence menus."""

import math
import string
from random import Random

from competition.planet.evidence import baseline, estimate

METHODS = ("signal", "structured", "phrase", "base", "tuned")


def _star(target, source, values):
    m, dm, r, dr = values
    return f"{source} gives the stellar fit of {target} as {m:g}±{dm:g} Msun, {r:g}±{dr:g} Rsun."


def _note(letter, kind, value, text):
    return {"id": letter, "kind": kind, "data": value, "text": text}


def cards(token, signal, hosts, issues, *, context="Q5", revision="Q12", decision=None):
    """Two analyst-written snapshots. The protocol is prescribed, not a quotation from the archive."""
    target = f"Field-{token}"
    rng = Random("evidence:" + token)
    a, b, p, d = rng.sample(string.ascii_uppercase, 4)
    old, new = hosts
    current = _star(target, old[0], old[1])
    updated = _star(target, new[0], new[1]) if new else None
    depth = signal["depth_ppm"]
    if depth <= 0 or depth >= 1e6:
        raise ValueError("No physical dip")
    period = signal["period"]
    # No mass estimate is made from a transit. A period error is not measured by this box search.
    period_note = f"{context} measured a recurrence period of {period:.7g} d for {target}."
    dip_note = f"The {context} dip of {target} is {depth:.6g}±{signal['err_ppm']:.4g} ppm."
    evidence = []
    for stage in ("initial", "review"):
        revised = stage == "review"
        adopt = not revised or not issues
        host_id = b if revised and new else a
        verdict = f"Use the stellar fit in {host_id}."
        if revised and new:
            verdict = f"The fit in {b} replaces {a} for this star."
        if not revised:
            marker = "Retain the period and depth for the first screen."
        elif decision is not None:
            marker = decision
        elif adopt:
            marker = f"{revision} review passed. Keep both {p} and {d} for the transit interpretation."
        else:
            marker = f"{revision} review found {', '.join(issues)}. Set aside {p} and {d} for planet estimates."
        notes = [
            _note(a, "host", old[1], f"{current} {marker}"),
            _note(p, "period", [period, None, "d"], f"{period_note} {verdict}"),
            _note(d, "depth", [depth, signal["err_ppm"], "ppm"], dip_note),
        ]
        if revised and new:
            notes.append(_note(b, "host", new[1], updated))
        rng.shuffle(notes)
        evidence.append(
            {
                "id": f"{token}-{stage}",
                "target": target,
                "stage": stage,
                "notes": notes,
                "claims": {},
                "answer": [host_id, p if adopt else "-", d if adopt else "-", "-"],
            }
        )
    return evidence


def read_card(card, predictions):
    outputs = {"structured": card["answer"], "phrase": baseline(card), **predictions}
    if set(outputs) != set(METHODS[1:]) or any(ids[-1] != "-" for ids in outputs.values()):
        raise ValueError("Expected the two frozen models, no RV data")
    return {key: estimate(card, ids) for key, ids in outputs.items()}


def score(signal, result):
    """The signal-only screen uses quoted BLS S/N. Rank reviewed records by support and physical plausibility."""
    if result is None:
        return signal["grid_snr"]
    size = result["result"]["radius"]["value"]
    if any(key == "-" for key in result["ids"][:3]) or size is None or size > 22:
        return None
    # Prefer individually repeatable, smaller shapes over very deep eclipses with high photometric S/N.
    return math.log1p(max(0.0, signal["weakest_drop_snr"])) / (1 + (size / 12) ** 2)


def rank(rows, method):
    return sorted(
        (row for row in rows if row["scores"][method] is not None),
        key=lambda r: (-r["scores"][method], r["id"]),
    )
