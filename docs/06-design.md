<!--
LECTURER GUIDELINES: SYSTEM DESIGN — COMBINED SDD + EDD
(lecture 02a, slides 3, 9, 12-17, 22; lecture 03a, slides 6-7)
(Hidden on GitHub, visible when editing.)

Assignment To Do 3 and 4:
3. "High-level design: Define the main software components, assuming we want to
   both simulate the best method and actually implement it on a microcontroller (ESP32)."
4. "Low-level design: Define a detailed abstraction of the problem and define the
   main classes, and for each define the main public methods and parameters."

This document combines the lecturer's SDD (whole-system architecture) and EDD
(detailed component engineering design) into two parts:

PART A — SDD: SOFTWARE DESIGN DOCUMENT (lecture 02a, slide 12; lecture 03a, slide 6)
Answers: How is the whole system structured?
Required sections:
- Context: passengers, operator / researcher, PC simulator, ESP32, sensors
- Decomposition: numbered subsections (2.1..2.n) for SDD §2.n traceability
- Interfaces: how components communicate (incl. PC <-> ESP32 over BLE or WiFi)
- Data: main entities (building, elevator, request, stop, allocation) and files
- Deployment: devices and processes (Component & Deployment Mermaid diagrams)
- Rationale: alternatives and why this architecture
- Requirement allocation: every REQ-nn allocated to an SDD component (PDR exit criterion)

PART B — EDD: ENGINEERING DESIGN DOCUMENT (lecture 02a, slides 13-17; lecture 03a, slide 7)
Answers: How is each component built?
Required sections:
1. Module and class design (Mermaid classDiagram with +/- visibility, the main
   PUBLIC METHODS AND PARAMETERS of every class (To Do 4), multiplicities, and
   one EDD-<Name> heading per component)
2. Algorithms and data structures (event / time-step loop, elevator stop queues;
   the allocation method is summarized here and specified in docs/07-allocation-method.md)
3. Database schema and data formats (summary; full spec in docs/08-data-formats.md)
4. Sequence diagrams for key flows (Mermaid sequenceDiagram: request -> allocation
   -> stops; PC simulator -> ESP32 -> allocation back)
5. Error handling and edge cases (Mermaid stateDiagram-v2 for the elevator; lost
   BLE/WiFi link, overload, invalid request)
6. Configuration and performance budget (decision time on PC and on ESP32,
   message latency, memory on the ESP32)
7. Alternatives considered and trade-offs
8. Testing and rollout plan (plus the PC <-> ESP32 message protocol)

FOR OUR PROJECT
The allocation runs in the PC simulator and on the ESP32 (To Do 11); the
design shows where it runs in each mode. The GUI is a 3D building view.
-->

# System Design (SDD + EDD) — Ex3: Smart Elevator Allocation System

# Part A: Software Design Document (SDD)

## Context

_TODO._

## Decomposition

_TODO: `### 2.1 ...` .. `### 2.n ...` one subsection per component._

## Interfaces

_TODO._

## Data

_TODO._

## Deployment

_TODO: component and deployment diagrams (PC, ESP32)._

## Rationale

_TODO._

## Requirement Allocation

| Requirement | Component (SDD §2.n) |
|-------------|----------------------|
| _TODO_ | |

# Part B: Engineering Design Document (EDD)

## Module and Class Design

_TODO: classDiagram with the main public methods and parameters of every class. Draft component names below._

### EDD-Simulator

_TODO._

### EDD-Allocator

_TODO._

### EDD-Generator

_TODO._

### EDD-GUI

_TODO: 3D building view._

### EDD-Firmware

_TODO._

### EDD-Link

_TODO._

## Algorithms and Data Structures

_TODO._

## Database Schema and Data Formats

_TODO: summary; full spec in [08-data-formats.md](08-data-formats.md)._

## Sequence Diagrams for Key Flows

_TODO._

## Error Handling and Edge Cases

_TODO._

## Configuration and Performance Budget

_TODO._

## Alternatives Considered and Trade-offs

_TODO._

## Testing and Rollout Plan

_TODO._
