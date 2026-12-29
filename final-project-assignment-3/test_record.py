"""Tests of record.py: python -m pytest test_record.py"""
import json

import numpy as np
import pytest

import grid
import lessons
import record
import why
from bench import T_END
from fast import LIBRARY
from grid import building, passengers
from ours import OurSim

SCENARIO = (10, 4, "lunch", 1.0)


def same(a, b):
    return a.pcar == b.pcar and all(np.array_equal(x, y, equal_nan=True)
                                    for x, y in ((a.board_t, b.board_t), (a.alight_t, b.alight_t)))


@pytest.fixture(scope="module")
def run():
    return record.RecordedSim(building(10, 4), passengers("verify", *SCENARIO, 0), T_END, load_price=0.15).run()


def test_recording_changes_nothing(run):
    assert same(run, OurSim(building(10, 4), passengers("verify", *SCENARIO, 0), T_END, load_price=0.15).run())


@pytest.mark.skipif(not LIBRARY.exists(), reason="build core.dll first (see fast.py)")
def test_example_is_the_one_of_the_notes():
    scenario, rep, _ = lessons.EXAMPLE
    for car, expected in zip((lessons.CAR_B, lessons.CAR_A), lessons.both_runs()):
        sim = record.RecordedExample(building(*scenario[:2]), passengers("why", *scenario, rep), T_END, load_price=why.PRICE)
        sim.car = car
        assert same(sim.run(), expected)


def test_recording_is_possible_in_a_real_building(run):
    """Each flight starts where the last one ended, doors open only between flights, and people step in
    and out only while the doors are open."""
    for flights, stops in zip(run.flights, run.stops):
        for a, b in zip(flights, flights[1:]):
            assert a[2] == b[1] and a[3] <= b[0]
        for start, _, _, closed in stops:
            assert closed is None or not any(f[0] < closed - 1e-9 and (f[3] or 1e9) > start + 1e-9 for f in flights)
    for p, second in run.stepped_in.items():
        assert any(opened - 1e-9 <= second and (close is None or second <= close + 1e-9)
                   for _, opened, close, _ in run.stops[run.pcar[p]]), p
        assert run.at[p] <= second and not run.alight_t[p] < second


def test_hour_is_chosen_by_the_rule():
    rep, here, mean, saved = record.typical(record.HOURS[1])
    assert mean == pytest.approx(67.5, abs=0.1) and here == pytest.approx(100 * (saved[1] / saved[0] - 1))
    diff = grid.difference(grid.table(grid.load_rows("check"), "RT900")[1])[:, 1]
    assert grid.GRID[int(diff.argmax())] == record.HOURS[1]        # it is the largest loss, as the page says


def test_page_holds_the_runs(tmp_path):
    html = record.make_page(tmp_path / "demo.html").read_text(encoding="utf-8")
    assert record.PLACE not in html and "src=" not in html          # one file, nothing to load
    scenes = json.loads(html[html.index("const D=") + 8:html.index(",H=3.6")])
    assert [s["kind"] for s in scenes] == ["example", "hour", "hour"]
    assert scenes[2]["all"] == {"won": 330, "of": 360, "mean": -5.2}
    times = [[next(p[6] - p[1] for p in r["people"] if p[0] == i) for r in scenes[0]["runs"]] for i in scenes[0]["marked"]]
    assert np.allclose(times, [[35.7, 42.6], [56.8, 29.5]], atol=0.06)
