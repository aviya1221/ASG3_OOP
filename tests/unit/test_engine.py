"""SimulationEngine, ElevatorCar, Leg, Passenger, Event, DoorState
(TC-002, TC-010, TC-012, TC-013, TC-020..TC-027, TC-048)."""
import math

import pytest

from app.elevator_sim.engine import DoorState, Event, Leg, Passenger, Phase
from app.elevator_sim.requests import Request
from tests.helpers import (B1_PATH, B2_PATH, LoadProbe, Recorder, Spy, event_rows, load, oracle,
                           reqs, simulate, with_spec)

DT = 0.1


def kinds(rec, rid=None):
    return [(e.kind, e.request.request_id, round(e.time_s, 3), e.floor, e.elevator_id)
            for e in rec.events if rid is None or e.request.request_id == rid]


class DoorProbe:
    """Records (time, phase, leg direction, door, position) of one car after each step."""

    def __init__(self, engine, car=0):
        self.car, self.rows = engine.cars[car], []

    def on_event(self, e):
        pass

    def on_step(self, state):
        c = self.car
        d = c.leg.dir if c.phase == Phase.MOVING and c.leg else 0
        self.rows.append((state.time_s, c.phase, d, c.door, c.position))


def run_with_probe(building, requests, **kw):
    from tests.helpers import run_config, AllocationGateway, REGISTRY, SimulationEngine, \
        boarding_draws
    rc = run_config(dt_s=kw.pop("dt_s", DT))
    gw = AllocationGateway(kw.pop("allocator", None) or REGISTRY.get("best_insertion", building, 75),
                           building)
    eng = SimulationEngine(building, rc, gw, kw.pop("boarding", None) or
                           boarding_draws(requests, building.seed))
    probe, rec = DoorProbe(eng), Recorder()
    eng.add_listener(rec)
    eng.add_listener(probe)
    return eng.run(requests), eng, rec, probe


def test_tc002_cars_start_at_initial_floors():
    from tests.helpers import run_config, AllocationGateway, REGISTRY, SimulationEngine
    b = load(B2_PATH)
    eng = SimulationEngine(b, run_config(), AllocationGateway(REGISTRY.get("eta", b, 75), b), {})
    snap = eng.snapshot()
    assert snap.time_s == 0
    assert [(c.elevator_id, c.position, c.direction, c.load, c.stops) for c in snap.cars] == [
        ("E1", 0.0, 0, 0, ()), ("E2", 5.0, 0, 0, ())]
    assert all(c.phase == Phase.IDLE and c.door == DoorState.CLOSED for c in eng.cars)


def test_tc010_requests_reach_the_allocator_online():
    spy = Spy()
    simulate(load(B2_PATH), reqs((1, 0.0, 0, 4), (2, 4.0, 5, 1), (3, 9.5, 2, 8)), allocator=spy)
    assert len(spy.calls) == 3
    for clock, r, state in spy.calls:
        assert r.time_s <= clock < r.time_s + DT + 1e-9
        assert state.time_s == clock
        assert not hasattr(state, "requests")         # the allocator sees cars, not the list


def test_tc011_same_time_requests_reach_allocator_in_file_order():
    spy = Spy()
    rs = [Request("5", 2.0, 0, 4), Request("3", 2.0, 0, 7), Request("9", 2.0, 6, 1)]
    simulate(load(B2_PATH), rs, allocator=spy)
    assert [r.request_id for _, r, _ in spy.calls] == ["5", "3", "9"]


def test_tc012_passengers_share_one_car():
    res, eng, rec, _ = simulate(load(B1_PATH), reqs((1, 0.0, 0, 5), (2, 0.0, 0, 6)))
    pick = [e for e in rec.events if e.kind == "PICKUP"]
    drop = [e for e in rec.events if e.kind == "DROPOFF"]
    assert {e.time_s for e in pick} == {2.0} and {e.floor for e in pick} == {0}
    assert [(e.request.request_id, e.floor) for e in drop] == [("R1", 5), ("R2", 6)]
    assert eng.cars[0].stops_made == 3                    # 0, 5, 6: never back to 0
    assert eng.cars[0].floors_travelled == pytest.approx(6.0)


def test_tc013_full_car_makes_a_linked_retry():
    res, eng, rec, _ = simulate(with_spec(load(B1_PATH), max_persons=1),
                                reqs((1, 0.0, 0, 5), (2, 0.0, 0, 6)))
    assert kinds(rec, "R2") == [("ASSIGN", "R2", 0.0, 0, "E1")]       # never boards
    first_retry, first_parent = res.retries[0]
    assert (first_retry, first_parent) == ("R2.1", "R2")
    r21 = next(r for r in res.requests if r.request_id == "R2.1")
    assert (r21.src, r21.dst, r21.retry_of) == (0, 6, "R2")
    assert r21.time_s == pytest.approx(5.0)        # doors closed on the full car: 2 + 1 + 2 s
    # the chain ends with one delivered passenger whose wait counts from the original call
    last = [p for p in res.passengers if p.arrival_s is not None and p.request.src == 0
            and p.request.dst == 6]
    assert len(last) == 1 and last[0].original_call_s == 0.0
    assert last[0].waiting_time() == pytest.approx(last[0].arrival_s - 0.0)
    assert all(parent.startswith("R2") for _, parent in res.retries)
    retried = {parent for _, parent in res.retries}
    assert oracle(event_rows(rec.events), eng.building, dict(res.retries)) == []
    assert "R2" in retried


def test_tc020_time_advances_in_run_file_steps():
    for dt in (0.1, 0.5):
        res, eng, rec, _ = simulate(load(B1_PATH), reqs((1, 0.0, 0, 9)), dt_s=dt)
        times = [s.time_s for s in rec.states]
        assert times[0] == 0.0
        assert all(b - a == pytest.approx(dt) for a, b in zip(times, times[1:]))
        # event times do not depend on the step (exact times inside a step)
        assert [e.time_s for e in rec.events] == pytest.approx([0.0, 2.0, 13.5])


def test_tc021_motion_respects_speed_and_acceleration():
    b = load(B1_PATH)
    for dst, travel in ((9, 6.5), (2, 2 * math.sqrt(2))):
        res, eng, rec, probe = run_with_probe(b, reqs((1, 0.0, 0, dst)))
        drop = [e for e in rec.events if e.kind == "DROPOFF"][0]
        # leaves at 2 (open) + 1 (board) + 2 (close) = 5 s, doors open again after 2 s
        assert drop.time_s == pytest.approx(5.0 + travel + 2.0)
        assert travel == pytest.approx(b.elevators[0].travel_time(0, dst))
        pos = [(t, x) for t, ph, d, door, x in probe.rows]
        speeds = [(x2 - x1) / DT for (_, x1), (_, x2) in zip(pos, pos[1:])]
        assert max(speeds) <= 2.0 + 1e-6
        assert all(abs(v2 - v1) <= 1.0 * DT * 2 + 1e-6 for v1, v2 in zip(speeds, speeds[1:]))
    leg = Leg(0.0, 0.0, 0.0, 2, 2.0, 1.0)
    assert leg.at(math.sqrt(2))[1] == pytest.approx(math.sqrt(2))   # peak speed 1.41 floors/s
    assert leg.end == pytest.approx(2 * math.sqrt(2))
    assert Leg(0.0, 0.0, 0.0, 9, 2.0, 1.0).end == pytest.approx(6.5)


def test_tc022_stops_at_every_boarding_and_leaving_floor():
    res, eng, rec, probe = run_with_probe(load(B1_PATH), reqs((1, 0.0, 2, 7), (2, 0.0, 4, 5)))
    opened, prev = [], None
    for t, ph, d, door, x in probe.rows:
        if ph == Phase.OPENING and prev != Phase.OPENING:
            opened.append(round(x))
        prev = ph
    assert opened == [2, 4, 5, 7]
    dirs = {d for t, ph, d, door, x in probe.rows if ph == Phase.MOVING}
    assert dirs == {1}                                         # up all the way to 7


def test_tc023_dwell_is_doors_plus_boarding_durations():
    b = with_spec(load(B1_PATH), boarding_std_s=1.0)          # board = 1.0 + 1.0 * z
    res, eng, rec, probe = run_with_probe(b, reqs((1, 0.0, 0, 5), (2, 0.0, 0, 6)),
                                          boarding={"R1": (0.0, 0.0), "R2": (0.5, 0.0)})
    left = next(t for t, ph, d, door, x in probe.rows if ph == Phase.MOVING)
    assert left == pytest.approx(6.5 - DT)        # row time = start of the step it left in
    # exact: leaves at 2 + 1.0 + 1.5 + 2 = 6.5 s, 0 -> 5 takes 4.5 s, doors open 2 s
    r1 = next(e for e in rec.events if e.kind == "DROPOFF" and e.request.request_id == "R1")
    assert r1.time_s == pytest.approx(6.5 + 4.5 + 2.0)


def test_tc024_passenger_boards_only_the_allocated_car():
    spy = Spy(force={"R1": "E1", "R2": "E2"})
    res, eng, rec, _ = simulate(load(B2_PATH), reqs((1, 0.0, 0, 3), (2, 0.0, 3, 8)), allocator=spy)
    assert [e[4] for e in kinds(rec, "R2")] == ["E2", "E2", "E2"]
    assert ("DROPOFF", "R1", 3, "E1") in [(k, r, f, e) for k, r, t, f, e in kinds(rec)]


def test_tc025_capacity_never_exceeded_weight_binds():
    b = with_spec(load(B1_PATH), max_persons=4, max_weight_kg=225.0)   # 3 x 75 kg
    rows = [(i, 0.0, 0, 1 + (i % 9)) for i in range(1, 11)]
    from tests.helpers import run_config, AllocationGateway, REGISTRY, SimulationEngine, \
        boarding_draws
    rs = reqs(*rows)
    eng = SimulationEngine(b, run_config(), AllocationGateway(REGISTRY.get("eta", b, 75), b),
                           boarding_draws(rs, b.seed))
    probe, rec = LoadProbe(eng), Recorder()
    eng.add_listener(probe)
    eng.add_listener(rec)
    res = eng.run(rs)
    assert probe.violations == [] and probe.max_load == 3
    assert len(res.retries) > 0
    assert sum(p.arrival_s is not None for p in res.passengers) == 10   # all delivered


def test_tc026_call_pickup_and_arrival_recorded():
    res, eng, rec, _ = simulate(load(B1_PATH), reqs((1, 1.0, 0, 9)))
    p = res.passengers[0]
    assert (p.original_call_s, p.pickup_s, p.arrival_s) == pytest.approx((1.0, 3.0, 14.5))
    assert p.original_call_s <= p.pickup_s <= p.arrival_s
    assert p.waiting_time() == pytest.approx(13.5)


def test_tc027_run_ends_after_last_dropoff():
    rows = [(i, 3.0 * i, i % 10, (i * 3 + 1) % 10) for i in range(10)]
    rows = [r for r in rows if r[2] != r[3]]
    res, eng, rec, _ = simulate(load(B2_PATH), reqs(*rows))
    last = max(e.time_s for e in rec.events if e.kind == "DROPOFF")
    assert last <= res.end_time_s <= last + DT + 1e-9
    assert not res.stopped_early
    assert sum(p.arrival_s is not None for p in res.passengers) == len(rows)


def test_run_stops_at_time_limit():
    res, *_ = simulate(load(B1_PATH), reqs((1, 0.0, 0, 9)), max_time_s=3.0)
    assert res.stopped_early


def test_passenger_waiting_time_counts_from_original_call():
    p = Passenger(Request("R1.1", 20.0, 0, 5, retry_of="R1"), 3.0, "E1", 1.0, 1.0,
                  pickup_s=25.0, arrival_s=40.0)
    assert p.waiting_time() == 37.0


def test_event_to_row():
    e = Event(12.345, "PICKUP", Request("R7", 1.0, 2, 9), "E3", 2)
    assert e.to_row() == ["R7", "12.35", "2", "9", "E3", "PICKUP", "2"]


def test_door_state_values_in_diagram_order():
    assert [d.name for d in DoorState] == ["CLOSED", "OPENING", "OPEN", "CLOSING"]


# --- TC-048: elevator state machine -------------------------------------------
ALLOWED = {
    ("start", "Idle"), ("Idle", "MovingUp"), ("Idle", "MovingDown"), ("Idle", "DoorsOpening"),
    ("MovingUp", "DoorsOpening"), ("MovingDown", "DoorsOpening"),
    ("DoorsOpening", "DoorsOpen"), ("DoorsOpen", "DoorsClosing"),
    ("DoorsClosing", "MovingUp"), ("DoorsClosing", "MovingDown"), ("DoorsClosing", "Idle"),
}
NAMES = {Phase.IDLE: "Idle", Phase.OPENING: "DoorsOpening", Phase.OPEN: "DoorsOpen",
         Phase.CLOSING: "DoorsClosing"}


def _state(ph, d):
    if ph == Phase.MOVING:
        return "MovingUp" if d > 0 else "MovingDown"
    return NAMES[ph]


def test_tc048_state_machine_transitions():
    b = with_spec(load(B1_PATH), initial_floor=4)
    # stop at the car's floor (4 -> 7), then a call below (1 -> 0), then a call above (5 -> 6)
    rs = reqs((1, 1.0, 4, 7), (2, 30.0, 1, 0), (3, 60.0, 5, 6))
    res, eng, rec, probe = run_with_probe(b, rs)
    seq = ["start"]
    for t, ph, d, door, x in probe.rows:
        s = _state(ph, d)
        if s != seq[-1]:
            seq.append(s)
        if ph == Phase.MOVING:
            assert door == DoorState.CLOSED                      # never moving with doors open
        assert door == {Phase.OPENING: DoorState.OPENING, Phase.OPEN: DoorState.OPEN,
                        Phase.CLOSING: DoorState.CLOSING}.get(ph, DoorState.CLOSED)
    seen = set(zip(seq, seq[1:]))
    assert seen <= ALLOWED, seen - ALLOWED
    missing = ALLOWED - seen
    assert missing == set(), missing
    # 12: the run ends at the first step after the last DROPOFF (TC-027), so the car is
    # observed for the last time with doors open; nothing happens after that DROPOFF
    assert not res.stopped_early
    last_drop = max(e.time_s for e in rec.events if e.kind == "DROPOFF")
    assert max(e.time_s for e in rec.events) == last_drop
    assert seq[-1] == "DoorsOpen"
