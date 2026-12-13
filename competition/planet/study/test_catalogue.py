"""Exercise the archive filters and fictional edits on artificial Sun and Earth fixtures only."""

import csv
import io
from collections import Counter
from itertools import batched

import pytest

from competition.planet.study.catalogue import FIELDS, REVIEWS, agreement, inputs, packets, read_archive
from competition.planet.study.residuals import residuals

pytestmark = pytest.mark.cpu


def _example(name: str) -> dict:
    row = {
        "pl_name": name,
        "hostname": f"Host {name}",
        "pl_refname": '<a href="https://example.org/abs/2020xx/abstract">Example et al.</a>',
        "st_refname": "Example et al.",
        "rowupdate": "2020-01-01",
        "pl_pubdate": "2020-01",
        "releasedate": "2020-02-01",
        "default_flag": "1",
        "tran_flag": "1",
        "rv_flag": "1",
        "pl_bmassprov": "Mass",
        "pl_orbeccen": "0",
        "pl_orbincl": "90",
        "pl_orbeccenlim": "0",
        "pl_orbincllim": "0",
    }
    for k, value in zip(FIELDS, ("1", "1", "365.25", "0.008405", "0.08946", "1", "1"), strict=True):
        row.update({k: value, k + "err1": "0.00001", k + "err2": "-0.00002", k + "lim": "0"})
    return row


def _archive(**overrides) -> bytes:
    a, b = _example("A"), _example("B")
    b.update(overrides)
    file = io.StringIO()
    writer = csv.DictWriter(file, fieldnames=list(a))
    writer.writeheader()
    writer.writerows([a, b])
    return file.getvalue().encode()


def test_reference_magnitudes_and_provenance():
    rows, meta = read_archive(_archive())
    assert meta["sources"][0]["planet_reference"] == "Example et al. [2020xx]"
    assert meta["sources"][0]["sha256"] != meta["sources"][1]["sha256"]
    assert agreement(rows)["planets"] == agreement(rows)["distinct_hosts"] == 2
    assert max(agreement(rows)["median_absolute_fractional_difference"].values()) < 0.001
    data, claims = inputs(rows[0])
    assert data["depth"] == [0.008405, 0.00002, "%"]
    assert data["rv"] == [0.08946, 0.00002, "m/s"]
    assert claims["mass"] == [1, 0.00002]


@pytest.mark.parametrize(
    ("key", "value", "reason"),
    [
        ("pl_bmassprov", "M-R relationship", "mass measurement"),
        ("pl_rvamplim", "1", "bound"),
        ("pl_masseerr2", "0", "two-sided"),
        ("pl_orbeccen", "0.051", "Orbit"),
        ("pl_orbincl", "95", "Orbit"),
        ("pl_trandep", "1.01", "Depth"),
        ("pl_orbeccenlim", "-1", "bound"),
        ("pl_name", "A", "unique"),
        ("hostname", "Host A", "distinct named"),
    ],
)
def test_ineligible_row_stops_the_run(key, value, reason):
    with pytest.raises(ValueError, match=reason):
        read_archive(_archive(**{key: value}))


def test_exactly_one_hold_per_system():
    rows = [_example(f"S{i}") for i in range(80)]
    simulated = packets(rows)
    assert len({r["target"] for r in simulated}) == 80
    frequencies = Counter()
    for a, b in batched(simulated, 2):
        assert a["claims"] == b["claims"]
        admitted, held = sorted((a, b), key=lambda r: r["answer"].count("-"))
        assert "-" not in admitted["answer"]
        assert held["answer"].count("-") == 1
        focus = held["answer"].index("-")
        frequencies[a["scenario"], focus] += 1
        changes = []
        for left, right in zip(admitted["notes"], held["notes"], strict=True):
            for key in ("id", "kind", "data"):
                assert left[key] == right[key]
            if left["text"] != right["text"]:
                changes.append(right)
        assert len(changes) == 1
        assert (changes[0]["id"] == admitted["answer"][focus]) == (a["scenario"] == "filing")
    assert frequencies == Counter({(review, i): 5 for review in REVIEWS for i in range(4)})


def test_exploratory_bins_retain_every_planet_and_sign():
    rows = [_example(f"S{i}") for i in range(4)]
    for row, ratio in zip(rows, (1.0, 0.98, 1.1, 0.5), strict=True):
        row["pl_masse"] = str(ratio)
    summary = residuals(rows)
    assert summary["counts"] == {"mass": [1, 1, 1, 1], "radius": [4, 0, 0, 0]}
    results = summary["fractional_differences"]
    assert [r["planet"] for r in results] == [r["pl_name"] for r in rows]
    assert results[1]["mass"] > 0 and results[2]["mass"] < 0
