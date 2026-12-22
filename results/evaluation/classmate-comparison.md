# Evaluation: comparison with a classmate's simulator

A classmate sent us the four files of one of their runs:
- **Their simulation parameters:** "Ariel Tower", floors -2 to 20, 2 elevators, in the class JSON format.
- **Their generated request list:** 251 requests over about 30 minutes.
- **Their output:** `output.csv` and a stop list.

We ran our simulator on the same parameters and the same requests and compared the results with the same measuring code. This is the reference for ADR-6 in [doc 07](../../docs/07-allocation-method.md#adr-6-keep-the-direction-rule-instead-of-reordering-a-cars-stops) and for the comparison paragraph in [doc 11](../../docs/11-conclusion.md). The classmate's files are kept unchanged and without their name in [data/classmate/](../../data/classmate/README.md); `data/classmate/run-classmate.json` reruns our side.

## Setup

| | E1 | E2 |
|---|---|---|
| Floors served | -2 to 20 | 0 and 10 to 20 |
| Capacity, speed | 13 persons, 0.8 floors/s | 20 persons, 1.2 floors/s |

Our simulator read the classmate's parameter file without changes, including the basement floors and E2's floor list.

The run labelled `replay` uses the classmate's elevator choices, read from their `ASSIGN` rows, together with our stop order.

## Results (seconds)

| Run | W | mean | floor wait | ride | max | p95 |
|---|---:|---:|---:|---:|---:|---:|
| classmate | 22,614 | 90.1 | 55.3 | 34.8 | 391.9 | 218.8 |
| `best_insertion` | 25,473 | 101.5 | 68.8 | 32.7 | 289.6 | 221.7 |
| `replay` (their choices, our stop order) | 25,473 | 101.5 | 68.8 | 32.7 | 289.6 | 221.7 |
| `eta` | 29,541 | 117.7 | 79.5 | 38.2 | 355.1 | 267.5 |
| `nearest_car` | 37,886 | 150.9 | 103.5 | 47.4 | 628.1 | |

| | classmate | `best_insertion` |
|---|---:|---:|
| Same elevator as the other run | 251 / 251 | 251 / 251 |
| Passengers carried away from their target floor | 64 | 0 |
| Longest ride | 221.5 | 119.6 |
| Passengers with total time above 180 s | 22 | 32 |

## Findings

1. **The elevator choices are the same.** Each run chose the same elevator for all 251 requests. 139 requests use a floor that E2 does not serve, so only E1 can take them. Both runs gave all 112 other requests to E2.

   The `replay` run gives exactly our result. So the 11 % gap in $W$ comes entirely from the second decision variable of [doc 05](../../docs/05-optimization-problem.md), the stop order $\sigma_e$.

2. **The motion model agrees.**
   - **Travel:** neither output has a stop reached faster than the acceleration and maximum speed allow.
   - **Dwell time:** fitted from consecutive stops, it is about the door times plus 1.2 s per passenger on E1, in both outputs.

3. **The classmate's car reorders its stops; ours keeps the direction rule (doc 05, constraint 7).** Their car picks waiting passengers up sooner, even if it has to turn around with passengers on board. This shortens the mean floor wait by 13.5 s, and $W$ is a sum, so the sum drops.

   The price is that 64 passengers (25 %) were carried away from their target floor, and the longest trip is longer. For example, R224 went from floor 4 to floor 0 by way of floor 19: 36 floors travelled for a 4-floor trip. Our runs carry nobody away from the target.

4. **The classmate's stop list needed one interpretation.** In 9 requests the car was already standing at the source floor when the call came, and the passenger boarded at once. The output rows have the correct times. The stop list joins these passengers to the stop that began before their call. Under To Do 10, a stop is the rows with the same elevator, floor *and time*, so these are separate stops.

## Limits

- **One run.** It is one building, one request list and one seed.
- **Boarding times.** They are drawn separately in each simulator.
- **Stop-order rule.** We do not have the classmate's code, so their rule is inferred from their output.
- **No test of the elevator choice.** In this building E2's floor list leaves almost no choice of elevator, so the comparison tests only the stop order.
