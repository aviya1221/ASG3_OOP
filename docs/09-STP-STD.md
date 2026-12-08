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

_TODO: `### TC-nnn: <title>` blocks with Verifies, Preconditions, Steps, Input data, Expected result._
