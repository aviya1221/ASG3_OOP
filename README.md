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

## Problem Statement

A building has several floors and a set of elevators. Passengers use destination dispatch: when they call an elevator they also enter the floor they want to reach (keypad, keycard or app), so the system knows every trip in advance and can group passengers going to the same or adjacent floors into one car.

Calls arrive over time, and the system must choose an elevator for each call as soon as it arrives, without knowing future calls (online allocation). An allocation is final. The goal is to minimize the overall waiting time: for each passenger, the time from the call until reaching the destination floor, summed over all passengers.

The formal definition (inputs, decision variables, objective formula, constraints) is in [docs/05-optimization-problem.md](docs/05-optimization-problem.md).

## Scope

**In scope**

- Simulation parameters in a JSON file that follows the class-agreed schema.
- A time-based request list (`time, src, target`, written `request_id,time_s,src,dst` in the class contract) and a generator that builds one from the run file and the simulation JSON, including up-peak, down-peak and inter-floor traffic.
- A building simulator with several elevators that runs a request list and tests the allocation methods on total waiting time.
- A baseline and a proposed allocation method.
- Simulator output in the request-list format plus `elevator_id,event,floor` (a stop is the rows with the same elevator, floor and time), and a 3D GUI that shows the allocation.
- The allocation method on an ESP32 that receives each source-destination request from the PC simulator over BLE or WiFi.
- Testing strategy, automated tests, a demo and a conclusion.

**Out of scope**: physical sensors, a real elevator (motors, doors, safety), a real passenger keypad or app, reassigning a request after allocation, and machine-learning traffic prediction.

The formal scope, deliverables, milestones and risks are in [docs/02-SoW.md](docs/02-SoW.md).

## Quick Start

_TODO: install and run the simulator with one sample request list._

## Usage Example

_TODO: generate requests from `config/simulation.json`, run the simulation, read the output._

## Configuration and Environment

_TODO: Python version, `config/simulation.json` parameters (see [docs/08-data-formats.md](docs/08-data-formats.md)), ESP32 toolchain._

## Running the Tests

_TODO: the test command and what it covers (see [docs/09-STP-STD.md](docs/09-STP-STD.md))._

## Repository Structure

_TODO: fill in as folders get content._

```
docs/        lecturer document chain (SoW, SRS, use cases, problem, design, allocation, formats, tests, conclusion)
app/         PC side: request generator, simulator, allocation methods, GUI
firmware/    ESP32 allocation firmware and the BLE/WiFi link
config/      simulation parameter files (JSON)
schemas/     class-agreed JSON schemas
data/        generated request lists
results/     simulator outputs and benchmark summaries
```

## How to Contribute

_TODO: small atomic commits, one TODO.md item per commit, `check_docs.py` = 0 errors before every commit._

## License and Contact

_TODO._
