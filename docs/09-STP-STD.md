<!--
LECTURER GUIDELINES: STP AND STD (lecture 02a, slides 3, 9, 18, 19, 22; lecture 03a, slide 7)
(Hidden on GitHub, visible when editing.)

Assignment To Do 9: "Define a testing strategy."

"STP and STD: planning and describing the tests."
Cheat sheet: how we will test, and the tests themselves.

STP (Software Test Plan)
  Answers: How will we test; when are we done?
  Written by: test lead. Read by: QA team, project manager.
  Contents:
  - Scope and items under test
  - Test levels: unit, integration, system (simulation scenarios), hardware in the loop (ESP32)
  - Unit tests per class (every class from docs/06-design.md)
  - Approach and tools
  - Environment and test data
  - Entry and exit criteria
  - Schedule, roles and risks

STD (Software Test Description)
  Answers: Which exact tests, steps, results?
  Written by: test engineers. Read by: testers, auditors.
  Contents of each test case:
  - Test case ID and title (e.g. "### TC-001: ...")
  - Requirement it verifies ("- **Verifies:** REQ-nn, UC-nn")
  - Preconditions and setup ("- **Preconditions:** ...")
  - Step-by-step actions ("- **Steps:** ...")
  - Input data ("- **Input data:** ...")
  - Expected result ("- **Expected result:** ...")

State machines go in the STD too (slide 9): test every state transition.
Traceability (slide 19): every requirement traces to design and to test cases.

FOR OUR PROJECT (Ex3: End-to-End design of a smart elevator system)
Include unit tests for every class in the classDiagram of docs/06-design.md, and
STD test cases (TC-001..TC-nnn) covering:
- Every request in the list is allocated to exactly one elevator and delivered
- Capacity and motion constraints are never violated
- Request generator: same JSON + seed gives the same list; format time,src,target
- Output format: request-list columns + allocation + a stop line with elevator ID
- Allocation method beats the baseline on total waiting time in the agreed scenarios
- ESP32 over BLE/WiFi returns the same allocation as the PC implementation, within
  the time budget; lost-link handling
- Elevator state machine transitions
-->

# Software Test Plan (STP) and Test Description (STD) — Ex3: Smart Elevator Allocation System

This document answers two questions: how the smart elevator allocation system is tested and when testing is done (Test Plan, STP), and which exact tests are run, with which steps, data and expected results (Test Description, STD). Every test case names the requirements (`REQ-nn`, `NFR-nn`) and use cases (`UC-nn`) of [03-SRS.md](03-SRS.md) and [04-use-cases.md](04-use-cases.md) that it verifies. The Test cases column of the SRS traceability matrix points back here.

## Test Plan (STP)

### Scope and Items Under Test

**Under test**

| Item | What is tested | Design reference |
|------|----------------|------------------|
| Configuration loading | Simulation JSON (class schema), run file, building model, modes | SDD §2.1 |
| Request source | CSV request reader, request generator (up-peak, down-peak, inter-floor) | SDD §2.2 |
| Simulation engine | Time steps, car motion, stops, doors, boarding, capacity, retries, end of run | SDD §2.3 |
| Allocation methods | Baseline methods, proposed method, registry, determinism | SDD §2.4 |
| Allocation gateway | One allocation per request in PC-only and hardware-in-the-loop (HIL) mode | SDD §2.5 |
| ESP32 link client | Message format, message numbers, timeout, resend, lost link | SDD §2.6 |
| Output and metrics | Output CSV, run summary, waiting-time metrics, comparison table | SDD §2.7 |
| 3D view | Car positions, allocation display, frame rate, closing the window | SDD §2.8 |
| ESP32 firmware | Allocation on the board, same answer as the PC, memory, no reset | SDD §2.9 |
| Browser engine | Same allocations and event times as Python, live traffic, changes during a run | SDD §2.10 |
| Browser city view | Pace, smooth poses, places, light, focus by click, frame rate | SDD §2.11 |
| Data files | `data/requests/**/*.csv`, `results/**/*.csv`, `config/*.json` | [08-data-formats.md](08-data-formats.md) |

**Not under test**
- Physical sensors and real elevator hardware: out of scope in the SoW.
- The internals of third-party packages (the 3D library, the JSON-schema package, the ESP32 Arduino core): only our use of them is tested.
- The comparison against other teams' simulators: the class schema is checked, their code is not.

### Test Levels

| Level | What it covers | How it runs | Test cases |
|-------|----------------|-------------|------------|
| Unit | One class at a time (every class of the [06-design.md](06-design.md) class diagrams), with fakes for its neighbours | `pytest` on the PC, no board | Unit tests per class (below), TC-001..TC-005, TC-007..TC-011, TC-017, TC-018, TC-020..TC-024, TC-028..TC-032, TC-034, TC-048..TC-052; `node --test` for TC-054, TC-055, TC-057, TC-058 |
| Integration | Engine + gateway + allocator + output writer + metrics in one process; the link client with `LoopbackTransport` and the PC copy of `AllocationService` | `pytest` on the PC, no board | TC-006, TC-012..TC-016, TC-025..TC-027, TC-033, TC-039, TC-041..TC-044 |
| System | Whole scenarios from the simulation JSON and run file to the output CSV and run summary; the method comparison; performance | Command-line runs on the development laptop | TC-019, TC-035..TC-038, TC-046, TC-047, TC-053, TC-056, TC-059, TC-060 |
| Hardware in the loop | The real ESP32 over WiFi, against the PC-only run of the same scenario | Laptop + ESP32 board | TC-040, TC-045, and TC-044 repeated on the board |

The elevator state machine of [06-design.md](06-design.md) (Error Handling and Edge Cases) is tested transition by transition in TC-048.

### Unit Tests per Class

Every class of the two class diagrams in [06-design.md](06-design.md) (Module and Class Design) has unit tests. Test file names follow `tests/unit/test_<module>.py`.

| Class | Unit tests check | Related TC |
|-------|------------------|------------|
| `RunController` | `run` wires the loader, request source, engine and listeners and returns a `RunResult`; `run_batch` runs every method on every scenario | TC-005, TC-036 |
| `ConfigLoader` | `load_building` accepts a valid class-schema file and rejects an invalid one naming the field; `load_run_config` validates against `schemas/run-config.schema.json` | TC-001, TC-003, TC-004 |
| `Building` | Floor range, lobby, seed, elevator list; `spec` for a known and an unknown ID; `has_floor` at both ends of the range and outside it | TC-001 |
| `ElevatorSpec` | `serves` for served and unserved floors; `travel_time` for a trapezoid profile and a short triangle profile against hand-computed values | TC-021 |
| `RunConfig` | `validate` returns an empty list for a valid file and one message per problem (unknown method, `dt_s` ≤ 0, missing generator and request list) | TC-004 |
| `Request` | `direction` is +1 up and −1 down; `check` returns the reason for a floor outside the building and for `src = dst`, and an empty string otherwise | TC-008, TC-009 |
| `RequestSource` | Interface contract: both implementations return requests sorted by `time_s`, file order kept for equal times | TC-011 |
| `CsvRequestReader` | Header must be exactly `request_id,time_s,src,dst`; bad rows (floor outside, `src = dst`, bad number, duplicate ID) are dropped and logged; good rows kept | TC-007..TC-009 |
| `RequestGenerator` | Same seed gives the same list; traffic shares per profile; times inside the window; sorted output; `boarding_draws` repeatable; `write_csv` header | TC-028..TC-032 |
| `SimulationEngine` | `step` advances the clock by `dt_s`; requests released at their call time in file order; `snapshot` matches the cars; listeners receive every event; run ends when all are delivered | TC-010, TC-011, TC-020, TC-027 |
| `ElevatorCar` | `assign` adds the stops; `advance` moves with the speed and acceleration limits, opens and closes doors, boards only its own passengers; `can_board` for persons and weight; `state` | TC-021..TC-025, TC-048 |
| `StopList` | `add` and `remove`; `next_stop` keeps the current direction while stops remain on that side, then turns; `floors` without duplicates | TC-022, TC-048 |
| `Passenger` | `waiting_time` = arrival − original call, also for a retry passenger whose request is newer than the original call | TC-013, TC-026 |
| `Event` | `to_row` writes the request-list columns plus `elevator_id,event,floor` for `ASSIGN`, `PICKUP` and `DROPOFF` | TC-033 |
| `EventListener` | Interface contract: the engine calls `on_event` for every event and `on_step` once per step, in time order | TC-033 |
| `OutputWriter` | One row per event, exact header, rows in time order, `close` writes the run summary | TC-033, TC-035 |
| `MetricsCollector` | Total, average and maximum waiting time against hand-computed values; `summary` contains the seed, method and `retry_of` links | TC-013, TC-034 |
| `View3D` | `on_step` moves each car to its position; waiting passengers show their elevator; `is_open` turns false when the window closes | TC-037, TC-038 |
| `DoorState` | Values `CLOSED`, `OPENING`, `OPEN`, `CLOSING` follow the order of the state diagram | TC-048 |
| `Allocator` | Interface contract run on every implementation: returns an existing elevator ID that serves `src` and `dst`; same input gives the same output | TC-017 |
| `NearestCarAllocator`, `EtaAllocator` | Picks the car the baseline rule names on hand-built states (ties broken by the lowest ID) | TC-018 |
| `BestInsertionAllocator` | `cost` equals the hand-computed value on a small state; `allocate` returns the car with the lowest cost, ties by the lowest ID | TC-018 |
| `WeightedAllocator` | Score equals $\Delta W$ for equal weights without the price; normalized weights; price grows with the people in the building; no detour when the switch is off; `planner` returns the insertion that was scored | TC-049..TC-052 |
| `AllocatorRegistry` | `names` lists the baseline and proposed methods; `get` returns a working instance; an unknown name is an error | TC-004, TC-018 |
| `BuildingState` | `car` by ID; `to_message` gives the `alloc` fields and stays under 4,096 bytes for 20 floors and 4 cars | TC-039 |
| `ElevatorState` | `to_message` gives `pos`, `dir`, `load`, `stops` for one car | TC-039 |
| `AllocationGateway` | Calls its one `Allocator` once per accepted request; rejects a request no car can serve; never changes an allocation | TC-014, TC-015 |
| `LinkClient` | `open` sends `hello` (with the settings of `weighted` when it is the method) and waits for `ready`; `allocate` sends `alloc` and reads `result`; drops replies with another message number; timeout, resend, retry limit, unknown elevator ID | TC-039, TC-041..TC-044 |
| `Transport` | Interface contract run on every implementation: `send_line` then `receive_line` round trip, `receive_line` times out with no data | TC-039 |
| `ProcessTransport` | Runs the firmware's C++ core built for the PC; its replies equal the PC copy of `AllocationService` for every message type and bad line, and its allocations equal the PC methods on the evaluation scenarios (NFR-03) | TC-040, TC-043 |
| `WifiTransport` | Connects to host and port, sends and receives one line split over TCP segments, times out with no data, reports a closed connection; on the board, reconnects after a TCP reset | TC-039, TC-040, TC-044 |
| `LoopbackTransport` | Passes each line to `AllocationService.handle_line` and returns its answer, so link tests need no board | TC-039, TC-041 |
| `AllocationService` | `handle_line` answers `hello`, `alloc` and malformed lines with `ready`, `result` and `error`; refuses `weighted` without its settings or with a weight of 0; answers `error` with reason `too_long` for an oversized line | TC-039, TC-043 |

The browser engine has its own unit tests in `web/test/engine.test.js`; the classes it ports from Python are also covered by the replayed runs of TC-053.

| Class (JavaScript) | Unit tests check | Related TC |
|-------|------------------|------------|
| `WebSimulationEngine` (`SimulationEngine` in `web/engine/engine.js`) | `setAllocator` changes only later requests and no planned stop; every passenger arrives in the allocated car; capacity; a retry keeps the first call time | TC-053, TC-054 |
| `LiveTraffic` | Same calls for the same seed at any step size; rate, shares and draws of every profile; `set` during a run; wrong settings refused | TC-054 |
| `World` | Pause; a long gap counts as 0.1 s; the picture rate does not change the events | TC-055 |
| `BuildingSim` | Poses without jumps; doors between closed and open; counters add up; late work is dropped | TC-055 |
| `City` | Traffic and settings act on the running engines; structure restarts one building; compare mode and back | TC-057 |
| `SharedTraffic` | Every copy gets the same calls | TC-057 |
| `LiveMetrics` | Figures equal those computed from the passengers; a retry keeps one wait; wrong-way count as in Python | TC-058 |
| `OverloadDetector` | On when calls outrun the cars, off after the queue is gone, never at normal load | TC-058 |
| `Panel` | Needs a browser: checked in TC-059. Its texts are tested in `web/test/panel.test.js` | TC-058, TC-059 |
| `CityScene`, `Tower`, `Street` | Need a browser: checked in TC-056. Their places and light (`web/scene/layout.js`) are tested in `web/test/scene.test.js` | TC-055, TC-056 |

### Approach and Tools

- **Requirement-based.** Each test case verifies at least one `REQ`, `NFR` or `UC`. A requirement is covered when at least one test case that names it passes. Verification method: test (T) for every requirement; inspection (I) is added for REQ-22 (code review of the allocator inputs) and demonstration (D) for the 3D view (REQ-56, REQ-57).
- **Hand-computed scenarios.** Small buildings (1 or 2 cars, 10 floors) with 1 to 3 requests whose times can be worked out on paper; the expected values are written in the test.
- **Output oracle.** One helper checks any output CSV and run summary against the invariants of the guideline block: every accepted request has exactly one `ASSIGN`, one `PICKUP` and one `DROPOFF` row with the same elevator ID, in that time order, at its `src` and `dst`; the car load never exceeds `max_persons` or `max_weight_kg`; the car never moves faster than `max_speed`. The oracle runs on every system and HIL output.
- **Fakes.** A spy allocator records each call (clock, request, visible requests); a scripted fake transport drops, delays or corrupts replies; `LoopbackTransport` with the PC copy of `AllocationService` stands in for the board.
- **Statistical checks with fixed seeds.** Generator shares and uniformity are checked on 2,000 requests with a fixed seed, so the test result is the same every run.
- **Replay against Python.** Whole Python runs are exported and repeated by the JavaScript engine; every allocation must be equal and every event time within 1e-6 s. `pytest` also makes the runs again and compares them with the saved files, so old files are noticed.
- **Tools.** `node --test` (Node.js 22, no packages) for the browser engine, `pytest` and `pytest-cov` (test dependencies), `check_docs.py` for file formats, a serial monitor for the ESP32 log, the laptop clock for timing.
- **Firmware.** The allocation code is tested first on the PC through `LoopbackTransport`, then on the board in HIL mode with the same scenarios.

### Environment and Test Data

**Environment**
- Development laptop, Python 3.13, packages from the project's requirements file only (NFR-08).
- Node.js 22 or newer for the browser engine tests; without it `pytest` skips them.
- ESP32 development board with the project firmware, reachable from the laptop over WiFi (S11 decision: the board's own access point, [firmware/README.md](../firmware/README.md)).

**Test data**

| Data | Content | Used by |
|------|---------|---------|
| `B1` building | 10 floors (0..9), lobby 0, 1 car, `max_speed` 2 floors/s, `acceleration` 1 floor/s², doors 2 s + 2 s | Hand-computed unit and integration tests |
| `B2` building | As `B1` with 2 cars | Allocation, boarding and sharing tests |
| `B20` building | 20 floors, 4 cars, the evaluation building of [07-allocation-method.md](07-allocation-method.md) | System, performance and HIL tests |
| Invalid files | Simulation JSON with a missing field, a wrong type and an unknown field; run file with an unknown method; request CSVs with a wrong header, a floor outside the building, `src = dst`, a duplicate ID | Error-path tests |
| Evaluation scenarios | The scenarios, loads and paired seeds of the evaluation plan in [07-allocation-method.md](07-allocation-method.md) | TC-019, TC-040, TC-045 |
| Parity cases | 18 Python runs in `web/test/parity/` ([08-data-formats.md](08-data-formats.md), Parity Case Files) | TC-053 |
| 1,000-request scenario | Up-peak on `B20` | TC-046 |

The small buildings and invalid files live under `tests/fixtures/`. Generated request lists of the evaluation scenarios are written to `data/requests/` and their outputs to `results/`, so `check_docs.py` checks their headers.

### Entry and Exit Criteria

**Entry criteria**
- Unit tests of a class: the class exists with the public methods of the class diagram.
- Integration and system tests: all unit tests pass; the simulation JSON and run file of the scenario pass schema validation.
- HIL tests: the integration tests with `LoopbackTransport` pass; the firmware is flashed and answers `hello` with `ready`.

**Exit criteria (testing is done when)**
- Every test case TC-001..TC-060 has been run and passes, or a failure is recorded with its reason in [11-conclusion.md](11-conclusion.md).
- Every `REQ` and `NFR` of [03-SRS.md](03-SRS.md) is verified by at least one passing test case (no Gap in the traceability matrix).
- All Must requirements pass. A failing Should or Could requirement is allowed only when it is recorded with its reason.
- Line coverage of the PC package is at least 80% (`pytest-cov`). The 3D rendering layer (drawing code under `View3D`) is excluded from the measurement (`omit` in `.coveragerc`) and is verified by TC-037 and TC-038 instead.
- Every output file in `results/` passes `check_docs.py` with 0 errors (NFR-05).

**Suspension.** HIL tests stop when the board resets or the link cannot be opened after one reconnect; they resume after the cause is fixed, starting again from TC-040.

### Schedule, Roles and Risks

**Schedule** (ROADMAP cards)

| Card | Testing work |
|------|--------------|
| S8 | Unit tests written together with each class (simulator, generator, allocation, output) |
| S10 | Integration and system tests, output oracle, benchmark runs (TC-019, TC-046), coverage report |
| S11 | Link tests on the PC (TC-039, TC-041..TC-044) |
| S11b | Firmware tests on the board (TC-040, TC-044, TC-045) |
| S12 | 3D view tests during the demo preparation (TC-037, TC-038) |
| S21 | Browser engine tests (TC-053, TC-054) |
| S25 | `weighted` in the firmware: link tests on the PC (TC-039, TC-043, TC-050), then the board (TC-040, TC-045) |
| S22 | City view tests (TC-055, TC-056) |
| S23 | Control panel and compare mode tests (TC-057..TC-059) |
| S24 | Public page test (TC-060) |
| S13 | Results and any failed or skipped tests reported in the conclusion |

**Roles**
- Test lead: keeps this document and the traceability matrix current, reviews each test case against its requirement.
- Developer: writes the unit tests with each class and keeps them passing before each commit.
- HIL tester: runs the board tests and records the timing and serial log.

**Risks**

| Risk | Effect | Mitigation |
|------|--------|------------|
| No ESP32 board or no working link near the deadline | HIL tests (TC-040, TC-044, TC-045) cannot run | Run the same tests through `LoopbackTransport` with the PC copy of `AllocationService`; record the board tests as not run |
| The proposed method does not beat the baseline in a scenario | TC-019 fails | Report the scenario and the numbers honestly in the conclusion; the test still counts as run |
| Floating-point time steps make hand-computed times differ slightly | False failures in motion and dwell tests | Compare times with a tolerance of one time step (`dt_s`) |
| The 3D view is slow on the test laptop | NFR-07 fails; system tests slow down | Run all non-view tests with the view off; NFR-07 is a Could requirement |
| The class schema changes | Config tests and fixtures break | Fixtures are generated from `schemas/elevator-contract.schema.json`; schema tests run first |
| Statistical generator tests are flaky | Random failures | Fixed seeds and tolerances of more than 3 standard deviations |

## Test Cases (STD)

Default setup for all cases, unless a case says otherwise: PC-only mode, 3D view off, `dt_s` = 0.1 s, passenger weight 75 kg, boarding duration 1 s per passenger. Times are compared with a tolerance of one time step.

### TC-001: Building model loaded from a valid simulation JSON
- **Verifies:** REQ-01, REQ-02, REQ-03, REQ-40, UC-02
- **Preconditions:** `B2` simulation JSON valid against `schemas/elevator-contract.schema.json`.
- **Steps:** 1. Call `ConfigLoader.load_building` on the file. 2. Read the floor range, lobby, seed and every `ElevatorSpec` from the returned `Building`.
- **Input data:** `B2` simulation JSON (10 floors, lobby 0, 2 cars, each with every elevator parameter of the class schema set to a distinct value).
- **Expected result:** `min_floor` 0, `max_floor` 9, lobby 0, seed as in the file; 2 elevators with different IDs; every elevator parameter of each car equals the file value; `has_floor(9)` is true and `has_floor(10)` false.

### TC-002: Cars start at their initial floors
- **Verifies:** REQ-04, UC-02
- **Preconditions:** `B2` with initial floors 0 and 5.
- **Steps:** 1. Create a `SimulationEngine` for `B2` with no requests. 2. Call `snapshot()` before the first `step()`.
- **Input data:** `B2`, empty request list.
- **Expected result:** car 1 at position 0.0, car 2 at position 5.0, both idle with doors closed, time 0.

### TC-003: Invalid simulation JSON is rejected with the field name
- **Verifies:** REQ-05, UC-02
- **Preconditions:** Three invalid copies of `B2`.
- **Steps:** 1. Call `ConfigLoader.load_building` on each file. 2. Read the error message.
- **Input data:** (a) `max_speed` missing in car 1; (b) `max_persons` given as `"eight"`; (c) a negative number of floors.
- **Expected result:** each load fails before any run starts; the message names the JSON path of the first invalid field (for example `elevators[0].max_speed`); no output file is written.

### TC-004: Run file read and allocation method chosen from it
- **Verifies:** REQ-08, REQ-49, UC-02, UC-04
- **Preconditions:** Run files valid against `schemas/run-config.schema.json`.
- **Steps:** 1. Load a run file with `method` = baseline, run 3 requests, read the method in the run summary. 2. Repeat with `method` = proposed. 3. Load a run file with an unknown method name.
- **Input data:** `B2`, 3 requests, 3 run files.
- **Expected result:** steps 1 and 2 write the chosen method name in the run summary and `AllocatorRegistry.get` is called with that name; step 3 is rejected by `RunConfig.validate` with a message naming `method`, before the run.

### TC-005: PC-only mode makes every allocation on the PC
- **Verifies:** REQ-06, UC-02
- **Preconditions:** Run file with `mode` = PC-only.
- **Steps:** 1. Start `RunController.run`. 2. Inspect the `Allocator` held by the `AllocationGateway`. 3. Count transport connections.
- **Input data:** `B2`, 5 requests.
- **Expected result:** the gateway's target is the method from the run file (not a `LinkClient`); no `Transport` is created; 5 `ASSIGN` rows are written.

### TC-006: Hardware-in-the-loop mode sends every allocation to the link
- **Verifies:** REQ-07, REQ-60, UC-05
- **Preconditions:** Run file with `mode` = HIL; `LoopbackTransport` with the PC copy of `AllocationService` (no board).
- **Steps:** 1. Start the run. 2. Count the `alloc` lines that `AllocationService.handle_line` receives. 3. Compare each `ASSIGN` elevator ID with the `result` the service returned.
- **Input data:** `B2`, 20 requests.
- **Expected result:** the gateway's target is a `LinkClient`; 20 `alloc` lines, one per request; every `ASSIGN` elevator ID equals the service's answer.

### TC-007: Request list read from CSV with the exact header
- **Verifies:** REQ-10, REQ-41, UC-02
- **Preconditions:** `B1`.
- **Steps:** 1. Read a valid CSV with `CsvRequestReader`. 2. Read a CSV whose header is `time,src,target`.
- **Input data:** (1) header `request_id,time_s,src,dst`, rows `1,0.0,0,5` and `2,3.5,7,2`; (2) the same rows with the wrong header.
- **Expected result:** (1) two `Request` objects with the file's ID, time, `src` and `dst`; (2) the file is rejected with a message naming the expected header; no request is read.

### TC-008: Request with a floor outside the building is rejected
- **Verifies:** REQ-11, UC-01
- **Preconditions:** `B1` (floors 0..9).
- **Steps:** 1. Read the CSV. 2. Read the log.
- **Input data:** rows `1,0,0,5`, `2,1,0,10`, `3,2,-1,4`.
- **Expected result:** only request 1 is accepted; requests 2 and 3 are logged with the reason "floor outside the building" and the floor; the run continues.

### TC-009: Request with the same source and target floor is rejected
- **Verifies:** REQ-12, UC-01
- **Preconditions:** `B1`.
- **Steps:** 1. Read the CSV. 2. Read the log.
- **Input data:** rows `1,0,3,3`, `2,1,3,4`.
- **Expected result:** request 1 is logged with the reason "source equals target" and dropped; request 2 is accepted.

### TC-010: Requests reach the allocation method online
- **Verifies:** REQ-13, UC-01
- **Preconditions:** `B2`; a spy allocator that records the clock and the requests it can see at each call.
- **Steps:** 1. Run the engine with the spy as the gateway's target. 2. Compare each recorded clock with the request's `time_s`.
- **Input data:** requests at 0.0, 4.0 and 9.5 s.
- **Expected result:** 3 calls, each at the request's call time (within `dt_s`); at each call the spy sees only that request and none with a later call time.

### TC-011: Requests with the same call time keep file order
- **Verifies:** REQ-14, UC-02
- **Preconditions:** `B2`; spy allocator.
- **Steps:** 1. Run the requests. 2. Read the order of the spy's calls.
- **Input data:** rows `5,2.0,0,4`, `3,2.0,0,7`, `9,2.0,6,1` (same time, IDs out of order).
- **Expected result:** the spy is called for 5, 3, 9 in that order, the same for the CSV reader and the generator output.

### TC-012: Passengers share one car
- **Verifies:** REQ-15, UC-01
- **Preconditions:** `B1` (1 car, `max_persons` 8) at floor 0.
- **Steps:** 1. Run both requests. 2. Read the `PICKUP` and `DROPOFF` rows.
- **Input data:** `1,0.0,0,5` and `2,0.0,0,6`.
- **Expected result:** both passengers board at floor 0 in the same stop (same time); the car carries 2 passengers between floors 0 and 5; drop-offs at 5 then 6 without returning to floor 0.

### TC-013: Full car turns the passenger into a linked retry request
- **Verifies:** REQ-16, REQ-17, REQ-18, UC-01
- **Preconditions:** `B1` with `max_persons` = 1.
- **Steps:** 1. Run the two requests. 2. Read the output rows and the run summary.
- **Input data:** `1,0.0,0,5` and `2,0.0,0,6`.
- **Expected result:** request 1 boards; request 2 does not board and a new request `R2.1` (ID rule of [08-data-formats.md](08-data-formats.md)), floors 0 → 6, `time_s` = the moment the doors closed on the full car (5.0 s), is created and allocated; the run summary holds `retry_of`: `R2.1` → `R2`; the chain ends with exactly one delivery of that passenger, whose waiting time is its arrival time minus 0.0 (the original call), not minus the retry time. With one car the retry is given to the same full car, which passes the floor without opening, so a second retry `R2.2` → `R2.1` follows at once (full-car bypass, [06-design.md](06-design.md)).

### TC-014: Every accepted request is allocated to exactly one elevator and delivered
- **Verifies:** REQ-20, REQ-37, UC-01, UC-02
- **Preconditions:** Output oracle available.
- **Steps:** 1. Run each evaluation scenario on `B20` with every method. 2. Run the output oracle on each output.
- **Input data:** evaluation scenarios of [07-allocation-method.md](07-allocation-method.md).
- **Expected result:** for every accepted request: exactly one `ASSIGN` row with an existing elevator ID, exactly one `PICKUP` at `src` and one `DROPOFF` at `dst` with the same elevator ID; no request without a `DROPOFF`.

### TC-015: An allocation is never changed
- **Verifies:** REQ-21, UC-01
- **Preconditions:** `B20`; spy allocator wrapped around the proposed method.
- **Steps:** 1. Run a scenario. 2. Count the gateway calls per request ID. 3. Compare the `ASSIGN`, `PICKUP` and `DROPOFF` elevator IDs of each request.
- **Input data:** one up-peak evaluation scenario.
- **Expected result:** one call per request ID (a retry has its own ID); the three rows of a request name the same elevator.

### TC-016: The allocation uses only the request and the known elevator state
- **Verifies:** REQ-22, UC-01
- **Preconditions:** None (works on the allocator alone).
- **Steps:** 1. Inspection: check that `Allocator.allocate` and `BestInsertionAllocator.cost` read nothing but their `Request` and `BuildingState` arguments (no globals, files, clock or sensor input). 2. Build a `BuildingState` by hand, outside the simulator, and call `allocate`. 3. Run the same request and state through the simulator's snapshot.
- **Input data:** hand-built `B2` state: car 1 at 2.0 going up with stops [6], car 2 idle at 8.0; request 0 → 4.
- **Expected result:** step 1 finds no other input; steps 2 and 3 return the same elevator ID.

### TC-017: Same request and state give the same elevator
- **Verifies:** REQ-23
- **Preconditions:** Every method from `AllocatorRegistry.names()`.
- **Steps:** 1. Call `allocate` 100 times with the same request and state. 2. Create a new instance and call it again. 3. Repeat for every method.
- **Input data:** the state of TC-016 and 10 other hand-built states, including ties between two cars.
- **Expected result:** one elevator ID per (method, request, state) across all 101 calls; ties go to the lowest elevator ID; the ID always serves `src` and `dst`.

### TC-018: Baseline and proposed methods are available and correct on small cases
- **Verifies:** REQ-24, REQ-25, REQ-08, UC-04
- **Preconditions:** `AllocatorRegistry` filled.
- **Steps:** 1. Read `names()`. 2. For each hand-built state, compute by hand the baseline choice and the proposed `cost` of each car (cost function of [07-allocation-method.md](07-allocation-method.md)). 3. Call `NearestCarAllocator.allocate`, `EtaAllocator.allocate`, `BestInsertionAllocator.cost` and `BestInsertionAllocator.allocate`.
- **Input data:** 5 hand-built `B2` states (idle cars, a car passing the source floor in the right direction, a car going the wrong way, a nearly full car, a tie).
- **Expected result:** at least 1 baseline name and the proposed name are listed; the baseline returns the hand-computed car; `cost` equals the hand value within 0.01 s; the proposed method returns the car with the lowest hand-computed cost.

### TC-019: Proposed method beats the baseline on total waiting time
- **Verifies:** REQ-25, REQ-53, NFR-09, UC-04
- **Preconditions:** TC-014 passes; evaluation scenarios generated.
- **Steps:** 1. Run every scenario, load and paired seed of the evaluation plan with each baseline and with the proposed method (`RunController.run_batch`). 2. Compare the total waiting time per scenario and load, over the paired seeds.
- **Input data:** evaluation plan of [07-allocation-method.md](07-allocation-method.md) on `B20`.
- **Expected result:** for every scenario and load, the proposed method's mean total waiting time over the paired seeds is lower than that of every baseline and at least 4% below that of `nearest_car` (NFR-09). The proposed method is `weighted`; summed over the scenarios, its total is also below that of `best_insertion` at both loads (ADR-7). The numbers are written to the comparison table in `results/`.

### TC-020: Simulation time advances in run-file steps
- **Verifies:** REQ-30, UC-02
- **Preconditions:** `B1`; a listener that records the time of every `on_step`.
- **Steps:** 1. Run with `dt_s` = 0.1 for 10 s of simulated time. 2. Repeat with `dt_s` = 0.5.
- **Input data:** one request `1,0.0,0,9`.
- **Expected result:** consecutive step times differ by exactly the run file's `dt_s` (0.1 then 0.5 s); the first step is at 0.0.

### TC-021: Cars move with the speed and acceleration limits
- **Verifies:** REQ-31
- **Preconditions:** `B1` car idle at floor 0, doors closed; `max_speed` 2 floors/s, `acceleration` 1 floor/s².
- **Steps:** 1. Assign a stop at floor 9 and step until the car stops; record position per step. 2. Repeat from floor 0 to floor 2. 3. Compare with `ElevatorSpec.travel_time`.
- **Input data:** trips 0 → 9 and 0 → 2.
- **Expected result:** 0 → 9: 2 s accelerating (2 floors), 2.5 s at 2 floors/s (5 floors), 2 s braking (2 floors), arrival after 6.5 s; 0 → 2: no cruise phase, peak speed 1.41 floors/s, arrival after 2.83 s; speed never above 2 floors/s, change in speed never above 1 floor/s² per step; `travel_time` gives the same values.

### TC-022: Cars stop at every boarding and leaving floor
- **Verifies:** REQ-32, UC-01
- **Preconditions:** `B1` at floor 0.
- **Steps:** 1. Run the requests. 2. List the floors where the car opened its doors.
- **Input data:** `1,0.0,2,7` and `2,0.0,4,5`.
- **Expected result:** doors open at 2, 4, 5 and 7, in that order, and at no other floor; `StopList.next_stop` keeps the up direction until floor 7.

### TC-023: Dwell time at a stop
- **Verifies:** REQ-33
- **Preconditions:** `B1`, door opening 2 s, door closing 2 s; boarding durations set to 1.0 s and 1.5 s.
- **Steps:** 1. Two passengers board at floor 0. 2. Measure from the doors starting to open to the doors finished closing.
- **Input data:** `1,0.0,0,5` and `2,0.0,0,6`.
- **Expected result:** the car stays at floor 0 for 2 + 1.0 + 1.5 + 2 = 6.5 s, then leaves.

### TC-024: A passenger boards only the allocated car
- **Verifies:** REQ-34, UC-01
- **Preconditions:** `B2`, both cars arrive at floor 3 at the same time (car 1 for its own stop, car 2 for the passenger); allocation forced to car 2 with a stub allocator.
- **Steps:** 1. Run. 2. Read the `PICKUP` row.
- **Input data:** one request 3 → 8 allocated to car 2, plus one request 0 → 3 for car 1.
- **Expected result:** the passenger boards car 2 only; car 1 opens its doors at floor 3 and leaves without the passenger.

### TC-025: Capacity is never exceeded
- **Verifies:** REQ-35, REQ-38, UC-01
- **Preconditions:** Output oracle; a listener that checks every car's load at every step.
- **Steps:** 1. Run every evaluation scenario with every method. 2. Run a stress case on `B1` with `max_persons` 4 and `max_weight_kg` 225 (passenger weight 75 kg, so the weight limit binds at 3).
- **Input data:** evaluation scenarios; stress case of 10 requests at time 0 from floor 0.
- **Expected result:** at every step, passengers per car ≤ `max_persons` and passengers × 75 kg ≤ `max_weight_kg`; in the stress case at most 3 board per trip and the others become retry requests.

### TC-026: Call, pickup and arrival times are recorded
- **Verifies:** REQ-36, REQ-52, UC-02
- **Preconditions:** `B1` at floor 0.
- **Steps:** 1. Run the request. 2. Read the `Passenger` record and the output rows.
- **Input data:** `1,1.0,0,9`.
- **Expected result:** call 1.0 s; pickup after the door cycle at floor 0; arrival 6.5 s of travel plus the door opening later (TC-021, TC-023 values); call ≤ pickup ≤ arrival; `waiting_time()` = arrival − 1.0.

### TC-027: Run ends when every request has arrived
- **Verifies:** REQ-37, UC-02
- **Preconditions:** `B2`.
- **Steps:** 1. Run 10 requests. 2. Note the time of the last `DROPOFF` and the end time of the run.
- **Input data:** 10 requests between 0 and 30 s.
- **Expected result:** the run ends at the first step after the last `DROPOFF`; no step before it ends the run; `RunResult` reports 10 delivered.

### TC-028: Generated request lists are reproducible
- **Verifies:** REQ-43, NFR-01, UC-03
- **Preconditions:** Run file with a `generator` section; `B20` simulation JSON with seed 42.
- **Steps:** 1. Generate the list 10 times and write it with `RequestGenerator.write_csv`. 2. Compare the files byte by byte. 3. Generate once with seed 43.
- **Input data:** seeds 42 and 43.
- **Expected result:** the 10 files with seed 42 are byte-identical; `boarding_draws` are identical too; the file with seed 43 differs.

### TC-029: Up-peak traffic share
- **Verifies:** REQ-44, UC-03
- **Preconditions:** `B20`, `profile` up-peak, `lobby_share` 0.8, 2,000 requests, seed 42.
- **Steps:** 1. Generate. 2. Count requests with `src` = lobby.
- **Input data:** as above.
- **Expected result:** share from the lobby between 0.77 and 0.83 (more than 3 standard deviations around 0.8).

### TC-030: Down-peak traffic share
- **Verifies:** REQ-45, UC-03
- **Preconditions:** As TC-029 with `profile` down-peak.
- **Steps:** 1. Generate. 2. Count requests with `dst` = lobby.
- **Input data:** as above.
- **Expected result:** share to the lobby between 0.77 and 0.83.

### TC-031: Inter-floor traffic is uniform over floors
- **Verifies:** REQ-46, UC-03
- **Preconditions:** `B20`, `profile` inter-floor, 2,000 requests, seed 42.
- **Steps:** 1. Generate. 2. Count requests per source floor. 3. Chi-square test against the uniform distribution.
- **Input data:** as above.
- **Expected result:** p-value above 0.01; every floor appears as a source.

### TC-032: Generator window, order and file format
- **Verifies:** REQ-42, REQ-47, REQ-48, UC-03
- **Preconditions:** `B20`, `start_s` 100, `end_s` 400, each profile.
- **Steps:** 1. Generate and write each list. 2. Check times, order, floors and header. 3. Run `check_docs.py`.
- **Input data:** the three profiles, seed 42.
- **Expected result:** every `time_s` in [100, 400]; rows sorted by `time_s`; every floor inside the building and `src` ≠ `dst`; header exactly `request_id,time_s,src,dst`; `check_docs.py` reports 0 errors for the files.

### TC-033: Output file format
- **Verifies:** REQ-50, REQ-51, NFR-05, UC-02
- **Preconditions:** `B2`.
- **Steps:** 1. Run 3 requests. 2. Read the output CSV. 3. Run `check_docs.py` and the output oracle.
- **Input data:** `1,0.0,0,5`, `2,2.0,7,1`, `3,2.0,3,4`.
- **Expected result:** header exactly `request_id,time_s,src,dst,elevator_id,event,floor`; one `ASSIGN` row per request with its request-list columns and elevator ID; one `PICKUP` row at `src` and one `DROPOFF` row at `dst` per request, each with time, floor and elevator ID; rows in time order; 0 errors.

### TC-034: Waiting-time metrics
- **Verifies:** REQ-52, REQ-53, REQ-54, REQ-55, UC-04
- **Preconditions:** `MetricsCollector` fed with synthetic events (no simulation).
- **Steps:** 1. Send `ASSIGN`, `PICKUP` and `DROPOFF` events for 3 passengers. 2. Call `summary`.
- **Input data:** calls at 0, 5, 10 s; arrivals at 30, 45, 60 s.
- **Expected result:** waiting times 30, 40, 50 s; total 120 s; average 40 s; maximum 50 s; seed and method in the summary.

### TC-035: Simulator output is reproducible
- **Verifies:** NFR-02, UC-02
- **Preconditions:** `B20`, one evaluation scenario, proposed method.
- **Steps:** 1. Run 10 times. 2. Compare the output CSVs and run summaries byte by byte.
- **Input data:** as above.
- **Expected result:** all 10 output CSVs identical and all 10 run summaries identical.

### TC-036: Comparison table per method and scenario
- **Verifies:** REQ-58, UC-04
- **Preconditions:** TC-019 run.
- **Steps:** 1. Open the comparison table in `results/`. 2. Check one cell against the run summary it comes from.
- **Input data:** output of TC-019.
- **Expected result:** one row per scenario (and load), one column per method; every cell equals the total waiting time in the matching run summary.

### TC-037: 3D view shows cars and allocations
- **Verifies:** REQ-56, REQ-57, NFR-07, UC-06
- **Preconditions:** `B20` with the 3D view on.
- **Steps:** 1. Run a 60 s scenario. 2. Demonstration: watch that each car moves to its floor and each waiting passenger shows its elevator. 3. Test: compare `View3D` car positions with `snapshot()` at 10 steps. 4. Count frames for 30 s.
- **Input data:** one up-peak scenario of 60 s.
- **Expected result:** every car drawn at its snapshot position (within 0.05 floor); every waiting passenger marked with the elevator of its `ASSIGN` row; at least 20 frames per second on average.

### TC-038: Closing the 3D view ends the run and writes the output
- **Verifies:** REQ-59, UC-06
- **Preconditions:** `B20` with the 3D view on.
- **Steps:** 1. Start a long scenario. 2. Close the window halfway. 3. Read `results/`.
- **Input data:** one evaluation scenario.
- **Expected result:** `View3D.is_open` turns false; the engine stops; the output CSV holds every row up to the closing time and passes `check_docs.py`; the run summary is written.

### TC-039: PC to ESP32 messages carry the request and the elevator state
- **Verifies:** REQ-61, REQ-62, REQ-63, UC-05
- **Preconditions:** `LinkClient` with `LoopbackTransport` and the PC copy of `AllocationService`; a tap that records each line.
- **Steps:** 1. `open` the link. 2. Allocate one request on a hand-built `B20` state. 3. Read the recorded lines. 4. Repeat with `weighted` and the preset Smooth ride.
- **Input data:** request 0 → 12; 4 cars with known position, direction, load and stops.
- **Expected result:** `hello` answered by `ready`; one `alloc` line with the message number, `src`, `dst` and per car `pos`, `dir`, `load`, `stops` equal to the state; the line is at most 4,096 bytes; one `result` line with the same message number and an existing elevator ID, which `allocate` returns. Step 4: `hello` also carries the two weights, the detour switch and the load price of the preset, and the answer is the elevator of the PC method with the same settings.

### TC-040: ESP32 returns the same allocations as the PC
- **Verifies:** NFR-03, REQ-07, REQ-60, UC-05
- **Preconditions:** ESP32 flashed with the firmware, link open over WiFi; PC-only output of the same scenario available.
- **Steps:** 1. Run the evaluation scenario in HIL mode. 2. Compare the `ASSIGN` rows with the PC-only run. 3. Record the round-trip time of each request.
- **Input data:** the evaluation scenario on `B20` with the proposed method.
- **Expected result:** 100% of the `ASSIGN` rows name the same elevator as the PC-only run; every reply arrives within the run file's timeout without a resend; the round-trip times are reported (median and maximum) against the budget estimates of [06-design.md](06-design.md).

### TC-041: No reply within the timeout: resend and log
- **Verifies:** REQ-64, REQ-66, UC-05
- **Preconditions:** `LinkClient` with a scripted fake transport; timeout 0.2 s, retry count 3.
- **Steps:** 1. The fake drops the first reply to request 1, then answers. 2. Read the sent lines and the log.
- **Input data:** one request.
- **Expected result:** the same `alloc` line (same message number) is sent twice; the second reply is used; the log has one timeout entry naming request 1.

### TC-042: Retries used up stop the run with an error
- **Verifies:** REQ-65, UC-05
- **Preconditions:** As TC-041; the fake never answers.
- **Steps:** 1. Allocate one request. 2. Read the result and the log.
- **Input data:** one request, retry count 3.
- **Expected result:** 1 send plus 3 resends, then the run stops with a link error; the log has 4 timeout entries; the output and summary written so far are closed.

### TC-043: Reply with an unknown elevator ID is rejected
- **Verifies:** REQ-67, UC-05
- **Preconditions:** As TC-041; the fake answers `result` with elevator ID 99 (not in the building), then with a valid ID. A second fake answers with another message number first.
- **Steps:** 1. Allocate one request with each fake. 2. Read the log.
- **Input data:** `B20` (IDs 1..4).
- **Expected result:** the reply with ID 99 is logged and counted as a failed try, and the next valid reply is used; the reply with the wrong message number is dropped without counting; an oversized line sent to `AllocationService.handle_line` is answered `error` with reason `too_long`.

### TC-044: Lost link is reconnected once
- **Verifies:** UC-05, REQ-64
- **Preconditions:** Scripted fake transport that disconnects after request 5; on the board, the same test with `WifiTransport` and a forced disconnect.
- **Steps:** 1. Run 10 requests. 2. Read the sent lines and the log.
- **Input data:** `B20`, 10 requests.
- **Expected result:** one reconnect, `hello` sent again and answered `ready`, request 6 resent and answered; all 10 requests allocated; a second disconnect without reconnect stops the run with a link error.

### TC-045: ESP32 allocates the whole scenario without memory failure or reset
- **Verifies:** NFR-04, UC-05
- **Preconditions:** As TC-040, serial monitor open.
- **Steps:** 1. Run the evaluation scenario in HIL mode. 2. Read the serial log and the free-heap value the firmware prints every 100 requests.
- **Input data:** the evaluation scenario on `B20`.
- **Expected result:** 100% of the requests answered; no reset and no memory allocation failure in the serial log; free heap does not shrink from the first to the last report.

### TC-046: Simulator speed
- **Verifies:** NFR-06, UC-02
- **Preconditions:** Development laptop, PC-only mode, 3D view off.
- **Steps:** 1. Run the scenario 3 times. 2. Measure the wall time of each run.
- **Input data:** 1,000-request up-peak scenario on `B20` (20 floors, 4 elevators).
- **Expected result:** every run finishes in at most 60 s. NFR-06 is measured in PC-only mode only: a HIL run's wall time is about the number of requests times the link round trip and is not part of this test.

### TC-047: PC software runs on Python 3.13 with the listed packages
- **Verifies:** NFR-08
- **Preconditions:** A clean virtual environment with Python 3.13.
- **Steps:** 1. Install only the project's requirements file. 2. Run the test suite and one evaluation scenario.
- **Input data:** the requirements file, one evaluation scenario.
- **Expected result:** installation succeeds; no import error; the suite and the scenario run.

### TC-048: Elevator state machine transitions
- **Verifies:** REQ-31, REQ-32, REQ-33, UC-01
- **Preconditions:** One `ElevatorCar` of `B1`; a probe that reads the car state and its `DoorState` after each `advance`.
- **Steps:** Drive the car through each transition of the state diagram in [06-design.md](06-design.md) and check the state after it:

  | # | From → To | Trigger used in the test | Expected state after |
  |---|-----------|--------------------------|----------------------|
  | 1 | start → Idle | Create the car | Idle, doors `CLOSED` |
  | 2 | Idle → MovingUp | Assign a stop above the car | MovingUp |
  | 3 | Idle → MovingDown | Assign a stop below the car | MovingDown |
  | 4 | Idle → DoorsOpening | Assign a stop at the car's floor | DoorsOpening, doors `OPENING`, no movement |
  | 5 | MovingUp → DoorsOpening | Reach the stop above | DoorsOpening at the stop floor |
  | 6 | MovingDown → DoorsOpening | Reach the stop below | DoorsOpening at the stop floor |
  | 7 | DoorsOpening → DoorsOpen | Door opening time passes | DoorsOpen, doors `OPEN` |
  | 8 | DoorsOpen → DoorsClosing | Boarding durations pass | DoorsClosing, doors `CLOSING` |
  | 9 | DoorsClosing → MovingUp | Stops remain above, direction up | MovingUp |
  | 10 | DoorsClosing → MovingDown | Stops remain below, direction down | MovingDown |
  | 11 | DoorsClosing → Idle | Stop list empty | Idle, doors `CLOSED` |
  | 12 | → end | Last passenger arrives | The run ends at the first step after the last `DROPOFF` (TC-027), with the car's doors still open; no event after that `DROPOFF` |

- **Input data:** car at floor 4; stops at 7, 1 and 4 assigned one per row; door times 2 s and 2 s; boarding duration 1 s.
- **Expected result:** each row ends in its expected state; no other transition occurs (for example, never MovingUp straight to MovingDown, and never moving with doors not `CLOSED`).

### TC-049: Weighted score of a route
- **Verifies:** REQ-25, REQ-26
- **Preconditions:** `WeightedAllocator` on `B2`; hand-built car states.
- **Steps:** 1. Normalize (0.5, 0.5), (1, 1) and (1, 0.4). 2. With equal weights, load price 0 and detours off, score the direction-rule route of 3 requests and compare with the `best_insertion` cost $\Delta W$. 3. With weights (1, 0.4), score a route with one pickup and one drop-off by hand. 4. Read the price for an empty building and for one with 5 people and 2 cars.
- **Input data:** a car at floor 2 going up with 4 planned stops; requests 4 → 9, 5 → 1, 1 → 7.
- **Expected result:** step 1: the first two pairs give (1, 1), the third sums to 2. Step 2: both values are equal within $10^{-9}$ s. Step 3: normalized floor weight × wait + normalized cabin weight × ride. Step 4: 0, then `load_price` × 5 / 2.

### TC-050: Weights and settings of a run
- **Verifies:** REQ-26, UC-02
- **Preconditions:** `B2`; a run file with `allocator.method` = `weighted`.
- **Steps:** 1. Run the same 60 requests with weights (0.5, 0.5) and (1, 1). 2. Run a file that sets all four settings. 3. Load files with a floor weight of 0, a cabin weight of 1.5, a negative load price and a detour switch that is not a boolean. 4. Run the file of step 2 with `esp32.enabled: true` and the PC copy of the firmware.
- **Input data:** 60 random requests over floors 0..9 (seed 3).
- **Expected result:** step 1: identical events with identical times. Step 2: the method gets exactly the values of the file. Step 3: every file is rejected with a message naming the field. Step 4: `hello` carries exactly the settings of the file.

### TC-051: Detour switch
- **Verifies:** REQ-27, UC-01, UC-07
- **Preconditions:** `WeightedAllocator` on `B2`.
- **Steps:** 1. Run 60 requests with each preset that forbids detours and count the passengers carried away from their target floor. 2. Offer one request to a car with a rider going the other way, with the switch on and off. 3. With the switch off, offer 4 requests to a car whose planned route already holds a detour.
- **Input data:** presets Smooth ride and Classic; a car at floor 5 with a rider to floor 9.
- **Expected result:** step 1: 0 passengers. Step 2: the detour is taken only with the switch on. Step 3: the planned stops keep their order, no rider gets a longer detour, and the new passenger rides straight to the target floor.

### TC-052: Whole runs with the four presets
- **Verifies:** REQ-21, REQ-27, REQ-35, UC-01
- **Preconditions:** `B2` with a capacity of 2 persons per car.
- **Steps:** 1. Run 60 requests with each preset. 2. Check the events with the output oracle and the load at every step.
- **Input data:** 60 random requests, one every 3 s on average (seed 3).
- **Expected result:** every passenger arrives, in the car first allocated; the load reaches 2 and never exceeds it; there are 0 retries, because the method only uses positions at which the new passenger has room for the whole ride.

### TC-053: The browser engine repeats Python runs
- **Verifies:** NFR-10, REQ-09, REQ-29, UC-07
- **Preconditions:** Node.js 22; the parity cases in `web/test/parity/`.
- **Steps:** 1. Make every case again with the Python simulator and compare it with the saved file. 2. Repeat every case with the JavaScript engine: same building, requests, boarding draws, method and settings. 3. Compare allocations, events and retries in order, and the event times.
- **Input data:** 18 runs: the 4 presets on `B20` with mixed traffic (10 calls per minute) and up-peak (20 calls per minute); the 3 other methods on down-peak; all 4 methods with 3 persons per car (full cars); one run whose preset changes from Balanced to Smooth ride at 450 s; the classmate building (basements, cars that skip floors) with 2 presets.
- **Expected result:** step 1: no difference. Steps 2 and 3: the same elevator for 100 % of the requests, the same events in the same order, the same retries (more than 0 in total), and every event time within 1e-6 s.
- **Result (S21):** passed; 6,274 allocations and 1,979 retries, largest time difference 0 s. A wider sweep, not stored in the repository, also passed: 212 runs on both buildings, 78,358 allocations, 14,956 retries, largest time difference 0 s.

### TC-054: Live traffic and changes during a browser run
- **Verifies:** REQ-29, REQ-09, UC-07
- **Preconditions:** Node.js 22; the JavaScript engine on `B20`.
- **Steps:** 1. Take one hour of calls at once and in steps of 0.1 s with the same seed. 2. Count the call types and the rate of each profile over 20,000 s. 3. Set the rate to 0 and then to 60 calls per minute with another profile. 4. Run 20 minutes of live traffic twice, once with a change from Balanced to Smooth ride at 600 s. 5. Search the engine files for page access and for imports from outside the folder.
- **Input data:** seeds 2 to 6; 6 to 60 calls per minute.
- **Expected result:** step 1: the same calls. Step 2: rate within 4 %, lobby shares within 0.02 of the traffic model. Step 3: no calls at rate 0, then only calls of the new profile. Step 4: events before the change are equal, planned stops do not change at the switch, and every passenger arrives in the car first allocated. Step 5: none.

### TC-055: The city view follows the engine
- **Verifies:** REQ-09, UC-07
- **Preconditions:** Node.js 22; no browser.
- **Steps:** 1. Run the same building at 60 and at 23 pictures per second and compare the events. 2. Read the pose of every car 20,000 times in steps of 0.03 s. 3. Pause; then report a gap of 60 s; then give a building no time left. 4. Compute the places of the buildings and of 100 passengers per car. 5. Compute the light for every 0.01 hour of a day.
- **Input data:** 12 floors, 3 cars, 10 to 20 calls per minute, seeds 1 to 3.
- **Expected result:** step 1: the same events. Step 2: no car moves faster than 1 floor/s between two poses, and doors stay between closed and open. Step 3: no time passes; the gap counts as 0.1 s; the missed time is dropped. Step 4: buildings do not overlap, and passengers stand on the landing or inside the car. Step 5: no jump in the light.
- **Result (S22):** passed (`web/test/scene.test.js`).

### TC-056: The city page in a browser
- **Verifies:** REQ-09, UC-07
- **Preconditions:** `web/` served by a local web server; Chrome with WebGL 2; the PC application is not running.
- **Steps:** 1. Open the page with 4 buildings of 20 floors and 4 cars, 10 calls per minute each. 2. Measure the frame rate for 8 s, by day, at night and with the camera on one building. 3. Click a building, then press Esc. 4. Replace one building 12 times. 5. Open the page at the size of a phone screen (390 × 844).
- **Input data:** `?buildings=4&floors=20&cars=4&rate=10&hour=10` and `hour=21`.
- **Expected result:** no error in the browser console; at least 30 frames per second in every measurement; the camera goes to the clicked building and back to the street; the other buildings go on and graphics memory does not grow; no control covers another on the small screen.
- **Result (S22):** passed; 60.0 frames per second in all three measurements, slowest frame 20.9 ms ([web/README.md](../web/README.md)). A real phone was not tested.

### TC-057: Panel settings and compare mode
- **Verifies:** REQ-26, REQ-27, REQ-28, REQ-29, UC-07
- **Preconditions:** Node.js 22; no browser.
- **Steps:** 1. Run 3 buildings for 200 s; give one building the Smooth ride preset, evening traffic and another rate; run on. 2. Change the floors of one building, set the same value again, then change the number of buildings. 3. Compare 3 copies of a building for 600 s and change the traffic on the way; leave one frame without time; change the preset of one copy; go to 4 copies; leave the compare mode. 4. Read the full-day traffic for every quarter of an hour. 5. Write all settings to a link and read them back; read a broken link. 6. Look up each preset by its weights.
- **Input data:** 12 to 30 calls per minute; 3 buildings, then 2.
- **Expected result:** step 1: the same engines go on, only the chosen building has the new values, earlier passengers keep their car. Step 2: only the changed building restarts, and the same value restarts nothing. Step 3: all copies have the same passengers and the same clock, the detour switch off gives 0 wrong-way riders, a preset change restarts nothing, 4 copies have 4 different presets, and the street goes on from where it stopped. Step 4: all 4 profiles appear. Step 5: the same settings; the broken link gives values inside the limits. Step 6: every preset is found; 1 / 1 with detours is Balanced.
- **Result (S23):** passed (`web/test/panel.test.js`).

### TC-058: Live figures, overload sign and explanations
- **Verifies:** REQ-28, UC-07
- **Preconditions:** Node.js 22; no browser; `results/evaluation/weighted.md`.
- **Steps:** 1. Run 3 presets for 900 s and compute W, mean, floor wait, ride and maximum again from the passengers; let everyone arrive and count the wrong-way riders as `reorder.py` does. 2. Do the same for a car of 2 persons, where passengers press again. 3. Run 2 cars and 14 floors with 6 and with 22 calls per minute, then stop the calls. 4. Compare the texts of both languages. 5. Compute the percentages in the preset texts again from the results file.
- **Input data:** 6 to 22 calls per minute, seeds 1, 2 and 4.
- **Expected result:** steps 1 and 2: the same figures within 1e-6 s and the same count. Step 3: no sign at 6; a sign at 22, which goes off after the queue is gone. Step 4: no text is missing. Step 5: the same numbers.
- **Result (S23):** passed (`web/test/panel.test.js`).

### TC-059: The control panel in a browser
- **Verifies:** REQ-09, REQ-26, REQ-27, REQ-28, REQ-29, UC-07
- **Preconditions:** `web/` served by a local web server; Chrome with WebGL 2.
- **Steps:** 1. Use every control of the panel while the simulation runs: preset, weights, switch, rate, traffic, hour, floors, cars, number of buildings, pause. 2. Start compare mode, use 3 copies, change the preset of copy B, change the language. 3. Open the address of the page again. 4. Enter and leave compare mode 6 times. 5. Open a building with 2 cars and 40 calls per minute. 6. Open the page at 390 × 844 with the panel and compare mode. 7. Measure the frame rate for 8 s with 4 copies. 8. In the street view, change the floors and cars of one building in the table, then enter 999 floors and an empty value; fold and open the status card.
- **Input data:** the default street; `?b=14_2_noon_40_0.5_0.5_1&speed=32`; 4 copies of 20 floors × 4 cars and of 60 floors × 8 cars.
- **Expected result:** no error in the browser console; only a change of floors or cars restarts a building, and the camera stays on it; pause stops the clock; the table names the preset of each copy; step 3 gives the same settings; step 4 leaves no graphics memory behind; step 5 shows the overload sign; step 6: no control covers another; step 7: at least 30 frames per second; step 8: only that building restarts, 999 becomes 60, the empty value is put back, and the folded card is one line.
- **Result (S23):** passed in headless Chrome 158; 60.0 frames per second in both compare scenes, slowest frame 19.2 ms. Headless Chrome blocks the clipboard, so "Copy a link" was seen only with its fallback text. A real phone was not tested. Step 8 was added after the user's review and passed in the same browser.

### TC-060: The public page
- **Verifies:** REQ-09, UC-07
- **Preconditions:** the workflow `.github/workflows/pages.yml` has finished on `main`; internet access; a computer and a phone.
- **Steps:** 1. Compare the published `index.html`, `main.js`, `ui/panel.js` and `style.css` with the commit. 2. Open the page on a computer, change the weights and the detour switch while it runs, and measure the frame rate. 3. Open the compare link of the demo script. 4. Open the page on a phone and use it.
- **Input data:** <https://aviya1221.github.io/ASG3_OOP/>; the link of step 7:30 in [10-demo-plan.md](10-demo-plan.md).
- **Expected result:** step 1: the same content. Step 2: no error in the browser console, no building restarts, at least 30 frames per second. Step 3: two copies, with one column each in the table. Step 4: the page opens and can be used.
- **Result (S24, 2026-12-23):** passed. Steps 1 to 3 at commit `fcdfa12` in headless Chrome: 60.0 frames per second with the default street. Step 4 by hand on a team member's phone: works; the frame rate there was not measured.
