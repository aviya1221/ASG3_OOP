<!--
LECTURER GUIDELINES: CLOSING THE PROJECT (lecture 03a, slides 2, 17)
(Hidden on GitHub, visible when editing.)

Assignment To Do 12: "Conclude the assignment; write down a short description
of the results." Keep it short.

Closing is the last of the five process groups (slide 2):
"Closing: accept, hand over, learn."

Closing the project (slide 17):
- Acceptance: client or advisor signs off against release criteria
- Handover: repository, README, documents, deployment notes
- Retrospective: what to keep, stop and start
- Final report: plan versus actual (scope, time, effort)

FOR OUR PROJECT (Ex3: End-to-End design of a smart elevator system)
Summarize the quantitative results (total / mean / max waiting time of the
allocation method versus the baseline per scenario, ESP32 decision time and link
latency, PC vs. hardware-in-the-loop agreement), compare Plan (docs/02-SoW.md
deliverables D-1..D-7) vs. Actual, and give a concise retrospective.
-->

# Conclusion — Ex3: Smart Elevator Allocation System

## Results Summary

The proposed allocation method, `weighted` with equal weights, had a lower total waiting time than both baselines (`nearest_car` and `eta`) in all 8 traffic conditions we tested. It extends our first method, `best_insertion`, and lowers its total by 5.3 % at 10 calls/min and 7.2 % at 20 calls/min. The ESP32 runs `weighted` too, and it chose the same elevator as the PC for every request. Waiting time is measured from the call until the passenger reaches the destination floor.

### Waiting time

The comparison is 320 runs on one building with 20 floors and 4 elevators: 4 traffic scenarios × 2 loads × 10 random seeds × 4 methods. For each seed, all methods received the same request list, about 600 requests at 10 calls/min and 1,200 at 20 calls/min. Values are averages over the 10 seeds, in seconds per passenger; "Max" is the longest wait in a run. The last three columns are the change of the total of `weighted` against each other method.

| Scenario | Calls/min | Mean `nearest_car` | Mean `eta` | Mean `best_insertion` | Mean `weighted` | Max `nearest_car` | Max `weighted` | Total vs `nearest_car` | Total vs `eta` | Total vs `best_insertion` |
|----------|----------:|-----:|-----:|-----:|-----:|----:|----:|--------:|--------:|--------:|
| Up-peak | 10 | 51.4 | 45.5 | 37.6 | 38.1 | 148 | 90 | −25.9 % | −16.3 % | +1.3 % |
| Up-peak | 20 | 81.1 | 79.4 | 65.9 | 62.9 | 220 | 153 | −22.4 % | −20.8 % | −4.5 % |
| Mixed | 10 | 38.4 | 36.8 | 36.0 | 33.6 | 138 | 91 | −12.5 % | −8.7 % | −6.7 % |
| Mixed | 20 | 76.5 | 79.2 | 68.2 | 63.3 | 324 | 180 | −17.2 % | −20.1 % | −7.1 % |
| Down-peak | 10 | 43.1 | 41.2 | 39.0 | 36.3 | 142 | 97 | −15.9 % | −11.9 % | −6.9 % |
| Down-peak | 20 | 74.3 | 78.8 | 65.0 | 59.2 | 400 | 161 | −20.4 % | −24.9 % | −9.0 % |
| Inter-floor | 10 | 41.9 | 41.1 | 39.8 | 36.5 | 180 | 116 | −13.1 % | −11.2 % | −8.4 % |
| Inter-floor | 20 | 93.5 | 121.7 | 89.3 | 82.3 | 371 | 255 | −11.9 % | −32.4 % | −7.9 % |

The total waiting times and the other metrics are in [comparison.md](../results/evaluation/comparison.md).

- **Where the gain comes from.** Compared with `best_insertion`, the method adds a price for making a car's route longer, which grows with the number of people in the building. This gives most of the gain: 4.0 % and 6.2 % without detours. Allowing a car to carry a passenger away from the target floor for a while adds about 1 percentage point.
- **What it costs.** About 4 % of the passengers at 10 calls/min and 11 % at 20 calls/min ride the wrong way for a while. The cars travel 8 to 53 % more floors than with `nearest_car`. Energy is outside the scope, so the method does not try to limit this.
- **Where the gain is small.** In up-peak at 10 calls/min `best_insertion` is still 1.3 % better, and `weighted` won only 5 of the 10 seeds. Over all 80 paired runs it was lower than `best_insertion` in 75 and lower than each baseline in all 80.
- **Distance from the best fixed assignment.** For 10 small cases (10 requests, 3 elevators) we simulated all 59,049 possible assignments, with the stop order of the direction rule. `weighted` was on average 4.7 % above the lowest total (worst case 14.9 %), `best_insertion` 7.7 %, `nearest_car` 12.7 % and `eta` 14.1 %. In 4 of the 10 cases one of the baselines did better than `weighted`. In one case `weighted` was 2.0 % below the lowest total, because it can also change the stop order. The search knows all requests in advance and an online method does not, so part of this gap cannot be closed. Details: [optimality-gap.md](../results/evaluation/optimality-gap.md).

### What led to `weighted`

Our first method was `best_insertion`. We tested other ideas on the same 80 runs. The table shows the change of the total waiting time against `best_insertion`; a minus is better.

| Idea | 10 calls/min | 20 calls/min | Result |
|------|--------------|--------------|--------|
| Put the new stops anywhere in the car's route ([reorder.md](../results/evaluation/reorder.md)) | at most 2.5 % lower | higher in 7 of 8 cases, up to +7.5 % | Not used |
| Plan the car's whole route again on every call ([replan.md](../results/evaluation/replan.md)) | −1.0 % to +0.1 % | +0.3 % to +3.0 % | Not used |
| Move waiting passengers to another car ([reassign.md](../results/evaluation/reassign.md)) | −3.5 % | −7.1 % | Rejected: a passenger who was given a car keeps it |
| Add a fixed price for a longer route ([load-aware.md](../results/evaluation/load-aware.md)) | −3.6 % (weight 0.5), −1.1 % (weight 1) | −3.9 % (weight 0.5), −6.1 % (weight 1) | Used in `weighted`, with a price that follows the traffic |
| `weighted` ([weighted.md](../results/evaluation/weighted.md)) | −5.3 % | −7.2 % | The official method |

We also ran a classmate's building (2 elevators, 251 requests) and compared with their simulator. Both chose the same elevator for every request, but their car changes the order of its stops, and their total was 11 % lower than that of `best_insertion`. In return, 64 passengers were carried away from their target floor for a while. At first we did not allow such detours. The client then made clear that the goal is the lowest total, so `weighted` allows them when they lower it. On that building it gains only 0.6 %. Details: [classmate-comparison.md](../results/evaluation/classmate-comparison.md) and the decisions ADR-6 and ADR-7 in [07-allocation-method.md](07-allocation-method.md).

### ESP32

| Check | Result |
|-------|--------|
| Hardware-in-the-loop run vs. PC-only run with `weighted` (TC-040) | Same elevator for 627 of 627 requests; output files identical |
| All four methods over the evaluation scenarios, seeds 1 and 2, on the board | 57,701 decisions, 0 different |
| Slowest decision on the board | 5.3 ms for `weighted`, 2.9 ms for the other methods; the budget is 10 ms |
| Round trip over WiFi, TC-040 run | Home router: median 12.0 ms, maximum 36.7 ms. The board's own access point: median 11.1 ms, maximum 21.5 ms |
| Longest round trip over all scenario decisions | 126.2 ms, no timeouts |
| Board reset during a run (TC-044) | 4 of 4 runs reconnected once and finished with the same output (first firmware version) |

`weighted` tries every pair of positions, and the board computes 64-bit numbers in software, so the firmware reuses the shared part of the routes it compares. The board was tested with the official settings only; the other presets were compared with the same C++ code on the PC, also with 0 differences. The scenario decisions went through a home WiFi router, and the access point mode was run once. Details: [esp32-hil-run.md](../results/evaluation/esp32-hil-run.md) and [esp32-parity-board.md](../results/evaluation/esp32-parity-board.md).

### Browser simulator

A 3D page runs the same method in the browser, with live controls and a compare mode ([user guide](../web/README.md)). It repeats 18 exported Python runs with the same elevator for every request and event times equal within 1e-6 s (TC-053). It draws 60 frames per second with 4 buildings of 20 floors and 4 cars each on the development laptop; the target was 30.

### Tests

226 automated tests pass and 5 are skipped when the firmware's allocation code is built for the PC; on a fresh clone without it, 23 more are skipped. Of the 5, three need the board and passed there by hand (TC-040, TC-044, TC-045). The other two need the 3D window (TC-037, TC-038): a script compared the drawn car positions with the simulation and checked that closing the window stops the run. The browser simulator has 42 more tests in JavaScript, and all pass.

## Plan vs. Actual

The first seven deliverables in the [Scope of Work](02-SoW.md) meet their acceptance criteria, and so does D-8, which was added on 2026-12-23. The steps before submission that are still open are listed at the end of this section.

### Deliverables

| ID | Deliverable | Status | What differs from the plan |
|----|-------------|--------|----------------------------|
| D-1 | Optimization problem definition | Met | Nothing |
| D-2 | High-level and low-level design | Met | Nothing |
| D-3 | Allocation method | Met | Two baselines instead of one, and four scenarios instead of three (mixed lunchtime traffic was added) |
| D-4 | Simulation JSON, request list, generator | Met | The class contract names the request columns `request_id,time_s,src,dst`, not `time,src,target` |
| D-5 | Simulator, 3D view, output log | Met | Nothing |
| D-6 | ESP32 firmware and link | Met | WiFi only; BLE was not built, since the brief asks for one of the two |
| D-7 | Tests, demo, conclusion | Met | The rehearsal ran the ESP32 step with the firmware's allocation code on the PC; the board passed the same step the next day. The full script was run again on 2026-12-30 with the final method. There is no live presentation |
| D-8 | Browser simulator | Met | Not in the original plan: added after the client's clarification of the goal. On a phone it was tried by hand; the frame rate there was not measured |

Two results were added to the plan: the comparison with the lowest possible total (all assignments of small cases), and NFR-09, which requires the proposed method to be at least 4 % below `nearest_car` in every condition. The 4 % limit was chosen after the measurement, so it protects against later changes and is not independent evidence for the method. A 200 ms limit for the ESP32 reply was dropped early; the reply time was measured instead.

### Time

| Milestone | Checkpoint reached |
|-----------|--------------------|
| M1 Design | 2026-12-09 |
| M2 Simulation | 2026-12-09 for the first full run, 2026-12-17 with the 3D view |
| M3 ESP32, tests, demo, conclusion | 2026-12-21 |
| M4 Weighted allocation and browser simulator | 2026-12-23; `weighted` on the ESP32 on 2026-12-30 |

The dates come from the commit history, which starts on 2026-12-08 and has commits on 10 days.

### Risks

| ID | Risk | What happened |
|----|------|---------------|
| R-1 | Class JSON schema late or changed | Happened: the contract arrived after the SRS was written, and part of the SRS was rewritten |
| R-2 | WiFi link drops messages | Not seen in normal runs. In the reset test the link recovered, but a board that needs more than about 4 s to rejoin the network stops the run |
| R-3 | Method does not fit the ESP32 | Did not happen |
| R-4 | PC and ESP32 allocations differ | Did not happen. Both sides use 64-bit floating point instead of the planned integer arithmetic |
| R-5 | 3D view takes too long | Did not happen; the 2D fallback was not needed |
| R-6 | No improvement on the baseline | Did not happen. With `best_insertion` the gain was only 4 to 5 % in inter-floor traffic; with `weighted` it is 12 to 13 % |
| R-7 | Little time, no teammate | No work was committed between 2026-12-09 and 2026-12-17; all deliverables were still finished |
| R-8 | Detours raise the total | Did not happen: allowing them lowers the total by about 1 percentage point |
| R-9 | Browser and Python results differ | Did not happen; the exported runs are repeated in a test before every publication |

### Open before submission

The SoW also asks that the repository runs from the README Quick Start on a clean machine. This works on a fresh clone with a new Python environment, tried on the development laptop only.

## Retrospective

**Keep**

- Work on one topic per session, commit in small steps, and write down what is still open for the next session.
- Compare methods on the same request lists and seeds, and report the cases where the proposed method loses.
- Test the ESP32 code on the PC first. Compiled on the PC, the firmware's allocation code matched the simulator on all 218,991 decisions, and it then ran on the board without code changes.

**Stop**

- Writing requirements around a data format that is not agreed yet. The SRS had to be corrected a day later, when the class contract arrived.
- Documenting commands and behaviour without trying them. One ESP32 test command in the documents never worked, and the use case for closing the 3D window did not match the program until the rehearsal.

**Start**

- Connect the hardware earlier. The plan was to test the link early in M3, but the first run on the board was on the last day.
- Write the README together with the first version that runs, and try it on a fresh clone. Doing this at the end uncovered a test that failed there because of line endings.

## Future Work

- **Tune a penalty for long waits.** We tried one together with planning the whole route again. It changes only the order of a car's stops, never the passenger's car, and lowered the total by 1.2 % at 10 calls/min and 2.2 % at 20 calls/min ([reassign.md](../results/evaluation/reassign.md)). We tried only a few weights, and on the classmate building it was still worse than `best_insertion`. More buildings would show when it pays off.
- **Limit car travel.** Add the distance travelled to the cost function and measure how much waiting time it costs to save energy.
- **Park idle cars.** Send empty cars to the floors where the next calls are expected, for example the lobby in the morning.
- **Test more buildings and real traffic.** All results come from one building and generated requests that arrive one at a time. Other building sizes, groups of passengers and recorded traffic would show how general the gain is.
