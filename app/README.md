<!--
LECTURER GUIDELINES: IMPLEMENTATION (lecture 02a, slides 20, 21; lecture 03a, slides 8, 16)
(Hidden on GitHub, visible when editing.)

Assignment To Do 7, 8, 10 (PC side):
- Auto-generator of time-based requests (time, src, target) from the simulation JSON
- Complete simulation of a building with a set of elevators and a list of
  time-based requests, testing the allocation method for total waiting time
- Allocation GUI ("its design is open to your taste"); ours is a 3D building view,
  also used for the demo
- Output in the request-list format plus the allocation and one line per stop
  with the elevator ID

Docs as code (lecture 02a, slide 21):
- Definition of done: a feature is not done until its docs and tests are updated.
- A change to behaviour updates the doc in the same commit / PR.
- Record the sources and licenses of any reused code below.
-->

# App (PC side): generator, simulator, allocation, GUI

## Quick start

From the repository root, with Python 3.13 (3.12 also works) and `jsonschema` installed (`pip install jsonschema`; without it the schema check of the input files is skipped with a warning):

```bash
python -m app.elevator_sim config/run.json                      # default: mixed traffic, best_insertion
python -m app.elevator_sim config/run.json --method nearest_car --name mixed-nearest
python -m app.elevator_sim config/run-example-small.json        # the worked example of docs/08
```

A run reads the run file and the contract config it names, generates the request list (written to `data/requests/<name>.csv`) or reads `requests_file`, simulates, and writes `results/<name>.output.csv` and `results/<name>.summary.json`. Same files and seed give byte-identical output.

## Structure

Package `app/elevator_sim/`, one module per component of [docs/06-design.md](../docs/06-design.md):

| Module | Component | Main classes |
|--------|-----------|--------------|
| `config.py` | §2.1 (loading) | `ConfigLoader`, `Building`, `ElevatorSpec`, `RunConfig` |
| `requests.py` | §2.2 Request Source | `Request`, `CsvRequestReader`, `RequestGenerator`, `boarding_draws` |
| `route.py` | route model of docs/07, shared by cars and allocators | `plan_insertion`, `apply_insertion`, `PlanStop` |
| `state.py` | allocator input (`alloc` message content) | `BuildingState`, `ElevatorState` |
| `engine.py` | §2.3 Simulation Engine | `SimulationEngine`, `ElevatorCar`, `Leg`, `Passenger`, `Event` |
| `allocation.py` | §2.4 Allocator, §2.5 Gateway | `NearestCarAllocator`, `EtaAllocator`, `BestInsertionAllocator`, `AllocatorRegistry`, `AllocationGateway` |
| `output.py` | §2.7 Output and Metrics | `OutputWriter`, `MetricsCollector` |
| `run.py`, `__main__.py` | §2.1 Run Controller | `RunController`, command line |

Not built yet: the 3D view (§2.8, card S8c) and the ESP32 link (§2.6, card S11); a run file with `esp32.enabled: true` is refused.

## Reused code and licenses

No third-party code is copied into `app/`. Dependencies: Python standard library; `jsonschema` (MIT) for the schema check.
