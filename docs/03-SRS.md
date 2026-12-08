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

_TODO: purpose, scope, definitions, references (brief, papers)._

## Overall Description

_TODO: product perspective, user classes (passenger, building operator / researcher), operating environment (PC simulator, ESP32), constraints, assumptions._

## Specific Requirements

### Functional Requirements

_TODO: table columns `ID | Requirement | Deliverable | Priority` under each feature._

#### F0: Building Model, Configuration and Modes (`REQ-01` .. `REQ-09`)

_TODO._

#### F1: Destination Dispatch Requests (`REQ-10` .. `REQ-19`)

_TODO._

#### F2: Allocation Method (`REQ-20` .. `REQ-29`)

_TODO._

#### F3: Simulation Engine (`REQ-30` .. `REQ-39`)

_TODO._

#### F4: Simulation Parameters and Request Generator (`REQ-40` .. `REQ-49`)

_TODO._

#### F5: Output Log and Allocation GUI (`REQ-50` .. `REQ-59`)

_TODO._

#### F6: ESP32 Microcontroller and Wireless Link (`REQ-60` .. `REQ-69`)

_TODO._

### External Interfaces

_TODO: passenger destination input, simulation JSON, request list file, output file, PC ↔ ESP32 BLE/WiFi messages._

### Non-Functional Requirements

_TODO: table columns `ID | Requirement (measurable) | Deliverable | Priority`._

## Appendices

### Use Cases

See [04-use-cases.md](04-use-cases.md).

### Data Dictionary

_TODO: request, call time, src, target, waiting time, travel time, elevator ID, stop, capacity, ..._

### Traceability Matrix

| Requirement | Use case | Design | Test cases | Status |
|-------------|----------|--------|------------|--------|
| _TODO_ | | | | |
