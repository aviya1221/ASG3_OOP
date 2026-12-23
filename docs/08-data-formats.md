<!--
LECTURER GUIDELINES: DATA FORMATS (assignment brief, To Do 6, 7, 10; lecture 02a API docs)
(Hidden on GitHub, visible when editing.)

Assignment To Do 6: "Define a detailed list of all the simulation parameters -
this should be agreed upon through the class (make it in a JSON format)."
Assignment To Do 7: "Define a time-based request allocation list: time, src,
target. Define an auto-generator of time-based requests that takes the
simulation JSON as input."
Assignment To Do 10: "The output of the simulator should be the same format as
the time-based request list, just with an allocation, and a line for each stop
(with elevator ID)."

Required sections:
1. Simulation parameters: every JSON field with name, type, unit, range, default
   and meaning (building, elevators, kinematics, doors, capacity, traffic profile,
   random seed, ...)
2. Request list format: columns time, src, target (+ any agreed extra columns),
   units, ordering, file type
3. Request generator: inputs (the simulation JSON), the traffic model, seeding
   (same seed -> same list), output location
4. Simulator output format: request-list columns + allocation (elevator ID), plus
   one line for each stop with the elevator ID
5. Examples: a small JSON, a few request lines, the matching output lines
6. Versioning and class agreement: schema version, link to the class-agreed
   schema, what changed and when

FOR OUR PROJECT
The JSON is the shared language between the allocation algorithm and the
realistic request generator. The class-agreed JSON schema lives in schemas/;
config/*.json must validate against it. check_docs.py checks that request lists
in data/requests/*.csv start with time,src,target, that outputs in results/*.csv
start with the same columns and carry an elevator ID column, and that every
JSON file parses.
-->

# Data Formats — Ex3: Smart Elevator Allocation System

All data formats come from the class contract ([CONTRACT.md](CONTRACT.md), schema [`schemas/elevator-contract.schema.json`](../schemas/elevator-contract.schema.json)). The contract forbids extra keys and extra columns, so everything this project needs beyond it (generator settings, ESP32 link settings, the `retry_of` link, run metrics) lives in two project files with their own schema, [`schemas/run-config.schema.json`](../schemas/run-config.schema.json). Contract files stay exchangeable with every team in the class; project files are ours only.

| File | Format | Owner | Schema `$def` | Example |
|------|--------|-------|---------------|---------|
| Simulation config | JSON | class contract | `SimulationConfig` | [`config/simulation.json`](../config/simulation.json) |
| Request list | CSV | class contract | `RequestsCsvRow` | [`data/requests/example-small.csv`](../data/requests/example-small.csv) |
| Simulator output | CSV | class contract | `OutputCsvRow` | [`results/example-small.output.csv`](../results/example-small.output.csv) |
| Request / Response / ElevatorState (PC ↔ ESP32 messages) | JSON | class contract | `Request`, `Response`, `ElevatorState` | below |
| Run file | JSON | project | `RunConfig` | [`config/run.json`](../config/run.json) |
| Run summary | JSON | project | `RunSummary` | [`results/example-small.summary.json`](../results/example-small.summary.json) |
| Parity case (tests of the browser engine) | JSON | project | — (see Parity Case Files) | [`web/test/parity/`](../web/test/parity/) |

**General conventions (contract §2).** Time is seconds from the start of the run ($t = 0$), a decimal number, never wall-clock time. Floors are integers: 0 is the ground floor, negative floors are basements. Speed and acceleration are in floors per second and floors per second² (not metres). Weight is in kg. Keys are English `snake_case`. A key the schema does not define makes the file invalid.

## Simulation Parameters

The simulation config is the contract's `SimulationConfig`. It is sent once, before any request, to the allocator and to the generator. The default is [`config/simulation.json`](../config/simulation.json): 20 floors (0..19), lobby 0, 4 identical cars that serve every floor.

**`SimulationConfig` (file root)**

| Field | Type | Unit | Range | Required | Default | Meaning |
|-------|------|------|-------|----------|---------|---------|
| `seed` | integer | — | any | yes | 42 | Seed of every random value in the run (generated requests, boarding times). Same file + same seed = the same run in every simulator |
| `building` | `Building` | — | — | yes | — | Building and elevators |

**`Building`**

| Field | Type | Unit | Range | Required | Default | Meaning |
|-------|------|------|-------|----------|---------|---------|
| `name` | string | — | non-empty | yes | `"Default Office Tower"` | Building name |
| `address` | string | — | — | no | — | Information only |
| `floors` | `Floors` | floor | — | yes | `{"min": 0, "max": 19}` | All floors of the building |
| `metadata` | `BuildingMetadata` | — | — | no | see below | Hints for the allocator and the generator |
| `elevators` | array of `Elevator` | — | ≥ 1 item | yes | E1..E4 | All cars |

**`Floors`** is either a range `{"min": a, "max": b}` (every floor from `a` to `b` inclusive, `b ≥ a`) or a list `[0, 10, 11]` (only those floors; at least one, no duplicates). It describes both the building's floors and the floors each car stops at.

**`BuildingMetadata`** (all optional)

| Field | Type | Unit | Range | Default | Meaning |
|-------|------|------|-------|---------|---------|
| `building_type` | enum | — | `office`, `residential`, `hotel`, `hospital`, `mixed` | `office` | Hint about the traffic pattern |
| `lobby_floor` | integer | floor | a building floor | 0 | Main entrance. The generator's up-peak and down-peak traffic start or end here; if absent, the generator uses the lowest building floor |
| `occupants` | integer | persons | ≥ 0 | 800 | Estimated population, information only for this project |
| `timezone` | string | — | IANA name | `Asia/Jerusalem` | Display only |
| `notes` | string | — | — | — | Free text for people; never parsed |

**`Elevator`**. Motion model: constant acceleration up to the maximum speed, constant speed, then constant deceleration of the same magnitude.

| Field | Type | Unit | Range | Required | Default | Meaning |
|-------|------|------|-------|----------|---------|---------|
| `id` | string | — | non-empty, unique | yes | `E1`..`E4` | Car ID, used in every message and output row |
| `floors` | `Floors` | floor | subset of building floors | yes | `{"min": 0, "max": 19}` | Floors where the car stops |
| `initial_floor` | integer | floor | one of the car's floors | yes | 0 | Position at $t = 0$: at rest, doors closed |
| `max_weight_kg` | number | kg | > 0 | yes | 1000 | Maximum passenger load |
| `max_persons` | integer | persons | ≥ 1 | yes | 13 | Maximum passengers at once |
| `door_open_s` | number | s | ≥ 0 | yes | 2.0 | From stopping until the doors are fully open |
| `door_close_s` | number | s | ≥ 0 | yes | 2.5 | From the start of closing until the car can move |
| `max_speed_floors_per_s` | number | floors / s | > 0 | yes | 1.0 | Maximum speed |
| `acceleration_floors_per_s2` | number | floors / s² | > 0 | yes | 0.5 | Acceleration; deceleration has the same magnitude |
| `boarding_time_s` | object | s | — | yes | see below | Time for **one** passenger to board; the same value is used to leave |

**`boarding_time_s`**: a normal random variable drawn from the seed; a draw below `min` becomes `min`.

| Field | Type | Unit | Range | Required | Default | Meaning |
|-------|------|------|-------|----------|---------|---------|
| `mean` | number | s | > 0 | yes | 1.2 | Mean |
| `std` | number | s | ≥ 0 | yes | 0.3 | Standard deviation; 0 = always `mean` |
| `min` | number | s | ≥ 0, ≤ `mean` | yes | 0.3 | Lower bound |

**Rules the schema cannot check** (contract §13; the config loader checks them, REQ-40): car IDs unique; each car's floors are building floors; `initial_floor` is one of the car's floors; `max ≥ min` in every range; `boarding_time_s.min ≤ mean`; `lobby_floor` is a building floor; for every request `src ≠ dst` and at least one car stops at both; in every `Response` the car stops at both `src` and `dst`.

**Run file (project, `RunConfig`).** One run = one run file. It names the contract config and holds the settings the contract has no place for. Default: [`config/run.json`](../config/run.json).

| Field | Type | Unit | Range | Required | Default | Meaning |
|-------|------|------|-------|----------|---------|---------|
| `schema_version` | string | — | `"1.0"` | yes | `"1.0"` | Version of the project schema |
| `simulation_config` | string | path | existing file | yes | `config/simulation.json` | The contract config of this run |
| `requests_file` | string | path | existing CSV | one of the two | — | Replay this request list |
| `generator` | object | — | see below | one of the two | see below | Generate the request list instead |
| `simulation.time_step_s` | number | s | > 0 | yes | 0.1 | Simulation step $\Delta t$ |
| `simulation.passenger_weight_kg` | number | kg | > 0 | yes | 75 | Assumed weight of one passenger, compared against `max_weight_kg` (the contract gives passengers no weight) |
| `allocator.method` | string | — | a method name from [07-allocation-method.md](07-allocation-method.md) | yes | `weighted` | Allocation method of this run: `nearest_car`, `eta`, `best_insertion` or `weighted` (`weighted` runs on the PC only: with `esp32.enabled: true` the file is rejected) |
| `allocator.floor_weight` | number | — | 0.1 to 1 | no | 0.5 | $P_{floor}$: weight of one second of waiting at the floor (REQ-26) |
| `allocator.cabin_weight` | number | — | 0.1 to 1 | no | 0.5 | $P_{cabin}$: weight of one second in the car (REQ-26). Only the ratio of the two weights matters |
| `allocator.allow_detour` | boolean | — | — | no | true | Detour switch (REQ-27). `false`: the direction rule applies and no passenger is carried away from the target floor |
| `allocator.load_price` | number | cars / person | ≥ 0 | no | 0.25 | Price of a car's route time: $\mu$ = `load_price` × people in the system / cars ([07-allocation-method.md](07-allocation-method.md), `weighted`) |
| `esp32.enabled` | boolean | — | — | yes | `false` | Run the allocation on the ESP32 (hardware in the loop) |
| `esp32.transport` | enum | — | `wifi`, `ble`, `loopback` | yes | `wifi` | Link to the ESP32. `wifi` is built (S11); `ble` is refused; `loopback` runs the PC copy of the firmware (tests, no board) |
| `esp32.address` | string | — | `host:port` | no | `192.168.4.1:3333` | WiFi address of the board (its own access point by default, [firmware/README.md](../firmware/README.md)) |
| `esp32.timeout_ms` | integer | ms | ≥ 1 | yes | 1000 | Wait for a `Response` before retrying (REQ-64) |
| `esp32.max_retries` | integer | — | ≥ 0 | yes | 3 | Resends before the run stops with an error (REQ-65) |
| `output_dir` | string | path | — | yes | `results` | Where the output CSV and the run summary are written |

## Request List Format

The brief's request list "time, src, target" is the contract's `requests.csv`. Each row is one `Request`: one passenger who, at `time_s`, stands at floor `src` and enters target floor `dst` (destination dispatch).

| Column | Brief name | Type | Unit | Meaning |
|--------|-----------|------|------|---------|
| `request_id` | — | string | — | Unique in the run, `R1`, `R2`, ... |
| `time_s` | time | decimal ≥ 0 | s from $t = 0$ | Call time |
| `src` | src | integer | floor | Floor where the passenger waits |
| `dst` | target | integer | floor | Floor the passenger wants; `dst ≠ src` |

- File type: CSV, UTF-8, separator `,`, decimal point `.`, written with 2 decimals.
- Header exactly `request_id,time_s,src,dst` (checked by `check_docs.py`).
- Rows sorted by `time_s` ascending; equal times by `request_id` (the order the allocator receives them, REQ-14).
- Location: `data/requests/<scenario>.csv`.

**Full car.** If the allocated car arrives full, the passenger presses again: the simulator adds a new request with a new `request_id` (the first request's ID plus `.k` for the k-th retry, e.g. `R5.1`), the same `src` and `dst`, and the time at which the full car's doors have closed (or, if the full car passes without opening because nobody leaves, the time it passes). The retry draws no new boarding times: it is the same passenger. The contract has no column for the link, so the simulator keeps it internally and writes it to the run summary as `retry_of` (see Simulator Output Format). The allocator sees an ordinary request.

## Request Generator

**Input.** A run file with a `generator` section; it names the contract config (REQ-42). The generator uses the building floors, `metadata.lobby_floor`, each car's floors and `seed`.

**Traffic model.**

| `generator` field | Type | Unit | Range | Meaning |
|-------------------|------|------|-------|---------|
| `start_s` | number | s | ≥ 0 | First possible call time (REQ-47) |
| `end_s` | number | s | > `start_s` | Calls are generated in $[\text{start\_s}, \text{end\_s})$ (REQ-47) |
| `arrivals_per_minute` | number | 1 / min | > 0 | Mean call rate $\lambda$ |
| `profile` | enum | — | see below | Where calls come from and go to |
| `lobby_share` | number | — | 0..1 | Up-peak: share of calls from the lobby (REQ-44); down-peak: share of calls to the lobby (REQ-45) |

**Call types.** Every call is one of three types ($L$ = lobby, $F$ = building floors):

- **incoming:** `src` $= L$, `dst` uniform on $F \setminus \{L\}$;
- **outgoing:** `src` uniform on $F \setminus \{L\}$, `dst` $= L$;
- **inter-floor:** `src` uniform on $F \setminus \{L\}$, `dst` uniform on $F \setminus \{L, \text{src}\}$.

**Profiles.** A profile is the probability of each call type. Let $s$ = `lobby_share`.

| `profile` | Incoming | Outgoing | Inter-floor | Use |
|-----------|----------|----------|-------------|-----|
| `up_peak` | $s$ | $\frac{2}{3}(1-s)$ | $\frac{1}{3}(1-s)$ | Morning arrival (D-3 scenario, REQ-44) |
| `down_peak` | $\frac{2}{3}(1-s)$ | $s$ | $\frac{1}{3}(1-s)$ | Evening departure (D-3 scenario, REQ-45) |
| `inter_floor` | 0 | 0 | 1 (`src` uniform on $F$, `dst` uniform on $F \setminus \{\text{src}\}$) | Traffic that does not use the lobby (D-3 scenario, REQ-46) |
| `mixed` | 0.45 | 0.45 | 0.10 | Lunchtime two-way traffic, default |

- A drawn pair that no car serves at both ends is drawn again (contract rule 6).
- **Arrival times:** a Poisson process starting at `start_s`. Gaps between calls are exponential with mean $60 / \lambda$ s.

**Where the defaults come from.** Defaults ([`config/run.json`](../config/run.json)): `start_s` 0, `end_s` 3600, `mixed`, 10 calls per minute, `lobby_share` 0.85.

| Value | Source or reason |
|-------|------------------|
| `lobby_share` 0.85, rest split 2:1 counterflow : inter-floor | ISO 8100-32 gives 85 % incoming, 10 % outgoing, 5 % inter-floor as the realistic morning up-peak [1][2]; Siikonen's measurements in modern office buildings give the same mix [3]. |
| `down_peak` = mirror of `up_peak` | ISO 8100-32 has no down-peak template [1]; we use the mirror of the up-peak mix, so 85 % outgoing, 10 % incoming, 5 % inter-floor. |
| `mixed` = 45 / 45 / 10 | ISO 8100-32's typical lunchtime mix for office buildings [1]. Lunch is the busiest two-way period [3], so it is a fair single default. |
| `inter_floor` = 100 % inter-floor, lobby included | No standard template. It is a stress case that one of the three D-3 scenarios asks for: no call depends on the lobby. |
| Poisson arrivals | Measured morning arrivals in office buildings follow a Poisson process [4]. Later work finds small groups arriving together [5]; we ignore groups, so peaks are a little smoother than real ones. |
| 10 calls per minute | That is 50 calls in 5 minutes. Office lifts are sized for 12 % of the building population in the busiest 5 minutes [6][7], so 10 calls per minute matches the peak of a building with about 420 people. For another building, set $\lambda = 0.12 \cdot N / 5$ for $N$ people. |
| `start_s` 0, `end_s` 3600 | One hour of one profile per run (user decision, S6): long enough for the queue to reach a steady state, short enough for NFR-06. |

Sources:
1. ISO 8100-32:2020, *Lifts for the transportation of persons and goods, Part 32: Planning and selection of passenger lifts*, traffic mix templates. Sample: <https://cdn.standards.iteh.ai/samples/73084/bb5d9bc3552a47268448653453d3520a/ISO-8100-32-2020.pdf>
2. ISO/CD 8100-32 (2017 draft), section on traffic mixes. <https://static1.squarespace.com/static/5b75e04bec4eb76818b863ff/t/5ba3ab280e2e7299a6fb55ce/1537452841896/ISO_CD_8100-32_-_Planning_and_selection_of_passenger_lifts_to_be_install....pdf>
3. "Lift Passenger Demand in Office Buildings", *Elevator World* (reports M. Siikonen's measured traffic pattern). <https://elevatorworld.com/?p=41334>
4. M.-L. Siikonen, "Planning and Control Models for Elevators in High-Rise Buildings", Helsinki University of Technology, 1997. <https://sal.aalto.fi/publications/pdf-files/rsii97b.pdf>
5. "Passenger Batch Arrivals at Elevator Lobbies", *Elevator World*. <https://elevatorworld.com/article/passenger-batch-arrivals-at-elevator-lobbies/>
6. "Lifts for office buildings", Designing Buildings Wiki (BCO and CIBSE Guide D criteria). <https://www.designingbuildings.co.uk/wiki/Lifts%20for%20office%20buildings>
7. University of Hong Kong, "Introduction to lift traffic analysis" (CIBSE Guide D arrival rates). <https://www.eee.hku.hk/~work6000/LDb%20intro%20to%20lift%20traffic%20analysis.pdf>

**Seeding.** The generator uses its own random stream, `random.Random(seed)`, in this order for each call: gap, then call type, then floors. Same run file + same `seed` = byte-identical CSV (REQ-43, tested in S9). The simulator draws boarding times from a separate stream, `random.Random(seed + 1)`: two standard-normal values per request in `request_id` order (board, leave), so every allocation method sees the same passenger times and runs are comparable. The time is $\max(\text{min}, \text{mean}_e + \text{std}_e \cdot z)$ for the car $e$ that serves the request.

**Live generator of the browser.** `LiveTraffic` (`web/engine/traffic.js`) uses the same call types, profiles and Poisson arrivals, but makes the calls while the run goes on, so `arrivals_per_minute`, `profile` and `lobby_share` can change at any moment. It has its own seeded random stream: the same seed gives the same calls again in the browser, but not the list that Python makes. Its call times are not rounded.

**Output.** `data/requests/<run-file-name>.csv`, in the request list format above, sorted by call time (REQ-48).

## Simulator Output Format

The brief asks for "the same format as the time-based request list, just with an allocation, and a line for each stop (with elevator ID)". The contract's `output.csv` does this with the request-list columns plus three:

| Column | Type | Meaning |
|--------|------|---------|
| `request_id`, `src`, `dst` | as in the request list | Copied from the request |
| `time_s` | decimal ≥ 0, s | Time of **this event** (not the call time, except on `ASSIGN`) |
| `elevator_id` | string | The allocated car (the allocation) |
| `event` | `ASSIGN`, `PICKUP`, `DROPOFF` | What happened |
| `floor` | integer | Floor of the event |

| `event` | `time_s` | `floor` | Meaning |
|---------|----------|---------|---------|
| `ASSIGN` | call time | `src` | The allocator chose the car |
| `PICKUP` | doors fully open at `src` | `src` | The passenger boards |
| `DROPOFF` | doors fully open at `dst` | `dst` | The passenger leaves |

- Three rows per request; one row per passenger per event, never lists inside a cell.
- **A stop** is the set of `PICKUP`/`DROPOFF` rows with the same `elevator_id`, `floor` and `time_s`; this is the brief's "line for each stop with elevator ID".
- Header exactly `request_id,time_s,src,dst,elevator_id,event,floor` (checked by `check_docs.py`); same CSV rules as the request list.
- Rows sorted by `time_s`, then `ASSIGN` < `PICKUP` < `DROPOFF`, then `request_id`.
- A request that was retried has an `ASSIGN` row (and possibly no `PICKUP`/`DROPOFF`); its retry has its own three rows.
- Location: `results/<run-file-name>.output.csv`.

**Metrics from the file** (contract §12): wait = `PICKUP − ASSIGN`, ride = `DROPOFF − PICKUP`, total = `DROPOFF − ASSIGN`. The objective $W$ of [05-optimization-problem.md](05-optimization-problem.md) sums the total per passenger, from the `ASSIGN` of the original request to the `DROPOFF` of its last retry.

**Run summary (project, `RunSummary`).** Written next to the output as `results/<run-file-name>.summary.json`.

| Field | Type | Unit | Meaning |
|-------|------|------|---------|
| `schema_version` | string | — | `"1.0"` |
| `run_config` | string | path | The run file |
| `seed` | integer | — | Seed of the contract config |
| `allocator` | string | — | `allocator.method` |
| `requests` | integer | — | Rows of the request list, retries included |
| `passengers` | integer | — | Requests that are not retries |
| `retries` | array of `{request_id, retry_of}` | — | Each retry and the request it repeats (REQ-18) |
| `metrics.total_s` | number | s | $W$ |
| `metrics.mean_total_s`, `max_total_s`, `p95_total_s` | number | s | Mean, maximum and 95th percentile (nearest rank) of the per-passenger total |
| `metrics.mean_wait_s`, `mean_ride_s` | number | s | Mean floor wait and mean ride |

**PC ↔ ESP32 messages** (contract §8–10), one JSON object per message:

| Message | Direction | Fields |
|---------|-----------|--------|
| `ElevatorState` | PC → ESP32, one per car before each request (REQ-62) | `elevator_id`, `time_s`, `floor` (last floor passed), `queue` (stop floors, next first; empty = idle), optional `persons`, `load_kg` |
| `Request` | PC → ESP32 | `request_id`, `time_s`, `src`, `dst` |
| `Response` | ESP32 → PC | `request_id`, `elevator_id` (final, REQ-21) |

The framing of these messages on WiFi or BLE is part of the interface design in [06-design.md](06-design.md).

### Parity Case Files

One file per run in `web/test/parity/`. It holds all inputs of a Python run and its events, so the JavaScript engine can repeat the run (NFR-10). `python -m app.elevator_sim.export_web` writes the files; they are never edited by hand, and a test fails when they no longer match the Python simulator.

| Field | Type | Meaning |
|-------|------|---------|
| `format` | integer | Version of this format, 1 |
| `name` | string | File name without `.json` |
| `simulation_config` | object | The building, in the class schema (`SimulationConfig`), with the changes of the case (seed, `max_persons`) |
| `time_step_s`, `passenger_weight_kg` | number | As in the run file |
| `method` | string | `nearest_car`, `eta`, `best_insertion` or `weighted` |
| `settings` | object or null | For `weighted`: `preset` (`balanced`, `clear_lobby`, `smooth_ride`, `classic`) and its `floor_weight`, `cabin_weight`, `allow_detour`, `load_price`; null for the other methods |
| `change` | object or null | `time_s` and `settings`: the settings from that time on (REQ-29); null = no change |
| `requests` | list | `[request_id, time_s, src, dst, z_board, z_leave]`; the last two are the passenger's standard-normal draws |
| `events` | list | `[time_s, event, request_id, elevator_id, floor]` in the order the engine emits them |
| `retries` | list | `[request_id, retry_of]` |

Times are written with all their digits, not with the 2 decimals of the CSV files, because they are compared within 1e-6 s.

## Examples

A small building, [`config/example-small.json`](../config/example-small.json): floors 0..9, car E1 at floor 0 and E2 at floor 9, speed 1 floor/s, acceleration 0.5 floors/s², doors 2 s open and 2 s close, boarding exactly 1 s (`std` 0, so the example is exact).

```json
{
  "seed": 7,
  "building": {
    "name": "Example Small Building",
    "floors": { "min": 0, "max": 9 },
    "metadata": { "building_type": "office", "lobby_floor": 0 },
    "elevators": [
      { "id": "E1", "floors": { "min": 0, "max": 9 }, "initial_floor": 0,
        "max_weight_kg": 630, "max_persons": 8, "door_open_s": 2.0, "door_close_s": 2.0,
        "max_speed_floors_per_s": 1.0, "acceleration_floors_per_s2": 0.5,
        "boarding_time_s": { "mean": 1.0, "std": 0.0, "min": 0.5 } },
      { "id": "E2", "floors": { "min": 0, "max": 9 }, "initial_floor": 9,
        "max_weight_kg": 630, "max_persons": 8, "door_open_s": 2.0, "door_close_s": 2.0,
        "max_speed_floors_per_s": 1.0, "acceleration_floors_per_s2": 0.5,
        "boarding_time_s": { "mean": 1.0, "std": 0.0, "min": 0.5 } }
    ]
  }
}
```

Request list, [`data/requests/example-small.csv`](../data/requests/example-small.csv):

```csv
request_id,time_s,src,dst
R1,0.00,0,5
R2,1.00,0,3
R3,4.00,9,1
```

Output, [`results/example-small.output.csv`](../results/example-small.output.csv), with travel time $\tau(D) = D + 2$ s for $D \ge 2$ floors (the car reaches full speed):

```csv
request_id,time_s,src,dst,elevator_id,event,floor
R1,0.00,0,5,E1,ASSIGN,0
R2,1.00,0,3,E1,ASSIGN,0
R1,2.00,0,5,E1,PICKUP,0
R2,2.00,0,3,E1,PICKUP,0
R3,4.00,9,1,E2,ASSIGN,9
R3,6.00,9,1,E2,PICKUP,9
R2,13.00,0,3,E1,DROPOFF,3
R3,21.00,9,1,E2,DROPOFF,1
R1,22.00,0,5,E1,DROPOFF,5
```

How the times come out: E1 opens at floor 0 (doors open at 2.00, one stop for R1 and R2), boards R1 and R2 (1 s each, until 4.00), closes (6.00), travels 3 floors (5 s, 11.00), opens at floor 3 (13.00, R2 leaves), lets R2 out and closes (16.00), travels 2 floors (4 s, 20.00), opens at floor 5 (22.00). E2 opens at floor 9 at 6.00, boards R3, closes (9.00), travels 8 floors (10 s, 19.00), opens at floor 1 (21.00). Totals: R1 22 s, R2 12 s, R3 17 s, so $W = 51$ s.

Matching run summary, [`results/example-small.summary.json`](../results/example-small.summary.json):

```json
{
  "schema_version": "1.0",
  "run_config": "config/run-example-small.json",
  "seed": 7,
  "allocator": "nearest_car",
  "requests": 3,
  "passengers": 3,
  "retries": [],
  "metrics": { "total_s": 51.0, "mean_total_s": 17.0, "max_total_s": 22.0,
               "p95_total_s": 22.0, "mean_wait_s": 1.67, "mean_ride_s": 15.33 }
}
```

## Versioning and Class Agreement

| Part | Source | Version | Notes |
|------|--------|---------|-------|
| Class contract | [CONTRACT.md](CONTRACT.md) (Hebrew, as agreed in class) | as received 2026-12-09 | The contract has no version field. [`schemas/elevator-contract.schema.json`](../schemas/elevator-contract.schema.json) is its JSON Schema (draft 2020-12), copied unchanged. We never edit it; a new class version replaces both files in one commit |
| Project files | [`schemas/run-config.schema.json`](../schemas/run-config.schema.json) | `schema_version` `"1.0"` | Run file and run summary; changes bump `schema_version` |

**Changes caused by adopting the contract (2026-12-09)**

| Before (S1–S3) | After (contract) |
|----------------|------------------|
| Request list `time, src, target` | `request_id,time_s,src,dst` |
| Output "one line per stop" | Three event rows per request; a stop = rows with the same car, floor and time |
| `retry_of` field in the request list / output | Only in the run summary (the contract forbids extra columns) |
| ESP32 timeout and retry count (REQ-64/65) planned as simulation JSON fields | In the run file |
| Speeds in m/s, floor height | Floors/s, floors/s²; no floor height |
| Traffic shares and start/end times in the simulation JSON (REQ-44, 45, 47) | In the run file's `generator` section |
| Fixed door time per stop | `door_open_s` + `door_close_s` per stop, plus a random boarding time per passenger |
| All cars serve all floors | Each car has its own `floors` |

**Checks.** `check_docs.py` checks the exact CSV headers of `data/requests/` and `results/`, that every JSON file parses, and validates `config/*.json` against the contract schema (files with `building`) or the project schema (files with `simulation_config`).
