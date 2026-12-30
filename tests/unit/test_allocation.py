"""Allocator, NearestCar/Eta (baselines), BestInsertion (proposed), AllocatorRegistry,
AllocationGateway, BuildingState / ElevatorState (TC-014..TC-018, TC-039 message part)."""
import json
import math

import pytest

import app.elevator_sim.allocation as allocation_module
from app.elevator_sim.allocation import (BASELINE_METHODS, REGISTRY, AllocationError, AllocationGateway, Allocator,
                                         BestInsertionAllocator, stop_times)
from app.elevator_sim.requests import Request
from app.elevator_sim.route import PlanStop
from app.elevator_sim.state import BuildingState, ElevatorState
from tests.helpers import B2_PATH, B20_PATH, load, simulate

B2 = load(B2_PATH)


def car(eid, pos, nxt, d, load_, *stops):
    return ElevatorState(eid, pos, nxt, d, load_, tuple(PlanStop(*s) for s in stops))


def state(*cars, t=0.0):
    return BuildingState(t, tuple(cars))


# Hand-built B2 states for TC-017 / TC-018 (speed 2, acc 1, doors 2 + 2, boarding 1 s)
IDLE = state(car("E1", 0.0, 0, 0, 0), car("E2", 5.0, 5, 0, 0))
TIE = state(car("E1", 4.0, 4, 0, 0), car("E2", 4.0, 4, 0, 0))
WRONG_WAY = state(car("E1", 4.0, 4, -1, 1, (0, -1, 0, 1)), car("E2", 9.0, 9, 0, 0))
BUSY = state(car("E1", 0.0, 0, 1, 6, (4, 1, 0, 6)), car("E2", 5.0, 5, 0, 0))
FULL = state(car("E1", 2.0, 2, 1, 8, (6, 1, 0, 8)), car("E2", 9.0, 9, 0, 0))
TC016 = state(car("E1", 2.0, 2, 1, 1, (6, 1, 0, 1)), car("E2", 8.0, 8, 0, 0))
STATES = [IDLE, TIE, WRONG_WAY, BUSY, FULL, TC016,
          state(car("E1", 9.0, 9, 0, 0), car("E2", 0.0, 0, 0, 0)),
          state(car("E1", 3.0, 3, -1, 2, (1, -1, 0, 2)), car("E2", 3.0, 3, 1, 2, (8, 1, 0, 2))),
          state(car("E1", 5.5, 6, 1, 0, (7, 1, 1, 0), (2, 1, 0, 1)), car("E2", 1.0, 1, 0, 0)),
          state(car("E1", 0.0, 0, 0, 0), car("E2", 0.0, 0, 0, 0)),
          state(car("E1", 6.0, 6, -1, 3, (4, -1, 2, 1), (0, -1, 0, 4)), car("E2", 6.0, 6, 0, 0))]
REQS = [Request("R1", 0.0, 3, 8), Request("R2", 0.0, 2, 3), Request("R3", 0.0, 5, 9),
        Request("R4", 0.0, 0, 4), Request("R5", 0.0, 7, 1)]


def test_registry_lists_baselines_and_proposed():
    assert REGISTRY.names() == ["nearest_car", "eta", "best_insertion", "weighted"]
    for n in REGISTRY.names():
        a = REGISTRY.get(n, B2, 75)
        assert isinstance(a, Allocator) and a.name() == n
    with pytest.raises(KeyError):
        REGISTRY.get("round_robin", B2, 75)


def test_tc018_idle_cars():
    r = Request("R", 0.0, 3, 8)
    choice = {n: REGISTRY.get(n, B2, 75).allocate(r, IDLE) for n in REGISTRY.names()}
    assert choice == {"nearest_car": "E2", "eta": "E2", "best_insertion": "E2", "weighted": "E2"}
    bi = REGISTRY.get("best_insertion", B2, 75)
    # pickup travel + dwell (2 + 1 + 2) + 3 -> 8 (5 floors: 5/2 + 2/1 = 4.5 s)
    assert bi.cost(r, IDLE.car("E1")) == pytest.approx(2 * math.sqrt(3) + 5 + 4.5, abs=0.01)
    assert bi.cost(r, IDLE.car("E2")) == pytest.approx(2 * math.sqrt(2) + 5 + 4.5, abs=0.01)


def test_tc018_busy_car_baselines_and_proposed_disagree():
    r = Request("R", 0.0, 2, 3)
    nc, eta, bi = (REGISTRY.get(n, B2, 75) for n in BASELINE_METHODS)
    assert nc.allocate(r, BUSY) == "E1"          # 2 floors against 3
    assert eta.allocate(r, BUSY) == "E1"         # 2*sqrt(2) + 2 = 4.83 s against 2*sqrt(3) + 2
    assert bi.allocate(r, BUSY) == "E2"          # 6 riders of E1 would be delayed
    own = 2 * math.sqrt(2) + 5 + 2               # E1: to 2, dwell, 2 -> 3
    delay = 6 * ((own + 5 + 2) - 4.0)            # E1 reaches 4 at 14.83 s instead of 4.0 s
    assert bi.cost(r, BUSY.car("E1")) == pytest.approx(own + delay, abs=0.01)
    assert bi.cost(r, BUSY.car("E2")) == pytest.approx(2 * math.sqrt(3) + 7, abs=0.01)


def test_tc018_wrong_way_full_and_tie():
    for n in REGISTRY.names():
        a = REGISTRY.get(n, B2, 75)
        assert a.allocate(Request("R", 0.0, 5, 9), WRONG_WAY) == "E2"
        assert a.allocate(Request("R", 0.0, 3, 5), FULL) == "E2"       # E1 has 8 of 8 aboard
        assert a.allocate(Request("R", 0.0, 1, 7), TIE) == "E1"        # tie: lowest ID
    bi = REGISTRY.get("best_insertion", B2, 75)
    assert bi.cost(Request("R", 0.0, 5, 9), WRONG_WAY.car("E2")) == pytest.approx(13.0, abs=0.01)
    assert bi.cost(Request("R", 0.0, 5, 9), WRONG_WAY.car("E1")) == pytest.approx(22.5, abs=0.01)


def test_full_cars_everywhere_falls_back_to_cheapest():
    full = state(car("E1", 2.0, 2, 1, 8, (6, 1, 0, 8)), car("E2", 0.0, 0, 1, 8, (8, 1, 0, 8)))
    # both cars still carry 8 of 8 at floor 3: no feasible car, the cheapest is used
    assert REGISTRY.get("eta", B2, 75).allocate(Request("R", 0.0, 3, 5), full) == "E1"


def test_tc017_same_input_same_output_every_method():
    for n in REGISTRY.names():
        for s in STATES:
            for r in REQS:
                a = REGISTRY.get(n, B2, 75)
                first = a.allocate(r, s)
                assert all(a.allocate(r, s) == first for _ in range(100))
                assert REGISTRY.get(n, B2, 75).allocate(r, s) == first
                assert B2.spec(first).serves(r.src) and B2.spec(first).serves(r.dst)


def test_tc016_allocator_uses_only_request_and_state():
    # inspection: the allocation module imports nothing that reads clock, files or randomness
    for forbidden in ("random", "time", "os", "datetime", "socket"):
        assert forbidden not in vars(allocation_module)
    r = Request("R", 0.0, 0, 4)
    before = json.dumps(TC016.to_message())
    for n in REGISTRY.names():
        a = REGISTRY.get(n, B2, 75)
        assert a.allocate(r, TC016) == a.allocate(r, state(*TC016.cars))
    assert json.dumps(TC016.to_message()) == before          # the state is not changed


def test_tc016_hand_built_state_equals_simulator_snapshot():
    """The same answer from a hand-built state and from the engine's own snapshot."""
    from tests.helpers import Spy
    spy = Spy(REGISTRY.get("best_insertion", B2, 75))
    simulate(B2, [Request("R1", 0.0, 2, 6), Request("R2", 3.0, 0, 4)], allocator=spy)
    clock, r, snap = spy.calls[1]
    rebuilt = BuildingState(snap.time_s, tuple(
        ElevatorState(c.elevator_id, c.position, c.next_floor, c.direction, c.load,
                      tuple(PlanStop(s.floor, s.dir, s.on, s.off) for s in c.stops))
        for c in snap.cars))
    assert REGISTRY.get("best_insertion", B2, 75).allocate(r, rebuilt) == \
        REGISTRY.get("best_insertion", B2, 75).allocate(r, snap)


def test_stop_times_include_dwell():
    spec = B2.elevators[0]
    stops = [PlanStop(4, 1, 1, 0), PlanStop(9, 1, 0, 1)]
    t = stop_times(spec, 0.0, stops, 10.0)
    assert t[0] == pytest.approx(10.0 + 4.0)
    assert t[1] == pytest.approx(t[0] + 5.0 + spec.travel_time(4, 9))


class Fixed(Allocator):
    NAME = "fixed"

    def __init__(self, answer):
        self.answer = answer

    def allocate(self, request, state):
        return self.answer


def test_gateway_checks_the_answer():
    gw = AllocationGateway(Fixed("E9"), B2)
    with pytest.raises(AllocationError, match="unknown car"):
        gw.allocate(Request("R", 0.0, 1, 2), IDLE)
    narrow = load(B2_PATH)
    from dataclasses import replace
    narrow = replace(narrow, elevators=(replace(narrow.elevators[0], served_floors=frozenset({0, 1})),
                                        narrow.elevators[1]))
    with pytest.raises(AllocationError, match="does not serve"):
        AllocationGateway(Fixed("E1"), narrow).allocate(Request("R", 0.0, 1, 5), IDLE)
    ok = AllocationGateway(Fixed("E2"), B2)
    assert ok.allocate(Request("R", 0.0, 1, 2), IDLE) == "E2" and ok.calls == 1


def test_no_car_serves_raises():
    from dataclasses import replace
    narrow = replace(B2, elevators=tuple(replace(e, served_floors=frozenset({0, 1}))
                                         for e in B2.elevators))
    with pytest.raises(AllocationError):
        REGISTRY.get("eta", narrow, 75).allocate(Request("R", 0.0, 1, 5), IDLE)


def test_tc039_state_message_fields_and_size():
    b20 = load(B20_PATH)
    cars = tuple(car(e.id, float(i), i, 1, 13, *[(f, 1, 1, 1) for f in range(i + 1, 20)])
                 for i, e in enumerate(b20.elevators))
    s = state(*cars)
    msg = s.to_message()
    assert [set(m) for m in msg] == [{"id", "pos", "next", "dir", "load", "stops"}] * 4
    assert msg[0]["stops"][0] == [1, 1, 1, 1]
    line = json.dumps({"type": "alloc", "n": 1, "req": {"id": "R1", "t": 0.0, "src": 0, "dst": 12},
                       "cars": msg})
    assert len(line.encode()) <= 4096
    assert s.car("E3").position == 2.0
    with pytest.raises(KeyError):
        s.car("E9")
