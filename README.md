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

_TODO: one sentence that says what the system is._

## Problem Statement

_TODO: the elevator allocation problem in plain words (destination dispatch, online allocation, minimize total waiting time). Link to [docs/05-optimization-problem.md](docs/05-optimization-problem.md)._

## Scope

_TODO: short summary of what is in and out of scope (simulator, allocation method, request generator, GUI, ESP32 + BLE/WiFi). Formal version in [docs/02-SoW.md](docs/02-SoW.md)._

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
