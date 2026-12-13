"""Check the descriptive count of simple background choices and the two-order projections."""

import pytest

from competition.planet.study.extension.logs import pair
from competition.planet.study.extension.measure import attach
from competition.planet.study.extension.space import _projection, structure
from competition.planet.study.extension.test_extension import _example, _output

pytestmark = pytest.mark.cpu


def test_background_counts_exclude_the_intervention():
    local = _example()
    linked = {**local, "edit": [1, "Star {x} adopted. Retire the orbit."]}
    counts = structure(pair(local) + pair(linked))
    assert counts == {"sole_changed": 0, "sole_unchanged": 6, "edit_elsewhere": 1}


def test_projected_mass_responds_to_period_disagreement_but_radius_survives():
    logs = pair(_example())
    item = next(row for row in logs if "-" in row["answer"])
    full = next(row["answer"] for row in logs if "-" not in row["answer"])
    display = _projection(attach(item, _output(item, full, item["answer"])), "tuned")
    assert display["both"] == item["answer"]
    assert display["values"][0] and display["checked"][0] is None
    assert display["values"][1] == display["checked"][1]
