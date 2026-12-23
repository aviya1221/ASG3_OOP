"""System level: method comparison from the evaluation batch, comparison table,
speed and platform (TC-019 with NFR-09, TC-036, TC-046, TC-047).

TC-019 / TC-036 read `results/evaluation/runs.json`, written by
`python -m app.elevator_sim.batch config/run.json` (doc 07 Evaluation Plan)."""
import json
import re
import sys
import time
from dataclasses import replace

import pytest

from app.elevator_sim.batch import METHODS, PROPOSED
from app.elevator_sim.config import GeneratorConfig
from app.elevator_sim.requests import RequestGenerator
from tests.helpers import B20_PATH, REPO, load, simulate

EVAL = REPO / "results" / "evaluation"
BASELINES = ("nearest_car", "eta")


def _runs():
    path = EVAL / "runs.json"
    if not path.exists():
        pytest.skip("run the evaluation batch first: python -m app.elevator_sim.batch config/run.json")
    return json.loads(path.read_text())["runs"]


def _means(runs):
    groups = {}
    for r in runs:
        key = (r["profile"], r["calls_per_min"], r["allocator"])
        groups.setdefault(key, []).append(r["metrics"]["total_s"])
    return {k: sum(v) / len(v) for k, v in groups.items()}


def test_tc019_batch_is_complete_and_paired():
    runs = _runs()
    assert len(runs) == 4 * 2 * 10 * 4
    assert not any(r["stopped_early"] for r in runs)
    for (profile, rate, seed) in {(r["profile"], r["calls_per_min"], r["seed"]) for r in runs}:
        same = [r for r in runs if (r["profile"], r["calls_per_min"], r["seed"]) == (profile, rate, seed)]
        assert sorted(r["allocator"] for r in same) == sorted(METHODS)
        assert len({r["passengers"] for r in same}) == 1        # same passengers for every method


def test_tc019_proposed_beats_every_baseline_in_every_scenario():
    means = _means(_runs())
    losses = [(p, rate, base, round(means[(p, rate, PROPOSED)]), round(means[(p, rate, base)]))
              for (p, rate, m) in means if m == PROPOSED for base in BASELINES
              if means[(p, rate, PROPOSED)] >= means[(p, rate, base)]]
    assert losses == [], f"{PROPOSED} not lower than a baseline in: {losses}"


def test_tc019_nfr09_proposed_at_least_4_percent_below_nearest_car():
    means = _means(_runs())
    gains = {(p, rate): (means[(p, rate, "nearest_car")] - means[(p, rate, m)]) / means[(p, rate, "nearest_car")]
             for (p, rate, m) in means if m == PROPOSED}
    short = {k: f"{g:.1%}" for k, g in gains.items() if g < 0.04}
    assert len(gains) == 8 and short == {}, f"NFR-09: gain below 4% in {short}"


def test_tc019_official_method_below_best_insertion_at_both_loads():
    """Adoption condition of ADR-7: lower total W over the four scenarios at each load."""
    runs = _runs()
    for rate in (10.0, 20.0):
        w = {m: sum(r["metrics"]["total_s"] for r in runs
                    if r["calls_per_min"] == rate and r["allocator"] == m)
             for m in (PROPOSED, "best_insertion")}
        assert 0 < w[PROPOSED] < w["best_insertion"], (rate, w)


def test_tc036_comparison_table_matches_the_run_summaries():
    runs = _runs()
    table = (EVAL / "comparison.md").read_text()
    means = _means(runs)
    for (profile, rate, method), w in means.items():
        row = re.search(rf"^\| {profile} \| {rate:g} \|(.*)$", table, re.M)
        assert row, (profile, rate)
        cells = [c.strip().replace(",", "") for c in row.group(1).split("|") if c.strip()]
        assert float(cells[METHODS.index(method)]) == round(w)


@pytest.mark.slow
def test_tc046_simulator_speed_1000_requests():
    b = replace(load(B20_PATH), seed=42)
    gen = GeneratorConfig(0.0, 3000.0, "up_peak", 20.0, 0.85)       # about 1,000 calls
    requests = RequestGenerator(b, gen).requests()
    assert 900 <= len(requests) <= 1100
    walls = []
    for _ in range(3):
        t0 = time.perf_counter()
        res, *_ = simulate(b, requests, method=PROPOSED)
        walls.append(time.perf_counter() - t0)
        assert not res.stopped_early
    print(f"TC-046: {len(requests)} requests, wall times {[round(w, 2) for w in walls]} s")
    assert max(walls) <= 60.0


def test_tc047_python_version_and_requirements():
    assert sys.version_info[:2] >= (3, 12)
    reqs = (REPO / "requirements.txt").read_text().split()
    assert reqs == ["jsonschema>=4.20"]
    import jsonschema  # noqa: F401  (the only runtime package)
