<!--
LECTURER GUIDELINES: SCOPE OF WORK (lecture 02a, slides 3, 4, 22; lecture 03a, slides 11-14)
(Hidden on GitHub, visible when editing.)

"Scope of Work: the agreement before the code."
Answers: What is delivered, when, at what cost?
Written by: project manager, client. Read by: client, management, team.
When: before the project starts.
Cheat sheet: what we deliver, when, for how much, and how it is accepted.

Six parts:
1. Objectives: business problem, goals and background of the project
2. Deliverables: concrete outputs (software, documents, training, support)
3. In and out of scope: what is included, and explicitly what is not
4. Milestones: phases, dates and checkpoints
5. Acceptance criteria: how the client decides each deliverable is done
6. Assumptions, risks and roles: constraints, dependencies, who does what

Common pitfalls:
- Vague deliverables: "a working system" cannot be accepted or rejected
- No acceptance test: delivery turns into an argument
- No out-of-scope list: every new idea becomes "included"

Traceability (slide 19): deliverables get IDs (e.g. "D-3 Allocation method")
so the SRS requirements can trace back to them.

Tools from lecture 03a (Software Project Management):
- Milestones: work breakdown, then a Gantt chart (slide 11).
- Estimates: three-point estimate E = (O + 4M + P) / 6 (slide 12).
- Risks (slide 13): risk matrix and register (ID | Risk | Mitigation).
- Roles (slide 14): RACI table per activity.

FOR OUR PROJECT (Ex3: End-to-End design of a smart elevator system)
Every deliverable row needs a measurable acceptance criterion; together the
deliverables cover all 12 To Do items of the brief.
Note (brief): "This assignment should be addressed as a system challenge."
The simulation JSON parameters must be agreed upon through the class (To Do 6).
-->

# Scope of Work (SoW) — Ex3: Smart Elevator Allocation System

## Objectives

- **Business problem.** In a multi-story building, passengers lose time waiting for an elevator and riding a car that stops at many floors. With up/down buttons, the controller does not know where a passenger is going until they are inside the car, so it cannot plan the trip.
- **Goal.** Build an end-to-end system that allocates an elevator to every call online (each call is allocated when it arrives, with no knowledge of future calls) and minimizes the overall waiting time. Waiting time is measured for each passenger from the moment of the call until the passenger reaches the destination floor; the objective is the total of these times over all requests. The client confirmed that this total is the official goal even when it costs a passenger who is already in the car extra time. How much weight the floor wait and the time in the car get is therefore an operating setting; equal weights are the official goal.
- **Background.** The building uses destination dispatch: the passenger enters the target floor at call time (keypad, keycard or app), so the system can group passengers going to the same or adjacent floors into one car. The system covers three layers, as the brief asks: a simulator, the optimization (allocation method), and hardware (the allocation runs on an ESP32 microcontroller that talks to the PC simulator over BLE or WiFi). Traffic patterns such as morning up-peak and evening down-peak are part of the request generator and the test scenarios.

## Deliverables

| ID | Deliverable | To Do | Acceptance criterion |
|----|-------------|-------|----------------------|
| D-1 | Optimization problem definition (`05-optimization-problem.md`) | 2 | The document defines the inputs, the decision variables, the objective as a formula for total waiting time (call → arrival at the destination), the constraints and the online setting; `check_docs.py` reports 0 errors. |
| D-2 | High-level and low-level design, SDD + EDD (`06-design.md`) | 3, 4 | Component, deployment, class, sequence and state diagrams are present; every `REQ-nn` is allocated to an `SDD §2.n`; every class in the class diagram lists its main public methods with parameters; `check_docs.py` reports 0 errors. |
| D-3 | Allocation method: design (`07-allocation-method.md`) and implementation | 5, 8 | The document gives at least one baseline and the proposed method with cost function, pseudocode, time and memory complexity, and `ADR-n` records; both methods run in the simulator on the 3 evaluation scenarios (up-peak, down-peak, inter-floor) and their total and average waiting times are reported in `results/`. |
| D-4 | Simulation parameters JSON, request list format and request auto-generator | 6, 7 | `config/simulation.json` follows the class-agreed schema in `schemas/`; the request list is a CSV with the columns `time,src,target`; the generator reads the same JSON and, for the same JSON and random seed, writes an identical request list; all sample files pass `check_docs.py`. |
| D-5 | Building simulator with 3D allocation GUI and output log | 8, 10 | The simulator runs every request list in `data/requests/` to completion and writes, for each, an output file in the To Do 10 format (the request-list columns plus the allocated elevator ID, and one line per stop with the elevator ID) to `results/`; the 3D GUI shows every car's floor and its assigned requests during the run. |
| D-6 | ESP32 allocation firmware with BLE/WiFi link to the PC simulator | 11 | For one evaluation scenario, the PC simulator sends each src-target request to the ESP32 and receives the elevator ID; the hardware-in-the-loop run gives the same allocation as the PC-only run for 100% of the requests. |
| D-7 | Testing strategy, test suite, 3D demo and conclusion report | 9, 12 | `09-STP-STD.md` has `TC-nnn` cases covering every `REQ-nn`; the automated tests pass; the demo plan (`10-demo-plan.md`) is rehearsed once end to end; `11-conclusion.md` reports the results and compares plan vs. actual against this SoW. |
| D-8 | Browser simulator (`web/`): a 3D view with live controls, published as a public web page | 10, 12 | The page opens from a public link on a computer and on a phone; the traffic, the two weights, the detour switch and the presets can be changed during a run without a restart; the browser gives the same allocations as the Python simulator for 100% of the requests of the comparison runs; the 3D view draws at least 30 frames per second with 4 buildings of 20 floors and 4 cars each. |

## Scope

### In Scope

- Destination dispatch input: each request is a call time, a source floor and a target floor.
- Online allocation of exactly one elevator to each request when it arrives.
- A JSON file of simulation parameters (building, elevators, traffic), using the schema agreed through the class.
- A time-based request list (`time, src, target`) and an auto-generator that reads the simulation JSON, including peak-traffic patterns (up-peak, down-peak, inter-floor).
- A discrete-time simulation of one building with several elevators (floors, car capacity, speed, door times from the JSON).
- At least one baseline allocation method and one proposed method, compared on total waiting time.
- The simulator output in the To Do 10 format and a 3D GUI that shows the allocation during a run.
- Operating settings of the allocation: a weight for the floor wait, a weight for the time in the car, and a switch that sets whether a car may carry a passenger on board away from the target floor for a while. The total waiting time is always reported without weights.
- A browser simulator that runs without the PC application: 1 to 6 independent buildings in 3D, live traffic and allocation settings, ready-made presets, and a side-by-side comparison of two settings on the same passengers.
- The allocation method running on an ESP32, receiving requests from the PC simulator over BLE or WiFi.
- Testing strategy and automated tests, a demo, and the documentation chain in `docs/`.

### Out of Scope

- Physical sensors (brief feature 2: speed, position, load, vibration, door obstruction): the allocation does not use sensor data.
- A real elevator: motors, doors, brakes, safety circuits and emergency handling.
- A real passenger interface (keypad, keycard reader or mobile app); requests come only from the request list.
- Reassigning a request after it has been allocated: every allocation is final.
- Machine-learning traffic prediction trained on real building data; traffic patterns come only from the request generator.
- Objectives other than waiting time, such as energy use or wear. The weights only divide the waiting time into its two parts, floor wait and time in the car.
- Allocation across buildings: the browser simulator can show several buildings, but each one is a separate system with its own elevators and requests.
- User accounts, a server or stored user data for the browser simulator; it is a static web page.
- Access control or security features.

## Milestones

Estimates use the three-point formula E = (O + 4M + P) / 6, in working hours (O optimistic, M most likely, P pessimistic).

| ID | Milestone | Deliverables | Checkpoint | O | M | P | E |
|----|-----------|--------------|------------|---|---|---|---|
| M1 | Design: docs 02-08 | D-1, D-2, D-3 (design), D-4 (formats) | Docs 02-08 complete, `check_docs.py` = 0 errors | 20 | 30 | 45 | 30.8 |
| M2 | Simulation: generator, simulator, allocation, 3D GUI, output | D-3 (implementation), D-4 (generator), D-5 | One scenario runs end to end and writes its output to `results/` | 30 | 45 | 70 | 46.7 |
| M3 | ESP32 + BLE/WiFi, tests, demo, conclusion | D-6, D-7 | Hardware-in-the-loop run matches the PC run; tests pass; demo rehearsed | 20 | 35 | 60 | 36.7 |
| M4 | Weighted allocation and browser simulator | D-3 (weights and detour switch), D-8 | The public page runs the measured method; the browser and Python runs match | 15 | 25 | 45 | 26.7 |

Total expected effort: about 114 hours for M1 to M3, the original plan, and about 141 hours with M4. M4 was added on 2026-12-23, after the client's clarification of the goal.

### Gantt Chart

The plan had effort estimates and no dates, so the chart shows the actual dates, taken from the commit history. No work was committed between 2026-12-09 and 2026-12-17. The date on which each milestone was reached is in the [Conclusion](11-conclusion.md#time).

```mermaid
gantt
    title Work on the project, December 2026
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    tickInterval 2day
    inclusiveEndDates
    todayMarker off
    section M1 Design
    Scope, requirements, use cases (docs 02-04)   :2026-12-08, 2026-12-09
    Problem, design, method, formats (docs 05-08) :2026-12-09, 2026-12-09
    section M2 Simulation
    Generator, simulator, allocation, output      :2026-12-09, 2026-12-09
    3D view                                       :2026-12-17, 2026-12-17
    section M3 ESP32, tests
    Test plan (doc 09)                            :2026-12-09, 2026-12-09
    Tests, evaluation, optimality gap             :2026-12-17, 2026-12-20
    ESP32 firmware, WiFi link, board tests        :2026-12-20, 2026-12-21
    Demo plan, conclusion, README                 :2026-12-20, 2026-12-21
    section M4 Weights, browser
    Experiments with other methods (ADR-6)        :2026-12-22, 2026-12-23
    Weighted method (ADR-7)                       :2026-12-23, 2026-12-23
    Browser simulator and public page             :2026-12-23, 2026-12-23
    Weighted on the ESP32, second rehearsal       :2026-12-30, 2026-12-30
```

## Acceptance Criteria

- Each deliverable is accepted when its criterion in the Deliverables table is met; Aviya Cohen checks it at the end of its milestone.
- Every document change passes `check_docs.py` with 0 errors before it is committed.
- The final submission is accepted when M1, M2, M3 and M4 are complete, the repository runs from the README Quick Start on a clean machine, and the conclusion reports the measured waiting times.
- The client (the course lecturer) has the final say on acceptance.

## Assumptions, Risks and Roles

### Assumptions and Constraints

- Every passenger enters the target floor at call time (destination dispatch); a request is `(time, src, target)` with `src ≠ target`.
- Floors are discrete and numbered; time is measured in seconds from the start of the scenario.
- Building and elevator values (number of floors and elevators, capacity, speed, door times) come only from the simulation JSON.
- The allocator is deterministic: the same state and request always give the same elevator.
- Full car: when the allocated car arrives full, the passenger calls again and becomes a new request. The simulator links it to the original (`retry_of`) and counts the waiting time from the original call; the allocator does not know about the link.
- The simulation parameter schema is agreed through the class (To Do 6); our JSON follows it.
- The ESP32 has limited memory and CPU, so the allocation method must fit its budget (stated in `07-allocation-method.md`).

### Risk Register

| ID | Risk | Likelihood | Impact | Mitigation |
|----|------|------------|--------|------------|
| R-1 | The class-agreed JSON schema is late or changes after we start. | High | Medium | Keep all JSON reading in one loader class; work from a draft schema and adapt the loader when the final one arrives. |
| R-2 | The BLE/WiFi link drops or delays messages, so the hardware-in-the-loop run stalls. | Medium | High | Add a timeout and retry on the PC side; log every lost or late reply; test the link early in M3. |
| R-3 | The proposed method does not fit the ESP32 memory or time budget. | Medium | High | Check complexity on paper in M1; keep a simple baseline that surely fits as the fallback for the hardware run. |
| R-4 | The PC and ESP32 allocations differ (separate code, floating-point differences). | Medium | Medium | Use integer or fixed-precision arithmetic; compare both runs request by request in an automated test. |
| R-5 | The 3D GUI takes much more time than planned. | Medium | Medium | Build the GUI on top of the output log, after the simulator works; keep a 2D view as a fallback. |
| R-6 | The proposed method does not improve on the baseline. | Medium | Low | Report the measured results honestly in the conclusion and explain why. |
| R-7 | Time is short near exams and other deadlines, and there is no teammate to share the load. | High | Medium | Work in small cards with one topic each; finish M1 early; keep TODO.md current. |
| R-8 | Allowing detours raises the total waiting time instead of lowering it, as in most heavy-load scenarios of an earlier experiment. | Medium | Medium | Measure before adopting: the method becomes the official one only if its total waiting time is below that of `best_insertion` at both loads; otherwise `best_insertion` stays and the result is reported. |
| R-9 | The browser simulator (JavaScript) and the Python simulator give different results. | Medium | High | Export the requests, boarding draws and expected events from Python, and compare every allocation and event time in an automated test. |

### Roles (RACI)

R = Responsible, A = Accountable, C = Consulted, I = Informed.

This is a solo project: Aviya Cohen holds every project role (project lead, developer and tester).

| Activity | Aviya Cohen | Lecturer (client) |
|----------|-------------|-------------------|
| Scope of work and SRS | A, R | C |
| Optimization problem (D-1) | A, R | I |
| Design SDD + EDD (D-2) | A, R | I |
| Allocation method (D-3) | A, R | I |
| Simulation JSON and generator (D-4) | A, R | C |
| Simulator, 3D GUI and output (D-5) | A, R | I |
| ESP32 firmware and link (D-6) | A, R | I |
| Tests, demo and conclusion (D-7) | A, R | I |
| Browser simulator (D-8) | A, R | C |
| Acceptance of deliverables | R | A |
