<!--
LECTURER GUIDELINES: SRS (lecture 02a, slides 3, 5, 6, 19, 22; lecture 03a, slide 5)
(Hidden on GitHub, visible when editing.)

"SRS: what the system must do."
Answers: What must the system do? (with use cases)
Written by: analyst, product owner. Read by: developers, testers, client.
When: requirements phase.
Cheat sheet: what the system shall do, in testable statements.
Language (lecture 03a, slide 5, PRD vs SRS): "The system shall..."

Structure:
1. Introduction: purpose, scope, definitions, references
2. Overall description: product perspective, user classes, operating
   environment, constraints, assumptions
3. Specific requirements: functional requirements, external interfaces,
   non-functional requirements
4. Appendices: use cases, data dictionary, traceability matrix

Two kinds of requirement:
- Functional: behaviour the system provides.
  "REQ-21: The system shall assign every passenger request to exactly one elevator."
- Non-functional: qualities and constraints (performance, latency, reliability,
  usability, maintainability, safety constraints).
  "NFR-01: The ESP32 shall return an allocation within 50 ms of receiving a request."

Writing requirements that can be tested (slide 6):
- Unambiguous, verifiable, complete, consistent, traceable, prioritised.
- Avoid weak words (fast, easy, user-friendly, simple, robust, optimal, etc.).
- One requirement per ID (do not bundle multiple behaviours with "and").

FOR OUR PROJECT (Ex3: End-to-End design of a smart elevator system)
ID ranges (see docs/README.md):
- F0 (REQ-01..09): Building Model, Configuration & Modes
- F1 (REQ-10..19): Destination Dispatch Requests
- F2 (REQ-20..29): Allocation Method
- F3 (REQ-30..39): Simulation Engine
- F4 (REQ-40..49): Simulation Parameters JSON & Request Generator
- F5 (REQ-50..59): Output Log & Allocation GUI
- F6 (REQ-60..69): ESP32 Microcontroller & BLE/WiFi Link
Physical sensors (brief feature 2) are out of scope: the allocation uses only
the elevator state the simulator knows (position, direction, load).
Each requirement row cites the SoW deliverable it comes from (D-n) and its MoSCoW priority.
Requirements say WHAT; the cost function and algorithm belong in
docs/05-optimization-problem.md and docs/07-allocation-method.md.
-->

# Software Requirements Specification (SRS) — Ex3: Smart Elevator Allocation System

## Introduction

**Purpose.** This document states what the smart elevator allocation system must do, in testable statements. It is written for the developer, the tester and the client (the course lecturer). It says what the system does, not how: the formal problem is in [05-optimization-problem.md](05-optimization-problem.md), the design in [06-design.md](06-design.md) and the allocation algorithm in [07-allocation-method.md](07-allocation-method.md).

**Scope.** The system allocates an elevator to every destination-dispatch call in a multi-story building, online, with the goal of minimizing the total waiting time. It has three layers: a PC building simulator with a request generator, output log and 3D view; the allocation method; and an ESP32 microcontroller that runs the allocation and talks to the PC over BLE or WiFi. A browser simulator shows the same allocation in 3D with live controls. Each requirement traces to a deliverable `D-n` in [02-SoW.md](02-SoW.md). Physical sensors are out of scope (SoW, Out of Scope), so no requirement depends on sensor data.

**Definitions.** The full list is in the Data Dictionary appendix. The key term is **waiting time**: for one passenger, the time from the call until the passenger reaches the target floor. The objective of the system is the total waiting time over all passengers, where a second at the floor and a second in the car count the same. The weights of REQ-26 are an operating setting that the allocation uses to choose a car and a stop order; every reported waiting time (REQ-52 to REQ-55) is without weights.

**References.**
- Ex3 assignment brief: End-to-End design of a smart elevator system (problem statement, features, To Do 1-12).
- Lecture 02a (Software Engineering Documents) and lecture 03a (Software Project Management).
- [02-SoW.md](02-SoW.md) (deliverables, scope), [04-use-cases.md](04-use-cases.md) (use cases), [08-data-formats.md](08-data-formats.md) (file formats).
- The destination dispatch papers and overviews linked in the brief (feature 1).

## Overall Description

**Product perspective.** A self-contained system made of a PC application (simulator, request generator, allocation methods, output writer, 3D view) and ESP32 firmware (allocation method plus the BLE/WiFi link). In PC-only mode the PC makes every allocation; in hardware-in-the-loop mode the PC sends each request to the ESP32 and uses the elevator it returns. The browser simulator is a static web page with its own copy of the simulation engine; it needs neither the PC application nor the ESP32.

**User classes.**
- **Passenger**: calls an elevator by entering the source and target floors. Passengers are simulated: they come from the request list.
- **Researcher (operator)**: prepares the simulation JSON and the run file, generates request lists, runs simulations, compares allocation methods and watches the 3D view.
- **Visitor**: opens the browser simulator from a link, changes the settings and watches the effect, without installing anything.
- **PC simulator** (towards the ESP32): sends requests to the ESP32 and receives allocations.

**Operating environment.** A PC (Windows, macOS or Linux) with Python 3.13 for the simulator and the 3D view; an ESP32 development board connected to the PC over BLE or WiFi for hardware-in-the-loop runs; a web browser with WebGL on a computer or a phone for the browser simulator.

**Constraints.**
- Building and elevator parameters use the JSON schema agreed through the class (brief, To Do 6); settings the class schema has no place for (generator, time step, allocation method, ESP32 link) go in a separate run file.
- The request list has the columns `request_id,time_s,src,dst`, the class contract's names for the brief's `time, src, target` (To Do 7); the output adds `elevator_id,event,floor`, and a stop is the set of rows with the same elevator, floor and time (To Do 10).
- The allocation method must fit the memory and CPU of the ESP32 (To Do 11).

**Assumptions.**
- Every passenger enters the target floor at call time (destination dispatch).
- The allocation is online: a request is allocated at its call time, without knowledge of later requests, and an allocation is final.
- The allocation method is deterministic.
- Full car: the passenger calls again and becomes a new request linked to the original by `retry_of` in the run summary; the waiting time is counted from the original call. The allocation method does not see the link.

## Specific Requirements

### Functional Requirements

Each row gives the SoW deliverable it comes from and its MoSCoW priority (Must / Should / Could).

#### F0: Building Model, Configuration and Modes (`REQ-01` .. `REQ-09`)

| ID | Requirement | Deliverable | Priority |
|----|-------------|-------------|----------|
| REQ-01 | The system shall build the building model (building floors, lobby floor, elevators and the floors each elevator serves) from the simulation JSON. | D-5 | Must |
| REQ-02 | The system shall take every elevator parameter of the class-agreed schema (listed in 08-data-formats.md) from the simulation JSON. | D-5 | Must |
| REQ-03 | The system shall give every elevator a unique elevator ID. | D-5 | Must |
| REQ-04 | The system shall place every elevator at its initial floor from the simulation JSON at time 0. | D-5 | Must |
| REQ-05 | The system shall reject a simulation JSON that does not match the class-agreed schema, naming the first invalid field. | D-4 | Must |
| REQ-06 | The system shall run in PC-only mode, in which the PC makes every allocation. | D-5 | Must |
| REQ-07 | The system shall run in hardware-in-the-loop mode, in which the ESP32 makes every allocation. | D-6 | Must |
| REQ-08 | The system shall let the user choose the allocation method of a run in the run configuration. | D-3 | Must |
| REQ-09 | The system shall run the building simulation in a web browser from a static web page, without the PC application. | D-8 | Should |

#### F1: Destination Dispatch Requests (`REQ-10` .. `REQ-19`)

| ID | Requirement | Deliverable | Priority |
|----|-------------|-------------|----------|
| REQ-10 | The system shall accept a request as a request ID, a call time, a source floor (`src`) and a target floor (`dst`). | D-4 | Must |
| REQ-11 | The system shall reject a request whose source or target floor is outside the building, logging the reason. | D-5 | Must |
| REQ-12 | The system shall reject a request whose source floor equals its target floor, logging the reason. | D-5 | Must |
| REQ-13 | The system shall pass each request to the allocation method at its call time, without information about later requests. | D-3 | Must |
| REQ-14 | The system shall hand requests with the same call time to the allocation method in file order. | D-5 | Should |
| REQ-15 | The system shall let passengers with the same or adjacent target floors share one car. | D-3 | Should |
| REQ-16 | The system shall turn a passenger who finds the allocated car full into a new request with a new request ID, the same floors, at the current time. | D-5 | Must |
| REQ-17 | The system shall measure the waiting time of a retried passenger from the call time of the original request. | D-5 | Must |
| REQ-18 | The system shall write the link from each retry request to the request it repeats as `retry_of` in the run summary. | D-5 | Must |

#### F2: Allocation Method (`REQ-20` .. `REQ-29`)

| ID | Requirement | Deliverable | Priority |
|----|-------------|-------------|----------|
| REQ-20 | The system shall assign every accepted request to exactly one elevator. | D-3 | Must |
| REQ-21 | The system shall keep every allocation unchanged after it is made. | D-3 | Must |
| REQ-22 | The system shall base each allocation only on the request plus the elevator state known to the simulator (floor, direction, load, assigned stops), without sensor data. | D-3 | Must |
| REQ-23 | The system shall return the same elevator for the same request in the same elevator state. | D-3 | Must |
| REQ-24 | The system shall provide at least 1 baseline allocation method. | D-3 | Must |
| REQ-25 | The system shall provide a proposed allocation method whose objective is the total waiting time defined in `05-optimization-problem.md`. | D-3 | Must |
| REQ-26 | The system shall let the user set two weights of a run, one for the floor wait plus one for the time in the car, each from 0.1 to 1. | D-3 | Should |
| REQ-27 | The system shall apply the direction rule of `05-optimization-problem.md` (constraint 7) to every car when the detour switch of the run is off. | D-3 | Should |
| REQ-28 | The system shall offer 4 presets in the browser simulator, each of which sets both weights plus the detour switch: Balanced, Clear the lobby, Smooth ride, Classic. | D-8 | Should |
| REQ-29 | The system shall apply a change of a weight or of the detour switch, made during a browser run, to every request that arrives after the change, without restarting the run. | D-8 | Should |

With the detour switch on, a car may carry a passenger on board away from the target floor for a while. Allocations stay final in both positions of the switch (REQ-21). The preset values are in [07-allocation-method.md](07-allocation-method.md), section Decisions.

#### F3: Simulation Engine (`REQ-30` .. `REQ-39`)

| ID | Requirement | Deliverable | Priority |
|----|-------------|-------------|----------|
| REQ-30 | The system shall advance simulation time in steps of the time step given in the run configuration. | D-5 | Must |
| REQ-31 | The system shall move each elevator between floors with the maximum speed (floors / s) and the acceleration (floors / s², equal to the deceleration) given in the simulation JSON. | D-5 | Must |
| REQ-32 | The system shall stop an elevator at every floor where one of its assigned passengers boards or leaves. | D-5 | Must |
| REQ-33 | The system shall hold an elevator at every stop for its door opening time, plus the boarding time of each passenger who boards or leaves, plus its door closing time, as given in the simulation JSON. | D-5 | Must |
| REQ-34 | The system shall board a waiting passenger only into the elevator allocated to that passenger. | D-5 | Must |
| REQ-35 | The system shall keep the number of passengers in a car at or below its maximum number of persons. | D-5 | Must |
| REQ-36 | The system shall record the call time, boarding time and arrival time of every passenger. | D-5 | Must |
| REQ-37 | The system shall end a run when every accepted request has reached its target floor. | D-5 | Must |
| REQ-38 | The system shall keep the passenger load of a car, counted as the number of passengers times the passenger weight in the run file, at or below the car's maximum weight. | D-5 | Must |

#### F4: Simulation Parameters and Request Generator (`REQ-40` .. `REQ-49`)

| ID | Requirement | Deliverable | Priority |
|----|-------------|-------------|----------|
| REQ-40 | The system shall read the building, elevator and seed parameters from one simulation JSON file that follows the class-agreed schema `schemas/elevator-contract.schema.json`. | D-4 | Must |
| REQ-41 | The system shall read a request list from a CSV file whose header is exactly `request_id,time_s,src,dst`. | D-4 | Must |
| REQ-42 | The system shall generate a request list from the `generator` section of the run file and the building in the simulation JSON. | D-4 | Must |
| REQ-43 | The system shall use the random seed from the simulation JSON when it generates a request list. | D-4 | Must |
| REQ-44 | The system shall generate up-peak traffic, in which the share of requests from the lobby equals the `lobby_share` of the run file's `generator` section. | D-4 | Must |
| REQ-45 | The system shall generate down-peak traffic, in which the share of requests to the lobby equals the `lobby_share` of the run file's `generator` section. | D-4 | Must |
| REQ-46 | The system shall generate inter-floor traffic, in which source floors are spread uniformly over all floors. | D-4 | Must |
| REQ-47 | The system shall generate requests only between the start time (`start_s`) and the end time (`end_s`) of the run file's `generator` section. | D-4 | Must |
| REQ-48 | The system shall write a generated request list sorted by call time, in the format of REQ-41. | D-4 | Must |
| REQ-49 | The system shall read the run settings (request list or generator, time step, passenger weight, allocation method, ESP32 link) from a run file that follows `schemas/run-config.schema.json`. | D-4 | Must |

#### F5: Output Log and Allocation GUI (`REQ-50` .. `REQ-59`)

| ID | Requirement | Deliverable | Priority |
|----|-------------|-------------|----------|
| REQ-50 | The system shall write one `ASSIGN` output row per request, with the request-list columns plus the allocated elevator ID. | D-5 | Must |
| REQ-51 | The system shall write a `PICKUP` output row at boarding plus a `DROPOFF` output row at arrival for every passenger, each giving the time, floor and elevator ID of that stop. | D-5 | Must |
| REQ-52 | The system shall compute the waiting time of each passenger as arrival time at the target floor minus the original call time. | D-5 | Must |
| REQ-53 | The system shall report the total waiting time over all passengers of a run. | D-5 | Must |
| REQ-54 | The system shall report the average waiting time over all passengers of a run. | D-5 | Must |
| REQ-55 | The system shall report the maximum waiting time over all passengers of a run. | D-5 | Should |
| REQ-56 | The system shall show a 3D view of the building with every car at its current position during a run. | D-5 | Must |
| REQ-57 | The system shall show in the 3D view which elevator each waiting passenger is allocated to. | D-5 | Must |
| REQ-58 | The system shall write to `results/` a table of total waiting time per allocation method per scenario. | D-3 | Must |
| REQ-59 | The system shall finish a run and write its output file when the user closes the 3D view. | D-5 | Should |

#### F6: ESP32 Microcontroller and Wireless Link (`REQ-60` .. `REQ-69`)

| ID | Requirement | Deliverable | Priority |
|----|-------------|-------------|----------|
| REQ-60 | The system shall run the allocation method on the ESP32 in hardware-in-the-loop mode. | D-6 | Must |
| REQ-61 | The system shall send each request (source floor, target floor) from the PC simulator to the ESP32 over BLE or WiFi. | D-6 | Must |
| REQ-62 | The system shall send the ESP32 the elevator state that the allocation method needs, with each request. | D-6 | Must |
| REQ-63 | The system shall return the allocated elevator ID from the ESP32 to the PC simulator for each request. | D-6 | Must |
| REQ-64 | The system shall resend a request to the ESP32 when no reply arrives within the timeout set in the run configuration. | D-6 | Should |
| REQ-65 | The system shall stop a hardware-in-the-loop run with an error after the retry count set in the run configuration is used up. | D-6 | Should |
| REQ-66 | The system shall log every request whose ESP32 reply timed out. | D-6 | Should |
| REQ-67 | The system shall reject an ESP32 reply that names an elevator ID that does not exist, logging the reply. | D-6 | Must |

### External Interfaces

| Interface | Direction | Content | Format defined in |
|-----------|-----------|---------|-------------------|
| Passenger destination input | Passenger → system | Call time, source floor, target floor (simulated through the request list) | [08-data-formats.md](08-data-formats.md) |
| Simulation JSON | Researcher → system | Building, elevator and seed parameters (class-agreed schema) | [08-data-formats.md](08-data-formats.md), `schemas/elevator-contract.schema.json` |
| Run file | Researcher → system | Request list or generator settings, time step, passenger weight, allocation method, ESP32 link | [08-data-formats.md](08-data-formats.md), `schemas/run-config.schema.json` |
| Request list file | Generator / researcher → simulator | CSV with `request_id,time_s,src,dst` | [08-data-formats.md](08-data-formats.md) |
| Output file | Simulator → researcher | Request-list columns plus `elevator_id,event,floor`: `ASSIGN`, `PICKUP` and `DROPOFF` rows per request | [08-data-formats.md](08-data-formats.md) |
| Run summary | Simulator → researcher | Seed, allocation method, `retry_of` links, waiting-time metrics | [08-data-formats.md](08-data-formats.md) |
| 3D view | Simulator → researcher | Building, cars, waiting passengers, allocations | [06-design.md](06-design.md) |
| Browser control panel | Visitor → browser simulator | Buildings, traffic, weights, detour switch, presets | [06-design.md](06-design.md) (added with the browser simulator) |
| PC ↔ ESP32 messages | PC → ESP32: request plus elevator state; ESP32 → PC: elevator ID | BLE or WiFi messages | [06-design.md](06-design.md) |

### Non-Functional Requirements

| ID | Requirement | Deliverable | Priority |
|----|-------------|-------------|----------|
| NFR-01 | For the same run file and the same simulation JSON (same seed), the generator shall write byte-identical request lists in 10 out of 10 runs. | D-4 | Must |
| NFR-02 | For the same simulation JSON, run file and request list, the simulator shall write a byte-identical output CSV plus run summary in 10 out of 10 runs. | D-5 | Must |
| NFR-03 | In hardware-in-the-loop mode, the ESP32 shall return the same elevator as the PC-only run for 100% of the requests of the evaluation scenario. | D-6 | Must |
| NFR-04 | The ESP32 shall allocate 100% of the requests of the evaluation scenario without a memory allocation failure or a reset. | D-6 | Must |
| NFR-05 | Every simulator output file shall pass the format check of `check_docs.py` with 0 errors. | D-5 | Must |
| NFR-06 | With the 3D view off, the simulator shall finish a scenario of 1,000 requests in a 20-floor building with 4 elevators in at most 60 s on the development laptop. | D-5 | Should |
| NFR-07 | The 3D view shall redraw at least 20 times per second for a building of up to 20 floors with up to 4 elevators. | D-5 | Could |
| NFR-08 | The PC software shall run on Python 3.13 using only the packages listed in the project's requirements file. | D-5 | Should |
| NFR-09 | In every scenario and load of the evaluation plan in `07-allocation-method.md`, the proposed method's mean total waiting time over the paired seeds shall be at least 4% below that of the `nearest_car` baseline. | D-3 | Should |
| NFR-10 | For the same building, request list, boarding draws, weights, detour switch, the browser simulator shall choose the same elevator as the Python simulator for 100% of the requests, with every event time within 0.000001 s. | D-8 | Should |

NFR-06, NFR-07 and NFR-08 were reviewed against the measured runs (S10b) and kept unchanged: 1,028 requests in at most 3.3 s (limit 60 s), 27.6 redraws per second (limit 20), Python 3.13.15. These three measure software speed, not passenger waiting time; the waiting-time objective is defined in [05-optimization-problem.md](05-optimization-problem.md). NFR-09 is the one quality target on waiting time: the smallest gain measured with `best_insertion` over the 8 scenario × load cells was 4.4% (inter_floor, 20 calls / min), so it fixes that level as the floor a later change of the method must not fall below. With `weighted`, the official method since 2026-12-23, the smallest gain is 11.9% in the same cell.

## Appendices

### Use Cases

See [04-use-cases.md](04-use-cases.md).

### Data Dictionary

| Term | Meaning | Unit / type |
|------|---------|-------------|
| Request | One passenger call: request ID, call time, source floor, target floor | Row of the request list |
| Request ID (`request_id`) | Unique name of a request in a run (`R1`, `R2`, ...) | String |
| Call time (`time_s`) | Moment the passenger enters the target floor | Seconds from the start of the run |
| Source floor (`src`) | Floor where the passenger calls the elevator | Integer floor number |
| Target floor (`dst`) | Floor the passenger wants to reach | Integer floor number |
| Allocation | The elevator ID assigned to a request | Elevator ID |
| Elevator ID | Unique identifier of one elevator car | Integer |
| Stop | One halt of an elevator at a floor to let passengers board or leave | Output rows (`PICKUP`/`DROPOFF`) with the same elevator, floor and time |
| Pickup time | Moment the passenger enters the allocated car (`PICKUP` row) | Seconds |
| Boarding duration (`boarding_time_s`) | Time one passenger takes to board or leave, drawn per passenger from the seed | Seconds |
| Arrival time | Moment the passenger leaves the car at the target floor | Seconds |
| Waiting time | Arrival time minus the original call time (includes riding time) | Seconds |
| Total waiting time | Sum of the waiting times of all passengers of a run (the objective) | Seconds |
| Travel time | Arrival time minus pickup time (the part of the waiting time spent in the car) | Seconds |
| Floor wait | Pickup time minus the original call time (the part of the waiting time spent at the source floor) | Seconds |
| Floor weight, cabin weight | How much one second of floor wait and one second of travel time count when the allocation compares choices; only their ratio matters | Number from 0.1 to 1 |
| Detour switch | Whether a car may carry a passenger on board away from the target floor for a while; off means the direction rule applies | On / off |
| Preset | A named setting of both weights and the detour switch | Name |
| Capacity | Limits of one car: maximum persons (`max_persons`) and maximum load (`max_weight_kg`, each passenger counted at the run file's passenger weight) | Passengers, kg |
| Elevator state | Floor, direction, load and assigned stops of one elevator at a given time | Record |
| `retry_of` | Link from a retry request to the request it repeats after a full car, written in the run summary | Request ID |
| Simulation JSON | Building, elevator and seed parameters in the class-agreed schema | JSON file (`config/`) |
| Run configuration (run file) | Settings of one run that the class schema has no place for: request list or generator, time step, passenger weight, allocation method, ESP32 link | JSON file (`config/`) |
| Run summary | Per-run result file: seed, allocation method, `retry_of` links and waiting-time metrics | JSON file (`results/`) |
| Scenario | One simulation JSON, one run file and one request list | Files |
| Up-peak / down-peak / inter-floor | Traffic patterns: mostly from the lobby / mostly to the lobby / between all floors | `generator.profile` in the run file |
| PC-only mode | Run in which the PC makes every allocation | Run setting |
| Hardware-in-the-loop mode | Run in which the ESP32 makes every allocation | Run setting |
| Browser simulator | The simulation engine and a 3D view as a static web page | Web page (`web/`) |

### Traceability Matrix

Status after the S10 test run, with the NFR-09 check added in S10b (`pytest`, 105 passed, 10 skipped): "Passed (S10)" means every listed test case is automated and passes; board and 3D-view cases are marked with the card that runs them. Updated in S11b (`pytest`, 144 passed, 5 skipped: the board and 3D-view cases, run by hand): the ESP32 link rows; board results in [esp32-hil-run.md](../results/evaluation/esp32-hil-run.md). REQ-26 and REQ-27 were built and tested in Python in S20. The browser engine was built and tested in S21 (NFR-10, and the engine part of REQ-09 and REQ-29); "Not yet tested" and "not built yet" name the card that builds the rest.

| Requirement | Use case | Design | Test cases | Status |
|-------------|----------|--------|------------|--------|
| REQ-01 | UC-02 | SDD §2.1 | TC-001 | Passed (S10) |
| REQ-02 | UC-02 | SDD §2.1 | TC-001 | Passed (S10) |
| REQ-03 | UC-02 | SDD §2.1 | TC-001 | Passed (S10) |
| REQ-04 | UC-02 | SDD §2.3 | TC-002 | Passed (S10) |
| REQ-05 | UC-02, UC-03 | SDD §2.1 | TC-003 | Passed (S10) |
| REQ-06 | UC-02 | SDD §2.5 | TC-005 | Passed (S10) |
| REQ-07 | UC-05 | SDD §2.5 | TC-006, TC-040 | Passed (S11b, on the board) |
| REQ-08 | UC-02, UC-04 | SDD §2.1 | TC-004, TC-018 | Passed (S10) |
| REQ-09 | UC-07 | SDD §2.10, SDD §2.11 | TC-053, TC-054, TC-055, TC-056, TC-059, TC-060 | Passed (S22 from a local web server, S24 on the public page) |
| REQ-10 | UC-01 | SDD §2.2 | TC-007 | Passed (S10) |
| REQ-11 | UC-01 | SDD §2.2 | TC-008 | Passed (S10) |
| REQ-12 | UC-01 | SDD §2.2 | TC-009 | Passed (S10) |
| REQ-13 | UC-01 | SDD §2.3 | TC-010 | Passed (S10) |
| REQ-14 | UC-02 | SDD §2.3 | TC-011 | Passed (S10) |
| REQ-15 | UC-01 | SDD §2.4 | TC-012 | Passed (S10) |
| REQ-16 | UC-01 | SDD §2.3 | TC-013 | Passed (S10) |
| REQ-17 | UC-01 | SDD §2.3 | TC-013 | Passed (S10) |
| REQ-18 | UC-01 | SDD §2.7 | TC-013 | Passed (S10) |
| REQ-20 | UC-01 | SDD §2.5 | TC-014 | Passed (S10) |
| REQ-21 | UC-01 | SDD §2.5 | TC-015, TC-052 | Passed (S10) |
| REQ-22 | UC-01 | SDD §2.4 | TC-016 | Passed (S10) |
| REQ-23 | UC-01 | SDD §2.4 | TC-017 | Passed (S10) |
| REQ-24 | UC-04 | SDD §2.4 | TC-018 | Passed (S10) |
| REQ-25 | UC-04 | SDD §2.4 | TC-018, TC-019, TC-049 | Passed (S10) |
| REQ-26 | UC-02, UC-07 | SDD §2.4, SDD §2.11 | TC-049, TC-050, TC-057, TC-059 | Passed (S20 in Python, S23 in the browser) |
| REQ-27 | UC-01, UC-02, UC-07 | SDD §2.4, SDD §2.11 | TC-051, TC-052, TC-057, TC-059 | Passed (S20 in Python, S23 in the browser) |
| REQ-28 | UC-07 | SDD §2.11 | TC-057, TC-058, TC-059 | Passed (S23) |
| REQ-29 | UC-07 | SDD §2.10, SDD §2.11 | TC-053, TC-054, TC-057, TC-059 | Passed (S21 engine, S23 control panel) |
| REQ-30 | UC-02 | SDD §2.3 | TC-020 | Passed (S10) |
| REQ-31 | UC-02 | SDD §2.3 | TC-021, TC-048 | Passed (S10) |
| REQ-32 | UC-01 | SDD §2.3 | TC-022, TC-048 | Passed (S10) |
| REQ-33 | UC-02 | SDD §2.3 | TC-023, TC-048 | Passed (S10) |
| REQ-34 | UC-01 | SDD §2.3 | TC-024 | Passed (S10) |
| REQ-35 | UC-01 | SDD §2.3 | TC-025 | Passed (S10) |
| REQ-36 | UC-02 | SDD §2.3 | TC-026 | Passed (S10) |
| REQ-37 | UC-02 | SDD §2.3 | TC-014, TC-027 | Passed (S10) |
| REQ-38 | UC-01 | SDD §2.3 | TC-025 | Passed (S10) |
| REQ-40 | UC-02 | SDD §2.1 | TC-001 | Passed (S10) |
| REQ-41 | UC-02 | SDD §2.2 | TC-007 | Passed (S10) |
| REQ-42 | UC-03 | SDD §2.2 | TC-032 | Passed (S10) |
| REQ-43 | UC-03 | SDD §2.2 | TC-028 | Passed (S10) |
| REQ-44 | UC-03 | SDD §2.2 | TC-029 | Passed (S10) |
| REQ-45 | UC-03 | SDD §2.2 | TC-030 | Passed (S10) |
| REQ-46 | UC-03 | SDD §2.2 | TC-031 | Passed (S10) |
| REQ-47 | UC-03 | SDD §2.2 | TC-032 | Passed (S10) |
| REQ-48 | UC-03 | SDD §2.2 | TC-032 | Passed (S10) |
| REQ-49 | UC-02, UC-03 | SDD §2.1 | TC-004 | Passed (S10) |
| REQ-50 | UC-02 | SDD §2.7 | TC-033 | Passed (S10) |
| REQ-51 | UC-02 | SDD §2.7 | TC-033 | Passed (S10) |
| REQ-52 | UC-02 | SDD §2.7 | TC-026, TC-034 | Passed (S10) |
| REQ-53 | UC-02, UC-04 | SDD §2.7 | TC-019, TC-034 | Passed (S10) |
| REQ-54 | UC-02, UC-04 | SDD §2.7 | TC-034 | Passed (S10) |
| REQ-55 | UC-02 | SDD §2.7 | TC-034 | Passed (S10) |
| REQ-56 | UC-06 | SDD §2.8 | TC-037 | Passed (S8c scripted check; demonstration in S12) |
| REQ-57 | UC-06 | SDD §2.8 | TC-037 | Passed (S8c scripted check; demonstration in S12) |
| REQ-58 | UC-04 | SDD §2.7 | TC-036 | Passed (S10) |
| REQ-59 | UC-06 | SDD §2.8 | TC-038 | Passed (S8c scripted check; demonstration in S12) |
| REQ-60 | UC-05 | SDD §2.9 | TC-006, TC-040 | Passed (S11b, on the board) |
| REQ-61 | UC-05 | SDD §2.6 | TC-039 | Passed (S11, link tests on the PC) |
| REQ-62 | UC-05 | SDD §2.6 | TC-039 | Passed (S11, link tests on the PC) |
| REQ-63 | UC-05 | SDD §2.9 | TC-039 | Passed (S11, link tests on the PC) |
| REQ-64 | UC-05 | SDD §2.6 | TC-041, TC-044 | Passed (S11 on the PC; TC-044 also on the board, S11b) |
| REQ-65 | UC-05 | SDD §2.6 | TC-042 | Passed (S11, link tests on the PC) |
| REQ-66 | UC-05 | SDD §2.6 | TC-041 | Passed (S11, link tests on the PC) |
| REQ-67 | UC-05 | SDD §2.6 | TC-043 | Passed (S11, link tests on the PC) |
| NFR-01 | UC-03 | SDD §2.2 | TC-028 | Passed (S10) |
| NFR-02 | UC-02 | SDD §2.7 | TC-035 | Passed (S10) |
| NFR-03 | UC-05 | SDD §2.9 | TC-040 | Passed (S11b; S25 with `weighted`, on the board) |
| NFR-04 | UC-05 | SDD §2.9 | TC-045 | Passed (S11b; S25 with `weighted`, on the board) |
| NFR-05 | UC-02 | SDD §2.7 | TC-033 | Passed (S10) |
| NFR-06 | UC-02 | SDD §2.3 | TC-046 | Passed (S10) |
| NFR-07 | UC-06 | SDD §2.8 | TC-037 | Passed (S8c scripted check; demonstration in S12) |
| NFR-08 | UC-02 | SDD §2.1 | TC-047 | Passed (S10) |
| NFR-09 | UC-04 | SDD §2.4 | TC-019 | Passed (S10) |
| NFR-10 | UC-07 | SDD §2.10 | TC-053 | Passed (S21) |
