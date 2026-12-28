"""Checks of the official run's statistics and guards. No official result is computed here."""
import numpy as np
import pytest

import official
from official import BUILDINGS, METHODS, PEAK_SCENARIOS, SCEN, difference, interval, problems, resampled, verdict


def rows(reps=2):
    return [{"building": BUILDINGS[b].name, "pattern": SCEN[s][1], "load": SCEN[s][2], "rep": rep,
             "method": m, "n": 100 + rep, "RT900": 50.0, "R600": 10.0, "over_900": 0.0}
            for b, s in PEAK_SCENARIOS for rep in range(reps) for m in METHODS]


def test_the_design_is_the_one_in_the_protocol():
    assert len(PEAK_SCENARIOS) == 36
    assert len(PEAK_SCENARIOS) * official.REPS["run"] * len(METHODS) == 1440
    assert (official.LOAD_PRICE, official.BETWEEN_ZONES) == (0.1, "faster")


def test_difference_is_the_ratio_of_the_means():
    values = np.array([[[100.0, 80.0], [300.0, 280.0]]])        # means 200 and 180
    assert difference(values) == pytest.approx([-10.0])


def test_both_methods_use_the_same_repetitions():
    zoning = np.random.default_rng(0).uniform(50, 500, (3, 20))
    values = np.stack([zoning, 0.9 * zoning], axis=-1)          # always exactly 10 % faster
    assert resampled(values) == pytest.approx(-10.0)            # false if the pairs were broken


def test_interval_covers_only_the_picked_scenarios():
    values = np.ones((2, 20, 2))
    values[0, :, 1], values[1, :, 1] = 0.8, 1.5
    samples = resampled(values)
    assert interval(samples, np.array([True, False])) == pytest.approx([-20, -20])
    assert interval(samples, np.array([True, True])) == pytest.approx([15, 15])


@pytest.mark.parametrize("low, high, expected", [
    (-7, -3, "our method won"), (3, 7, "Zoning won"), (-1, 1, "no decision"), (-1, 0, "no decision")])
def test_verdict(low, high, expected):
    assert verdict(low, high) == expected


def test_complete_results_have_no_problems():
    assert problems(rows(), 2) == []


def test_problems_are_found():
    assert problems(rows()[1:], 2) == ["missing or unknown runs"]
    assert problems(rows() + rows()[:1], 2) == ["repeated runs"]
    broken = rows()
    broken[0]["RT900"] = float("nan")
    assert problems(broken, 2) == ["missing values"]
    broken = rows()
    broken[0]["n"] = 1
    assert problems(broken, 2) == ["the two methods did not get the same passengers"]


def test_the_official_run_is_not_repeated(tmp_path, monkeypatch):
    monkeypatch.setattr(official, "RESULTS", tmp_path / "official.csv")
    monkeypatch.setattr(official, "run", lambda mode: pytest.fail("ran again"))
    official.RESULTS.write_text("done")
    with pytest.raises(SystemExit):
        official.official()
