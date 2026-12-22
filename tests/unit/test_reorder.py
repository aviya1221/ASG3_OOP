"""Experiment reorder.py (doc 07 ADR-6): free insertion positions, bounded and free."""
import random

import pytest

from app.elevator_sim.allocation import REGISTRY, AllocationGateway
from app.elevator_sim.engine import SimulationEngine
from app.elevator_sim.reorder import (ReorderAllocator, candidate_insertions, route_ok,
                                      wrong_way)
from app.elevator_sim.requests import Request, boarding_draws
from app.elevator_sim.route import Insertion, PlanStop, apply_insertion, plan_insertion
from app.elevator_sim.state import ElevatorState
from tests.helpers import B2_PATH, load, run_config

B2 = load(B2_PATH)


def car(pos, nxt, d, load_, *stops):
    return ElevatorState("E1", pos, nxt, d, load_, tuple(PlanStop(*s) for s in stops))


def test_candidates_cover_every_pair_and_the_direction_rule_choice():
    stops = [PlanStop(7, 1, 0, 0), PlanStop(3, -1, 0, 0)]
    cands = list(candidate_insertions(stops, 4, 9))
    assert len(cands) == len(set(cands))
    assert plan_insertion(stops, 1, 2, 4, 9) in cands
    assert all(c.i_off > c.i_on for c in cands)
    assert Insertion(2, False, 3, False) in cands          # both at the end


def test_candidates_join_instead_of_twin_stop():
    stops = [PlanStop(4, 1, 1, 0), PlanStop(7, 1, 0, 1)]
    cands = list(candidate_insertions(stops, 4, 7))
    assert Insertion(0, True, 1, True) in cands
    assert Insertion(0, False, 1, False) not in cands      # twin of stop (4, up) right before it


def test_bounded_never_moves_a_rider_away_from_the_target():
    c = car(5.0, 5, 1, 1, (9, 1, 0, 1))                    # one rider going up to 9
    old = list(c.stops)
    down_first = Insertion(0, False, 1, False)             # pickup 3 (down) before floor 9
    new, *_ = apply_insertion(old, down_first, 3, 1)
    assert not route_ok(c, old, new, down_first, "bounded")
    assert route_ok(c, old, new, down_first, "free")
    after = Insertion(1, False, 2, False)
    new, *_ = apply_insertion(old, after, 3, 1)
    assert route_ok(c, old, new, after, "bounded")


def test_empty_car_may_turn_around_when_bounded():
    c = car(5.0, 5, 1, 0, (9, 1, 1, 0), (12, 1, 0, 1))     # going up to pick someone at 9
    old = list(c.stops)
    ins = Insertion(0, False, 1, False)                    # first serve 4 -> 2 below
    new, *_ = apply_insertion(old, ins, 4, 2)
    assert route_ok(c, old, new, ins, "bounded")


def test_car_at_its_first_stop_keeps_it_first():
    c = car(4.0, 4, 1, 0, (4, 1, 1, 0), (8, 1, 0, 1))
    old = list(c.stops)
    ins = Insertion(0, False, 1, False)
    new, *_ = apply_insertion(old, ins, 2, 0)
    assert not route_ok(c, old, new, ins, "free")


def test_moving_car_cannot_put_a_stop_behind_its_braking_point():
    c = car(5.5, 7, 1, 0, (9, 1, 1, 0), (12, 1, 0, 1))     # moving up, can stop at 7 at the earliest
    old = list(c.stops)
    ins = Insertion(0, False, 1, False)
    new, *_ = apply_insertion(old, ins, 6, 8)
    assert not route_ok(c, old, new, ins, "free")


@pytest.mark.parametrize("mode", ["bounded", "free"])
def test_cost_is_never_above_best_insertion_on_a_direction_rule_route(mode):
    bi = REGISTRY.get("best_insertion", B2, 75.0)
    ro = ReorderAllocator(B2, 75.0, mode)
    c = car(2.0, 2, 1, 1, (6, 1, 0, 1), (3, -1, 1, 0), (0, -1, 0, 1))
    for r in (Request("R1", 0.0, 4, 9), Request("R2", 0.0, 5, 1), Request("R3", 0.0, 1, 7)):
        assert ro.evaluate(r, c)[0] <= bi.evaluate(r, c)[0] + 1e-9


def _run(mode, requests):
    alloc = ReorderAllocator(B2, 75.0, mode)
    eng = SimulationEngine(B2, run_config(), AllocationGateway(alloc, B2),
                           boarding_draws(requests, B2.seed), alloc.planner)
    return eng.run(requests)


def _random_requests(n=60, seed=3):
    rnd = random.Random(seed)
    out, t = [], 0.0
    for i in range(n):
        t += rnd.expovariate(1 / 6)
        s, d = rnd.sample(range(10), 2)
        out.append(Request(f"R{i + 1}", round(t, 2), s, d))
    return out


@pytest.mark.parametrize("mode", ["bounded", "free"])
def test_every_passenger_arrives_and_the_rule_holds(mode):
    reqs = _random_requests()
    result = _run(mode, reqs)
    assert not result.stopped_early
    assert all(p.arrival_s is not None for p in result.passengers if p.refused_s is None)
    if mode == "bounded":
        assert wrong_way(result) == 0


def test_default_engine_is_unchanged_without_a_planner():
    reqs = _random_requests(30)
    bi = REGISTRY.get("best_insertion", B2, 75.0)
    a = SimulationEngine(B2, run_config(), AllocationGateway(bi, B2), boarding_draws(reqs, B2.seed)).run(reqs)
    b = SimulationEngine(B2, run_config(), AllocationGateway(bi, B2), boarding_draws(reqs, B2.seed), None).run(reqs)
    assert [(p.pickup_s, p.arrival_s) for p in a.passengers] == [(p.pickup_s, p.arrival_s) for p in b.passengers]
