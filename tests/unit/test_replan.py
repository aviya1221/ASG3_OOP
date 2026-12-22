"""Experiment replan.py (doc 07 ADR-6): whole-route re-planning under the rider rule."""
import random

import pytest

from app.elevator_sim.allocation import REGISTRY, AllocationGateway
from app.elevator_sim.engine import CarStop, ElevatorCar, Passenger, Phase, SimulationEngine
from app.elevator_sim.reorder import wrong_way
from app.elevator_sim.replan import (NEW, Planner, ReplanAllocator, RStop, View, allowed,
                                     take_out)
from app.elevator_sim.requests import Request, boarding_draws
from tests.helpers import B2_PATH, load, run_config

B2 = load(B2_PATH)
SPEC = B2.elevators[0]


def view(pos, nxt, d, riders, stops, src, dst, head_fixed=False, at_rest=True):
    load_ = sum(riders.values())
    t_call = {k: 0.0 for k in dst}
    return View(pos, nxt, d, load_, at_rest, head_fixed, riders, stops, src, dst, t_call)


def test_rider_is_never_carried_away_from_the_target():
    v = view(5.0, 5, 1, {1: 1, -1: 0}, [RStop(9, 1, (), (0,))], {NEW: 3}, {0: 9, NEW: 1})
    down_first = [RStop(3, -1, (NEW,), ()), RStop(1, -1, (), (NEW,)), RStop(9, 1, (), (0,))]
    assert not allowed(v, down_first)
    assert allowed(v, [RStop(9, 1, (), (0,)), RStop(3, -1, (NEW,), ()), RStop(1, -1, (), (NEW,))])


def test_doors_open_head_stays_first_with_its_passengers():
    head = RStop(4, 1, (0,), ())
    v = view(4.0, 4, 1, {1: 0, -1: 0}, [head, RStop(8, 1, (), (0,))], {0: 4, NEW: 2}, {0: 8, NEW: 0},
             head_fixed=True)
    route, _ = Planner(SPEC, 8, v, 0.0).plan()
    assert (route[0].floor, route[0].dir) == (4, 1) and 0 in route[0].on


def test_moving_car_keeps_its_first_stop_ahead_of_the_braking_point():
    v = view(5.5, 7, 1, {1: 0, -1: 0}, [RStop(9, 1, (0,), ()), RStop(12, 1, (), (0,))],
             {0: 9, NEW: 6}, {0: 12, NEW: 8}, at_rest=False)
    assert not allowed(v, [RStop(6, 1, (NEW,), ())] + v.stops)
    route, _ = Planner(SPEC, 8, v, 0.0).plan()
    assert route[0].floor >= 7


def test_plan_reorders_waiting_pickups_when_it_is_cheaper():
    # empty car at 5 planned to go up to 9 first; a call at 4 (down) is cheaper first
    stops = [RStop(9, 1, (0,), ()), RStop(10, 1, (), (0,))]
    v = view(5.0, 5, 1, {1: 0, -1: 0}, stops, {0: 9, NEW: 4}, {0: 10, NEW: 3})
    p = Planner(SPEC, 8, v, 0.0)
    route, (infeasible, cost) = p.plan()
    assert not infeasible
    assert cost <= p.score([*stops, RStop(4, -1, (NEW,), ()), RStop(3, -1, (), (NEW,))])[1] + 1e-9
    assert sorted(k for q in route for k in q.on) == sorted([0, NEW])


def test_take_out_merges_twins_and_drops_empty_stops():
    route = [RStop(3, 1, (), (0,)), RStop(5, 1, (1,), ()), RStop(3, 1, (), (2,))]
    assert take_out(route, {1}, False) == [RStop(3, 1, (), (0, 2))]


def _requests(n=60, seed=3, gap=6.0):
    rnd = random.Random(seed)
    out, t = [], 0.0
    for i in range(n):
        t += rnd.expovariate(1 / gap)
        s, d = rnd.sample(range(10), 2)
        out.append(Request(f"R{i + 1}", round(t, 2), s, d))
    return out


def _consistent(car) -> bool:
    """Every planned drop-off belongs to a rider or to a pickup earlier in the route."""
    known, offs = {id(q) for q in car.passengers}, []
    for s in car.stops:
        known |= {id(q) for q in s.board}
        offs += [id(q) for q in s.alight]
        if any(id(q) not in known for q in s.alight):
            return False
    return len(offs) == len(set(offs))


def test_every_passenger_arrives_and_no_rider_goes_the_wrong_way(monkeypatch):
    reqs = _requests()
    alloc = ReplanAllocator(B2, 75.0)
    eng = SimulationEngine(B2, run_config(), AllocationGateway(alloc, B2),
                           boarding_draws(reqs, B2.seed), alloc.planner)
    alloc.attach(eng)
    advance = ElevatorCar.advance

    def checked(self, dt, now):                         # a moved pickup never strands a drop-off
        out = advance(self, dt, now)
        assert _consistent(self)
        return out

    monkeypatch.setattr(ElevatorCar, "advance", checked)
    result = eng.run(reqs)
    assert not result.stopped_early
    assert all(p.arrival_s is not None for p in result.passengers if p.refused_s is None)
    assert wrong_way(result) == 0


def test_passenger_moved_into_the_open_stop_boards_at_once():
    """A re-plan may move a waiting passenger's pickup into the stop whose doors are
    open; that passenger boards now instead of being left in a served stop."""
    def pax(rid, src, dst):
        return Passenger(Request(rid, 0.0, src, dst), 0.0, "E1", 1.0, 1.0)

    waiting, new = pax("R1", 4, 1), pax("R2", 2, 0)

    def planner(car, p):        # stub whole-route planner: moves R1 into the open stop
        return [CarStop(4, -1, board=[waiting]), CarStop(2, -1, board=[p]),
                CarStop(1, -1, alight=[waiting]), CarStop(0, -1, alight=[p])]
    planner.whole_route = True

    car = ElevatorCar(SPEC, 75.0, planner)
    car.position, car.phase, car.phase_end = 4.0, Phase.OPEN, 10.0
    car.stops = [CarStop(4, -1), CarStop(6, -1, board=[waiting]), CarStop(1, -1, alight=[waiting])]
    events, _ = car.assign(new, 5.0)
    assert {e.request.request_id for e in events if e.kind == "PICKUP"} == {"R1"}
    assert _consistent(car)


def test_default_engine_is_unchanged_without_a_planner():
    reqs = _requests(30)
    bi = REGISTRY.get("best_insertion", B2, 75.0)
    a = SimulationEngine(B2, run_config(), AllocationGateway(bi, B2), boarding_draws(reqs, B2.seed)).run(reqs)
    b = SimulationEngine(B2, run_config(), AllocationGateway(bi, B2), boarding_draws(reqs, B2.seed), None).run(reqs)
    assert [(p.pickup_s, p.arrival_s) for p in a.passengers] == [(p.pickup_s, p.arrival_s) for p in b.passengers]
    assert "replan" not in REGISTRY.names()
