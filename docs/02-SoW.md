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

_TODO: the business problem (waiting time in multi-story buildings), the goal (online allocation minimizing total waiting time), and the background (destination dispatch, sensors, traffic algorithms)._

## Deliverables

Draft deliverables; S1 replaces the acceptance criteria with measurable ones.

| ID | Deliverable | To Do | Acceptance criterion |
|----|-------------|-------|----------------------|
| D-1 | Optimization problem definition (`05-optimization-problem.md`) | 2 | Draft, defined in S1 |
| D-2 | High-level and low-level design, SDD + EDD (`06-design.md`) | 3, 4 | Draft, defined in S1 |
| D-3 | Allocation method: design (`07-allocation-method.md`) and implementation | 5, 8 | Draft, defined in S1 |
| D-4 | Simulation parameters JSON, request list format and request auto-generator | 6, 7 | Draft, defined in S1 |
| D-5 | Building simulator with 3D allocation GUI and output log | 8, 10 | Draft, defined in S1 |
| D-6 | ESP32 allocation firmware with BLE/WiFi link to the PC simulator | 11 | Draft, defined in S1 |
| D-7 | Testing strategy, test suite, 3D demo and conclusion report | 9, 12 | Draft, defined in S1 |

## Scope

### In Scope

_TODO._

### Out of Scope

- Physical sensors (brief feature 2: speed, position, load, vibration, door obstruction): the allocation does not use sensor data.

_TODO: more items._

## Milestones

_TODO: M1 (design: docs 02-08), M2 (simulation: generator, simulator, allocation, 3D GUI, output), M3 (ESP32 + BLE/WiFi, tests, demo, conclusion). Three-point estimates; Gantt chart when dates are known._

## Acceptance Criteria

_TODO._

## Assumptions, Risks and Roles

### Assumptions and Constraints

_TODO._

### Risk Register

| ID | Risk | Likelihood | Impact | Mitigation |
|----|------|------------|--------|------------|
| _TODO_ | | | | |

### Roles (RACI)

_TODO._
