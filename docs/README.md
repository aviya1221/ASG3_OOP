# Documentation guide (Ex3: Smart Elevator Allocation System)

This explains how the documents in this folder fit together for **Ex3: End-to-End design of a smart elevator system**. It is based on the lecturer's slides (Boaz Ben-Moshe, Intro2SE) and the Ex3 assignment brief:

- **Lecture 02a: Software Engineering Documents** (SOW, SRS, use cases, SDD, EDD, API docs, STP/STD, README)
- **Lecture 03a: Software Project Management** (milestones, risks, roles, closing the project)

> **Every document file starts with a hidden comment block (`<!-- ... -->`) holding the lecturer's definition of that document.**
> You see it when you edit the file; GitHub hides it when it renders the page. Fill each section according to that definition. The blocks are read-only (`check_docs.py` compares them with `guidelines.lock.json`).

## The chain of documents

| Step | Ex3 To Do | Our file | Lecturer's document | Answers |
|------|-----------|----------|---------------------|---------|
| 1 | To Do 1 | [README.md](../README.md) | README | What is the system; how do I install, run, test? |
| 2 | To Do 1 (formal) | [02-SoW.md](02-SoW.md) | Scope of Work | What is delivered (`D-1..D-7`), when (`M1..M3`), how is it accepted? |
| 3 | To Do 1-2 | [03-SRS.md](03-SRS.md) | SRS | What must the simulator, allocator, generator, GUI and ESP32 do? |
| 4 | To Do 1-2 (appendix) | [04-use-cases.md](04-use-cases.md) | Use cases | How do passengers, the operator/researcher and the ESP32 interact with it? |
| 5 | To Do 2 | [05-optimization-problem.md](05-optimization-problem.md) | Problem definition (brief) | What exactly is optimized, under which constraints? |
| 6 | To Do 3 & 4 | [06-design.md](06-design.md) | Combined SDD + EDD | Part A: how is the whole system structured (PC + ESP32)? Part B: which classes, public methods and parameters? |
| 7 | To Do 5 | [07-allocation-method.md](07-allocation-method.md) | Algorithm design + ADRs | How is an elevator chosen for each request, and why this method? |
| 8 | To Do 6, 7, 10 | [08-data-formats.md](08-data-formats.md) | Data formats / API docs | Simulation JSON, request list, generator, simulator output |
| 9 | To Do 9 | [09-STP-STD.md](09-STP-STD.md) | STP / STD | How will we test every class and requirement; which test cases (`TC-nnn`)? |
| 10 | To Do 8, 11 | [../app/](../app/README.md) & [../firmware/](../firmware/README.md) | Implementation | Simulator, generator, GUI; ESP32 firmware and BLE/WiFi link |
| 11 | Team decision | [10-demo-plan.md](10-demo-plan.md) | The demo (lecture 03a) | Does the 3D simulation show the allocation working? |
| 12 | To Do 12 | [11-conclusion.md](11-conclusion.md) | Closing the project (03a) | Results, plan versus actual |

The lecturer's three rules for every document:

1. Write each document **for its reader**.
2. **Trace** it to the documents before and after it.
3. **Keep it current** as the code changes.

## Shared ID scheme (traceability)

| Prefix | Meaning | Defined in | Example |
|--------|---------|------------|---------|
| `D-n` | Deliverable | [02-SoW.md](02-SoW.md) | `D-5` Building simulator with allocation GUI |
| `REQ-nn` | Functional requirement | [03-SRS.md](03-SRS.md) | `REQ-21` The system shall assign each request to exactly one elevator |
| `NFR-nn` | Non-functional requirement | [03-SRS.md](03-SRS.md) | `NFR-01` Allocation decision within 50 ms on the ESP32 |
| `UC-nn` | Use case | [04-use-cases.md](04-use-cases.md) | `UC-02` Run a simulation from a parameters file |
| `SDD §2.n` | Component (Part A of design) | [06-design.md](06-design.md) | `SDD §2.2` Allocation service |
| `EDD-<Name>` | Detailed design of one component (Part B) | [06-design.md](06-design.md) | `EDD-Simulator`, `EDD-Allocator`, `EDD-Generator`, `EDD-GUI`, `EDD-Firmware`, `EDD-Link` |
| `ADR-n` | Architecture / algorithm decision | [07-allocation-method.md](07-allocation-method.md) | `ADR-1` Cost-based insertion over nearest-car |
| `TC-nnn` | Test case | [09-STP-STD.md](09-STP-STD.md) | `TC-001` |
| `R-n` | Risk | [02-SoW.md](02-SoW.md) | `R-1` BLE latency higher than the allocation budget |

Requirement number ranges per Ex3 feature group (physical sensors, brief feature 2, are out of scope, so there is no `F7`):

| Feature | Requirement IDs | Scope |
|---------|-----------------|-------|
| `F0` Building Model, Configuration & Modes | `REQ-01` to `REQ-09` | Floors, elevators, capacity, speeds; PC-only vs. hardware-in-the-loop mode |
| `F1` Destination Dispatch Requests | `REQ-10` to `REQ-19` | Passenger enters source and target floor; grouping of same / adjacent destinations |
| `F2` Allocation Method | `REQ-20` to `REQ-29` | Online assignment of each request to one elevator, minimizing total waiting time |
| `F3` Simulation Engine | `REQ-30` to `REQ-39` | Time-based building simulation: motion, stops, doors, boarding, capacity |
| `F4` Simulation Parameters & Request Generator | `REQ-40` to `REQ-49` | Class-agreed JSON parameters; time-based request auto-generator (To Do 6, 7) |
| `F5` Output Log & Allocation GUI | `REQ-50` to `REQ-59` | Output in request-list format + allocation + stop lines (To Do 10); 3D GUI (To Do 8); metrics |
| `F6` ESP32 Microcontroller & Wireless Link | `REQ-60` to `REQ-69` | Allocation on the ESP32; PC ↔ ESP32 over BLE or WiFi (To Do 11) |

The **traceability matrix** lives in the SRS appendix and grows with each step:

| Requirement | Use case | Design | Test cases | Status |
|-------------|----------|--------|------------|--------|
| REQ-21 | UC-02 | SDD §2.2, EDD-Allocator | TC-010 | Planned |

A requirement with no test case is a **Gap**.

## UML: which diagram goes where

From lecture 02a, slide 9:

| Diagram | Shows | Goes in |
|---------|-------|---------|
| Use case | Actors, goals, system boundary | [04-use-cases.md](04-use-cases.md) |
| Activity | Step-by-step flow with decisions | [03-SRS.md](03-SRS.md), [04-use-cases.md](04-use-cases.md) |
| Component | Deployable parts and interfaces | [06-design.md](06-design.md) (Part A) |
| Deployment | Devices (PC, ESP32) and what runs on each | [06-design.md](06-design.md) (Part A) |
| Class | Classes, public methods, parameters, relationships | [06-design.md](06-design.md) (Part B) |
| Sequence | Messages: request → allocation → elevator stops; PC ↔ ESP32 | [06-design.md](06-design.md) (Part B) |
| State machine | Elevator states (idle, moving, doors open, ...) | [06-design.md](06-design.md) (Part B), [09-STP-STD.md](09-STP-STD.md) |
| Gantt | Milestones over time | [02-SoW.md](02-SoW.md), [11-conclusion.md](11-conclusion.md) |
