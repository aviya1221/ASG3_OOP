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

The system allocates an elevator to every destination-dispatch call and measures the total waiting time (call → arrival at the target floor, [05-optimization-problem.md](05-optimization-problem.md)). It has two devices and two kinds of user:

- **Researcher (operator)**: writes the simulation JSON and the run file, starts runs, watches the 3D view and reads the results.
- **Passengers**: simulated. Each passenger is one row of the request list (call time, source floor, target floor), read from a file or made by the generator.
- **PC application**: generator, simulation engine, allocation methods, output writer and 3D view. In PC-only mode it also makes every allocation.
- **ESP32 board**: in hardware-in-the-loop (HIL) mode it receives each request plus the elevator state over BLE or WiFi and returns the allocated elevator ID.

There are no physical sensors (SoW, Out of Scope): the elevator state the allocation sees (floor, direction, load, assigned stops) comes from the simulator.

```mermaid
flowchart LR
    R([Researcher]) -- "simulation JSON, run file, request list" --> PC[PC application]
    P([Simulated passengers]) -. "request list rows" .-> PC
    PC -- "output CSV, run summary, comparison table" --> R
    PC -- "3D view" --> R
    PC <-- "request + elevator state / elevator ID (BLE or WiFi)" --> E[ESP32 board]
```

## Decomposition

The PC application has eight components (§2.1..§2.8); the ESP32 firmware is the ninth (§2.9); the browser simulation engine is the tenth (§2.10) and the browser city view is the eleventh (§2.11). Part B details each one in the `EDD-<Name>` block named in the last column.

| SDD § | Component | Device | Detailed in |
|-------|-----------|--------|-------------|
| 2.1 | Run Controller | PC | EDD-Simulator |
| 2.2 | Request Source (reader + generator) | PC | EDD-Generator |
| 2.3 | Simulation Engine | PC | EDD-Simulator |
| 2.4 | Allocator (allocation methods) | PC | EDD-Allocator |
| 2.5 | Allocation Gateway | PC | EDD-Allocator |
| 2.6 | ESP32 Link Client | PC | EDD-Link |
| 2.7 | Output and Metrics | PC | EDD-Simulator |
| 2.8 | 3D View | PC | EDD-GUI |
| 2.9 | ESP32 Allocation Firmware | ESP32 | EDD-Firmware |
| 2.10 | Browser Simulation Engine | Web browser | EDD-Web |
| 2.11 | Browser City View | Web browser | EDD-WebView |

### 2.1 Run Controller

Entry point of a run. Reads and validates the simulation JSON against `schemas/elevator-contract.schema.json` and the run file against `schemas/run-config.schema.json`, stopping with the first invalid field. Builds the building model (floors, lobby, elevators with unique IDs, served floors, speed, acceleration, door and capacity parameters). Reads the run mode (PC-only or HIL) and the allocation method name from the run file, wires the other components together, starts the run, and runs a batch of scenarios × methods for the comparison table.

### 2.2 Request Source

Gives the engine the request list of a run, sorted by call time. Two ways in: (a) **reader**: reads a CSV with the header `request_id,time_s,src,dst`; (b) **generator**: makes a list from the run file's `generator` section (profile, start/end time, rate, `lobby_share`) and the building, with `Random(seed)` from the simulation JSON, and writes it in the same CSV format. Both reject a request whose floor is outside the building or whose source equals its target, and log the reason. Profiles and their defaults: [08-data-formats.md](08-data-formats.md).

### 2.3 Simulation Engine

Owns the simulation clock and every elevator. Advances time in steps of the run file's Δt; releases each request to the Allocation Gateway at its call time (same-time requests in file order); keeps each car's stop list; moves cars with the trapezoidal profile (max speed, acceleration = deceleration); holds a car at a stop for door opening + per-passenger boarding + door closing; boards a passenger only into the allocated car and only within `max_persons` and `max_weight_kg` (passenger weight from the run file). A passenger who finds the car full becomes a new request (new ID, same floors, current time) linked to the original; the original call time is kept for the waiting time. The run ends when every accepted request has arrived. The engine sends every event (assign, pickup, dropoff, reject, retry) to Output and Metrics and a state snapshot per step to the 3D View.

### 2.4 Allocator

The allocation methods: at least one baseline and the proposed method whose objective is the total waiting time (method and cost function: [07-allocation-method.md](07-allocation-method.md)). Every method has the same interface: `allocate(request, building state) → elevator ID`. A method uses only the request and the elevator state (floor, direction, load, assigned stops), keeps no hidden state between calls, and is deterministic. Passengers going to the same or adjacent floors can share a car because the cost of adding a stop the car already has is low.

### 2.5 Allocation Gateway

The one place the engine asks for an allocation. In PC-only mode it calls the chosen method of the Allocator; in HIL mode it calls the ESP32 Link Client. It returns the elevator ID to the engine, which adds the passenger's stops to that car; the allocation is never changed afterwards. The engine does not know which mode is running.

### 2.6 ESP32 Link Client

The PC side of the link. For each request it builds a message with the request (ID, source, target) and the state of every elevator, sends it over the transport (BLE or WiFi, behind one interface), and waits for the reply. If no reply arrives within the run file's timeout it resends, up to the run file's retry count, then stops the run with an error. It logs every timeout and rejects (and logs) a reply with an unknown elevator ID. The simulation clock does not advance while it waits (S3: ESP32 latency does not change the waiting time).

### 2.7 Output and Metrics

Writes the output CSV (`request_id,time_s,src,dst,elevator_id,event,floor`): one `ASSIGN` row per request and one `PICKUP` and one `DROPOFF` row per passenger; a stop is the set of rows with the same elevator, floor and time. Computes each waiting time as arrival minus the original call time, and the total, average and maximum over the run. Writes the run summary (seed, method, `retry_of` links, metrics) to `results/<run>.summary.json` and the table of total waiting time per method per scenario to `results/`. Formats: [08-data-formats.md](08-data-formats.md).

### 2.8 3D View

Draws the building, every car at its current position and every waiting passenger with the car allocated to them, from the engine's per-step snapshot. It only reads state. Closing the window ends the run, and the run's output is still written.

### 2.9 ESP32 Allocation Firmware

Runs on the ESP32. Receives a request message, runs the allocation method on the request and the elevator state in the message, and returns the elevator ID with the same message number. It keeps no building state between messages beyond the building parameters needed by the cost function, sent once at the start of the run. It has the four methods of the PC. It chooses only the car; the order of the stops inside the car stays on the PC (§2.3). It is a C++ port of the PC Allocator (S11 decision, because ADR-5 needs 64-bit floats), and it must return the same elevator as the PC for every request (NFR-03); the port is checked against the PC on every decision of the evaluation scenarios ([firmware/README.md](../firmware/README.md)).

### 2.10 Browser Simulation Engine

Runs the simulation inside a web page, without the PC application (`web/engine/`). It is a JavaScript port of the parts of §2.3 and §2.4 that decide the result: the building model, the route model, the cars, the engine loop and the four allocation methods. It adds a live request generator whose rate and profile can change during a run, and it accepts a new method or new settings during a run. It has no display code: the page reads the cars and the events from it, as the 3D View (§2.8) does on the PC. It must give the same allocations and event times as the Python simulator (NFR-10).

### 2.11 Browser City View

The web page around the engine (`web/`). It runs one engine and one live request generator per building, turns real time into simulated time, and draws the buildings as a street in 3D: transparent floors, every car at its position with its doors, waiting passengers in the colour of the car allocated to them, riders, and light that follows the hour of the day. The user turns and zooms the camera and clicks a building to focus on it. It only reads the state of §2.10; the drawing speed never changes an allocation or an event time.

The page also has the control panel: number and size of the buildings, traffic, the two weights, the detour switch, the four presets, pause and speed, in English and Hebrew. A change of traffic, weights, switch or preset holds for later calls without a restart; a change of floors or cars, for all buildings together or for each one in a table, restarts only that building. The status card is small at first; it opens to all waiting times and folds to one line. In compare mode, two to four copies of one building get the same passengers, each copy with its own settings, and the page shows live waiting times per copy. An overload sign appears when the queue keeps growing. The settings are kept in the page address; nothing is stored on a server.

## Interfaces

| From → To | Interface | Content |
|-----------|-----------|---------|
| Researcher → §2.1 | Files | Simulation JSON (class schema), run file (run schema), optional request list CSV |
| §2.1 → §2.2, §2.3, §2.5 | Function calls | Building model, run settings, chosen mode and method |
| §2.2 → §2.3 | Request list | Requests sorted by call time (`request_id,time_s,src,dst`) |
| §2.3 → §2.5 | `allocate(request, state) → elevator ID` | One call per accepted request (and per retry request), at its call time |
| §2.5 → §2.4 | Same `allocate` call | PC-only mode |
| §2.5 → §2.6 → §2.9 | Same `allocate` call, carried as messages | HIL mode |
| §2.3 → §2.7 | Events | `ASSIGN`, `PICKUP`, `DROPOFF`, reject, retry (with `retry_of`) |
| §2.3 → §2.8 | Snapshot per step | Car positions, doors, waiting passengers and their cars |
| §2.7 → Researcher | Files | Output CSV, run summary JSON, comparison table |
| §2.11 → §2.10 | Function calls | Building (class schema, as an object), method and settings, requests, time steps; a new method or settings during the run |
| §2.10 → §2.11 | Events and state | `ASSIGN`, `PICKUP`, `DROPOFF`; car positions, doors, stops, passengers |
| §2.3 → §2.10 (tests only) | Parity case files | Inputs and expected events of Python runs ([08-data-formats.md](08-data-formats.md), Parity Case Files) |

**PC ↔ ESP32 messages.** One message per line, JSON text, the same over BLE (one GATT characteristic for writes, notifications for replies) or WiFi (TCP socket); the Link Client hides which one.

| Message | Direction | Fields |
|---------|-----------|--------|
| `hello` | PC → ESP32 | Message number, building parameters the method needs (floors, lobby, per car: served floors, speed, acceleration, door times, `max_persons`), method name, and for `weighted` its settings (the two weights, the detour switch, the load price) |
| `ready` | ESP32 → PC | Message number, firmware version, method name |
| `alloc` | PC → ESP32 | Message number, request (`request_id`, `src`, `dst`, `time_s`), per car: floor, direction, load, assigned stops |
| `result` | ESP32 → PC | Message number, `elevator_id` |
| `error` | ESP32 → PC | Message number, reason (bad message, unknown method, out of memory) |

The ESP32 answers a resent `alloc` with the same result, because the method is deterministic and the state travels in the message. The PC drops a reply whose message number is not the one it waits for. Field types, sizes and the timing budget are set in Part B (Testing and Rollout Plan, Configuration and Performance Budget).

## Data

| Entity | Meaning | Owner |
|--------|---------|-------|
| Building | Floors, lobby floor, elevators (from the simulation JSON) | §2.1 |
| Elevator (parameters) | ID, served floors, initial floor, speed, acceleration, door times, `max_persons`, `max_weight_kg` | §2.1 |
| Elevator state | Floor, direction, load, assigned stops at one moment | §2.3 |
| Request | `request_id`, `time_s`, `src`, `dst` | §2.2 |
| Passenger | A request plus allocation, pickup and arrival times, boarding duration, `retry_of` | §2.3 |
| Stop | One halt of a car at a floor (output rows with the same elevator, floor and time) | §2.3, §2.7 |
| Allocation | Request ID → elevator ID, final once made | §2.5 |
| Run result | Output rows, waiting-time metrics, `retry_of` links | §2.7 |

| File | Written by | Read by | Format |
|------|-----------|---------|--------|
| `config/simulation.json` | Researcher | §2.1 | Class contract, `schemas/elevator-contract.schema.json` |
| `config/run.json` | Researcher | §2.1 | `schemas/run-config.schema.json` |
| `data/requests/*.csv` | Researcher or §2.2 | §2.2 | `request_id,time_s,src,dst` |
| `results/<run>.csv` | §2.7 | Researcher | `request_id,time_s,src,dst,elevator_id,event,floor` |
| `results/<run>.summary.json` | §2.7 | Researcher | Run summary |
| Comparison table in `results/` | §2.7 | Researcher | Total waiting time per method per scenario |

All formats are specified in [08-data-formats.md](08-data-formats.md).

## Deployment

Component diagram (PC application and ESP32 firmware):

```mermaid
flowchart TB
    subgraph PC["PC application (Python 3.13)"]
        RC["2.1 Run Controller"]
        RS["2.2 Request Source"]
        SE["2.3 Simulation Engine"]
        AL["2.4 Allocator"]
        GW["2.5 Allocation Gateway"]
        LC["2.6 ESP32 Link Client"]
        OM["2.7 Output and Metrics"]
        V3["2.8 3D View"]
        RC --> RS
        RC --> SE
        RC --> GW
        RS -->|requests| SE
        SE -->|"allocate()"| GW
        GW -->|PC-only| AL
        GW -->|HIL| LC
        SE -->|events| OM
        SE -->|snapshots| V3
    end
    subgraph ESP["ESP32 firmware"]
        FW["2.9 ESP32 Allocation Firmware"]
    end
    LC <-->|"alloc / result messages"| FW
    subgraph WEB["Web page (JavaScript)"]
        WE["2.10 Browser Simulation Engine"]
        WV["2.11 Browser City View"]
        WV -->|"requests, time steps"| WE
        WE -->|"events, car state"| WV
    end
    SE -.->|"parity cases (tests)"| WE
```

Deployment diagram (devices and processes):

```mermaid
flowchart LR
    subgraph Laptop["Device: PC (Windows / macOS / Linux)"]
        P1["Process: simulator (2.1-2.7)"]
        P2["Window: 3D view (2.8)"]
        FS[("Files: config/, data/requests/, results/")]
        P1 --- P2
        P1 --- FS
    end
    subgraph Board["Device: ESP32 development board"]
        F1["Firmware: allocation service (2.9)"]
    end
    P1 <-->|"WiFi TCP (the board's access point)"| F1
    subgraph Pages["GitHub Pages"]
        G1[("Static files: web/")]
    end
    subgraph Visitor["Device: visitor's computer or phone"]
        B1["Browser: simulator page (2.10, 2.11)"]
    end
    G1 -->|HTTPS| B1
```

In PC-only mode the ESP32 is not needed. In HIL mode the same simulator runs, and only the Allocation Gateway's target changes. The browser simulator (2.10 and 2.11) is static files, including the 3D library, that run on the visitor's device; it never talks to the PC application or to the ESP32. A GitHub Actions workflow (`.github/workflows/pages.yml`) runs the JavaScript tests on every push to `main` that changes `web/`, and publishes the folder only if they pass.

## Rationale

- **One allocation interface, two places to run it.** To Do 3 asks for a design that both simulates the method and runs it on the ESP32. Putting the Allocation Gateway between the engine and the allocation means the engine, output and 3D view are the same in both modes, so a HIL run can be compared one-to-one with a PC-only run (NFR-03). The alternative, a separate HIL simulator, would duplicate the engine and make parity hard to show.
- **Stateless ESP32, state sent with each request.** The alternative is to keep a copy of the elevator state on the ESP32 and send only changes. Sending the state each time (REQ-62) costs a larger message but removes state drift between the devices, makes a resend safe (same input, same answer), and keeps the ESP32 memory use bounded by one message.
- **Simulation clock pauses during the link call.** The waiting time measures the building, not the radio (S3 decision), and a paused clock keeps HIL results identical to PC-only results.
- **Allocation methods as plug-ins with one interface.** Baseline and proposed methods are compared on the same request lists (REQ-24, REQ-25, REQ-58); a new method needs no change elsewhere.
- **Transport behind the Link Client.** BLE vs. WiFi is weighed in Part B (Alternatives Considered); S11 chose WiFi, with the board as its own access point. The rest of the design does not depend on it.
- **A port for the browser, checked by replay.** A static web page cannot run the Python simulator, so the engine exists twice. The risk is that the two drift apart (R-9). Python therefore exports whole runs, and the JavaScript tests repeat them event by event; a change in one engine without the other fails the tests.
- **Fixed time step engine.** Needed for the 3D view (smooth redraw, REQ-56) and named in REQ-30; the event-driven alternative is discussed in Part B.

## Requirement Allocation

| Requirement | Component (SDD §2.n) |
|-------------|----------------------|
| REQ-01 | §2.1 Run Controller |
| REQ-02 | §2.1 Run Controller |
| REQ-03 | §2.1 Run Controller |
| REQ-04 | §2.3 Simulation Engine |
| REQ-05 | §2.1 Run Controller |
| REQ-06 | §2.5 Allocation Gateway |
| REQ-07 | §2.5 Allocation Gateway |
| REQ-08 | §2.1 Run Controller |
| REQ-09 | §2.10 Browser Simulation Engine, §2.11 Browser City View |
| REQ-10 | §2.2 Request Source |
| REQ-11 | §2.2 Request Source |
| REQ-12 | §2.2 Request Source |
| REQ-13 | §2.3 Simulation Engine |
| REQ-14 | §2.3 Simulation Engine |
| REQ-15 | §2.4 Allocator |
| REQ-16 | §2.3 Simulation Engine |
| REQ-17 | §2.3 Simulation Engine |
| REQ-18 | §2.7 Output and Metrics |
| REQ-20 | §2.5 Allocation Gateway |
| REQ-21 | §2.5 Allocation Gateway |
| REQ-22 | §2.4 Allocator |
| REQ-23 | §2.4 Allocator |
| REQ-24 | §2.4 Allocator |
| REQ-25 | §2.4 Allocator |
| REQ-26 | §2.4 Allocator, §2.11 Browser City View |
| REQ-27 | §2.4 Allocator, §2.11 Browser City View |
| REQ-28 | §2.11 Browser City View |
| REQ-29 | §2.10 Browser Simulation Engine, §2.11 Browser City View |
| REQ-30 | §2.3 Simulation Engine |
| REQ-31 | §2.3 Simulation Engine |
| REQ-32 | §2.3 Simulation Engine |
| REQ-33 | §2.3 Simulation Engine |
| REQ-34 | §2.3 Simulation Engine |
| REQ-35 | §2.3 Simulation Engine |
| REQ-36 | §2.3 Simulation Engine |
| REQ-37 | §2.3 Simulation Engine |
| REQ-38 | §2.3 Simulation Engine |
| REQ-40 | §2.1 Run Controller |
| REQ-41 | §2.2 Request Source |
| REQ-42 | §2.2 Request Source |
| REQ-43 | §2.2 Request Source |
| REQ-44 | §2.2 Request Source |
| REQ-45 | §2.2 Request Source |
| REQ-46 | §2.2 Request Source |
| REQ-47 | §2.2 Request Source |
| REQ-48 | §2.2 Request Source |
| REQ-49 | §2.1 Run Controller |
| REQ-50 | §2.7 Output and Metrics |
| REQ-51 | §2.7 Output and Metrics |
| REQ-52 | §2.7 Output and Metrics |
| REQ-53 | §2.7 Output and Metrics |
| REQ-54 | §2.7 Output and Metrics |
| REQ-55 | §2.7 Output and Metrics |
| REQ-56 | §2.8 3D View |
| REQ-57 | §2.8 3D View |
| REQ-58 | §2.7 Output and Metrics |
| REQ-59 | §2.8 3D View |
| REQ-60 | §2.9 ESP32 Allocation Firmware |
| REQ-61 | §2.6 ESP32 Link Client |
| REQ-62 | §2.6 ESP32 Link Client |
| REQ-63 | §2.9 ESP32 Allocation Firmware |
| REQ-64 | §2.6 ESP32 Link Client |
| REQ-65 | §2.6 ESP32 Link Client |
| REQ-66 | §2.6 ESP32 Link Client |
| REQ-67 | §2.6 ESP32 Link Client |
| NFR-01 | §2.2 Request Source |
| NFR-02 | §2.7 Output and Metrics |
| NFR-03 | §2.9 ESP32 Allocation Firmware |
| NFR-04 | §2.9 ESP32 Allocation Firmware |
| NFR-05 | §2.7 Output and Metrics |
| NFR-06 | §2.3 Simulation Engine |
| NFR-07 | §2.8 3D View |
| NFR-08 | §2.1 Run Controller |
| NFR-09 | §2.4 Allocator |
| NFR-10 | §2.10 Browser Simulation Engine |

# Part B: Engineering Design Document (EDD)

## Module and Class Design

The PC application is one Python package; each SDD component is one module. The classes below are the main ones. Every class lists its main public methods with their parameters (To Do 4). Types: `ElevatorId` is a string, the contract's car ID (`E1`), used unchanged in the output CSV and the PC ↔ ESP32 messages (S8 decision); times are seconds (float), floors are integers, positions are floors (float).

PC simulator, generator and output (EDD-Simulator, EDD-Generator, EDD-GUI):

```mermaid
classDiagram
    direction LR
    class RunController {
        -building: Building
        -run_config: RunConfig
        +run(sim_path: str, run_path: str) RunResult
        +run_batch(scenarios: list~str~, methods: list~str~) ComparisonTable
    }
    class ConfigLoader {
        +load_building(path: str) Building
        +load_run_config(path: str) RunConfig
    }
    class Building {
        +min_floor: int
        +max_floor: int
        +lobby: int
        +seed: int
        +elevators: list~ElevatorSpec~
        +spec(elevator_id: ElevatorId) ElevatorSpec
        +has_floor(floor: int) bool
    }
    class ElevatorSpec {
        +id: ElevatorId
        +served_floors: set~int~
        +initial_floor: int
        +max_speed: float
        +acceleration: float
        +door_open_s: float
        +door_close_s: float
        +max_persons: int
        +max_weight_kg: float
        +serves(floor: int) bool
        +travel_time(from_pos: float, to_floor: int) float
    }
    class RunConfig {
        +mode: str
        +method: str
        +dt_s: float
        +passenger_weight_kg: float
        +generator: GeneratorConfig
        +link: LinkConfig
        +output_dir: str
        +validate(building: Building) list~str~
    }
    class Request {
        +request_id: int
        +time_s: float
        +src: int
        +dst: int
        +retry_of: int
        +direction() int
        +check(building: Building) str
    }
    class RequestSource {
        <<interface>>
        +requests() list~Request~
    }
    class CsvRequestReader {
        +CsvRequestReader(path: str, building: Building)
        +requests() list~Request~
    }
    class RequestGenerator {
        +RequestGenerator(building: Building, config: GeneratorConfig)
        +requests() list~Request~
        +write_csv(path: str) None
    }
    class SimulationEngine {
        -clock_s: float
        -cars: list~ElevatorCar~
        -pending: list~Request~
        +SimulationEngine(building: Building, config: RunConfig, gateway: AllocationGateway)
        +run(requests: list~Request~) RunResult
        +step() None
        +snapshot() BuildingState
        +add_listener(listener: EventListener) None
    }
    class ElevatorCar {
        +spec: ElevatorSpec
        +position: float
        +direction: int
        +door: DoorState
        +passengers: list~Passenger~
        +stops: StopList
        +assign(passenger: Passenger) None
        +advance(dt_s: float, now_s: float) list~Event~
        +can_board(weight_kg: float) bool
        +state() ElevatorState
    }
    class StopList {
        +add(floor: int, direction: int) None
        +next_stop(position: float, direction: int) int
        +remove(floor: int) None
        +floors() list~int~
    }
    class Passenger {
        +request: Request
        +original_call_s: float
        +elevator_id: ElevatorId
        +boarding_s: float
        +pickup_s: float
        +arrival_s: float
        +waiting_time() float
    }
    class Event {
        +time_s: float
        +kind: str
        +request: Request
        +elevator_id: ElevatorId
        +floor: int
        +to_row() list~str~
    }
    class EventListener {
        <<interface>>
        +on_event(event: Event) None
        +on_step(state: BuildingState) None
    }
    class OutputWriter {
        +OutputWriter(output_dir: str, run_name: str)
        +on_event(event: Event) None
        +on_step(state: BuildingState) None
        +close(summary: RunSummary) None
    }
    class MetricsCollector {
        +on_event(event: Event) None
        +on_step(state: BuildingState) None
        +summary(seed: int, method: str) RunSummary
    }
    class View3D {
        -speed: float
        +attach(engine: SimulationEngine) None
        +on_event(event: Event) None
        +on_step(state: BuildingState) None
        +is_open() bool
        +finish(message: str) None
    }
    class DoorState {
        <<enumeration>>
        CLOSED
        OPENING
        OPEN
        CLOSING
    }
    RunController ..> ConfigLoader : uses
    RunController --> "1" SimulationEngine
    RunController --> "1" RequestSource
    Building "1" *-- "1..*" ElevatorSpec
    RequestSource <|.. CsvRequestReader
    RequestSource <|.. RequestGenerator
    SimulationEngine "1" *-- "1..*" ElevatorCar
    SimulationEngine "1" o-- "0..*" Passenger
    SimulationEngine "1" --> "0..*" EventListener
    ElevatorCar "1" *-- "1" StopList
    ElevatorCar "1" o-- "0..*" Passenger
    ElevatorCar --> DoorState
    Passenger "1" --> "1" Request
    EventListener <|.. OutputWriter
    EventListener <|.. MetricsCollector
    EventListener <|.. View3D
```

Three names in this diagram are roles, not Python classes. `StopList` is the list `ElevatorCar.stops` together with the functions of `route.py`. `RequestSource` and `EventListener` are interfaces that Python does not declare: every class with these methods can be used.

Allocation, link and firmware (EDD-Allocator, EDD-Link, EDD-Firmware):

```mermaid
classDiagram
    direction LR
    class Allocator {
        <<interface>>
        +name() str
        +allocate(request: Request, state: BuildingState) ElevatorId
    }
    class NearestCarAllocator {
        +name() str
        +allocate(request: Request, state: BuildingState) ElevatorId
    }
    class EtaAllocator {
        +name() str
        +allocate(request: Request, state: BuildingState) ElevatorId
    }
    class BestInsertionAllocator {
        +BestInsertionAllocator(building: Building, passenger_weight_kg: float)
        +name() str
        +allocate(request: Request, state: BuildingState) ElevatorId
        +cost(request: Request, car: ElevatorState) float
    }
    class WeightedAllocator {
        +WeightedAllocator(building: Building, passenger_weight_kg: float, settings: WeightedConfig)
        +name() str
        +allocate(request: Request, state: BuildingState) ElevatorId
        +planner(car: ElevatorState, request: Request, state: BuildingState) Insertion
    }
    class AllocatorRegistry {
        +register(allocator_class: type) None
        +get(name: str, building: Building, passenger_weight_kg: float, settings: WeightedConfig) Allocator
        +names() list~str~
    }
    class BuildingState {
        +time_s: float
        +cars: list~ElevatorState~
        +car(elevator_id: ElevatorId) ElevatorState
        +to_message() dict
    }
    class ElevatorState {
        +elevator_id: ElevatorId
        +position: float
        +next_floor: int
        +direction: int
        +load: int
        +stops: list~PlanStop~
        +to_message() dict
    }
    class AllocationGateway {
        +AllocationGateway(target: Allocator)
        +allocate(request: Request, state: BuildingState) ElevatorId
    }
    class LinkClient {
        -transport: Transport
        -next_number: int
        +LinkClient(transport: Transport, building: Building, passenger_weight_kg: float, timeout_ms: int, max_retries: int, settings: WeightedConfig)
        +open(method: str) None
        +name() str
        +allocate(request: Request, state: BuildingState) ElevatorId
        +close() None
    }
    class Transport {
        <<interface>>
        +open() None
        +send_line(line: str) None
        +receive_line(timeout_s: float) str
        +close() None
    }
    class ProcessTransport {
        +ProcessTransport(command: list)
        +open() None
        +send_line(line: str) None
        +receive_line(timeout_s: float) str
        +close() None
    }
    class WifiTransport {
        +WifiTransport(address: str)
        +open() None
        +send_line(line: str) None
        +receive_line(timeout_s: float) str
        +close() None
    }
    class LoopbackTransport {
        +LoopbackTransport(service: AllocationService)
        +open() None
        +send_line(line: str) None
        +receive_line(timeout_s: float) str
        +close() None
    }
    class AllocationService {
        -building: BuildingParams
        -allocator: Allocator
        +handle_line(line: str) str
    }
    Allocator <|.. NearestCarAllocator
    Allocator <|.. EtaAllocator
    Allocator <|.. BestInsertionAllocator
    Allocator <|.. WeightedAllocator
    Allocator <|.. LinkClient
    AllocatorRegistry "1" o-- "1..*" Allocator
    AllocationGateway "1" --> "1" Allocator : target
    LinkClient "1" --> "1" Transport
    Transport <|.. ProcessTransport
    Transport <|.. WifiTransport
    Transport <|.. LoopbackTransport
    LoopbackTransport --> AllocationService
    BuildingState "1" *-- "1..*" ElevatorState
    AllocationService --> Allocator
```

`LinkClient` implements the `Allocator` interface, so the gateway holds one `Allocator` in both modes: the chosen method in PC-only mode, the link client in HIL mode. `AllocationService` is the firmware's message handler. Its PC copy is used by `LoopbackTransport` for tests without a board. The ESP32 runs a C++ port (S11); `ProcessTransport` runs the same C++ code built for the PC, so the port is compared with the PC methods without a board.

Browser engine (EDD-Web). The JavaScript classes keep the names of the Python classes they port; only the classes that differ from Python are shown. The allocator classes `NearestCarAllocator`, `EtaAllocator`, `BestInsertionAllocator` and `WeightedAllocator` implement the same `allocate(request, state)`.

```mermaid
classDiagram
    direction LR
    class WebSimulationEngine["SimulationEngine (JavaScript)"] {
        +clockS: float
        +cars: list~ElevatorCar~
        +passengers: list~Passenger~
        +SimulationEngine(building: Building, allocator: Allocator, options: dtS, passengerWeightKg)
        +addRequest(request: Request, draws: list~float~) None
        +setAllocator(allocator: Allocator) None
        +onEvent(listener: function) None
        +step() None
        +run(maxTimeS: float) bool
        +isDone() bool
        +snapshot() BuildingState
    }
    class LiveTraffic {
        +arrivalsPerMinute: float
        +profile: str
        +LiveTraffic(building: Building, options: seed, startS, arrivalsPerMinute, profile, lobbyShare)
        +set(options: arrivalsPerMinute, profile, lobbyShare) None
        +until(t: float) list~Call~
    }
    LiveTraffic ..> WebSimulationEngine : requests and draws
    WebSimulationEngine "1" --> "1" Allocator
    WebSimulationEngine "1" *-- "1..*" ElevatorCar
```

Browser city view (EDD-WebView):

```mermaid
classDiagram
    direction LR
    class World {
        +speed: float
        +paused: bool
        +linked: bool
        +World(sims: list~BuildingSim~, options: speed, frameBudgetMs)
        +advance(wallS: float) float
    }
    class BuildingSim {
        +engine: WebSimulationEngine
        +traffic: LiveTraffic
        +metrics: LiveMetrics
        +overload: OverloadDetector
        +BuildingSim(config: SimulationJson, options: method, settings, seed, arrivalsPerMinute, profile, traffic, title)
        +setSettings(settings: Settings) None
        +advance(simS: float, deadline: float) None
        +pose(i: int) CarPose
        +counts() Counts
    }
    class City {
        +sims: list~BuildingSim~
        +world: World
        +City(state: PanelState, options: onSims)
        +setBuildingCount(n: int) None
        +setStructure(i: int, change: floors, cars) None
        +setTraffic(i: int, change: traffic, rate) None
        +setHour(hour: float) None
        +setSettings(i: int, change: Settings) None
        +startCompare(index: int, copies: list~Settings~) None
        +setCopies(n: int) None
        +stopCompare() None
    }
    class SharedTraffic {
        +SharedTraffic(source: LiveTraffic, copies: int)
        +reader(k: int) TrafficReader
    }
    class LiveMetrics {
        +LiveMetrics(engine: WebSimulationEngine)
        +step() None
        +report() Figures
    }
    class OverloadDetector {
        +on: bool
        +step(timeS: float, people: int, cars: int) None
    }
    class Panel {
        +Panel(city: City, options: lang, actions)
        +setLanguage(lang: str) None
        +rebuild() None
        +focus(i: int) None
        +refresh() None
        +tick(hour: float, fps: float) None
        +show(open: bool) None
    }
    class CityScene {
        +CityScene(container: Element, options: onFocus)
        +setInsets(insets: left, right, top, bottom) None
        +setBuildings(sims: list~BuildingSim~) None
        +focus(i: int, options: fly) None
        +render(frame: wallS, simS, hour) None
    }
    class Tower {
        +Tower(sim: BuildingSim, x: float)
        +update(simS: float, night: float) None
        +dispose() None
    }
    class Street {
        +Street(scene: Scene, length: float)
        +update(hour: float, simS: float, camera: Camera) float
        +dispose() None
    }
    World "1" o-- "1..6" BuildingSim
    BuildingSim "1" *-- "1" WebSimulationEngine
    BuildingSim "1" --> "1" LiveTraffic : own, or shared in compare mode
    BuildingSim "1" *-- "1" LiveMetrics
    BuildingSim "1" *-- "1" OverloadDetector
    City "1" *-- "1" World
    City "1" *-- "0..1" SharedTraffic
    SharedTraffic "1" --> "1" LiveTraffic
    Panel "1" --> "1" City
    CityScene "1" *-- "1..6" Tower
    CityScene "1" *-- "1" Street
    Tower ..> BuildingSim : reads
```

### EDD-Simulator

Covers §2.1 Run Controller, §2.3 Simulation Engine and §2.7 Output and Metrics.

- **`RunController.run(sim_path, run_path)`**: calls `ConfigLoader` (schema check of both files, stops at the first invalid field with its JSON path), runs `RunConfig.validate(building)` (method name known, Δt > 0, timeout and retries ≥ 0 in HIL mode), builds the request source, the gateway (method from `AllocatorRegistry` or a `LinkClient`), the engine and the listeners, then calls `SimulationEngine.run`. `run_batch` repeats this for every scenario × method with the same seed and writes the comparison table.
- **`SimulationEngine.run(requests)`**: keeps the requests sorted by `(time_s, file order)`; calls `step()` until every accepted request has arrived (REQ-37); returns a `RunResult` (passengers and summary).
- **`SimulationEngine.step()`**: one time step of Δt (see Algorithms and Data Structures).
- **`ElevatorCar.assign(passenger)`**: adds the passenger's source stop and target stop to the `StopList`, never removes one (allocation is final).
- **`ElevatorCar.advance(dt_s, now_s)`**: moves the car or runs the door cycle for one step and returns the `PICKUP` and `DROPOFF` events that happened in it.
- **`ElevatorCar.can_board(weight_kg)`**: true if one more passenger stays within `max_persons` and `max_weight_kg` (REQ-35, REQ-38).
- **`Passenger.waiting_time()`**: `arrival_s − original_call_s`. For a retry request `original_call_s` is the call time of the first request in its `retry_of` chain (doc 05).
- **`OutputWriter`** writes one CSV row per event as it happens (`Event.to_row()` gives `request_id,time_s,src,dst,elevator_id,event,floor`), and the run summary in `close()`. **`MetricsCollector`** keeps total, average and maximum waiting time and the `retry_of` links.

### EDD-Allocator

Covers §2.4 Allocator and §2.5 Allocation Gateway.

- **`Allocator.allocate(request, state) → ElevatorId`** is the shared interface. Contract: the result is the ID of a car that serves both `src` and `dst`. The method reads only `request` and `state`, plus the building parameters given to its constructor. It keeps nothing between calls and uses no randomness, so the same input always gives the same ID (needed for NFR-03 and for safe resends).
- **`NearestCarAllocator`** and **`EtaAllocator`**: the two baselines. **`BestInsertionAllocator`**: picks the car with the lowest `cost(request, car)`, the estimated added total waiting time. Ties go to the lowest elevator ID. Method names (`nearest_car`, `eta`, `best_insertion`, `weighted`), the cost function and the pseudocode are in [07-allocation-method.md](07-allocation-method.md); this document fixes only the interface.
- **`WeightedAllocator`** (`weighted`, ADR-7): searches every insertion position of every car with the weights, the detour switch and the load price of the run file (`WeightedConfig`). Because it also chooses the stop order, the engine asks its `planner(car, request, state)` where to put the two stops in the chosen car. Both calls get the same snapshot, so the car drives exactly the route that was scored. It is the official method and the default of `config/run.json`. The other methods have no planner: their cars follow the direction rule of the route model. In HIL mode the ESP32 chooses the car with the same method, and the engine still asks the PC's `planner` for the stop order, because the reply holds only the elevator ID.
- **`AllocatorRegistry.get(name, building, passenger_weight_kg, settings)`** turns the method name of the run file into an object, so a new method is one new class plus one `register` call.
- **`AllocationGateway.allocate`** calls its target, checks that the returned ID exists and serves both floors, and returns it. The engine then calls `ElevatorCar.assign`.

### EDD-Generator

Covers §2.2 Request Source.

- **`CsvRequestReader.requests()`**: reads a CSV whose header is exactly `request_id,time_s,src,dst`, sorts by `time_s` (stable, so file order breaks ties), and drops and logs every row with a floor outside the building, `src = dst`, a non-numeric field or a duplicate `request_id`.
- **`RequestGenerator.requests()`**: makes the list from the run file's `generator` section with `Random(seed)`. Per request it draws the gap to the next call (Poisson process), then the call type (incoming, outgoing, inter-floor, by the profile's shares), then the floors. This is the seeding order in [08-data-formats.md](08-data-formats.md). The module function `boarding_draws(requests, seed)` draws each request's boarding duration with `Random(seed + 1)`, so every method sees the same passengers. `write_csv(path)` saves the list in the reader's format, so a generated list can be read back unchanged.

### EDD-GUI

Covers §2.8 3D View.

- **`View3D`** is an `EventListener`. `on_step(state)` stores the latest snapshot and redraws the building (one slab per floor), each car at `position` with its door state, and each waiting passenger at the source floor, coloured by the allocated car. `on_event` updates the waiting passengers (an `ASSIGN` adds one, a `PICKUP` removes one, an `ASSIGN` of a retry replaces the request it retries). `finish(message)` keeps the last picture on screen after the output is written, until the window is closed.
- It never changes the simulation. `is_open()` becomes false when the user closes the window; the engine then stops stepping, and the Run Controller still writes the output and the summary.
- `attach(engine)` registers the view as a listener. The door state (and how far the doors are open) is read from the engine's cars without changing them, because `BuildingState` holds only what the allocator's `alloc` message carries.
- The view paces the run: `on_step` waits until the wall clock reaches the step's simulated time divided by the speed factor (`--speed`), redrawing at most 30 times per second while it waits. If drawing cannot keep up, it moves on without catching up in a burst. The pace never changes the simulated times, so the output is the same with and without the view.
- Library: tkinter (Python standard library) with its own perspective projection; named with its license in `app/README.md`.

### EDD-Firmware

Covers §2.9 ESP32 Allocation Firmware.

- **`AllocationService.handle_line(line) → line`**: parses one JSON line and answers with one JSON line. `hello` stores the building parameters and the settings of `weighted`, and selects the method by name, answering `ready`. `weighted` without its settings, or with a weight that is not positive, is answered `error` `bad_message`. `alloc` builds a `BuildingState` from the message, calls `allocator.allocate`, and answers `result`. Anything else answers `error`. It keeps only the `hello` parameters between messages.
- **`weighted` on the board.** The load price $\mu$ changes with the state, so it is not sent: the board computes it from the people in the `alloc` message. The method scores every pair of positions, and the board computes 64-bit floats in software, so the port avoids repeated work in two ways: the travel times between floors and the door times are kept in small tables made at `hello`, and routes that begin with the same stops share the sums of that beginning. The additions and their order are the same as in Python, so the scores are equal bit for bit.
- The main loop reads bytes from the transport into a fixed line buffer, calls `handle_line` at each `\n`, and writes the reply. A line longer than the buffer is dropped and answered with `error` reason `too_long`.
- Language (S11): C++ with a port of `route.py`, `allocation.py` and `weighted.py`, because ADR-5 needs 64-bit floats and default MicroPython has 32-bit floats. The port computes in `double` in Python's order of operations, is built with `-ffp-contract=off` (no fused multiply-add), and reads numbers with `strtod`, so every value arrives bit for bit. It has no heap: fixed limits of 8 cars, 64 served floors and 128 stops per car; a message over a limit is answered `error` `out_of_memory`.
- Board: Waveshare ESP32-S3-Zero. Build, flash and the parity check: [firmware/README.md](../firmware/README.md).

### EDD-Link

Covers §2.6 ESP32 Link Client.

- **`LinkClient.open(method)`**: connects the transport, sends `hello` (for `weighted` with the settings of the run file), and waits for `ready` with the same method name (otherwise it stops the run).
- **`LinkClient.allocate(request, state)`**: sends `alloc` with the next message number and waits up to the run file's timeout. On timeout it logs the request (REQ-66) and resends the same line (same number), up to the run file's retry count (REQ-64), then raises a link error that stops the run (REQ-65). A reply with another message number is dropped. A `result` with an unknown elevator ID is logged and rejected (REQ-67); it counts as a failed try.
- **`Transport`** carries text lines ending in `\n`. `WifiTransport` uses one TCP socket to `esp32.address` (default `192.168.4.1:3333`, the board's own access point). `LoopbackTransport` calls a PC copy of `AllocationService` directly. `ProcessTransport` talks to the firmware's C++ core built for the PC over stdin / stdout. BLE is not built (S11 chose WiFi); a run file asking for it is refused.
- A lost connection (TCP reset) is reopened once, with a new `hello`, and the same line is resent; if reopening fails, or the link is lost again during the same request, the run stops with a link error.

### EDD-Web

Covers §2.10 Browser Simulation Engine. ES modules in `web/engine/`, without a library and without access to the page.

| Module | Port of | Content |
|--------|---------|---------|
| `config.js` | `config.py` | `Building`, `ElevatorSpec`, from an object in the class schema |
| `route.js` | `route.py` | Sweeps, insertion positions, wrong-way floors |
| `allocation.js`, `weighted.js` | `allocation.py`, `weighted.py` | The four methods, `PRESETS` |
| `engine.js` | `engine.py` | `SimulationEngine`, `ElevatorCar`, `Passenger` |
| `traffic.js` | — | `LiveTraffic` |
| `pymath.js` | — | Python's `round` and `sum` (see Algorithms and Data Structures) |
| `index.js` | — | The exports a page uses; `createAllocator(name, building, options)` takes the place of `AllocatorRegistry` |

- **`SimulationEngine.setAllocator(allocator)`**: the next request uses the new method or settings (REQ-29). Cars, planned stops and earlier allocations do not change, so a detour that is already planned is still driven after the detour switch goes off (UC-07, 3a).
- **`SimulationEngine.addRequest(request, draws)`**: works before the run and during it. `draws` are the two standard-normal values of the passenger's boarding and leaving times.
- **`LiveTraffic.until(t)`** returns the calls since the last `until`. The calls are the same whatever the step size. The returned objects are frozen, so several engines can get the same passengers (comparison in UC-07). `set` changes the rate, the profile or the lobby share from the current time on.
- Not ported: the CSV reader, the output files, the link and the experiments of S15 to S18.

### EDD-WebView

Covers §2.11 Browser City View. `web/main.js` makes the objects and runs one loop per picture: `World.advance`, `City.setHour`, then `CityScene.render`. The panel numbers are written four times per second.

- **`World.advance(wallS)`** gives every building `wallS × speed` simulated seconds and returns that amount. A gap longer than 0.1 s counts as 0.1 s, so a hidden tab does not catch up in a burst. All buildings together get 12 ms per picture; what does not fit is dropped, so an overloaded building runs slower and the page stays usable.
- **`BuildingSim.advance(simS)`** runs whole engine steps and keeps the rest for the next picture, so the picture rate changes no result. Each building has its own clock, so one building can be replaced while the others go on.
- **`BuildingSim.pose(i)`** gives position and door opening between the last two steps. Without it a car would jump, because steps (0.1 s) and pictures do not line up. The picture is at most one step late.
- **`CityScene.setBuildings(sims)`** keeps the tower of every `BuildingSim` it already shows and frees the graphics memory of the others. `focus(i)` flies to building `i`, or to the whole street for -1; dragging stops the flight.
- **`Tower`** draws the floors, cars, doors and people of one building with `InstancedMesh`, one draw call per kind of part. Waiting passengers come from the `board` lists of the stops of each car and riders from its `passengers`. A figure belongs to the first request of a retry chain, so a passenger who presses again stays the same figure. Walking is decoration; pickup and arrival times come from the engine. At most 800 people per building are drawn; the counters include everyone.
- **`Street`** draws everything else. `daylight(hour)` in `layout.js` gives the sky colours, the sun and how much night it is. The hour runs 60 times faster than the simulation. It changes the traffic only of a building set to "Full day".
- **`City`** (`web/sim/city.js`) holds what the panel chose and applies it, without page code. `setTraffic` and `setSettings` act on the running engines (REQ-29), for one building or for all (-1). `setStructure` replaces the `BuildingSim` of the changed building only.
- **`City.startCompare(index, copies)`** starts the copies at time 0 with one `SharedTraffic`, which hands every call to every copy. `World.linked` then advances all copies step by step together and drops late work for all of them alike, so their clocks stay equal. The street waits meanwhile and goes on after `stopCompare`.
- **`LiveMetrics.report()`** gives the sums behind W, mean, floor wait, ride, maximum and the passengers carried the wrong way, always without weights. Passengers who have not arrived count with their time so far. If only arrivals counted, a copy that leaves people waiting would look better than it is.
- **`OverloadDetector`** compares the mean number of people in the building over the last three periods of 100 s. The sign goes on when there are more than 10 people per car and both steps grew by more than 8 %, and off when the number falls below 80 % of its peak or below 8 people per car. It needs 5 simulated minutes, so a short rush does not raise it.
- **`settings.js`** has the limits, the full-day table and the link: `parseLink(search)` turns any address into valid settings, `makeLink(state)` writes them. The full day is a rough model of an office day, not a measured one: morning rush 7:30 to 9:30, noon 12:00 to 14:00, evening rush 16:00 to 19:00, traffic between floors in between, and a tenth of the rate at night.
- **`Panel`** (`web/ui/panel.js`) reads and writes the page elements; every text is in `web/ui/texts.js` in both languages.
- Library: three.js 0.188 (MIT License), stored in `web/vendor/three/` and loaded through an import map; nothing comes from a CDN.

## Algorithms and Data Structures

**Simulation loop (fixed time step, REQ-30).** One call of `SimulationEngine.step()`:

```text
now = clock_s
for each request r with r.time_s <= now, not yet released, in (time_s, file order):
    e = gateway.allocate(r, snapshot())          # clock does not move during this call
    passenger = Passenger(r, elevator_id = e)
    cars[e].assign(passenger); emit ASSIGN
for each car in elevator-ID order:
    events = car.advance(dt_s, now)              # move, or run the door cycle at a stop
    for each passenger refused because the car is full:
        create retry request (new ID, same src/dst, time_s = when the doors have closed, retry_of = old ID)
    emit events
notify listeners on_step(snapshot())
clock_s = now + dt_s
stop when every accepted passenger has arrived
```

**Car movement.** A car moves toward `StopList.next_stop`. Its speed follows the trapezoidal profile: it accelerates at `acceleration` up to `max_speed`, and starts braking when the distance left equals `v² / (2·acceleration)`. `ElevatorSpec.travel_time` gives the same profile in closed form, so allocators can estimate arrival times without stepping. At a stop the car runs CLOSED → OPENING → OPEN → CLOSING. OPEN lasts the sum of the boarding durations of the passengers who leave and board there (REQ-33).

**Stop list.** A car keeps its stops as one list in visiting order; each stop is (floor, direction) with the passengers who board and leave there. The list holds the three sweeps of the route model in [07-allocation-method.md](07-allocation-method.md): stops in the current direction at or beyond the next stoppable floor, then the opposite direction, then the current direction behind it, each in travel order. The car always drives to the first stop, so the car and every allocator plan with the same route (one function, `route.plan_insertion`, places a request for both). The direction rule of doc 05 holds: a car keeps its direction while stops remain ahead and boards only passengers going its way. A new stop is inserted at its place in the right sweep (insert-only, matching σ_e in doc 05), and a stop with the same floor and direction is joined, not added twice, which is how passengers to the same floor share a stop. Placing a request costs O(S) for S stops per car (S ≤ about 3N).

**JavaScript port (NFR-10).** Both languages compute with 64-bit floats, so the port gives equal results as long as every operation runs in the same order. Python differs in two functions, and `pymath.js` repeats both: `round` sends a half to the even neighbour, and `sum` of floats is compensated since Python 3.12. The insertion positions are tried in Python's order, because a tie within 1e-6 s keeps the first one. The live generator has its own random stream (Python's Mersenne Twister is not ported), so its lists differ from Python's for the same seed; parity runs therefore use exported requests and draws.

**Request queue.** The pending requests are a list sorted once by `(time_s, file order)` with a pointer to the next unreleased one; retry requests are inserted at the current time. Each step costs O(E + released requests).

**Allocation.** Summary only: the proposed method evaluates each of the E cars with `cost`, so a decision costs O(E · S). The method is specified in [07-allocation-method.md](07-allocation-method.md).

## Database Schema and Data Formats

There is no database; all data is in files. Summary (full specification: [08-data-formats.md](08-data-formats.md)):

| File | Class that reads / writes it | Content |
|------|------------------------------|---------|
| Simulation JSON (`config/simulation.json`) | `ConfigLoader.load_building` → `Building`, `ElevatorSpec` | Class contract: floors, lobby, seed, elevators with speed, acceleration, door times, capacity |
| Run file (`config/run.json`) | `ConfigLoader.load_run_config` → `RunConfig` | Mode, method, Δt, passenger weight, generator section, ESP32 timeout and retries |
| Request list CSV | `CsvRequestReader`, `RequestGenerator.write_csv` | `request_id,time_s,src,dst` |
| Output CSV | `OutputWriter` from `Event.to_row()` | `request_id,time_s,src,dst,elevator_id,event,floor` |
| Run summary JSON | `OutputWriter.close(summary)` | Seed, method, `retry_of` links, metrics |
| PC ↔ ESP32 messages | `LinkClient`, `AllocationService` | JSON lines, see Testing and Rollout Plan |

## Sequence Diagrams for Key Flows

Request → allocation → stops (PC-only mode):

```mermaid
sequenceDiagram
    participant RS as RequestSource
    participant SE as SimulationEngine
    participant GW as AllocationGateway
    participant AL as Allocator
    participant C as ElevatorCar
    participant OW as OutputWriter
    RS->>SE: requests() sorted by time_s
    loop every step Δt
        SE->>SE: release requests with time_s ≤ clock
        SE->>GW: allocate(request, snapshot())
        GW->>AL: allocate(request, state)
        AL-->>GW: elevator_id
        GW-->>SE: elevator_id (checked)
        SE->>C: assign(passenger)
        SE->>OW: on_event(ASSIGN)
        SE->>C: advance(Δt, now)
        C-->>SE: PICKUP at src, later DROPOFF at dst
        SE->>OW: on_event(PICKUP / DROPOFF)
    end
    SE->>OW: close(summary)
```

PC simulator → ESP32 → allocation back (HIL mode, with one lost reply):

```mermaid
sequenceDiagram
    participant SE as SimulationEngine
    participant GW as AllocationGateway
    participant LC as LinkClient
    participant T as Transport
    participant FW as ESP32 AllocationService
    Note over LC,FW: start of run
    LC->>T: hello n=0 (building parameters, method)
    T->>FW: line
    FW-->>LC: ready n=0 (firmware version, method)
    Note over SE,FW: each request (simulation clock paused)
    SE->>GW: allocate(request, snapshot())
    GW->>LC: allocate(request, state)
    LC->>T: alloc n=17 (request, car states)
    T--xFW: line lost
    LC->>LC: timeout, log request, try 2 of 1 + retries
    LC->>T: alloc n=17 (same line)
    T->>FW: line
    FW->>FW: allocator.allocate(request, state)
    FW-->>LC: result n=17 elevator_id=E2
    LC-->>GW: E2
    GW-->>SE: E2 (checked)
```

## Error Handling and Edge Cases

Elevator car states (one `ElevatorCar`):

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> MovingUp: next stop above
    Idle --> MovingDown: next stop below
    Idle --> DoorsOpening: stop at current floor
    MovingUp --> DoorsOpening: arrived at stop
    MovingDown --> DoorsOpening: arrived at stop
    DoorsOpening --> DoorsOpen: door opening time over
    DoorsOpen --> DoorsClosing: boarding durations over
    DoorsClosing --> MovingUp: stops remain above in this direction
    DoorsClosing --> MovingDown: stops remain below in this direction
    DoorsClosing --> Idle: stop list empty
    Idle --> [*]: run ends
```

An out-of-service state is not modelled: no requirement asks for car failures, and every car serves the whole run.

| Case | Where it is caught | Handling |
|------|-------------------|----------|
| Invalid simulation JSON or run file | `ConfigLoader` | Stop before the run; print the field's JSON path and the schema rule |
| Request with a floor outside the building, `src = dst`, bad number or duplicate ID | `CsvRequestReader` | Drop the row, log it with the reason; the run continues |
| No car serves both `src` and `dst` | `AllocationGateway` | Reject the request, log it, emit a reject event; it does not count in the metrics |
| Car full (persons or weight) when the passenger would board | `ElevatorCar.advance` | Passenger does not board; when the doors have closed, the engine creates a retry request with `retry_of`; waiting time still counts from the original call. A full car where nobody leaves does not open its doors (full-load bypass): its callers retry at once and the car goes on, so a full car cannot reopen at the same floor forever |
| Several requests at the same `time_s` | `SimulationEngine.step` | Released and allocated in file order |
| Request at the floor where a car is idle | `StopList`, car states | Car goes Idle → DoorsOpening without moving |
| No ESP32 reply within the timeout | `LinkClient` | Log, resend the same line; after the last retry stop the run with a link error |
| Reply with another message number | `LinkClient` | Drop it and keep waiting until the timeout |
| Reply with an unknown elevator ID, or an `error` message | `LinkClient` | Log the reply; count it as a failed try |
| Link drops (BLE disconnect, TCP reset) | `Transport` | Reconnect once and resend `hello`, then continue with the resend rule above |
| Line too long for the ESP32 buffer | `AllocationService` | Answer `error` with reason `too_long`; the PC stops the run (the building is too large for the board) |
| 3D window closed during the run | `View3D.is_open` | Engine stops; output and summary are still written |

## Configuration and Performance Budget

**Configuration.** All values come from the two input files; nothing is hard-coded.

| Setting | File | Used by |
|---------|------|---------|
| Floors, lobby, seed, elevators (served floors, speed, acceleration, door times, `max_persons`, `max_weight_kg`) | Simulation JSON | `Building`, `ElevatorSpec`, `RequestGenerator`, `hello` message |
| Mode (PC-only or HIL), allocation method, Δt, passenger weight | Run file | `RunController`, `SimulationEngine`, `ElevatorCar` |
| Generator profile, start / end time, rate, `lobby_share` | Run file | `RequestGenerator` |
| ESP32 transport and address, reply timeout, retry count | Run file | `LinkClient`, `Transport` |

**Budget.** The numbers are estimates for planning; the ESP32 rows also give the values measured on the board in S25, with firmware 0.2.0 ([esp32-hil-run.md](../results/evaluation/esp32-hil-run.md), [esp32-parity-board.md](../results/evaluation/esp32-parity-board.md)). The round trip was measured through a home WiFi router with the board in station mode, and in one run on the board's own access point. Sizing case: 20 floors, 4 elevators (NFR-06).

| Item | Budget | Reasoning |
|------|--------|-----------|
| `alloc` message size | ≤ 1 KB, hard limit 4 KB (ESP32 line buffer) | About 80 bytes of header and request, plus about 40 bytes per car and 3 to 4 bytes per stop; with at most 2 × 20 stops per car that is under 1 KB for 4 cars |
| Allocation decision on the PC | < 1 ms | O(E · S) with E = 4 and S ≤ 40 |
| Allocation decision on the ESP32 | < 10 ms | Same work on a 240 MHz core, plus JSON parsing of a 1 KB line. **Measured** (parse and reply included): slowest 5.31 ms for `weighted` and 2.90 ms for the three other methods, over 57,701 scenario decisions, within the budget |
| Link round trip, WiFi TCP on a local network | about 5 to 30 ms | Typical LAN latency; no requirement is set (S2 decision); the board's own access point is a single hop. **Measured:** station mode with a home router: median 12.0 to 14.2 ms, within the range; single replies up to 126.2 ms, above it. The board's access point (627 requests): median 11.1 ms, at most 21.5 ms |
| Link round trip, BLE | about 20 to 100 ms | One to a few connection intervals (7.5 to 30 ms) per direction, more if a line is split into several MTU chunks |
| Default reply timeout | longer than the worst measured round trip; set in the run file | Too short a timeout creates resends; a resend is safe because the ESP32 is stateless. The 1,000 ms of `config/run-hil.json` is about 8 times the worst measured round trip |
| ESP32 memory for one request | ≤ 32 KB, static (no heap) | Built (S25): 4 KB line buffer, 10 KB parsed message, 6 KB building parameters with their time tables, 6 KB route scratch, about 26 KB in all, sized for 8 cars × 64 floors; the board has about 300 KB of RAM (NFR-04). **Measured:** about 250 KB of heap free during the run, no reset |
| PC run time, PC-only, 3D view off | ≤ 60 s for 1,000 requests (NFR-06) | Steps = run length / Δt, each O(E); allocations are 1,000 × < 1 ms |
| Allocation decision in the browser engine (`weighted`) | ≤ 33 ms (one picture at 30 per second) | O(E · S³): every pair of positions, each scored over the route. **Measured** (Node.js 22, laptop also running other work): mean 0.8 to 1.1 ms at 20 calls per minute in the 20-floor tower (at most 11 stops per car), slowest single call 36 ms, a little above the budget. In the classmate building at overload (65 stops per car): mean 6.4 ms, slowest 46 ms |
| HIL run time | wall time ≈ PC-only time + requests × round trip | 1,000 requests × 100 ms ≈ 100 s over BLE. This is why NFR-06 is measured with the 3D view off in PC-only mode; S9 must state this in the STP. **Measured:** 627 requests in 8.8 to 12.2 s over WiFi |
| Browser city view | ≥ 30 pictures per second with 4 buildings of 20 floors and 4 cars (D-8) | About 80 draw calls, because equal parts share one call. **Measured:** 60 per second, about 3 ms of work per picture, on integrated graphics ([web/README.md](../web/README.md)) |
| 3D redraw | ≥ 20 per second (NFR-07) | The view draws from the latest snapshot in its own loop and does not wait for engine steps |

The simulation clock does not advance during a link call, so link latency changes only the wall time of a HIL run, never the waiting times.

## Alternatives Considered and Trade-offs

| Topic | Options | Choice now | Why |
|-------|---------|-----------|-----|
| Transport | BLE GATT, or WiFi TCP | WiFi TCP, the board as access point (S11) | BLE needs no network and pairs directly, but has a small MTU and higher latency. WiFi has a simpler stream and lower latency, but needs a network and credentials (never committed). The protocol is the same on both |
| Time advance | Fixed time step, or event-driven (jump to the next event) | Fixed time step | REQ-30 names a time step, and the 3D view needs regular snapshots. Event-driven would be faster for long runs; if NFR-06 is missed, the engine can skip empty steps while keeping the same results |
| ESP32 state | Stateless (state in every `alloc`), or stateful (send only changes) | Stateless | No drift between devices, and resends are safe. The cost is a bigger message, within the 1 KB budget |
| Message encoding | JSON lines, or a binary layout (struct, CBOR) | JSON lines | Readable in logs and tests, and the same parser on both sides. Binary would be about 3 to 4 times smaller; it would be needed only if BLE chunking makes the round trip too slow |
| Allocation on the ESP32 | Same code as the PC (MicroPython), or a C++ port | C++ port (S11) | Same code gives parity for free; a port is faster and uses less memory but must be tested against the PC on every request (NFR-03) |
| Simulation in the browser | JavaScript port, Python in the browser (Pyodide), or playing recorded runs | JavaScript port (S21) | Recorded runs cannot change during the run (REQ-29). Pyodide gives parity for free, but downloads several MB before the first picture and runs slower. The port is small and is checked by replaying Python runs |
| 3D drawing in the browser | three.js, plain WebGL, or a 2D canvas as in the PC view | three.js, stored in the repository (S22) | Plain WebGL needs much more code for the same picture; a 2D canvas is too slow for several transparent buildings. The cost is about 2 MB of library files. A stored copy works offline and cannot change by itself, as a CDN copy could |
| Car state for the allocator | Floor only, or position + direction + load + stops | Position, direction, load, stops | REQ-62; the cost function needs where the car will stop next, not only where it is |

## Testing and Rollout Plan

**Testing** (test cases in [09-STP-STD.md](09-STP-STD.md), S9):

- Unit tests for every class in the class diagrams, for example `StopList` order and no duplicate floors, `ElevatorSpec.travel_time` against hand-computed trapezoid times, `ElevatorCar.can_board` at the person and weight limits, `RequestGenerator` giving the same list for the same seed, `Event.to_row` header and order, and `AllocationService.handle_line` for each message type and for bad lines.
- Integration: a small building and a short hand-made request list with the expected output CSV row by row.
- Simulation system: the evaluation scenarios (up-peak, down-peak, inter-floor) for every method, with total waiting time in the comparison table.
- Browser engine: runs exported from Python are repeated in JavaScript and compared event by event (NFR-10).
- Browser city view: pace, poses, places and light are tested without a browser; the drawing and the frame rate are checked in a browser.
- Hardware in the loop: the same scenario in PC-only and HIL mode; the two output CSVs must be equal (NFR-03), with timeout and retry counts logged.

**Rollout.**

1. PC-only with the baseline method; output passes `check_docs.py`.
2. Proposed method added; comparison table produced.
3. HIL through `LoopbackTransport` (PC copy of the firmware): checks the protocol and the resend logic without a board.
4. ESP32 over the chosen transport, first with the baseline method (simple to port), then with the proposed method.
5. Lost-link test: unplug or move the board out of range during a run and check the timeout, log and stop.

**PC ↔ ESP32 message protocol.** UTF-8 JSON, one object per line, ending in `\n`; at most 4,096 bytes per line. Every message has `"type"` and `"n"` (message number, integer, 0 to 2³¹ − 1, starting at 0 with `hello` and increasing by 1 per new request; a resend keeps its number). Floors are integers as in the simulation JSON; `pos` is a float in floors; `dir` is −1 (down), 0 (idle) or 1 (up).

| Type | Direction | Fields (name: type) |
|------|-----------|---------------------|
| `hello` | PC → ESP32 | `n`: int, `proto`: int (protocol version, 3), `method`: str, `lobby`: int, `cars`: list of {`id`: str (contract car ID), `floors`: list of int, `v`: float (floors/s), `a`: float (floors/s²), `t_open`: float (s), `t_close`: float (s), `t_board`: float (s, mean boarding time per passenger), `cap`: int (capacity in persons: min of `max_persons` and `max_weight_kg` / passenger weight)}; only for `weighted`, `weighted`: {`floor_weight`: float, `cabin_weight`: float, `allow_detour`: bool, `load_price`: float (score per second of route time, per person per car)} |
| `ready` | ESP32 → PC | `n`: int, `fw`: str (firmware version), `method`: str |
| `alloc` | PC → ESP32 | `n`: int, `req`: {`id`: str, `t`: float (s), `src`: int, `dst`: int}, `cars`: list of {`id`: str, `pos`: float, `next`: int (nearest floor where the car can still stop), `dir`: int, `load`: int (persons), `stops`: list of [`floor`: int, `dir`: int, `on`: int, `off`: int] in visiting order} |
| `result` | ESP32 → PC | `n`: int, `elevator_id`: str |
| `error` | ESP32 → PC | `n`: int (−1 when the line could not be read), `reason`: str (`bad_message`, `unknown_method`, `no_hello`, `too_long`, `out_of_memory`) |

Example exchange:

```text
PC  → {"type":"hello","n":0,"proto":3,"method":"weighted","lobby":0,"cars":[{"id":"E1","floors":[0,1,2,3],"v":1.0,"a":0.5,"t_open":2.0,"t_close":2.0,"t_board":1.2,"cap":8}],"weighted":{"floor_weight":0.5,"cabin_weight":0.5,"allow_detour":true,"load_price":0.25}}
ESP → {"type":"ready","n":0,"fw":"0.2.0","method":"weighted"}
PC  → {"type":"alloc","n":1,"req":{"id":"R1","t":3.5,"src":0,"dst":3},"cars":[{"id":"E1","pos":2.0,"next":2,"dir":0,"load":0,"stops":[]}]}
ESP → {"type":"result","n":1,"elevator_id":"E1"}
```

Version 2 (S7, ADR-4 in [07-allocation-method.md](07-allocation-method.md)) added `t_board`, `cap`, `next` and the per-stop counts that the cost function needs. Car and request IDs are the contract's strings (S8 decision): no index table is needed on either side, a `result` is checked by direct lookup, and the cost is a few bytes per car. Version 3 (S25, ADR-7) added the settings of `weighted` to `hello`; the `alloc` message did not change. Any further field is added to `hello` or `alloc` and `proto` goes up by 1; the firmware answers `error` `bad_message` to a protocol version it does not know.
