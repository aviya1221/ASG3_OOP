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

_TODO._

### Test Levels

_TODO._

### Unit Tests per Class

_TODO._

### Approach and Tools

_TODO._

### Environment and Test Data

_TODO._

### Entry and Exit Criteria

_TODO._

### Schedule, Roles and Risks

_TODO._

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
- **Expected result:** request 1 boards; request 2 does not board and a new request with a new ID (3), floors 0 → 6 and `time_s` = the moment the car was full is created and allocated; the run summary holds `retry_of`: 3 → 2; the waiting time of that passenger is its arrival time minus 0.0 (the original call), not minus the retry time.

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
- **Steps:** 1. Inspection: check that `Allocator.allocate` and `ProposedAllocator.cost` read nothing but their `Request` and `BuildingState` arguments (no globals, files, clock or sensor input). 2. Build a `BuildingState` by hand, outside the simulator, and call `allocate`. 3. Run the same request and state through the simulator's snapshot.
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
- **Steps:** 1. Read `names()`. 2. For each hand-built state, compute by hand the baseline choice and the proposed `cost` of each car (cost function of [07-allocation-method.md](07-allocation-method.md)). 3. Call `BaselineAllocator.allocate`, `ProposedAllocator.cost` and `ProposedAllocator.allocate`.
- **Input data:** 5 hand-built `B2` states (idle cars, a car passing the source floor in the right direction, a car going the wrong way, a nearly full car, a tie).
- **Expected result:** at least 1 baseline name and the proposed name are listed; the baseline returns the hand-computed car; `cost` equals the hand value within 0.01 s; the proposed method returns the car with the lowest hand-computed cost.

### TC-019: Proposed method beats the baseline on total waiting time
- **Verifies:** REQ-25, REQ-53, UC-04
- **Preconditions:** TC-014 passes; evaluation scenarios generated.
- **Steps:** 1. Run every scenario, load and paired seed of the evaluation plan with each baseline and with the proposed method (`RunController.run_batch`). 2. Compare the total waiting time per scenario and load, over the paired seeds.
- **Input data:** evaluation plan of [07-allocation-method.md](07-allocation-method.md) on `B20`.
- **Expected result:** for every scenario and load, the proposed method's mean total waiting time over the paired seeds is lower than that of every baseline; the numbers are written to the comparison table in `results/`.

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
