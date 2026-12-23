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

To only look at the method at work, open the [browser simulator](https://aviya1221.github.io/ASG3_OOP/); it needs no installation. The application below produces the measured results and the output files.

From the repository root, with Python 3.13 (3.12 also works) and `jsonschema` installed (`pip install jsonschema`; without it the schema check of the input files is skipped with a warning):

```bash
python -m app.elevator_sim config/run.json                      # default: mixed traffic, weighted
python -m app.elevator_sim config/run.json --method nearest_car --name mixed-nearest
python -m app.elevator_sim config/run-example-small.json        # the worked example of docs/08
python -m app.elevator_sim config/run.json --view               # same run, shown in the 3D view
python -m app.elevator_sim config/run.json --view --speed 1     # real time (default --speed 10)
```

A run reads the run file and the contract config it names, generates the request list (written to `data/requests/<name>.csv`) or reads `requests_file`, simulates, and writes `results/<name>.output.csv` and `results/<name>.summary.json`. Same files and seed give byte-identical output.

## Tests and evaluation

```bash
py -3.13 -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest                       # all tests (TC-001..TC-054 of docs/09-STP-STD.md)
.venv/Scripts/python -m pytest -m "not slow" --cov   # quick run with line coverage (3D view omitted)
.venv/Scripts/python -m app.elevator_sim.batch config/run.json --jobs 6   # evaluation plan of docs/07: 320 runs, about 4 min
```

Tests live in `tests/unit`, `tests/integration` and `tests/system`, with the `B1` / `B2` buildings in `tests/fixtures/`. The batch writes `results/evaluation/runs.json` (one summary per run) and `results/evaluation/comparison.md`; TC-019 and TC-036 read them. The browser engine (`web/engine/`) is tested with Node.js 22 or newer: `node --test "web/test/*.test.js"`. `pytest` runs these tests too and skips them without Node.js. After a change in the simulator or in an allocation method, change the JavaScript port as well and write the parity cases again with `python -m app.elevator_sim.export_web`. Board cases (S11) and 3D-view demonstrations (S12) are listed as skipped.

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
| `weighted.py` | §2.4 Allocator: the method `weighted` (doc 07 ADR-7) | `WeightedAllocator`, `PRESETS` |
| `weighted_eval.py` | evaluation of `weighted` (PC only) | writes `results/evaluation/weighted.md` |
| `output.py` | §2.7 Output and Metrics | `OutputWriter`, `MetricsCollector` |
| `view3d.py` | §2.8 3D View | `View3D` |
| `run.py`, `__main__.py` | §2.1 Run Controller | `RunController`, command line |
| `batch.py` | §2.1 Run Controller (`run_batch`) | evaluation batch and comparison table |
| `link.py` | §2.6 ESP32 Link Client, PC copy of §2.9 | `LinkClient`, `WifiTransport`, `LoopbackTransport`, `ProcessTransport`, `AllocationService` |
| `export_web.py` | NFR-10 check (TC-053) | writes the runs that the browser engine must repeat |
| `parity.py` | NFR-03 check (TC-040) | PC-only vs. HIL run; every decision of the evaluation scenarios |
| `reorder.py` | experiment of doc 07 ADR-6 (PC only, not in the registry) | `ReorderAllocator` (`reorder_bounded`, `reorder_free`): free insertion positions instead of the direction rule |
| `replan.py`, `reassign.py`, `load_aware.py` | experiments of doc 07 ADR-6 (PC only, not in the registry) | `ReplanAllocator`, `PenaltyReplanAllocator`, `ReassignEngine`, `LoadAwareAllocator`: whole-route re-planning, reassignment, a price for the route time |

Hardware in the loop: a run file with `esp32.enabled: true` sends every request to the ESP32 over WiFi (`config/run-hil.json`; board setup in [firmware/README.md](../firmware/README.md)). `"transport": "loopback"` runs the PC copy of the firmware instead, with no board. BLE is not built.

## 3D view

`--view` opens a window that shows the run as it is simulated: one slab per floor, each car at its position with its doors opening and closing, the number of passengers on board next to each car, and each waiting passenger as a dot on the landing of the source floor, in the colour of the car it was allocated to. The run is paced to wall-clock time: `--speed` simulated seconds per real second (default 10). The window redraws at most 30 times per second; the frame count and average rate are printed at the end (NFR-07 asks for at least 20).

Keys: Space pauses, `+` / `-` double or halve the speed, a mouse drag or the arrow keys rotate the camera, the wheel zooms, Esc closes. Closing the window stops the run; the output CSV and the summary are still written, with every row up to that moment, and the command exits with code 1. When the run ends on its own, the output is written first and the window stays open on the last picture until it is closed.

## Reused code and licenses

No third-party code is copied into `app/`. Dependencies: Python standard library; `jsonschema` (MIT) for the schema check.

3D library: **tkinter** (Python standard library, Tcl/Tk 8.6; Python Software Foundation License, Tcl/Tk under the BSD-style Tcl license). `view3d.py` draws on a `tkinter.Canvas` with its own perspective projection, because the view needs only boxes, colours and a camera: nothing to install, and it runs wherever Python runs with a display.
