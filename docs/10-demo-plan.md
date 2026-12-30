<!--
LECTURER GUIDELINES: THE DEMO (lecture 03a, slides 15, 16)
(Hidden on GitHub, visible when editing.)

"The demo: show that it meets the requirements."
Golden rule (slide 15): every step of the demo shows a requirement or a use case
working; nothing is shown that is not traced.

Preparing the demo (slides 15-16):
- Demo script: the steps, in order, each tied to a UC-nn or REQ-nn
- Release: which version / commit is shown
- Demo data: prepared inputs and the expected results
- Rehearsals: at least one full run before the real demo, with notes
- Backup plan: a recording or fallback if the live run fails
- Known issues: what does not work yet, said up front

FOR OUR PROJECT (Ex3: End-to-End design of a smart elevator system)
The brief has no demo To Do; this demo is a team decision. It is the 3D building
simulation: elevators serving a generated request list with our allocation
method, compared with a baseline (total waiting time), optionally with the ESP32
making the decisions over BLE/WiFi.
-->

# Demo Plan — Ex3: Smart Elevator Allocation System

## Demo Script

There is no live presentation (team decision, 2026-12-30). The script is kept as a guided tour: a reader can run every step and compare the result with the expected value.

About 11 minutes. All commands run from the repository root with the project `.venv` (`python` below = `.venv/Scripts/python.exe`). Every step shows a use case or a requirement; the expected values come from the rehearsal (see Rehearsals).

| Time | Step | Shows (UC / REQ) |
|------|------|------------------|
| 0:00 | Problem and objective in one slide: minimize the total waiting time W, from the call until the passenger reaches the target floor (`docs/05-optimization-problem.md`). | UC-01 (goal of the passenger) |
| 1:00 | Small example: `python -m app.elevator_sim config/run-example-small.json --name demo-small`. Open `results/demo-small.output.csv`: one `ASSIGN` line per request with its elevator ID, then `PICKUP` / `DROPOFF` lines per stop. Expected: 3 passengers, W = 51.0 s, file identical to the doc 08 example. | UC-01 main flow; UC-02 steps 1 to 8 (output file, To Do 10) |
| 2:30 | 3D view of the default scenario (20 floors, mixed traffic, 10 calls per minute, 1 hour): `python -m app.elevator_sim config/run.json --view --speed 60`. Point at the cars moving, the doors opening at stops and the waiting passengers coloured by their allocated car. Press Space to pause, drag to turn the building. | UC-06 steps 1 to 4; UC-02; NFR-07 (≥ 20 redraws per second) |
| 4:00 | The run ends after 1 to 1.5 minutes; the console prints `weighted: 627 passengers, 0 retries, W = 22547.47 s, mean 35.96 s`. The output is the same as a run without the view. | UC-06 postcondition; UC-02 step 8 |
| 4:30 | Request list from the JSON: show `data/requests/run.csv` (header `request_id,time_s,src,dst`, 627 rows). The same seed always gives the same list. | UC-03; NFR-01 |
| 5:00 | Baseline on the same requests: `python -m app.elevator_sim config/run.json --method nearest_car --name demo-nearest`. Expected: W = 26177.83 s, mean 41.75 s, max 147.93 s, against 22547.47 s / 35.96 s / 105.23 s for `weighted` (−13.9 % W, −29 % max). | UC-04 main flow |
| 6:00 | Comparison table over all scenarios, loads and 10 seeds: `results/evaluation/comparison.md` (prepared; 320 runs take about 4 minutes with `--jobs 6`). `weighted` has a lower mean W than both baselines in all 8 cells, and the lowest W of all four methods in 7; in light up-peak `best_insertion` is 1.3 % lower. Then `results/evaluation/optimality-gap.md`: mean gap to W*, the best fixed assignment, is 4.7 % for `weighted`, 7.7 % for `best_insertion`, 12.7 % for `nearest_car`, 14.1 % for `eta`. | UC-04 postcondition; NFR-09 |
| 7:30 | Browser simulator, from the public link: [Balanced against Smooth ride](https://aviya1221.github.io/ASG3_OOP/?b=20_4_noon_20_0.5_0.5_1&compare=0&c=0.5_0.5_1&c=0.6_1_0&speed=16). Two copies of one building get the same passengers. Point at the table: Smooth ride has a shorter time in the car, a longer wait at the floor and 0 passengers who rode the wrong way. One run is one sample, so let it run while you talk and quote the averages of `results/evaluation/weighted.md`. Then change a weight, the traffic and the detour switch while it runs. | UC-07 main flow; REQ-09, REQ-26 to REQ-29 |
| 8:45 | Allocation on the ESP32 (hardware in the loop): `python -m app.elevator_sim.parity config/run-hil.json`. The board runs `weighted`, the official method, on the request list of step 4:30. Expected: `ASSIGN rows with the same elevator: 627 / 627`, output CSVs byte-identical, W = 22547.47 s on both sides as in step 4:00, `Result: PASS (TC-040)`. The run takes about 10 seconds. Without the board, the same command with `--transport process` uses the PC build of the same C++ firmware core. | UC-05 main flow; NFR-03 |
| 9:45 | Error case: a simulation JSON with `"floors": "ten"`. Expected: `error: ...: building/floors: 'ten' is not valid under any of the given schemas`, exit code 2, no output file. Also `--method magic` → `unknown method 'magic'`. | UC-02 alternative flow 2a |
| 10:15 | Questions; Known Issues said up front. | |

## Release

- Code: `main` at commit `4dd7ccc`, used in Rehearsal 2. Later commits change documents only. After a change under `app/`, `firmware/`, `web/` or `config/`, run the script again.
- Python 3.13.15 with `requirements.txt`; the 3D view uses only `tkinter` (no extra install).
- ESP32 step: firmware 0.2.0 from `firmware/` (board: Waveshare ESP32-S3-Zero, access point `elevator-esp32`, `192.168.4.1:3333`). Flash it without `include/secrets.h` for this access point, or use station mode with an existing network ([firmware/README.md](../firmware/README.md)).

## Demo Data

| Input | File | Expected result |
|-------|------|-----------------|
| Small example (2 cars, 3 requests) | `config/run-example-small.json`, `data/requests/example-small.csv` | `nearest_car`: W = 51.0 s, mean 17.0 s, max 22.0 s; output = `results/example-small.output.csv` |
| Default scenario (mixed, 10/min, 1 h, seed of `config/simulation.json`) | `config/run.json`, `config/simulation.json` | 627 passengers, 0 retries. W: `weighted` 22547.47 s, `best_insertion` 23991.82 s, `eta` 23862.44 s, `nearest_car` 26177.83 s |
| Hardware in the loop | `config/run-hil.json` (`weighted`) | 627 / 627 same allocations, byte-identical CSV, W = 22547.47 s, TC-040 PASS |
| Evaluation (prepared) | `results/evaluation/comparison.md`, `runs.json` | `weighted` below both baselines in all 8 scenario × load cells |
| Optimality gap (prepared) | `results/evaluation/optimality-gap.md` | gap to W* of `weighted` / `best_insertion` / `nearest_car` / `eta`: 4.7 % / 7.7 % / 12.7 % / 14.1 % (mean, seeds 1..10) |
| Error case | a copy of `config/simulation.json` with `"floors": "ten"`, and a run file that points to it (kept outside the repository) | schema error naming `building/floors`, exit code 2 |

## Rehearsals

**Rehearsal 1 (2026-12-20, code at `fa4129b`, Windows 11, laptop, no board):** full script, every command run. The default method was then `best_insertion`.

| Step | Result | Notes |
|------|--------|-------|
| Small example | Pass: W = 51.0 s; output byte-identical to `results/example-small.output.csv` | under 1 s |
| 3D view `--speed 60` | Pass: run ended and wrote its output within 80 s (start-up included); output byte-identical to `results/run.output.csv` | the window stays open after the end; close it with Esc before the next step |
| Request list | Pass: 627 rows; same list for all three methods | |
| Baseline | Pass: values as in the Demo Script | `eta` is 0.5 % lower than `best_insertion` on this one seed (see Known Issues) |
| Comparison table | Not rerun (prepared file); numbers read from the file | rerun only if the code changes |
| ESP32 | Pass with `--transport process`: 627 / 627, byte-identical, round trip median 0.1 ms, 0.9 s wall time | board not connected; run on the board later in S11b: 627 / 627, byte-identical, round trip median 12.3 ms, 9.5 s wall time |
| Error case | Pass: schema error, exit 2; unknown method, exit 2 | |

**Rehearsal 2 (2026-12-30, code at `4dd7ccc`, Windows 11, laptop):** every command of the script, with `weighted` as the default method. Some steps ran at the same time as the 3D view, so this was a check of the commands and results, not of the speaking time.

| Step | Result | Notes |
|------|--------|-------|
| Small example | Pass: W = 51.0 s; output byte-identical to `results/example-small.output.csv` | under 1 s |
| 3D view `--speed 60` | Pass: 627 passengers, W = 22547.47 s; output byte-identical to `results/run.output.csv` | 65 s, 29.5 redraws per second on average |
| Request list | Pass: 627 rows, unchanged by the run | |
| Baseline | Pass: W = 26177.83 s, max 147.93 s | 2 s |
| Comparison table | Pass: the counts of the script recomputed from `runs.json` | the 320 runs were not repeated |
| Browser simulator | Pass on the public page after 45 s: Smooth ride has 28 s in the car against 34 s, 37 s at the floor against 30 s, and 0 passengers who rode the wrong way against 18 | a weight, the call rate and the detour switch changed during the run; no page errors |
| ESP32 | Pass with `--transport process`: 627 / 627, byte-identical | the laptop was away from the network the board is set for; the board passed the same step earlier that day, in both WiFi modes ([esp32-hil-run.md](../results/evaluation/esp32-hil-run.md)) |
| Error case | Pass: schema error, exit 2; unknown method, exit 2 | no output file |

Lessons: generated files (`results/demo-*`, `data/requests/*.csv` from `--name`) are left in the working tree; delete them afterwards. A board in station mode works only within reach of the network it is set for; the access point mode works anywhere.

## Backup Plan

- **3D view does not open** (projector or display problem): run the same command without `--view` and show the output file; the browser simulator shows the same method in 3D.
- **No internet for the browser simulator:** run `python -m http.server 8000 --bind 127.0.0.1 --directory web` and open <http://localhost:8000> with the same options after the address. The page loads nothing else from the internet.
- **ESP32 does not connect:** run the parity check with `--transport process` (same C++ core, built for the PC) and show `results/evaluation/esp32-parity-host.md` (334,724 decisions, all equal).
- **Laptop fails:** the repository on GitHub has every prepared result under `results/`, and the browser simulator opens on any other computer or phone.

## Known Issues

- The ESP32 step passed on the board in both WiFi modes (S25, [esp32-hil-run.md](../results/evaluation/esp32-hil-run.md)): through a home WiFi router, and once on the board's own access point, which needs no other network. The board is left set for the home router, so elsewhere it must be flashed again ([firmware/README.md](../firmware/README.md)) or replaced by `--transport process`. While a laptop is connected to the access point it has no internet, so the browser step (7:30) then needs the local copy of the page.
- On the default scenario seed, `weighted` has the lowest W of the four methods, but its maximum wait (105.23 s) is slightly above that of `best_insertion` (101.87 s). Some passengers ride away from their target floor for a while. Say this when showing step 5:00.
- `weighted` is not optimal: in the optimality-gap study it is up to 14.9 % above W*, and one of the baselines is lower on seeds 3, 4, 6 and 7. On seed 2 it is below W*, because W* covers only fixed assignments with the direction rule.
- Closing the 3D window during a run stops the run (UC-06 alternative flow 3a: the output is written up to that moment, exit code 1). Do not close the window during the demo until the run has ended.
- The 3D view (TC-037, TC-038) is checked by hand only; it does not run in headless CI.
