"""Configuration: the class-contract simulation JSON and the project run file.

EDD-Simulator (ConfigLoader, Building, ElevatorSpec, RunConfig), doc 08.
Both files are checked against their JSON Schema first, then against the rules
the schema cannot express (doc 08, "Rules the schema cannot check").
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

ElevatorId = str  # contract IDs are strings ("E1"); S8 decision, doc 06

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_SCHEMA = REPO_ROOT / "schemas" / "elevator-contract.schema.json"
RUN_SCHEMA = REPO_ROOT / "schemas" / "run-config.schema.json"


class ConfigError(ValueError):
    """An input file is invalid; the message names the field."""


def floors_of(spec) -> list[int]:
    """Expand a contract `Floors` value (range object or list) to a sorted list."""
    if isinstance(spec, dict):
        return list(range(int(spec["min"]), int(spec["max"]) + 1))
    return sorted(int(f) for f in spec)


@dataclass(frozen=True)
class ElevatorSpec:
    id: ElevatorId
    served_floors: frozenset[int]
    initial_floor: int
    max_speed: float          # floors / s
    acceleration: float       # floors / s^2, deceleration has the same magnitude
    door_open_s: float
    door_close_s: float
    max_persons: int
    max_weight_kg: float
    boarding_mean_s: float
    boarding_std_s: float
    boarding_min_s: float

    def serves(self, floor: int) -> bool:
        return floor in self.served_floors

    def travel_time(self, from_pos: float, to_floor: float) -> float:
        """Trapezoidal travel time from rest to rest (doc 05 constraint 8)."""
        d = abs(to_floor - from_pos)
        if d <= 0.0:
            return 0.0
        v, a = self.max_speed, self.acceleration
        if d >= v * v / a:               # reaches full speed
            return d / v + v / a
        return 2.0 * math.sqrt(d / a)    # triangular profile

    def capacity_persons(self, passenger_weight_kg: float) -> int:
        """Effective capacity in persons, C_eff = min(C, floor(W / w)) (doc 07)."""
        return min(self.max_persons, int(self.max_weight_kg // passenger_weight_kg))

    def boarding_time(self, z: float) -> float:
        """Boarding (or leaving) time for a standard-normal draw z (doc 08)."""
        return max(self.boarding_min_s, self.boarding_mean_s + self.boarding_std_s * z)


@dataclass(frozen=True)
class Building:
    name: str
    floors: tuple[int, ...]
    lobby: int
    seed: int
    elevators: tuple[ElevatorSpec, ...]

    @property
    def min_floor(self) -> int:
        return self.floors[0]

    @property
    def max_floor(self) -> int:
        return self.floors[-1]

    def has_floor(self, floor: int) -> bool:
        return floor in self.floors

    def spec(self, elevator_id: ElevatorId) -> ElevatorSpec:
        for e in self.elevators:
            if e.id == elevator_id:
                return e
        raise KeyError(elevator_id)

    def any_car_serves(self, src: int, dst: int) -> bool:
        return any(e.serves(src) and e.serves(dst) for e in self.elevators)


@dataclass(frozen=True)
class GeneratorConfig:
    start_s: float
    end_s: float
    profile: str
    arrivals_per_minute: float
    lobby_share: float


@dataclass(frozen=True)
class LinkConfig:
    enabled: bool
    transport: str
    timeout_ms: int
    max_retries: int
    address: str = ""         # WiFi: "host:port" of the board; empty = its access point default


@dataclass(frozen=True)
class WeightedConfig:
    """Settings of the `weighted` method (doc 07 ADR-7); the defaults are the preset Balanced."""
    floor_weight: float = 0.5     # P_floor, 0.1 to 1
    cabin_weight: float = 0.5     # P_cabin, 0.1 to 1
    allow_detour: bool = True     # False: direction rule (doc 05 constraint 7)
    load_price: float = 0.25      # price of route time per person per car (mu = load_price * people / cars)


@dataclass(frozen=True)
class RunConfig:
    path: str
    simulation_config: str
    requests_file: str | None
    generator: GeneratorConfig | None
    dt_s: float
    passenger_weight_kg: float
    method: str
    link: LinkConfig
    output_dir: str
    extra: dict = field(default_factory=dict)
    weighted: WeightedConfig = WeightedConfig()

    @property
    def mode(self) -> str:
        return "hil" if self.link.enabled else "pc"

    @property
    def run_name(self) -> str:
        return Path(self.path).stem

    def validate(self, building: Building, known_methods: list[str]) -> list[str]:
        problems = []
        if self.method not in known_methods:
            problems.append(f"allocator.method: unknown method {self.method!r} (known: {known_methods})")
        if self.dt_s <= 0:
            problems.append("simulation.time_step_s: must be > 0")
        if self.link.enabled and (self.link.timeout_ms < 1 or self.link.max_retries < 0):
            problems.append("esp32: timeout_ms >= 1 and max_retries >= 0 are required")
        for name in ("floor_weight", "cabin_weight"):
            if not 0.1 <= getattr(self.weighted, name) <= 1.0:
                problems.append(f"allocator.{name}: must be from 0.1 to 1")
        if self.weighted.load_price < 0:
            problems.append("allocator.load_price: must be >= 0")
        for e in building.elevators:
            if e.capacity_persons(self.passenger_weight_kg) < 1:
                problems.append(f"elevator {e.id}: max_weight_kg below one passenger")
        return problems


def _validate_schema(data: dict, schema_path: Path, def_name: str | None, path: str) -> None:
    try:
        import jsonschema
    except ImportError:  # schema check is skipped only if the library is missing
        import warnings
        warnings.warn("jsonschema not installed: schema check of the input files skipped")
        return
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    if def_name:
        schema = {"$ref": f"#/$defs/{def_name}", "$defs": schema.get("$defs", {})}
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
    if errors:
        err = errors[0]
        where = "/".join(str(p) for p in err.absolute_path) or "(root)"
        raise ConfigError(f"{path}: {where}: {err.message}")


class ConfigLoader:
    """Loads and checks the two input files (REQ-40, REQ-49)."""

    @staticmethod
    def load_building(path: str | Path) -> Building:
        path = str(path)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        _validate_schema(data, CONTRACT_SCHEMA, "SimulationConfig", path)
        b = data["building"]
        floors = floors_of(b["floors"])
        lobby = int(b.get("metadata", {}).get("lobby_floor", floors[0]))
        specs, ids = [], set()
        for i, e in enumerate(b["elevators"]):
            where = f"{path}: building/elevators/{i}"
            served = floors_of(e["floors"])
            if e["id"] in ids:
                raise ConfigError(f"{where}/id: duplicate elevator id {e['id']!r}")
            ids.add(e["id"])
            if not set(served) <= set(floors):
                raise ConfigError(f"{where}/floors: floors outside the building")
            if e["initial_floor"] not in served:
                raise ConfigError(f"{where}/initial_floor: not one of the car's floors")
            bt = e["boarding_time_s"]
            if bt["min"] > bt["mean"]:
                raise ConfigError(f"{where}/boarding_time_s: min > mean")
            specs.append(ElevatorSpec(
                id=e["id"], served_floors=frozenset(served), initial_floor=int(e["initial_floor"]),
                max_speed=float(e["max_speed_floors_per_s"]),
                acceleration=float(e["acceleration_floors_per_s2"]),
                door_open_s=float(e["door_open_s"]), door_close_s=float(e["door_close_s"]),
                max_persons=int(e["max_persons"]), max_weight_kg=float(e["max_weight_kg"]),
                boarding_mean_s=float(bt["mean"]), boarding_std_s=float(bt["std"]),
                boarding_min_s=float(bt["min"])))
        if lobby not in floors:
            raise ConfigError(f"{path}: building/metadata/lobby_floor: not a building floor")
        return Building(name=b["name"], floors=tuple(floors), lobby=lobby,
                        seed=int(data["seed"]), elevators=tuple(specs))

    @staticmethod
    def load_run_config(path: str | Path) -> RunConfig:
        path = str(path)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        _validate_schema(data, RUN_SCHEMA, "RunConfig", path)
        g = data.get("generator")
        gen = None
        if g is not None:
            gen = GeneratorConfig(start_s=float(g["start_s"]), end_s=float(g["end_s"]),
                                  profile=g["profile"],
                                  arrivals_per_minute=float(g["arrivals_per_minute"]),
                                  lobby_share=float(g["lobby_share"]))
            if gen.end_s <= gen.start_s:
                raise ConfigError(f"{path}: generator/end_s: must be > start_s")
        if (gen is None) == (data.get("requests_file") is None):
            raise ConfigError(f"{path}: give exactly one of requests_file and generator")
        esp = data["esp32"]
        settings = {k: v for k, v in data["allocator"].items() if k != "method"}
        return RunConfig(
            path=path, simulation_config=data["simulation_config"],
            requests_file=data.get("requests_file"), generator=gen,
            dt_s=float(data["simulation"]["time_step_s"]),
            passenger_weight_kg=float(data["simulation"]["passenger_weight_kg"]),
            method=data["allocator"]["method"],
            link=LinkConfig(enabled=bool(esp["enabled"]), transport=esp["transport"],
                            timeout_ms=int(esp["timeout_ms"]), max_retries=int(esp["max_retries"]),
                            address=esp.get("address", "")),
            output_dir=data["output_dir"], weighted=WeightedConfig(**settings))
