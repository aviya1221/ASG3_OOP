<!--
LECTURER GUIDELINES: USE CASES (lecture 02a, slides 3, 7, 8, 9, 10, 11, 22)
(Hidden on GitHub, visible when editing.)

"Use cases: requirements as user goals."
Answers: How do users interact with it?
Written by: analyst, UX designer. Read by: developers, testers, client.
When: with the SRS (use cases are an SRS appendix).
Cheat sheet: how each actor reaches a goal, including the errors.

Use-case template (slide 7):
1. Name and ID: verb phrase, e.g. "UC-01 Request an elevator by destination"
2. Actor: who starts it (a person or another system)
3. Preconditions: what must be true before it starts
4. Main success flow: numbered steps, actor and system alternating
5. Alternative flows: branches and errors, numbered from the step they leave (e.g. 2a., 3a.)
6. Postconditions: what is guaranteed when it ends

Use-case diagram (slide 10) and Activity diagram (slide 11) go here.
User stories (slide 8): "As a <role>, I want <goal> so that <benefit>" plus
Given / When / Then acceptance criteria.

FOR OUR PROJECT (Ex3: End-to-End design of a smart elevator system)
Each use case lists the requirements it covers (REQ-nn, NFR-nn), so the SRS
traceability matrix can fill its "Use case" column.
Alternative flows include the error cases (invalid floor, car full, lost
BLE/WiFi link, malformed JSON).
-->

# Use Cases — Ex3: Smart Elevator Allocation System

## Actors

_TODO._

## Use-Case Diagram

_TODO: Mermaid diagram._

## Use Cases

_TODO: draft names; each block gets Actor, Preconditions, Main success flow, Alternative flows, Postconditions, Covers._

### UC-01: Request an elevator by destination floor

_TODO._

### UC-02: Run a building simulation from a parameters JSON and a request list

_TODO._

### UC-03: Generate a time-based request list from the simulation JSON

_TODO._

### UC-04: Compare allocation methods on the same scenarios

_TODO._

### UC-05: Allocate a request on the ESP32 over BLE/WiFi

_TODO._

### UC-06: Watch a simulation run in the 3D view

_TODO._

## Activity Diagrams

_TODO._

## User Stories

_TODO._
