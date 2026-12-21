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

The proposed allocation method, `best_insertion`, had a lower total waiting time than both baselines (`nearest_car` and `eta`) in all 8 traffic conditions we tested. The same method runs on the ESP32 and chose the same elevator as the PC for every request. Waiting time is measured from the call until the passenger reaches the destination floor.

### Waiting time

The comparison is 240 runs on one building with 20 floors and 4 elevators: 4 traffic scenarios × 2 loads × 10 random seeds × 3 methods. For each seed, all methods received the same request list, about 600 requests at 10 calls/min and 1,200 at 20 calls/min. Values are averages over the 10 seeds, in seconds per passenger; "Max" is the longest wait in a run.

| Scenario | Calls/min | Mean `nearest_car` | Mean `eta` | Mean `best_insertion` | Max `nearest_car` | Max `best_insertion` | Total vs `nearest_car` | Total vs `eta` |
|----------|----------:|-----:|-----:|-----:|----:|----:|--------:|--------:|
| Up-peak | 10 | 51.4 | 45.5 | 37.6 | 148 | 96 | −26.8 % | −17.4 % |
| Up-peak | 20 | 81.1 | 79.4 | 65.9 | 220 | 178 | −18.8 % | −17.1 % |
| Mixed | 10 | 38.4 | 36.8 | 36.0 | 138 | 100 | −6.1 % | −2.1 % |
| Mixed | 20 | 76.5 | 79.2 | 68.2 | 324 | 193 | −10.9 % | −14.0 % |
| Down-peak | 10 | 43.1 | 41.2 | 39.0 | 142 | 104 | −9.6 % | −5.3 % |
| Down-peak | 20 | 74.3 | 78.8 | 65.0 | 400 | 176 | −12.5 % | −17.5 % |
| Inter-floor | 10 | 41.9 | 41.1 | 39.8 | 180 | 123 | −5.1 % | −3.1 % |
| Inter-floor | 20 | 93.5 | 121.7 | 89.3 | 371 | 280 | −4.4 % | −26.6 % |

The total waiting times and the other metrics are in [comparison.md](../results/evaluation/comparison.md).

- **Where the gain comes from.** Compared with `nearest_car`, passengers wait 5 to 27 % longer at the floor but ride 18 to 40 % less, because the method avoids adding stops that delay people already in the car.
- **What it costs.** The cars travel 19 to 88 % more floors than with `nearest_car`. Energy is outside the scope, so the method does not try to limit this.
- **Where the gain is small.** In mixed traffic at 10 calls/min it beat `eta` on only 6 of 10 seeds, and on the demo run (seed 42) `eta` is slightly lower: 23,862 s against 23,992 s in total. Against `nearest_car`, it was lower in 79 of the 80 paired runs.
- **Distance from the lowest possible total.** For 10 small cases (10 requests, 3 elevators) we simulated all 59,049 possible assignments. `best_insertion` was on average 7.7 % above the lowest total (worst case 14.9 %), `nearest_car` 12.7 % and `eta` 14.1 %. In 5 of the 10 cases one of the baselines did better than `best_insertion`. The search knows all requests in advance and an online method does not, so part of this gap cannot be closed. Details: [optimality-gap.md](../results/evaluation/optimality-gap.md).

### ESP32

| Check | Result |
|-------|--------|
| Hardware-in-the-loop run vs. PC-only run (TC-040) | Same elevator for 627 of 627 requests; output files identical |
| All three methods over the evaluation scenarios, seeds 1 and 2, on the board | 43,329 decisions, 0 different |
| Slowest decision on the board | 2.95 ms |
| Round trip over WiFi, TC-040 run | Median 12.3 ms, maximum 39.4 ms |
| Longest round trip over all scenario decisions | 107.9 ms, no timeouts |
| Board reset during a run (TC-044) | 4 of 4 runs reconnected once and finished with the same output |

The round trips were measured through a home WiFi router. The board's own access point mode has not been tested on the board. Details: [esp32-hil-run.md](../results/evaluation/esp32-hil-run.md) and [esp32-parity-board.md](../results/evaluation/esp32-parity-board.md).

### Tests

144 automated tests pass and 5 are skipped. Three of the skipped tests need the board and passed there by hand (TC-040, TC-044, TC-045). The other two need the 3D window (TC-037, TC-038): a script compared the drawn car positions with the simulation and checked that closing the window stops the run.

## Plan vs. Actual

_TODO._

## Retrospective

_TODO._

## Future Work

_TODO._
