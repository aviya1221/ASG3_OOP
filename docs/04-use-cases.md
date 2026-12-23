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

| Actor | Kind | Goal |
|-------|------|------|
| Passenger | Person (simulated through the request list) | Reach the target floor with the shortest waiting time |
| Researcher (operator) | Person | Prepare scenarios, run simulations, compare allocation methods, watch the 3D view |
| Visitor | Person | Open the browser simulator from a link, change the settings and see the effect on the waiting time |
| PC simulator | System (towards the ESP32) | Get an allocation from the ESP32 for each request in hardware-in-the-loop mode |

## Use-Case Diagram

```mermaid
flowchart LR
    P([Passenger])
    R([Researcher])
    V([Visitor])
    PC([PC simulator])
    subgraph S[Smart elevator allocation system]
        UC01((UC-01 Request an elevator by destination floor))
        UC02((UC-02 Run a building simulation))
        UC03((UC-03 Generate a request list))
        UC04((UC-04 Compare allocation methods))
        UC05((UC-05 Allocate a request on the ESP32))
        UC06((UC-06 Watch a run in the 3D view))
        UC07((UC-07 Explore the allocation in the browser))
    end
    P --- UC01
    R --- UC02
    R --- UC03
    R --- UC04
    R --- UC06
    V --- UC07
    PC --- UC05
    UC04 -. include .-> UC02
    UC02 -. include .-> UC01
    UC05 -. extend .-> UC01
    UC06 -. extend .-> UC02
    UC07 -. include .-> UC01
```

UC-04 includes UC-02 once per method and scenario; every request in UC-02 goes through UC-01; in hardware-in-the-loop mode UC-05 extends the allocation step of UC-01; UC-06 extends UC-02 when the 3D view is open; every request in the browser simulator (UC-07) also goes through UC-01.

## Use Cases

### UC-01: Request an elevator by destination floor

**Actor:** Passenger (a row of the request list, delivered by the simulator at its call time).

**Preconditions:** A simulation run is in progress (UC-02); the building has at least 2 floors and 1 elevator.

**Main success flow:**
1. The passenger calls an elevator at the source floor, entering the target floor.
2. The system checks that both floors exist in the building and differ.
3. The system passes the request to the allocation method, with the current elevator state and no information about later requests.
4. The allocation method returns exactly one elevator; the system records the allocation as final.
5. The allocated elevator stops at the source floor; the passenger boards it.
6. The elevator stops at the target floor; the passenger leaves.
7. The system records the arrival time and computes the waiting time from the call time.

**Alternative flows:**
- 2a. The source or target floor is outside the building: the system rejects the request, logs the reason and the use case ends.
- 2b. The source floor equals the target floor: the system rejects the request, logs the reason and the use case ends.
- 4a. The run is in hardware-in-the-loop mode: the allocation is made on the ESP32 (UC-05), then the flow continues at step 5.
- 5a. The allocated car arrives full: the passenger calls again; the system creates a new request with the same floors, linked by `retry_of`, and the flow restarts at step 2 for it. The waiting time still counts from the original call.

**Postconditions:** Either the request is rejected with a logged reason, or it is assigned to exactly one elevator and the passenger's waiting time is recorded.

**Covers:** REQ-10, REQ-11, REQ-12, REQ-13, REQ-15, REQ-16, REQ-17, REQ-18, REQ-20, REQ-21, REQ-22, REQ-23, REQ-27, REQ-32, REQ-34, REQ-35, REQ-38

### UC-02: Run a building simulation from a parameters JSON and a request list

**Actor:** Researcher.

**Preconditions:** A simulation JSON and a request list file exist; the allocation method and the mode (PC-only or hardware-in-the-loop) are chosen in the run configuration. The weights and the detour switch are optional settings of the same file.

**Main success flow:**
1. The researcher starts a run with the simulation JSON, the request list and the run configuration.
2. The system checks the JSON against the class-agreed schema and builds the building model.
3. The system reads the request list.
4. The system places every elevator at its initial floor at time 0.
5. The system advances time step by step; at each request's call time it handles the request (UC-01).
6. The system moves the elevators, opens doors at stops, boards and drops off passengers, keeping every car within capacity.
7. When every accepted request has reached its target floor, the system ends the run.
8. The system writes the output file (one line per request with its elevator ID, one line per stop) and reports total, average and maximum waiting time.

**Alternative flows:**
- 2a. The JSON is malformed or does not match the schema: the system names the first invalid field and stops before the run starts.
- 3a. The request list header does not start with `time,src,target`: the system reports the file and line and stops before the run starts.
- 5a. In hardware-in-the-loop mode the ESP32 does not answer after the configured retries (UC-05, 3b): the system stops the run with an error and keeps the log written so far.
- 5b. The 3D view is open: the system also shows the run (UC-06).

**Postconditions:** The output file and the waiting-time report exist in `results/`, or the run stopped with an error message that names the cause.

**Covers:** REQ-01, REQ-02, REQ-03, REQ-04, REQ-05, REQ-06, REQ-08, REQ-14, REQ-26, REQ-27, REQ-30, REQ-31, REQ-33, REQ-36, REQ-37, REQ-40, REQ-41, REQ-49, REQ-50, REQ-51, REQ-52, REQ-53, REQ-54, REQ-55, NFR-02, NFR-05, NFR-06, NFR-08

### UC-03: Generate a time-based request list from the simulation JSON

**Actor:** Researcher.

**Preconditions:** A simulation JSON with traffic settings (pattern, start time, end time, seed) exists.

**Main success flow:**
1. The researcher runs the generator with the simulation JSON.
2. The system checks the JSON against the class-agreed schema.
3. The system reads the traffic pattern (up-peak, down-peak or inter-floor), the time window and the random seed.
4. The system generates requests inside the time window, following the pattern.
5. The system writes the request list sorted by call time, with the columns `time,src,target`, to `data/requests/`.

**Alternative flows:**
- 2a. The JSON is malformed or does not match the schema: the system names the first invalid field and writes no file.
- 3a. The traffic pattern is not one of the supported patterns: the system reports the value and writes no file.

**Postconditions:** A request list exists that is identical every time the same JSON and seed are used.

**Covers:** REQ-05, REQ-42, REQ-43, REQ-44, REQ-45, REQ-46, REQ-47, REQ-48, REQ-49, NFR-01

### UC-04: Compare allocation methods on the same scenarios

**Actor:** Researcher.

**Preconditions:** The evaluation scenarios (up-peak, down-peak, inter-floor) exist; at least 1 baseline and the proposed method are available.

**Main success flow:**
1. The researcher selects the scenarios and the allocation methods to compare.
2. For each scenario and each method, the system runs a simulation (UC-02) in PC-only mode.
3. The system collects the total, average and maximum waiting time of every run.
4. The system writes a table of waiting time per method per scenario to `results/`.

**Alternative flows:**
- 2a. One run stops with an error: the system marks that cell of the table as failed with the error and continues with the next run.

**Postconditions:** A comparison table for all selected scenarios and methods exists in `results/`.

**Covers:** REQ-08, REQ-24, REQ-25, REQ-53, REQ-54, REQ-58, NFR-09

### UC-05: Allocate a request on the ESP32 over BLE/WiFi

**Actor:** PC simulator.

**Preconditions:** The run is in hardware-in-the-loop mode; the ESP32 runs the allocation firmware and is connected to the PC over BLE or WiFi.

**Main success flow:**
1. The PC simulator sends the request (source floor, target floor) with the current elevator state to the ESP32.
2. The ESP32 runs the allocation method on the request.
3. The ESP32 returns the allocated elevator ID to the PC simulator.
4. The PC simulator checks that the elevator ID exists and records the allocation.

**Alternative flows:**
- 3a. No reply arrives within the configured timeout: the PC simulator logs the timeout and resends the request (back to step 1).
- 3b. The configured retry count is used up: the PC simulator stops the run with an error (UC-02, 5a).
- 4a. The reply names an elevator ID that does not exist: the PC simulator rejects the reply, logs it and stops the run with an error.

**Postconditions:** The request is assigned to exactly one elevator chosen by the ESP32, or the run stopped with a logged error.

**Covers:** REQ-07, REQ-60, REQ-61, REQ-62, REQ-63, REQ-64, REQ-65, REQ-66, REQ-67, NFR-03, NFR-04

### UC-06: Watch a simulation run in the 3D view

**Actor:** Researcher.

**Preconditions:** A simulation run (UC-02) is starting with the 3D view enabled.

**Main success flow:**
1. The researcher opens the 3D view for the run.
2. The system draws the building, its floors and every car at its current position.
3. As time advances, the system moves the cars and shows waiting passengers at their floors.
4. The system marks each waiting passenger with the elevator allocated to them.
5. When the run ends, the system shows the total waiting time.

**Alternative flows:**
- 1a. The 3D view cannot open (no display available): the system reports it and the run continues without the view.
- 3a. The researcher closes the 3D view during the run: the system stops the run at that moment, writes the output file and the summary with every row up to the closing time, and exits with code 1 (run stopped early).

**Postconditions:** The output file and the summary are written: for the whole run, or, if the researcher closed the 3D view, up to the closing time.

**Covers:** REQ-56, REQ-57, REQ-59, NFR-07

### UC-07: Explore the allocation in the browser simulator

**Actor:** Visitor.

**Preconditions:** The browser simulator is published as a web page; the visitor has its link and a browser that supports WebGL.

**Main success flow:**
1. The visitor opens the link.
2. The system starts a run with the Balanced preset and shows the buildings, the cars and the waiting passengers in 3D.
3. The visitor chooses a preset, moves a weight slider or changes the detour switch.
4. The system uses the new setting for every request that arrives from then on, without restarting the run.
5. The visitor turns on the comparison of two settings.
6. The system runs the same building and the same passengers side by side, one copy per setting, and shows for each copy the total waiting time without weights, the average, the floor wait, the travel time, the maximum and the number of passengers carried away from their target floor.

**Alternative flows:**
- 2a. The browser does not support WebGL: the system shows a message that names the missing feature and does not start the run.
- 3a. The visitor turns the detour switch off while a passenger is on a detour: planned stops stay as they are, and the direction rule applies to every request that arrives from then on.
- 3b. The visitor changes the number of floors or elevators of a building: the system restarts that building only.
- 4a. Requests arrive faster than the cars can serve them, so the queue keeps growing: the system shows an overload sign.

**Postconditions:** The visitor has seen the waiting times of the chosen settings; nothing is stored on a server.

**Covers:** REQ-09, REQ-26, REQ-27, REQ-28, REQ-29, NFR-10

## Activity Diagrams

**Request life cycle (UC-01 with UC-05):**

```mermaid
flowchart TD
    A[Passenger calls: src, target] --> B{Floors valid and src differs from target?}
    B -- no --> X[Reject request, log reason]
    B -- yes --> C{Hardware-in-the-loop mode?}
    C -- no --> D[PC allocation method picks 1 elevator]
    C -- yes --> E[Send request and elevator state to ESP32]
    E --> F{Reply within timeout?}
    F -- no --> G{Retries left?}
    G -- yes --> E
    G -- no --> Y[Stop run with error]
    F -- yes --> H{Elevator ID exists?}
    H -- no --> Y
    H -- yes --> I[Record final allocation]
    D --> I
    I --> J[Car arrives at src]
    J --> K{Car full?}
    K -- yes --> L[New request linked by retry_of] --> B
    K -- no --> M[Passenger boards, rides to target]
    M --> N[Record waiting time from the original call]
```

**Simulation run (UC-02):**

```mermaid
flowchart TD
    A[Load simulation JSON] --> B{Matches schema?}
    B -- no --> X[Report first invalid field, stop]
    B -- yes --> C[Read request list]
    C --> D{Header starts with time,src,target?}
    D -- no --> X2[Report file and line, stop]
    D -- yes --> E[Place elevators at initial floors]
    E --> F[Advance one time step]
    F --> G[Handle requests whose call time has come: UC-01]
    G --> H[Move cars, open doors, board and drop off]
    H --> I{All accepted requests arrived?}
    I -- no --> F
    I -- yes --> J[Write output file and waiting-time report]
```

## User Stories

- **As a passenger**, I want to enter my target floor when I call the elevator so that I am sent to a car that takes me there without extra stops.
  - Given a 10-floor building with 2 elevators and a request from floor 0 to floor 7,
  - When the request reaches the system at its call time,
  - Then it is assigned to exactly 1 elevator and the output file has a line with that elevator ID.
- **As a passenger**, I want my waiting time to count from my first call even when the car was full so that the results show my real delay.
  - Given a request at time 10 whose allocated car arrives full,
  - When the passenger calls again at time 40 and arrives at time 90,
  - Then the reported waiting time is 80 s, not 50 s.
- **As a researcher**, I want to generate a request list from the simulation JSON so that every run of a scenario uses the same requests.
  - Given a simulation JSON with an up-peak pattern and seed 42,
  - When I run the generator twice,
  - Then both request lists are byte-identical and start with the header `time,src,target`.
- **As a researcher**, I want to compare the baseline with the proposed method on the same scenarios so that I can show which one gives the lower total waiting time.
  - Given the up-peak, down-peak and inter-floor scenarios,
  - When I run the comparison for both methods,
  - Then `results/` has a table with the total and average waiting time of every method in every scenario.
- **As a researcher**, I want the ESP32 to make the allocations in hardware-in-the-loop mode so that I can show the method runs on the microcontroller.
  - Given the ESP32 is connected over BLE or WiFi,
  - When I run the evaluation scenario in hardware-in-the-loop mode,
  - Then every allocation matches the PC-only run of the same scenario.
- **As a researcher**, I want to watch the run in 3D so that I can see which car serves which passenger.
  - Given a run with the 3D view open,
  - When a passenger is allocated,
  - Then the view marks that passenger with the elevator ID.
- **As a visitor**, I want to change how much the floor wait and the time in the car count so that I can see what each choice costs the passengers.
  - Given a browser run with the Balanced preset,
  - When I choose the Smooth ride preset during the run,
  - Then the run continues without a restart, and no passenger who calls after the change is carried away from the target floor.
