<!--
LECTURER GUIDELINES: README (lecture 02a, slides 3, 20)
(Hidden on GitHub, visible when editing.)

"README: the front door of the repository."
Answers: How do I install, run, contribute?
Written by: maintainers. Read by: new developers, users.
When: from the first commit.
Cheat sheet: how to install, run and contribute in minutes.

What goes in a README:
1. What it is, in one sentence
2. Quick start: install and run
3. Usage example
4. Configuration and environment
5. How to run the tests
6. Project structure
7. How to contribute
8. License and contact

FOR OUR PROJECT (Ex3: End-to-End design of a smart elevator system)
Assignment To Do 1: "Construct a repo."
Problem statement (brief): given a multi-story building with a set of smart
elevators, allocate an elevator upon a call in real time (online) so that the
overall waiting time (from calling an elevator until reaching the destination)
is minimized. Destination dispatch: passengers enter the target floor in advance.
The system covers simulator, optimization, and hardware (ESP32 + BLE/WiFi).
The formal scope lives in docs/02-SoW.md; the formal problem in
docs/05-optimization-problem.md. Sections 3-7 are updated as the code grows.
-->

# Ex3: Smart Elevator Allocation System

An end-to-end system that assigns an elevator to every destination-dispatch call in a multi-story building, simulated on a PC and running on an ESP32, with the goal of minimizing the total passenger waiting time.

[![One day in the simulator, from morning to night: coloured elevators carry passengers in four transparent buildings](docs/images/simulator-day.webp)](https://aviya1221.github.io/ASG3_OOP/)

**[▶ Open the simulator in your browser](https://aviya1221.github.io/ASG3_OOP/)**: nothing to install. Change the buildings, the traffic and the way the elevators choose while it runs. The [user guide](web/README.md#user-guide) explains every control.

Or start from a ready scene:

| Morning rush | Two settings compared, at sunset | Overload at night |
|:---:|:---:|:---:|
| [![Three buildings in the morning, with people going up from the lobby](docs/images/morning-rush.jpg)](https://aviya1221.github.io/ASG3_OOP/?b=12_4_morning_24_0.5_0.5_1&b=9_2_morning_9_0.5_0.5_1&b=14_4_morning_24_0.5_0.5_1&speed=8&hour=7) | [![Two copies of one building, A and B, side by side at sunset](docs/images/compare-evening.jpg)](https://aviya1221.github.io/ASG3_OOP/?b=10_3_evening_20_0.5_0.5_1&compare=0&c=0.5_0.5_1&c=0.6_1_0&speed=8&hour=17) | [![A building at night with queues on every floor](docs/images/overload-night.jpg)](https://aviya1221.github.io/ASG3_OOP/?b=10_2_noon_40_0.5_0.5_1&speed=16&hour=20) |
| [Open](https://aviya1221.github.io/ASG3_OOP/?b=12_4_morning_24_0.5_0.5_1&b=9_2_morning_9_0.5_0.5_1&b=14_4_morning_24_0.5_0.5_1&speed=8&hour=7): most people go up from the lobby | [Open](https://aviya1221.github.io/ASG3_OOP/?b=10_3_evening_20_0.5_0.5_1&compare=0&c=0.5_0.5_1&c=0.6_1_0&speed=8&hour=17): Balanced against Smooth ride, with the same passengers | [Open](https://aviya1221.github.io/ASG3_OOP/?b=10_2_noon_40_0.5_0.5_1&speed=16&hour=20): 40 calls per minute are too many for 2 elevators |

## Problem Statement

A building has several floors and a set of elevators. Passengers use destination dispatch: when they call an elevator they also enter the floor they want to reach (keypad, keycard or app), so the system knows every trip in advance and can group passengers going to the same or adjacent floors into one car.

Calls arrive over time, and the system must choose an elevator for each call as soon as it arrives, without knowing future calls (online allocation). An allocation is final. The goal is to minimize the overall waiting time: for each passenger, the time from the call until reaching the destination floor, summed over all passengers. This total counts every second the same, also when a passenger already in the car rides a little longer so that others arrive sooner.

The formal definition (inputs, decision variables, objective formula, constraints) is in [docs/05-optimization-problem.md](docs/05-optimization-problem.md).

## Scope

**In scope**

- Simulation parameters in a JSON file that follows the class-agreed schema.
- A time-based request list (`time, src, target`, written `request_id,time_s,src,dst` in the class contract) and a generator that builds one from the run file and the simulation JSON, including up-peak, down-peak and inter-floor traffic.
- A building simulator with several elevators that runs a request list and tests the allocation methods on total waiting time.
- A baseline and a proposed allocation method.
- Simulator output in the request-list format plus `elevator_id,event,floor` (a stop is the rows with the same elevator, floor and time), and a 3D GUI that shows the allocation.
- The allocation method on an ESP32 that receives each source-destination request from the PC simulator over BLE or WiFi.
- Operating settings for the allocation: how much the floor wait and the time in the car count, and whether a car may take a passenger on a short detour.
- A 3D simulator in the browser with live controls, opened from a link.
- Testing strategy, automated tests, a demo and a conclusion.

**Out of scope**: physical sensors, a real elevator (motors, doors, safety), a real passenger keypad or app, reassigning a request after allocation, and machine-learning traffic prediction.

The formal scope, deliverables, milestones and risks are in [docs/02-SoW.md](docs/02-SoW.md).

## Quick Start

You need [Python 3.13](https://www.python.org/downloads/) and Git. On Windows:

```bash
git clone https://github.com/aviya1221/ASG3_OOP.git
cd ASG3_OOP
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m app.elevator_sim config/run.json
```

The last command simulates one hour of mixed traffic in a building with 20 floors and 4 elevators. It takes a few seconds and prints:

```
weighted: 627 passengers, 0 retries, W = 22547.47 s, mean 35.96 s (wait 13.25, ride 22.71), max 105.23 s
wrote results\run.output.csv and results\run.summary.json
```

`W` is the total waiting time over all passengers, from the call to the destination floor. Add `--view` to watch the same run in 3D:

```bash
.venv/Scripts/python -m app.elevator_sim config/run.json --view --speed 60
```

On macOS and Linux, use `python3.13` instead of `py -3.13` and `.venv/bin/python` instead of `.venv/Scripts/python`. The project was only tested on Windows 11.

## Usage Example

**Run a small request list.** `data/requests/example-small.csv` holds three requests:

```
request_id,time_s,src,dst
R1,0.00,0,5
R2,1.00,0,3
R3,4.00,9,1
```

```bash
.venv/Scripts/python -m app.elevator_sim config/run-example-small.json --name example-small
```

The output, `results/example-small.output.csv`, has one `ASSIGN` row per request with the chosen elevator, then a row for each pickup and drop-off. These are the rows of request `R1`: elevator `E1` is assigned at 0 s, picks the passenger up on floor 0 at 2 s and reaches floor 5 at 22 s, so the waiting time is 22 s.

```
request_id,time_s,src,dst,elevator_id,event,floor
R1,0.00,0,5,E1,ASSIGN,0
R1,2.00,0,5,E1,PICKUP,0
R1,22.00,0,5,E1,DROPOFF,5
```

**Compare allocation methods.** `--method` runs the same requests with another method (`best_insertion`, `nearest_car` or `eta`; the default is `weighted`):

```bash
.venv/Scripts/python -m app.elevator_sim config/run.json --method nearest_car --name mixed-nearest
```

**Generate your own traffic.** Copy `config/run.json` to `config/local/my-run.json`, change `profile` (`up_peak`, `down_peak`, `inter_floor` or `mixed`) or `arrivals_per_minute`, and run it. The generated request list is written to `data/requests/my-run.csv`.

```bash
.venv/Scripts/python -m app.elevator_sim config/local/my-run.json
```

The measured comparison of the four methods is in [docs/11-conclusion.md](docs/11-conclusion.md).

## Configuration and Environment

| What | Where |
|------|-------|
| Building and elevators: floors, capacity, speed, door times, random seed | `config/simulation.json`, in the format agreed by the class |
| One run: traffic, allocation method, time step, ESP32 link | a run file such as `config/run.json` |
| Your own run files (ignored by Git) | `config/local/` |

Every field is described in [docs/08-data-formats.md](docs/08-data-formats.md). The simulator checks both files against the schemas in `schemas/` before it starts.

- **PC:** Python 3.13 and one package, `jsonschema`. The 3D view uses `tkinter`, which is included in the Python installer for Windows.
- **ESP32 (optional):** a Waveshare ESP32-S3-Zero and [PlatformIO](https://platformio.org/). The PC and the board talk over WiFi. To flash the board and run the allocation on it, follow [firmware/README.md](firmware/README.md). WiFi passwords go in `firmware/include/secrets.h`, which Git ignores.

## Running the Tests

```bash
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest
```

On a fresh clone, expect 195 passed and 20 skipped, in about 2 to 4 minutes. The skipped tests need something a clone does not have:

- 15 need the firmware's allocation code built for the PC ([how to build it](firmware/README.md#check-the-port-on-the-pc-no-board)).
- 3 need the ESP32 board.
- 2 need a person to watch the 3D window.

Without [Node.js](https://nodejs.org/) 22 or newer, one more test is skipped: the one that compares the browser engine with Python.

The tests cover every class and every requirement; the test plan is in [docs/09-STP-STD.md](docs/09-STP-STD.md).

## Repository Structure

```
app/         PC side: request generator, simulator, allocation methods, 3D view
firmware/    ESP32 allocation firmware and the WiFi link
web/         browser simulator: 3D city page, the simulation engine in JavaScript and its tests; see web/README.md
config/      simulation parameters and run files (JSON)
schemas/     JSON schemas for the files in config/
data/        request lists (CSV)
results/     simulator outputs and the evaluation reports
tests/       unit, integration and system tests
docs/        project documents, from the scope of work to the conclusion
.claude/     document check, commit check and session roadmap
```

Start with [docs/README.md](docs/README.md) for the documents and [app/README.md](app/README.md) for the code.

## How to Contribute

1. Pick an open item in [TODO.md](TODO.md).
2. Make one small change. If it changes behaviour, update its tests and documents in the same commit.
3. Run the tests and the document check; both must finish without errors:

   ```bash
   .venv/Scripts/python -m pytest
   .venv/Scripts/python .claude/skills/lecturer-doc-check/scripts/check_docs.py
   ```

4. Commit with a short message that names the To Do item or requirement, for example `feat(generator): add seeded request lists (REQ-41, To Do 7)`.

## License and Contact

This is a course project (Introduction to Software Engineering, assignment 3). No open-source license has been chosen, so please ask before reusing the code. The only third-party code in the repository is three.js (MIT License) in `web/vendor/three/`; the licenses of all libraries are listed in [app/README.md](app/README.md), [firmware/README.md](firmware/README.md) and [web/README.md](web/README.md).

Contact: Aviya Cohen, [@aviya1221](https://github.com/aviya1221) on GitHub, or open an issue in this repository.
