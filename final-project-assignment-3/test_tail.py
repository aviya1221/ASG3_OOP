"""Checks of tail.py. No result is computed here."""
import numpy as np
import pytest

import tail
from bench import T_END
from fast import LIBRARY
from grid import job as grid_job
from tail import RUSH, measure

needs_core = pytest.mark.skipif(not LIBRARY.exists(), reason="build core.dll first (see fast.py)")


def test_only_the_measured_passengers_count_and_nobody_is_left_out():
    called = np.array([0.0, 300.0, 400.0, 3599.0, 3600.0])
    never = float("nan")
    found = measure({"t": called, "board": called + [1, 10, never, 20, 1], "alight": called + [1, 30, never, 70, 1]})
    assert found["n"] == 3
    assert found["RT900"] == pytest.approx((30 + 900 + 70) / 3)
    assert found["T95"] == pytest.approx(np.percentile([30, 70, 900], 95))
    assert T_END - 3600 >= tail.LIMIT                       # everyone is followed long enough


@needs_core
def test_the_small_weight_is_only_for_the_busy_morning():
    assert RUSH.sum() == 40
    assert [r["price"] for r in tail.job(((10, 3, "uppeak", 1.15), 0))] == [0.0, 0.05, 0.15]


@needs_core
def test_the_runs_are_those_of_the_check():
    scenario = (10, 3, "lunch", 0.5)
    ours = tail.job((scenario, 0))
    theirs = grid_job(("check", scenario, 0, (0.0, 0.15)))
    assert [r["RT900"] for r in ours] == [r["RT900"] for r in theirs]
