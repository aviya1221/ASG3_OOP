"""Simulation engine: cars, passengers, events and the fixed-step loop.

EDD-Simulator (§2.3 Simulation Engine); loop and car model: doc 06 "Algorithms
and Data Structures". The clock advances in fixed steps of dt (REQ-30), but the
car computes the exact time of every arrival and door change inside a step, so
event times do not depend on dt. Requests are released at the first step time
>= their call time.
"""
from __future__ import annotations

import heapq
import logging
import math
from dataclasses import dataclass, field
from enum import Enum

from .allocation import LinkError
from .config import Building, ElevatorId, ElevatorSpec, RunConfig
from .requests import Request
from .route import EPS, PlanStop, next_stoppable_floor, plan_insertion, travel_direction
from .state import BuildingState, ElevatorState

log = logging.getLogger(__name__)


class DoorState(Enum):
    CLOSED = "closed"
    OPENING = "opening"
    OPEN = "open"
    CLOSING = "closing"


class Phase(Enum):
    IDLE = "idle"
    MOVING = "moving"
    OPENING = "opening"
    OPEN = "open"
    CLOSING = "closing"


@dataclass
class Passenger:
    request: Request
    original_call_s: float
    elevator_id: ElevatorId
    board_s: float               # boarding duration in this car
    leave_s: float               # leaving duration in this car
    pickup_s: float | None = None
    arrival_s: float | None = None
    refused_s: float | None = None   # time the car was full at the pickup

    def waiting_time(self) -> float:
        """Call (of the first request in the retry chain) to arrival (doc 05)."""
        return self.arrival_s - self.original_call_s


@dataclass(frozen=True)
class Event:
    time_s: float
    kind: str                    # ASSIGN, PICKUP, DROPOFF
    request: Request
    elevator_id: ElevatorId
    floor: int

    def to_row(self) -> list[str]:
        r = self.request
        return [r.request_id, f"{self.time_s:.2f}", str(r.src), str(r.dst),
                self.elevator_id, self.kind, str(self.floor)]


@dataclass
class CarStop:
    floor: int
    dir: int
    board: list[Passenger] = field(default_factory=list)
    alight: list[Passenger] = field(default_factory=list)


class Leg:
    """One trip toward a target floor from position x0 with speed v0 >= 0 toward it:
    accelerate to the peak speed, cruise, brake to rest at the target."""

    def __init__(self, t0: float, x0: float, v0: float, target: int, vmax: float, a: float):
        self.t0, self.x0, self.target = t0, x0, target
        self.dir = 1 if target > x0 else -1
        dist = abs(target - x0)
        vp = max(v0, min(vmax, math.sqrt(a * dist + v0 * v0 / 2.0)))
        d1 = (vp * vp - v0 * v0) / (2.0 * a)
        d3 = vp * vp / (2.0 * a)
        d2 = max(0.0, dist - d1 - d3)
        self.segments = [((vp - v0) / a, v0, a), (d2 / vp if vp > 0 else 0.0, vp, 0.0), (vp / a, vp, -a)]
        self.end = t0 + sum(s[0] for s in self.segments)

    def at(self, t: float) -> tuple[float, float]:
        """(position, speed) at time t."""
        if t >= self.end:
            return float(self.target), 0.0
        tau, x = t - self.t0, 0.0
        for dur, v, acc in self.segments:
            if tau <= dur:
                return self.x0 + self.dir * (x + v * tau + 0.5 * acc * tau * tau), v + acc * tau
            x += v * dur + 0.5 * acc * dur * dur
            tau -= dur
        return float(self.target), 0.0


class ElevatorCar:
    def __init__(self, spec: ElevatorSpec, passenger_weight_kg: float, planner=None):
        self.spec = spec
        self.weight = passenger_weight_kg
        self.planner = planner      # (ElevatorState, Request[, BuildingState]) -> Insertion; None: direction rule
        self.position: float = float(spec.initial_floor)
        self.speed = 0.0
        self.leg: Leg | None = None
        self.phase = Phase.IDLE
        self.phase_end = 0.0
        self.stops: list[CarStop] = []
        self.passengers: list[Passenger] = []        # on board
        self.floors_travelled = 0.0
        self.stops_made = 0
        self._left_behind: list[Passenger] = []   # refused at the open stop

    # --- state -----------------------------------------------------------------
    @property
    def door(self) -> DoorState:
        return {Phase.OPENING: DoorState.OPENING, Phase.OPEN: DoorState.OPEN,
                Phase.CLOSING: DoorState.CLOSING}.get(self.phase, DoorState.CLOSED)

    @property
    def direction(self) -> int:
        return travel_direction(self.position, self.stops)

    def next_floor(self) -> int:
        motion = self.leg.dir if self.phase == Phase.MOVING and self.leg else 0
        return next_stoppable_floor(self.position, self.speed, motion, self.spec.acceleration)

    def state(self) -> ElevatorState:
        plan = tuple(PlanStop(s.floor, s.dir, len(s.board), len(s.alight)) for s in self.stops)
        return ElevatorState(self.spec.id, self.position, self.next_floor(), self.direction,
                             len(self.passengers), plan)

    def can_board(self, weight_kg: float) -> bool:
        n = len(self.passengers) + 1
        return n <= self.spec.max_persons and n * weight_kg <= self.spec.max_weight_kg + EPS

    # --- allocation ------------------------------------------------------------
    def assign(self, p: Passenger, now: float, building: BuildingState | None = None
               ) -> tuple[list[Event], list[Passenger]]:
        """Insert the passenger's pickup and drop-off stops (insert-only). A passenger
        who joins the stop whose doors are open boards at once. `building` is the
        snapshot the car was chosen with."""
        r = p.request
        if getattr(self.planner, "whole_route", False):   # experiment replan.py: a new route
            self.stops = self.planner(self, p)
            # anyone the new route moved into the stop whose doors are open boards now
            if self.stops and self.stops[0].board and self.phase == Phase.OPEN:
                events, refused, dwell = self._board(self.stops[0], now)
                self.phase_end += dwell
                return events, refused
            return [], []
        if getattr(self.planner, "needs_building", False):    # weighted.py
            ins = self.planner(self.state(), r, building)
        elif self.planner is not None:                # experimental stop order (reorder.py)
            ins = self.planner(self.state(), r)
        else:
            ins = plan_insertion(self.stops, self.direction, self.next_floor(), r.src, r.dst)
        delta = r.direction()
        if ins.join_on:
            self.stops[ins.i_on].board.append(p)
        else:
            self.stops.insert(ins.i_on, CarStop(r.src, delta, board=[p]))
        if ins.join_off:
            self.stops[ins.i_off].alight.append(p)
        else:
            self.stops.insert(ins.i_off, CarStop(r.dst, delta, alight=[p]))
        if ins.i_on == 0 and ins.join_on and self.phase == Phase.OPEN:
            events, refused, dwell = self._board(self.stops[0], now)
            self.phase_end += dwell
            return events, refused                    # refused is empty: held until closing
        return [], []

    # --- motion ----------------------------------------------------------------
    def advance(self, dt_s: float, now_s: float) -> tuple[list[Event], list[Passenger]]:
        """Run the car from now_s to now_s + dt_s; return events and refused passengers."""
        t, end = now_s, now_s + dt_s
        events: list[Event] = []
        refused: list[Passenger] = []
        while True:
            if self.phase == Phase.IDLE:
                if not self.stops:
                    break
                head = self.stops[0]
                if abs(head.floor - self.position) <= EPS:
                    self.position = float(head.floor)
                    if not head.alight and not self.can_board(self.weight):
                        # full-load bypass: nobody leaves and nobody fits, so the doors
                        # stay closed; the callers press again (retry) and the car goes on
                        for p in list(head.board):
                            p.refused_s = t
                            refused.append(p)
                            self._drop_plan(p)
                        self.stops.pop(0)
                        continue
                    self.phase, self.phase_end = Phase.OPENING, t + self.spec.door_open_s
                else:
                    self.leg = Leg(t, self.position, 0.0, head.floor,
                                   self.spec.max_speed, self.spec.acceleration)
                    self.phase = Phase.MOVING
            elif self.phase == Phase.MOVING:
                head = self.stops[0]
                if head.floor != self.leg.target:
                    self._retarget(t, head.floor)
                if self.leg.end <= end + EPS:
                    t = self.leg.end
                    self.floors_travelled += abs(self.leg.target - self.leg.x0)
                    self.position, self.speed = float(self.leg.target), 0.0
                    self.leg, self.phase = None, Phase.IDLE
                else:
                    self.position, self.speed = self.leg.at(end)
                    break
            elif self.phase_end > end + EPS:
                break
            else:
                t = self.phase_end
                if self.phase == Phase.OPENING:
                    self.stops_made += 1
                    ev, ref, dwell = self._serve(self.stops[0], t)
                    events += ev
                    refused += ref
                    self.phase, self.phase_end = Phase.OPEN, t + dwell
                elif self.phase == Phase.OPEN:
                    self.stops.pop(0)
                    self.phase, self.phase_end = Phase.CLOSING, t + self.spec.door_close_s
                else:                                   # CLOSING
                    self.phase = Phase.IDLE
                    for p in self._left_behind:         # full car: callers press again now
                        p.refused_s = t
                    refused += self._left_behind
                    self._left_behind = []
        return events, refused

    def _retarget(self, t: float, floor: int) -> None:
        x, v = self.leg.at(t)
        braking = v * v / (2.0 * self.spec.acceleration)
        ahead = (floor - x) * self.leg.dir
        if ahead + 1e-6 < braking:
            log.warning("car %s cannot stop at floor %d any more", self.spec.id, floor)
            return
        self.floors_travelled += abs(x - self.leg.x0)
        self.leg = Leg(t, x, v, floor, self.spec.max_speed, self.spec.acceleration)

    def _serve(self, stop: CarStop, t: float) -> tuple[list[Event], list[Passenger], float]:
        """Doors fully open: passengers leave, then board (REQ-33)."""
        events, dwell = [], 0.0
        for p in stop.alight:
            self.passengers.remove(p)
            p.arrival_s = t
            dwell += p.leave_s
            events.append(Event(t, "DROPOFF", p.request, self.spec.id, stop.floor))
        stop.alight.clear()
        ev, refused, bdwell = self._board(stop, t)
        return events + ev, refused, dwell + bdwell

    def _board(self, stop: CarStop, t: float) -> tuple[list[Event], list[Passenger], float]:
        events, refused, dwell = [], [], 0.0
        for p in stop.board:
            if self.can_board(self.weight):
                self.passengers.append(p)
                p.pickup_s = t
                dwell += p.board_s
                events.append(Event(t, "PICKUP", p.request, self.spec.id, stop.floor))
            else:
                self._left_behind.append(p)      # presses again when the doors have closed
                self._drop_plan(p)
        stop.board.clear()
        return events, refused, dwell

    def _drop_plan(self, p: Passenger) -> None:
        """A refused passenger no longer rides: remove its drop-off (and the stop if empty)."""
        for i, s in enumerate(self.stops):
            if p in s.alight:
                s.alight.remove(p)
                if i > 0 and not s.alight and not s.board:
                    del self.stops[i]
                return


@dataclass
class RunResult:
    passengers: list[Passenger]
    requests: list[Request]            # released requests, retries included
    retries: list[tuple[str, str]]     # (request_id, retry_of)
    rejected: list[Request]
    end_time_s: float
    stopped_early: bool
    cars: list[ElevatorCar]
    error: str | None = None           # why the run stopped early (link error), else None


class SimulationEngine:
    def __init__(self, building: Building, config: RunConfig, gateway,
                 boarding: dict[str, tuple[float, float]], planner=None):
        """`planner` (optional) gives every car the stop order of a method that
        chooses its insertion positions (weighted.py, reorder.py); it must be the one the allocator itself plans with."""
        self.building = building
        self.config = config
        self.gateway = gateway
        self.boarding = boarding
        self.cars = [ElevatorCar(s, config.passenger_weight_kg, planner) for s in building.elevators]
        self._car_by_id = {c.spec.id: c for c in self.cars}
        self.listeners = []
        self.step_index = 0
        self._queue: list = []          # heap of (time_s, seq, Request)
        self._seq = 0
        self._root: dict[str, Request] = {}
        self._retry_count: dict[str, int] = {}
        self.passengers: list[Passenger] = []
        self.released: list[Request] = []
        self.retries: list[tuple[str, str]] = []
        self.rejected: list[Request] = []
        self._open = 0                  # passengers assigned and not yet arrived

    @property
    def clock_s(self) -> float:
        return self.step_index * self.config.dt_s

    def add_listener(self, listener) -> None:
        self.listeners.append(listener)

    def snapshot(self) -> BuildingState:
        return BuildingState(self.clock_s, tuple(c.state() for c in self.cars))

    def _push(self, r: Request) -> None:
        heapq.heappush(self._queue, (r.time_s, self._seq, r))
        self._seq += 1

    def _emit(self, events: list[Event]) -> None:
        for e in events:
            for listener in self.listeners:
                listener.on_event(e)

    def _release(self, r: Request, now: float) -> None:
        self.released.append(r)
        if not self.building.any_car_serves(r.src, r.dst):
            log.warning("request %s rejected: no car serves floors %d and %d", r.request_id, r.src, r.dst)
            self.rejected.append(r)
            return
        state = self.snapshot()
        e = self.gateway.allocate(r, state)
        car = self._car_by_id[e]
        root = self._root.get(r.request_id, r)
        z_board, z_leave = self.boarding[root.request_id]
        p = Passenger(r, root.time_s, e, car.spec.boarding_time(z_board), car.spec.boarding_time(z_leave))
        self.passengers.append(p)
        self._open += 1
        self._emit([Event(r.time_s, "ASSIGN", r, e, r.src)])
        events, refused = car.assign(p, now, state)
        self._emit(events)
        self._retry(refused)

    def _retry(self, refused: list[Passenger]) -> None:
        """Full car: the passenger presses again (doc 05 assumption 2, REQ-18)."""
        for p in refused:
            self._open -= 1
            old = p.request
            root = self._root.get(old.request_id, old)
            n = self._retry_count.get(root.request_id, 0) + 1
            self._retry_count[root.request_id] = n
            new = Request(f"{root.request_id}.{n}", p.refused_s, old.src, old.dst, retry_of=old.request_id)
            self._root[new.request_id] = root
            self.retries.append((new.request_id, old.request_id))
            self._push(new)

    def step(self) -> None:
        now = self.clock_s
        due = []
        while self._queue and self._queue[0][0] <= now + EPS:
            due.append(heapq.heappop(self._queue)[2])
        for r in due:        # a retry made here is released at the next step, never in a loop
            self._release(r, now)
        for car in self.cars:
            events, refused = car.advance(self.config.dt_s, now)
            self._emit(events)
            self._open -= sum(1 for e in events if e.kind == "DROPOFF")
            self._retry(refused)
        state = self.snapshot() if self.listeners else None
        for listener in self.listeners:
            listener.on_step(state)
        self.step_index += 1

    def _done(self) -> bool:
        return not self._queue and self._open == 0

    def run(self, requests: list[Request], max_time_s: float | None = None) -> RunResult:
        for r in requests:
            self._push(r)
        last_call = max((r.time_s for r in requests), default=0.0)
        limit = max_time_s if max_time_s is not None else last_call + 24 * 3600.0
        stopped, error = False, None
        while not self._done():
            if any(hasattr(l, "is_open") and not l.is_open() for l in self.listeners):
                stopped = True              # 3D window closed: stop, still write output
                break
            if self.clock_s > limit:
                log.error("run stopped at %.1f s: passengers still travelling", self.clock_s)
                stopped = True
                break
            try:
                self.step()
            except LinkError as exc:        # REQ-65: stop the run, output is still written
                log.error("run stopped at %.1f s: %s", self.clock_s, exc)
                stopped, error = True, str(exc)
                break
        return RunResult(self.passengers, self.released, self.retries, self.rejected,
                         self.clock_s, stopped, self.cars, error)
