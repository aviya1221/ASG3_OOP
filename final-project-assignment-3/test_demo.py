"""Tests of demo.py: python -m pytest test_demo.py"""
import subprocess

import pytest

import demo
import grid
from fast import LIBRARY


def saved_rows():
    return [r for r in grid.load_rows("check") if r["rep"] == 0 and r["floors"] == 10]


def test_sample_covers_every_building_traffic_and_load():
    assert len(demo.SAMPLE) == len(set(demo.SAMPLE)) == 60
    assert {sc[:2] for sc in demo.SAMPLE} == {sc[:2] for sc in grid.GRID}
    for traffic in grid.TRAFFIC:
        assert {sc[3] for sc in demo.SAMPLE if sc[2] == traffic} == set(grid.LOADS)


def test_a_small_difference_is_found():
    rows, saved = saved_rows(), saved_rows()
    assert demo.compare(rows, saved) == (len(rows), [])
    rows[3]["R600"] += 1e-9
    rows[7]["choices"] += 1
    equal, different = demo.compare(rows, saved)
    assert equal == len(rows) - 2 and len(different) == 2


def test_a_run_that_was_not_saved_is_found():
    rows = saved_rows()
    assert demo.compare(rows, rows[1:])[0] == len(rows) - 1


@pytest.mark.parametrize("compiled", (True, False))
def test_full_repeats_both_stages(compiled, monkeypatch, tmp_path, capsys):
    """The whole path on six small scenarios. The price is fixed, because six scenarios cannot choose it."""
    if compiled and not LIBRARY.exists():
        pytest.skip("build core.dll first (see fast.py)")
    monkeypatch.setattr(grid, "GRID", [(10, 3, t, x) for t in grid.TRAFFIC for x in (0.5, 0.7)])
    monkeypatch.setattr(grid, "REPS", 4)
    monkeypatch.setattr(grid, "WORKERS", 2)
    monkeypatch.setattr(grid, "choose", lambda prices, diff: 0.15)
    monkeypatch.setattr(demo, "LOADS", (0.5, 0.7))
    monkeypatch.setattr(demo, "REPEATED", tmp_path)
    monkeypatch.setattr(demo, "build_core", lambda: compiled)
    assert demo.full()
    assert {p.name for p in tmp_path.iterdir()} == {"grid-search.csv.gz", "grid-check.csv.gz"}
    text = capsys.readouterr().out
    assert "192 of 192 runs" in text and "72 of 72 runs" in text and ("plain Python" in text) != compiled


def test_without_a_compiler_it_goes_on_in_python(monkeypatch, tmp_path):
    def fail(command, check):
        raise subprocess.CalledProcessError(1, command)
    monkeypatch.setattr(demo, "LIBRARY", tmp_path / "core.dll")
    monkeypatch.setattr(demo.subprocess, "run", fail)
    assert demo.build_core() is False
