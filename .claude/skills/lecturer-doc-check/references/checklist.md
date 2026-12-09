# Meaning checklist per document (Ex3: Smart Elevator Allocation)

These are the checks the script cannot make. They are derived from the lecturer's definitions (lecture 02a "Software Engineering Documents", lecture 03a "Software Project Management") and the Ex3 assignment brief ("End-to-End design of a smart elevator system", `I2SE_Exe3.docx (1).md` in the project folder, kept local only). The guideline block at the top of each file is the full source. If this list and a guideline block ever disagree, the guideline block wins.

## Contents

- [Every document](#every-document)
- [README](#readme)
- [Doc 02: SoW](#doc-02-sow)
- [Doc 03: SRS](#doc-03-srs)
- [Doc 04: Use cases](#doc-04-use-cases)
- [Doc 05: Optimization problem (To Do 2)](#doc-05-optimization-problem-to-do-2)
- [Doc 06: Design (To Do 3 & 4 — SDD + EDD)](#doc-06-design-to-do-3--4--sdd--edd)
- [Doc 07: Allocation method (To Do 5)](#doc-07-allocation-method-to-do-5)
- [Doc 08: Data formats (To Do 6, 7, 10)](#doc-08-data-formats-to-do-6-7-10)
- [Doc 09: STP / STD (To Do 9)](#doc-09-stp--std-to-do-9)
- [App & firmware READMEs (To Do 8, 11)](#app--firmware-readmes-to-do-8-11)
- [Doc 10: Demo plan (3D simulation)](#doc-10-demo-plan-3d-simulation)
- [Doc 11: Conclusion (To Do 12)](#doc-11-conclusion-to-do-12)
- [Across documents](#across-documents)
- [TODO.md](#todomd)

## Every document

The lecturer's three rules (02a slide 2):

- **Written for its reader.** The SRS is for developers, testers and the client, so it avoids implementation jargon. The EDD part is for implementers, so it is precise about classes, methods, parameters and flows.
- **Traced** to the documents before and after it, using the shared IDs (`D-n`, `REQ-nn`, `NFR-nn`, `UC-nn`, `SDD §2.n`, `EDD-<Name>`, `ADR-n`, `TC-nnn`, `R-n`).
- **Kept current.** A change in one document that makes another one wrong is a contradiction until both are updated.

Ex3 assignment brief rules that apply everywhere:

- **System challenge:** "make sure you fully understand the problem state and the requirements." The design covers all three layers: simulator, optimization, and hardware (microcontroller + wireless).
- **Objective:** allocation is online (real time), and minimizes the overall waiting time = the time between calling an elevator and getting to the destination. Every document uses this same definition.
- **Destination dispatch:** the passenger gives the target floor at call time (keypad, keycard, app); the system can group passengers going to the same or adjacent floors.
- **Sensors and real-time monitoring (brief feature 2): out of scope (team decision).** There are no physical sensors; the allocation uses only the state the simulator knows (position, direction, load). The SoW out-of-scope list says so, and no requirement depends on sensor data.
- **Traffic patterns:** rush hours / peak traffic (brief feature 3) should appear in the scenarios and the request generator.
- **Shared language:** the simulation parameters are a JSON agreed through the class; the same JSON drives the request generator and the simulation.

## README

(02a slide 20; Ex3 To Do 1)

- The first line under the title says what the system is, in one sentence.
- Problem statement and scope summary are here; the formal scope is in `docs/02-SoW.md`, the formal problem in `docs/05-optimization-problem.md`.
- The required sections are present: problem statement, scope, quick start, usage example, configuration and environment, running the tests, repository structure, how to contribute, license and contact.
- Quick start uses real commands. No secrets, WiFi passwords or API keys anywhere (ESP32 WiFi credentials go in an ignored local file).

## Doc 02: SoW

(02a slides 3-4; 03a slides 11-14)

- **Objectives:** the waiting-time problem and the online allocation goal.
- **Deliverables:** a table with IDs (`D-1`..`D-7`) and measurable acceptance criteria. "A working simulator" is vague; "simulator runs the agreed scenario files and writes the To Do 10 output for each" is acceptable.
- **In and out of scope:** both lists populated; out of scope includes physical sensors (team decision), and states other limits (e.g. a real elevator/motor, a mobile app).
- **Milestones:** `M1` design (docs 02-08), `M2` simulation (generator, simulator, allocation, 3D GUI, output), `M3` ESP32 + link, tests, demo, conclusion.
- Nothing promised in the SoW is missing from the SRS, and nothing in the SRS falls outside the SoW.

## Doc 03: SRS

(02a slides 5-6, 19; 03a slide 5)

- **What, not how.** Requirements describe observable behaviour and qualities. The cost function, data structures and class names belong in docs 05-07.
- Functional requirements read "The system shall...", **one behaviour per ID**.
- NFRs are measurable: number, unit and condition (e.g. allocation decision ≤ N ms on the ESP32, BLE/WiFi round trip ≤ N ms, simulation of N requests in ≤ N s, mean waiting time ≥ N % below the baseline in scenario X).
- Each requirement is unambiguous, verifiable, complete, consistent, traceable (to a `D-n`) and prioritised (MoSCoW).
- **All 7 Ex3 feature groups (`F0`..`F6`) are covered** (no `F7`: physical sensors are out of scope):
  - `F0` (`REQ-01..09`): building model, configuration, PC-only vs. hardware-in-the-loop mode
  - `F1` (`REQ-10..19`): destination dispatch requests, grouping
  - `F2` (`REQ-20..29`): online allocation method
  - `F3` (`REQ-30..39`): simulation engine (motion, stops, doors, boarding, capacity)
  - `F4` (`REQ-40..49`): simulation parameters JSON + request generator
  - `F5` (`REQ-50..59`): output log (To Do 10) + 3D allocation GUI (To Do 8) + metrics
  - `F6` (`REQ-60..69`): ESP32 allocation + BLE/WiFi link (To Do 11)
- The appendices exist: use cases (link to `04-use-cases.md`), data dictionary (request, call time, `src`, `target`, waiting time, travel time, elevator ID, stop, capacity, ...) and traceability matrix.

## Doc 04: Use cases

(02a slides 7-11)

- Names are verb phrases (e.g. `UC-01 Request an elevator by destination floor`).
- The actor is who starts the use case: Passenger, Operator / Researcher, PC Simulator (towards the ESP32), or a timer.
- Preconditions are things that must be true before it starts.
- The main success flow has numbered steps, alternating between actor and system.
- **Alternative flows include errors**, numbered from the step they leave (`2a.`, `3a.`): invalid floor, src = target, car full, elevator out of service, ESP32 not responding, malformed JSON.
- Postconditions state what is guaranteed at the end (e.g. request assigned to exactly one elevator; output row written).
- Each use case lists the `REQ-nn` / `NFR-nn` it covers.
- Use-case diagram and activity diagrams match the text flows.
- User stories follow "As a ... I want ... so that ..." with Given / When / Then.

## Doc 05: Optimization problem (To Do 2)

(Ex3 To Do 2; problem statement)

- The objective is the brief's: total (or mean, stated explicitly) of (arrival at destination − call time) over all requests. If waiting-in-lobby and riding time are weighted differently, say so and justify it.
- Notation matches the JSON parameters (doc 08) and the classes (doc 06).
- Decision variables are explicit: which elevator serves each request, and the stop order of each elevator.
- Constraints include capacity, each request served by exactly one elevator, physical motion (speed, acceleration, door/boarding times), and any direction rules.
- The **online** nature is explicit: future requests are unknown. **Team decision: an assignment is final** once the passenger is told the car (no reassignment), as in real destination dispatch; the constraints say so.
- **Team decision: hidden group size and the full car.** Each request is assumed to bring one person (the average, rounded down), so the allocator can underestimate a car's load (e.g. a mother and child on one request). If the assigned car arrives full, the passenger is not boarded and presses again: the simulator creates a **new request** (same src and target, new timestamp), allocated like any other. The assumptions section states this, and the simulator, the use cases (an alternative flow) and a test case cover it. **The metric counts that person's wait from the original call** (team decision). This works because the simulator, not the allocator, creates the retry, so it links it to the original request (a `retry_of` request ID in the simulator's records and the run summary JSON; the class contract forbids extra CSV columns). The allocator stays online and unaware: it sees the retry as an ordinary new request and never predicts a full car or future requests. Doc 08 defines the link field; tests check that a retry's wait is measured from the first call.
- Evaluation metrics go beyond the mean: max / 95th percentile waiting time, number of stops.

## Doc 06: Design (To Do 3 & 4 — SDD + EDD)

(02a slides 9, 12-17; 03a slides 6-7)

- **Part A (SDD):** Context, Decomposition (`### 2.1`..`### 2.n` for `SDD §2.n`), Interfaces, Data, Deployment (Component & Deployment Mermaid diagrams showing the PC and the ESP32), Rationale, Requirement Allocation (every `REQ-nn` allocated).
- To Do 3 asks for the main software components "assuming we want to both simulate the best method and actually implement it on a microcontroller (ESP32)": the design shows where the allocation runs in each mode. Whether the PC and the ESP32 share one allocation component is an **open decision** (ROADMAP S11); do not require it before then.
- **Part B (EDD):** the 8 lecturer EDD sections and `EDD-<Name>` blocks (`EDD-Simulator`, `EDD-Allocator`, `EDD-Generator`, `EDD-GUI`, `EDD-Firmware`, `EDD-Link`):
  1. Module and class design: Mermaid `classDiagram` with `+`/`-` visibility and multiplicities; To Do 4 requires **the main public methods and their parameters for every main class** (e.g. `+allocate(request: Request, state: BuildingState) ElevatorId`)
  2. Algorithms and data structures (simulation loop, stop queues; summary of doc 07)
  3. Database schema and data formats (summary of doc 08)
  4. Sequence diagrams: request → allocation → stops; PC simulator → ESP32 → allocation back
  5. Error handling and edge cases, with a `stateDiagram-v2` for the elevator (idle, moving up/down, doors opening/open/closing, out of service)
  6. Configuration and performance budget (decision time on PC and ESP32, link latency, ESP32 memory)
  7. Alternatives considered and trade-offs (BLE vs. WiFi, event-driven vs. fixed time step)
  8. Testing and rollout plan, plus the PC ↔ ESP32 message protocol

## Doc 07: Allocation method (To Do 5)

(Ex3 To Do 5; ADRs, 02a slide 21)

- At least one baseline (nearest car, round robin, or collective control) to compare against.
- The cost function is written in the notation of doc 05 and explains how destination grouping (same / adjacent floors) is rewarded.
- Pseudocode for one incoming request. **Team decision: the allocator is deterministic** (same input → same answer, no randomness), so PC and ESP32 outputs can be compared; randomness lives only in the request generator (seeded).
- Complexity per decision, as a function of floors F, elevators E and pending requests; fits the ESP32 time and memory budget.
- `ADR-n` blocks record context, decision, alternatives and consequences.
- Evaluation plan with traffic scenarios (up-peak, down-peak, lunch, uniform) produced by the request generator.

## Doc 08: Data formats (To Do 6, 7, 10)

(Ex3 To Do 6, 7, 10)

- **Simulation parameters:** every JSON field has name, type, unit, range, default and meaning. The list is the class-agreed one (To Do 6); differences from the class schema are stated.
- **Request list:** `time, src, target` (class contract: `request_id,time_s,src,dst`) with units (seconds? floor numbering from 0 or 1? lobby?), sorted by time, file type stated.
- **Request generator:** takes the simulation JSON as input; the same JSON + seed gives the same list; the traffic model is described.
- **Simulator output:** the same columns as the request list plus the allocation (elevator ID), and one line for each stop with the elevator ID (To Do 10). Class contract: `elevator_id,event,floor` added, events `ASSIGN`/`PICKUP`/`DROPOFF`; rows with the same `elevator_id`, `floor` and `time_s` form one stop. Fields the contract forbids (e.g. `retry_of`) live in project files outside the contract.
- **Examples** are consistent with the definitions, and with the sample files in `config/`, `data/requests/` and `results/`.
- **Versioning:** schema version and a link to the class-agreed schema.

## Doc 09: STP / STD (To Do 9)

(02a slides 18-19; 03a slide 7)

- STP: scope and items under test, test levels (unit, integration, simulation system, hardware in the loop), unit tests per class (every class in `06-design.md`), approach and tools, environment and test data, entry and exit criteria, schedule, roles and risks.
- STD: every test case (`TC-001`, ...) has an ID and title, `Verifies:` (`REQ-nn` / `NFR-nn` / `UC-nn`), preconditions, steps, input data and a concrete expected result.
- Includes test cases for: every request delivered exactly once; capacity never exceeded; generator determinism and format; To Do 10 output format; allocation vs. baseline on total waiting time; ESP32 gives the same allocation as the PC within the time budget; lost link; elevator state transitions.

## App & firmware READMEs (To Do 8, 11)

(02a slides 20-21)

- `app/README.md` documents the PC side (generator, simulator, allocation methods, 3D GUI), quick start, and attribution/license for reused code (including any 3D library).
- `firmware/README.md` documents board, toolchain, build & flash, transport (BLE or WiFi), protocol, and the hardware-in-the-loop run.
- No WiFi credentials or keys committed.

## Doc 10: Demo plan (3D simulation)

(03a slides 15-16; team decision: the demo is the 3D building simulation)

- Demo script rows each map to a `UC-nn` or `REQ-nn` (lecture 03a golden rule).
- Demo data: which request lists / scenarios are shown, and the expected numbers (waiting time vs. baseline).
- Rehearsals are logged; a backup recording of the 3D view exists in case the live run fails.
- Known issues are listed honestly.

## Doc 11: Conclusion (To Do 12)

(03a slide 17; Ex3 To Do 12)

- Short summary of the results: waiting-time metrics per scenario vs. the baseline, ESP32 decision time and link latency, PC vs. hardware-in-the-loop agreement.
- Plan vs. actual against the `02-SoW.md` deliverables (`D-1`..`D-7`) and milestones.
- Retrospective (keep, stop, start) and future work.

## Across documents

- **Names are consistent.** The same actor, component, class and JSON field names are used across SRS, use cases, problem, design, allocation, formats and STD.
- **Traceability holds in both directions:** `D-n` (SoW) → `REQ-nn` / `NFR-nn` (SRS) → `UC-nn` (use cases) → `SDD §2.n` & `EDD-<Name>` (design) → `TC-nnn` (STD).
- **One definition of waiting time** across docs 03, 05, 07, 08, 09 and 10.
- **Diagrams sit in the right document** (02a slide 9):
  - Use case and activity diagrams: `03-SRS.md` / `04-use-cases.md`
  - Component, deployment, class, sequence and state machine diagrams: `06-design.md` (state machines also in `09-STP-STD.md`)
  - Gantt chart: `02-SoW.md` / `11-conclusion.md`

## TODO.md

- A ticked checkbox whose section is still empty contradicts the commit rules ("tick the checkbox in the same commit that finishes the task").
- Tasks map cleanly to the 12 items in the Ex3 To Do list.
