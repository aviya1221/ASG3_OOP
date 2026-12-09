"""Snapshot of the building given to an allocator (EDD-Allocator: BuildingState,
ElevatorState). It holds exactly what the `alloc` message carries (protocol v2,
doc 06), so the PC and the ESP32 decide from the same data."""
from __future__ import annotations

from dataclasses import dataclass

from .config import ElevatorId
from .route import PlanStop


@dataclass(frozen=True)
class ElevatorState:
    elevator_id: ElevatorId
    position: float          # floors
    next_floor: int          # g: nearest floor where the car can still stop
    direction: int           # d: -1, 0 (idle), 1
    load: int                # persons on board
    stops: tuple[PlanStop, ...]   # visiting order

    def to_message(self) -> dict:
        return {"id": self.elevator_id, "pos": self.position, "next": self.next_floor,
                "dir": self.direction, "load": self.load,
                "stops": [[s.floor, s.dir, s.on, s.off] for s in self.stops]}


@dataclass(frozen=True)
class BuildingState:
    time_s: float
    cars: tuple[ElevatorState, ...]

    def car(self, elevator_id: ElevatorId) -> ElevatorState:
        for c in self.cars:
            if c.elevator_id == elevator_id:
                return c
        raise KeyError(elevator_id)

    def to_message(self) -> list[dict]:
        return [c.to_message() for c in self.cars]
