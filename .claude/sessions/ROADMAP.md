# Session Roadmap: one topic per session (Ex3: Smart Elevator Allocation)

Checklist: [TODO.md](../../TODO.md). Assignment brief: `I2SE_Exe3.docx (1).md` (repository root). Each session handles **one card only**.

## Session protocol
**Opening** (paste into a new session):
> Read `.claude/sessions/ROADMAP.md` and do card `S<n>` only. Read only the files listed in the card's "Read" field.

**Closing** (at the end of every session):
1. Small commits with the `frequent-commit` skill. Every documentation change also goes through `lecturer-doc-check`.
2. Tick the matching item in `TODO.md`, if there is one.
3. Update this card: set the status to ✅ and fill in "Handoff" (5 lines max: what was built, important decisions, what is still open).
4. The `session-handoff` skill says when to switch sessions and prints the next prompt.

**Rules**
- If the scope grows beyond the card, **open a new card** instead of continuing in the same session.
- Hitting the card's timebox → stop, write a Handoff, and split the card.
- Documentation-only cards can run on a cheaper model (`/model`). Design and code cards stay on the strong model.

Status: ⬜ not started · 🔄 in progress · ✅ done · 🚫 stopped · ⏸ waiting on the lecturer or a class decision (the card says which)

---

### S0: Setup ✅ (small)
- **Goal:** git repo connected to `https://github.com/aviya1221/ASG3_OOP.git`, the three skills adapted from Ex4, documentation skeleton with lecturer guideline blocks, `TODO.md` mapped to the 12 To Do items.
- **Read:** `TODO.md`, `docs/README.md`.
- **Done:** `check_docs.py` = 0 errors; first commit pushed.
- **Handoff:** Skeleton and skills are in place; `guidelines.lock.json` recorded. All 16 setup decisions reviewed with the user: no F7 (no sensors), 3D demo doc added, no reassignment, deterministic allocator, the assignment brief stays local (gitignored). Full-car case decided (retry_of, wait from first call; see S3). Pushed to origin/main.

### S1: Docs: README + SoW ✅ (needs S0)
- **Goal:** README Problem Statement + Scope; `docs/02-SoW.md` (D-1..D-7, M1..M3, risks, RACI).
- **Read:** the brief, `README.md`, `docs/02-SoW.md`.
- **Done:** `check_docs.py` = 0 errors.
- **Handoff:** README one-liner, Problem Statement and Scope filled; SoW complete (8/8 sections), 0 errors. D-1..D-7 have measurable criteria: 3 evaluation scenarios (up-peak, down-peak, inter-floor), generator reproducible per JSON + seed, ESP32 reply ≤ 200 ms and 100% match with the PC run. Out of scope adds: real elevator, real keypad/app, reassignment, ML prediction, non-waiting objectives, multi-building. Risks R-1..R-7 defined.
- **Update after S1:** solo project, so RACI assigns every role to Aviya Cohen. The 200 ms ESP32 reply target was removed from D-6 (only the PC parity check stays); this and the 3 D-3 scenarios are tentative, so confirm them with the user before building NFRs on them. Gantt chart waits for the submission date. S2 must give every SoW in-scope item a `REQ-nn` traced to a `D-n`.

### S2: Docs: SRS + use cases ✅ (needs S1)
- **Goal:** `docs/03-SRS.md` (F0..F6, NFRs, data dictionary, traceability matrix), `docs/04-use-cases.md`.
- **Read:** those two files, `docs/02-SoW.md`, `docs/README.md` (feature ranges).
- **Done:** `check_docs.py` = 0 errors; every REQ traces to a D-n.
- **Handoff:** SRS: 57 REQs (F0 REQ-01..08, F1 10..17, F2 20..25, F3 30..37, F4 40..48, F5 50..59, F6 60..67) + NFR-01..08, each with D-n and MoSCoW; data dictionary; matrix fills the Use case column, Design/Test columns wait for S4/S9. Use cases UC-01..UC-06 with error flows, use-case + 2 activity diagrams, 6 user stories. 0 errors, 0 warnings.
- **Decisions:** no ESP32 latency NFR (user removed the 200 ms target); ESP32 timeout/retry count come from the run configuration (REQ-64/65), so S6 must add those fields. PC sends the elevator state with each request (REQ-62); S11 still decides shared vs. separate allocator code.
- **Proposed numbers to confirm with the user:** NFR-06 (1,000 requests, 20 floors, 4 elevators, ≤ 60 s), NFR-07 (≥ 20 redraws/s), NFR-08 (Python 3.13). S3 needs from here: waiting time = arrival − original call time (REQ-52, REQ-17), online + final allocation (REQ-13, REQ-21).

### S3: Optimization problem (To Do 2) ✅ (needs S0; best after S2)
- **Goal:** `docs/05-optimization-problem.md`.
- **Read:** the brief (problem statement, features), `docs/05-optimization-problem.md`, the class JSON schema if available.
- **Done:** objective formula for total waiting time (call → arrival), constraints, online setting; 0 errors.
- **Decided:** full-car case (checklist, doc 05): the passenger re-presses and becomes a new request; the simulator links it to the original (`retry_of`), and the wait is counted from the original call. The allocator does not know about the link. Write this in the assumptions; the field itself goes into doc 08 (S6).
- **Handoff:** Doc 05 filled (8/8 sections), 0 errors, 0 warnings. Objective: min W = Σ over passengers (arrival of last retry − original call time); total stated, mean has the same minimizer; floor wait and ride weighted equally (brief wording). Decision vars: x_{r,e} (final at t_r) + stop order σ_e (insert-only).
- **Decisions (confirmed by user):** trapezoidal motion, acceleration = deceleration, max speed (params come with the class JSON; REQ-01/02/31 updated); fixed door time per stop; direction rule (car keeps direction while stops remain ahead, boards only same-direction passengers); ESP32 latency does not change W (sim clock waits), no latency number set.
- **Open:** symbols use *planned* JSON field names, S6 must confirm them and update the notation table. Metrics beyond SRS (95th percentile, stops, floors travelled, retries) are defined here; S9/S10 decide whether to add REQs for them.

### S4: High-level design / SDD (To Do 3) ✅ (needs S3)
- **Goal:** Part A of `docs/06-design.md`: components for simulator + ESP32, PC ↔ ESP32 interface, deployment, requirement allocation.
- **Read:** `docs/06-design.md`, `docs/03-SRS.md`, the S3 Handoff.
- **Done:** every REQ allocated to an `SDD §2.n`; 0 errors.
- **Handoff:** Part A filled: 9 components §2.1 Run Controller, §2.2 Request Source, §2.3 Simulation Engine, §2.4 Allocator, §2.5 Allocation Gateway (PC-only → Allocator, HIL → Link Client), §2.6 ESP32 Link Client, §2.7 Output and Metrics, §2.8 3D View, §2.9 ESP32 Firmware; each maps to an existing `EDD-<Name>` block. All 60 REQs + 8 NFRs allocated; SRS matrix Design column filled. 0 errors, 0 warnings.
- **Decisions:** stateless ESP32 (state sent per request, REQ-62) so resends are safe; sim clock pauses during the link call; PC ↔ ESP32 = JSON lines, messages `hello/ready/alloc/result/error` with a message number, same over BLE GATT or WiFi TCP.
- **Open for S5:** field types/sizes and timing budget of the messages (Part B protocol + performance budget); `allocate(request, state) → elevator ID` is the shared interface. BLE vs. WiFi and shared vs. separate ESP32 code stay open for S11.

### S5: Low-level design / EDD (To Do 4) ✅ (needs S4)
- **Goal:** Part B of `docs/06-design.md`: class diagram with main public methods and parameters, `EDD-<Name>` blocks, sequence and state diagrams.
- **Read:** `docs/06-design.md`, the S4 Handoff.
- **Done:** no "class shows no public method" WARN; 0 errors.
- **Handoff:** Part B filled (8/8 sections), 0 errors, 0 warnings. 2 class diagrams (~35 classes, all with public methods): `Allocator.allocate(request, state) → ElevatorId` interface, implemented by `BaselineAllocator`, `ProposedAllocator` (+`cost`) and `LinkClient`, so `AllocationGateway` holds one `Allocator` in both modes; `Transport` (BLE/WiFi/Loopback); `AllocationService.handle_line` = firmware handler; `EventListener` for output, metrics, 3D view. Also: step pseudocode, two-direction `StopList`, 2 sequence diagrams, elevator state diagram, edge-case table.
- **Protocol:** JSON lines ≤ 4,096 bytes, `type` + `n`; `hello` (`proto`=1, building), `ready`, `alloc` (req + per car `pos,dir,load,stops`), `result`, `error` (reasons listed). Budget values are estimates (alloc ≤ 1 KB, ESP32 decision < 10 ms, BLE 20–100 ms, ESP32 ≤ 16 KB per request), not requirements.
- **Open:** S7 fixes the method names and the cost function; if it needs more state, `proto` goes to 2. S9 must state that NFR-06 is measured PC-only (HIL wall time ≈ requests × round trip). The 3D library is chosen in S8, and BLE vs. WiFi plus the firmware language in S11.

### S6: Data formats + class JSON schema (To Do 6, 7, 10 docs) ✅ (needs S3)
- **Goal:** put the class-agreed JSON schema in `schemas/`, a default `config/simulation.json`, and `docs/08-data-formats.md` (parameters, request list, generator, output format, examples).
- **Read:** `docs/08-data-formats.md`, the schema file, `check_docs.py` constants (`REQUEST_COLUMNS`, `ELEVATOR_COLUMNS`).
- **Done:** every JSON field documented; sample files pass `check_docs.py`.
- **From S3 (user decision):** the user attaches the parameters JSON at the start of this session. Align with it: the notation table in `docs/05-optimization-problem.md` (planned field names, units of v, α, h) and the SRS requirements that name JSON parameters (REQ-01, REQ-02, REQ-30, REQ-31, REQ-64, REQ-65).
- **Handoff:** Class contract = `docs/CONTRACT.md` (Hebrew); its schema copied unchanged to `schemas/elevator-contract.schema.json`. CSVs: `request_id,time_s,src,dst`; output adds `elevator_id,event,floor` (ASSIGN/PICKUP/DROPOFF; a stop = same car+floor+time). The contract forbids extra keys, so project settings go in a run file (`config/run.json`, `schemas/run-config.schema.json`): generator (start/end, profile, rate, lobby_share), Δt, passenger weight, allocator, ESP32 timeout/retries; `retry_of` + metrics go to `results/<run>.summary.json`.
- **Decisions:** generator uses `Random(seed)`, boarding times `Random(seed+1)` per request, so all methods see the same passengers. Doc 05 notation + stop-time constraint and REQ-01/02/30/31 now use contract fields (floors/s, door open/close + per-passenger boarding, per-car floors, kg limit); REQ-64/65 already said run configuration. `check_docs.py` checks exact CSV headers and validates `config/*.json` against both schemas.
- **Open:** other SRS lines still conflict with the contract (card S6b). Allocator names (`nearest_car` placeholder) are fixed in S7.
- **User decisions (2026-12-09):** (1) generator defaults (mixed, 10 calls/min, `lobby_share` 0.8; no clock-time rush hours, one profile per run) stay as a starting point, verified in S6c; (2) boarding times drawn in advance per request (fair comparison); (3) capacity = `max_persons` and `max_weight_kg` with a fixed 75 kg per passenger; (4) D-3 = the 3 scenarios up-peak, down-peak, inter-floor (confirmed, no longer tentative).

### S6b: Finish aligning SRS and READMEs with the class contract ✅ (needs S6)
- **Goal:** update the remaining REQs that name old formats or put generator settings in the simulation JSON (REQ-16, 33, 35, 41, 42..45, 47, 48, NFR-01/02), the data dictionary (add "Run configuration", "Run summary"), and the `time, src, target` lines in `README.md` and `app/README.md`.
- **Read:** `docs/03-SRS.md`, the "Changes caused by adopting the contract" table in `docs/08-data-formats.md`, the S6 Handoff.
- **Done:** no REQ contradicts doc 08; 0 errors.
- **Handoff:** SRS uses contract names (`request_id,time_s,src,dst`, `ASSIGN/PICKUP/DROPOFF` rows) and the run file. REQ-10, 16, 33, 35, 40..42, 44, 45, 47, 50, 51 and NFR-01/02 were rewritten; External Interfaces adds "Run file" and "Run summary"; the data dictionary adds Request ID, Simulation JSON, Run configuration, Run summary and Boarding duration, and "Boarding time" is renamed "Pickup time". 0 errors, 0 warnings.
- **New REQs:** REQ-18 (`retry_of` in the run summary, split from REQ-16), REQ-38 (load = passengers × run-file passenger weight ≤ `max_weight_kg`), REQ-49 (read the run file). UC-01/02/03 Covers and doc 08 (`retries` → REQ-18) were updated. REQ-43 is unchanged because `seed` is still in the simulation JSON.
- **Open:** `app/README.md` still says `time, src, target` and "one line per stop", but only inside its read-only guideline block (a quote of the brief), so it was left alone. S4 must allocate REQ-18/38/49.

### S6c: Traffic model research (To Do 7) ✅ (needs S6)
- **Goal:** check that the generator's traffic model is realistic: find published elevator traffic studies (e.g. up-peak / down-peak / inter-floor shares, arrival rates per building size) and how real traffic generators or simulators distribute calls. Update the defaults and the profile rules in `docs/08-data-formats.md` and `config/run.json`, citing sources.
- **Read:** the "Request Generator" section of `docs/08-data-formats.md`, `config/run.json`, the S6 Handoff.
- **Done:** every default value has a source or a stated reason; 0 errors.
- **Handoff:** Doc 08 generator now uses 3 call types (incoming, outgoing, inter-floor) and gives each profile as type shares; a "Where the defaults come from" table and 7 sources were added. User chose option A: `lobby_share` 0.85 (in `config/run.json`), rest split 2:1 counterflow : inter-floor, so up-peak = 85/10/5 (ISO 8100-32, Siikonen); down-peak = mirror (no ISO template); `mixed` = ISO lunchtime office mix 45/45/10; `inter_floor` stays 100 % (D-3 stress case).
- **Reasons recorded:** Poisson arrivals (measured morning arrivals; group arrivals ignored); 10 calls/min = 12 % of ~420 people per 5 min, formula λ = 0.12·N/5 for other buildings. No schema change; REQ-44..46 still hold. 0 errors, 0 warnings.
- **Open:** the S8 generator must draw gap, then call type, then floors (seeding order in doc 08). S7's evaluation plan can use `mixed` as the lunch scenario.

### S7: Allocation method (To Do 5) ✅ (needs S3, S5)
- **Goal:** `docs/07-allocation-method.md`: baseline(s), proposed method, cost function, pseudocode, complexity, ESP32 constraints, ADRs, evaluation plan.
- **Read:** `docs/05-optimization-problem.md`, `docs/07-allocation-method.md`, the S5 Handoff.
- **Done:** 0 errors; method fits the ESP32 budget on paper.
- **Handoff:** Doc 07 filled (8/8), 0 errors, 0 warnings. Proposed `best_insertion` = Best Insertion with ETD cost ΔW_e(r) = new passenger's estimated call→arrival + Σ n_off × delay at old stops (only drop-off times change W); baselines `nearest_car`, `eta`; all share one 3-sweep route model; capacity = feasibility filter. O(M·N) per request (~1–3 ms ESP32 estimate). ADR-1..5; evaluation = 4 profiles × 2 loads (10, 20/min) × seeds 1..10, paired.
- **Decisions (user, 2026-12-09):** BI+ETD (sources: Hiller & Tuchscherer microcontroller paper, Smith ETD); pure ΔW, no fairness term; per-stop counts → protocol v2 (`t_board`, `cap`, `next`, stops `[floor,dir,on,off]`; doc 06 updated); round robin dropped. Brief's references: only [2] standby and [3] DQN describe algorithms (both low relevance); [1][4][5], NPR, Medium, Elmasry could not be opened; the rest are marketing.
- **Open:** S8 must build the route exactly as doc 07 (sweeps from `next`, join same floor+direction) and share it with the engine's `StopList`; S11 firmware needs 64-bit floats (ADR-5, rules out default MicroPython). Protocol `id` is int but contract elevator IDs are strings (`E1`): fix in S8/S11.

### S8: Simulator, generator, allocation, GUI, output (To Do 7, 8, 10 code) ✅ (needs S5, S6, S7)
- **Goal:** request generator, simulation engine, allocation method(s), 3D GUI, output writer. Expect to split (S8a generator + engine, S8b allocation + output, S8c 3D GUI).
- **Read:** `docs/06-design.md` Part B, `docs/08-data-formats.md`, `docs/07-allocation-method.md`.
- **Done:** a scenario runs end to end and writes the To Do 10 output to `results/`.
- **From S7:** (1) elevator IDs: the contract uses strings (`E1`), but the PC ↔ ESP32 protocol in `docs/06-design.md` uses `id: int`. Decide (send the string, or the index in `building.elevators`) and update the protocol table. (2) Build the route exactly as in doc 07 (sweeps from `next`, join same floor + direction) and share it with `StopList`.
- **Handoff:** Package `app/elevator_sim/` (README: quick start, modules): generator, CSV reader, engine (exact trapezoid legs and door times inside fixed steps), `nearest_car`/`eta`/`best_insertion`, output CSV + summary, CLI `python -m app.elevator_sim <run file>`. It reproduces the doc 08 example byte for byte; `results/run.*` = default mixed run (best_insertion W 23,992 s; NFR-06 size runs take about 1–5 s). Split as planned: GUI → S8c.
- **Decisions:** IDs stay contract strings (`E1`, `R1`) in the protocol (doc 06 updated). The stop list is one visiting-order list; `route.plan_insertion` places a request for both car and allocators; sweeps recovered from the list (doc 07). Full car: retry `R5.1`, made when the doors close; a full car where nobody leaves does not open (bypass) — without it, overload livelocked (doc 06/08).
- **Open:** no tests yet (S10). The diagram's `StopList` is `ElevatorCar.stops` + `route.py`; S10 tests those. HIL refused until S11 (`LinkClient`, `Transport`, `AllocationService` missing). `run_batch` not built (S10). The summary schema has no stops / floors-travelled / retries count (doc 05 metrics), but `ElevatorCar.stops_made`/`floors_travelled` exist. 40 calls/min up-peak overloads 4 cars (20 to 80 s per run, thousands of retries).

### S8c: 3D GUI (To Do 8) ✅ (needs S8)
- **Goal:** `View3D` as an `EventListener` (EDD-GUI): building slabs, cars at `position` with door state, waiting passengers coloured by car; ≥ 20 redraws/s (NFR-07); closing the window stops the run but still writes the output. Choose the 3D library and name it with its license in `app/README.md`.
- **Read:** `docs/06-design.md` EDD-GUI, `app/README.md`, `app/elevator_sim/engine.py` (listener interface, `ElevatorCar` fields), the S8 Handoff.
- **Done:** `python -m app.elevator_sim config/run.json --view` shows the run; TC-037/TC-038 can be run by hand.
- **Handoff:** `app/elevator_sim/view3d.py`: `View3D` on a `tkinter.Canvas` with its own perspective projection (stdlib, PSF/Tcl license, named in `app/README.md`). It draws slabs, cars with animated doors and load, and waiting passengers coloured by car. CLI `--view --speed N` (default 10 sim s per real s); keys: Space, +/-, drag/arrows, wheel, Esc.
- **Decisions:** the view paces the run inside `on_step` (redraws at most 30 per second, no burst catch-up); output is identical with and without the view. Door state is read from `engine.cars` via `attach(engine)`, because `BuildingState` = the `alloc` message. A retry's `ASSIGN` replaces the old waiting dot. After a normal end, the output is written, then the window stays open (`finish`).
- **Checked (scripted, B20 = config/run.json):** 60 s at x1 → 27.6 fps average; drawn car positions = snapshot in 6,748 checks (0 off by > 0.05 floor); closing at 60 s / 900 s stops the engine (`stopped_early`, exit 1) and writes the CSV + summary.
- **Open:** TC-037/TC-038 not yet automated (S10; omit `view3d.py` from coverage). No 3D window in headless CI.

### S9: Testing strategy (To Do 9 docs) ✅ (needs S5)
- **Goal:** `docs/09-STP-STD.md` (STP + TC-001..TC-nnn).
- **Read:** `docs/09-STP-STD.md`, `docs/03-SRS.md`, `docs/06-design.md` class diagram.
- **Done:** no requirement Gap WARN; 0 errors.
- **Handoff:** `docs/09-STP-STD.md` filled (9/9 sections), 0 errors, 0 warnings. STP: 4 levels (unit, integration with `LoopbackTransport`, system, HIL), unit-test table for all 32 classes of the 06-design class diagrams, output oracle (one ASSIGN/PICKUP/DROPOFF per request, capacity, speed), fixtures `B1`/`B2`/`B20` under `tests/fixtures/`, exit = all TCs run, no Gap, all Must pass, ≥ 80% line coverage. STD: TC-001..TC-048, every REQ-01..67 and NFR-01..08 covered; TC-048 tests all 12 state-diagram transitions; TC-046 states NFR-06 is PC-only. SRS matrix Test cases column filled (Status still Planned).
- **Open:** S10 implements the tests, sets matrix Status to Passed/Failed and checks TC-018/TC-019 expected values against the final S7 cost function and evaluation plan (scenario names, baseline list). TC-040/TC-044/TC-045 need the board (S11); TC-037/TC-038 the 3D library (S8). For the ≥ 80% coverage target, S10 excludes the 3D rendering layer from measurement (`.coveragerc` omit) or keeps it very thin, so GUI code does not pull coverage down.

### S10: Test implementation + benchmark runs ✅ (needs S8, S9)
- **Goal:** automated tests per the STD; run the evaluation scenarios.
- **Read:** `docs/09-STP-STD.md`, the S8 Handoff.
- **Done:** tests green; results in `results/`.
- **Added 2026-12-17 (user decision): optimality gap**, a separate item from the tests: doc 07 Evaluation Plan item 5. Exhaustive search over all 3^10 assignments (10 requests, 3 cars, seeds 1..10), each fixed in advance and simulated with the same route model and boarding times, gives W*; report (W − W*) / W* in % for all three methods. Needs a way to run the engine with a fixed assignment (an allocator that reads a list). An evaluation result, not a pass / fail test. Time it first: 59,049 runs × 10 seeds may take hours in Python; if so, use 8 requests (6,561 runs) and update doc 07 item 5. If S10 runs long, split it off as S10b.
- **From S2 (user decision):** review the provisional NFR-06/07/08 numbers against the measured runs; then decide whether to add an NFR "proposed method's average waiting time is at least X% below the baseline" with X set from the results.
- **Handoff:** `tests/` (unit, integration, system; fixtures B1/B2; output oracle in `tests/helpers.py`): 104 passed, 10 skipped (TC-006, 039 link, 040..045 → S11; TC-037/038 → S12), line coverage 97% (`.coveragerc` omits `view3d.py`). Python 3.13.15 `.venv` from `requirements.txt` / `requirements-dev.txt`. `RunController.run_batch` + `python -m app.elevator_sim.batch` → `results/evaluation/runs.json` + `comparison.md` (240 runs, ~4 min).
- **Results:** `best_insertion` has the lowest mean W in all 8 scenario × load cells (TC-019 passes); −4 % (inter_floor 10/min) to −27 % (up_peak 10/min) vs `nearest_car`; wins ≥ 9/10 paired seeds everywhere except mixed 10/min vs `eta` (6/10). `eta` is worse than `nearest_car` at 20/min in mixed, down_peak, inter_floor (+30 %). TC-046: 1,028 requests in ≤ 3.3 s.
- **Doc fixes:** STD TC-013 (retry IDs `R2.1`, and with one car an immediate second retry `R2.2` from the full-car bypass) and TC-048 row 12 (run ends with doors open, as TC-027); SRS matrix Status filled.
- **Open → S10b:** optimality gap (timed: ~31 ms per fixed-assignment run, so 3^10 × 10 seeds ≈ 5 h on one core) and the NFR review.

### S10b: Optimality gap + NFR review ✅ (needs S10)
- **Goal:** doc 07 Evaluation Plan item 5, and the S2 NFR decision.
- **Read:** doc 07 "Evaluation Plan", `results/evaluation/comparison.md`, `app/elevator_sim/batch.py`, the S10 Handoff.
- **Optimality gap:** an allocator that reads a fixed list (`request_id` root → car), exhaustive search over all 3^10 = 59,049 assignments, same route model and boarding draws; 3 cars = the first 3 cars of `config/simulation.json`, first 10 requests of `mixed` seed s, seeds 1..10. **Decided (user, 2026-12-18): N = 10 as in doc 07, `dt_s` = 0.1 (same as the main evaluation), run on all 8 cores with `multiprocessing.Pool`.** Measured on this laptop: 4.4 ms per run on 8 cores → ~4.4 min per seed, ~45 min for 10 seeds (run it in the background). For comparison: 1 core 17 ms per run (~3 h); `dt_s` = 1.0 is 8× faster but adds 1–5 s to W per assignment, so it was not chosen. Timing script to start from: `gap_timing.py` (S10 scratchpad; rebuild if gone: `Fixed` allocator + `simulate` from `tests/helpers.py`). Write the result to `results/evaluation/optimality-gap.md`.
- **NFR review (user decision):** measured NFR-06 ≤ 3.3 s for 1,028 requests (limit 60 s), NFR-07 27.6 fps (S8c), NFR-08 ran on Python 3.13.15: all hold. Ask whether to add "best_insertion mean waiting time ≥ X % below `nearest_car`" (the smallest measured gain is 4 %, inter_floor 10/min).
- **Done:** gap table for the three methods; NFR decision recorded in the SRS; 0 errors.
- **Handoff:** `python -m app.elevator_sim.gap config/run.json` (`app/elevator_sim/gap.py`: `FixedAllocator` reads `request_id` root → car; `multiprocessing.Pool`) → `results/evaluation/optimality-gap.md` + `.json` (per seed W*, the optimal assignment, each method's W and assignment). Full run: 20 min on 8 cores (not 45). Check: replaying a method's own assignment as a fixed plan gives the same W, so W* ≤ W.
- **Results (gap to W*, mean / max over seeds 1..10):** `nearest_car` 12.7 % / 26.4 %, `eta` 14.1 % / 28.1 %, `best_insertion` 7.7 % / 14.9 %. `best_insertion` hits W* on 1/10 seeds and is not best on every seed: `nearest_car` is lower on seeds 5, 6, 7 (W* on seed 7). Material for S13.
- **NFR decision (user, 2026-12-20):** NFR-06/07/08 kept, "provisional" note replaced by the measured values. Added **NFR-09** (Should, D-3): best_insertion mean W ≥ 4 % below `nearest_car` in every scenario × load (smallest measured gain 4.4 %, inter_floor 20/min); traced UC-04, SDD §2.4, TC-019; new test `test_tc019_nfr09_...`. The brief itself asks for no waiting-time target (only "test the method for total waiting time", To Do 8, and results, To Do 12). pytest 105 passed, 10 skipped; `check_docs.py` 0 errors.

### S11: ESP32 + BLE/WiFi link (To Do 11) ✅ (needs S7, S8)
- **Goal:** allocation on the ESP32 under `firmware/`; PC simulator sends each src-target request and receives the allocation; hardware-in-the-loop run.
- **Read:** `firmware/README.md`, `docs/06-design.md` (protocol, EDD-Firmware, EDD-Link), the S8 Handoff.
- **Done:** HIL run gives the same allocation as the PC run within the time budget.
- **Open decision (from S0 review):** does the ESP32 use the same allocation component as the PC, or its own implementation? Decide at the start of this card.
- **From S7 (ADR-5):** the firmware must compute in 64-bit floats (`double`) in the same order of operations as the PC, otherwise NFR-03 can fail. This rules out MicroPython with its default 32-bit floats, so factor it into the language choice. Also check the elevator ID format that S8 decided (string vs. index).
- **Decisions (user, 2026-12-20):** C++ port (not MicroPython); WiFi TCP with the board as its own access point (`192.168.4.1:3333`, station mode is a `secrets.h` switch); BLE not built (refused in the run file). Board: Waveshare ESP32-S3-Zero. Split: no board connected in this session → the on-board run is S11b.
- **Handoff:** `firmware/`: C++ core `lib/alloc/` (route + 3 methods + own JSON reader with `strtod`, static memory ~20 KB, no heap), `src/main.cpp` (AP + TCP, free heap every 100 allocations), `platformio.ini`, `host/host_service.cpp` (same core on the PC). PC: `app/elevator_sim/link.py` (`LinkClient`, `WifiTransport`, `LoopbackTransport`, `ProcessTransport`, `AllocationService` copy), HIL in `RunController` (`config/run-hil.json`, `esp32.address`, transport `loopback`), `LinkError` stops the run and output is kept; `python -m app.elevator_sim.parity`.
- **Results:** C++ core built on the PC with zig (`pip install ziglang`, scratch only) matches Python on all 218,991 decisions (3 methods × 4 profiles × 2 loads × seeds 1..10; `results/evaluation/esp32-parity-host.md`); TC-040 check through it: 627/627 ASSIGN rows, CSV byte-identical. pytest 144 passed, 5 skipped (TC-040/044-board/045 → S11b; TC-037/038 → S12). Docs 06/08/09, `firmware/README.md`, `app/README.md` updated; 0 errors.
- **Open → S11b:** never built for the ESP32 (no PlatformIO here): first `pio run` may need small fixes. ESP32 `strtod` correct rounding is assumed (newlib); the board parity run checks it.

### S11b: ESP32 on the board: flash + HIL run (To Do 11) ✅ (needs S11; needs the board connected by USB)
- **Goal:** flash the firmware on the ESP32-S3-Zero and run TC-040, TC-044 (board), TC-045; measure round trip and decision time against the doc 06 budget.
- **Read:** `firmware/README.md`, the S11 Handoff.
- **Steps:** install PlatformIO; `pio run -t upload` from `firmware/`; serial monitor; connect the PC to `elevator-esp32`; `python -m app.elevator_sim.parity config/run-hil.json --out results/evaluation/esp32-hil-run.md`; `--scenarios --seeds 1-2 --out results/evaluation/esp32-parity-board.md`; TC-044: reset the board mid-run (one reconnect); TC-045: heap lines in the serial log.
- **Done:** TC-040 PASS on the board; round-trip median/max and slowest decision recorded in doc 06 budget; STD/SRS matrix status updated; last To Do 11 box ticked; 0 errors.
- **Handoff:** firmware built and flashed without code changes (PlatformIO 6.2.0). Network (user decision): board in station mode on a home WiFi router, not its own access point; the round trips are for that setup. Reports: `results/evaluation/esp32-hil-run.md`, `esp32-parity-board.md`.
- **Results:** TC-040 PASS (627/627, CSV byte-identical, round trip median 12.3 ms, max 39.4 ms); 43,329 scenario decisions, 0 different (max round trip 107.9 ms, no timeouts); slowest decision 2.95 ms; TC-044 PASS (4 resets, one reconnect each; board gone → link error, exit 1); TC-045 PASS (no reset; heap constant on the scenario, 284 bytes lower after 43,956 allocations, then flat).
- **Fixed:** `parity config/run-hil.json --scenarios` never worked (no `generator`); use `config/run.json --transport wifi`, or a copy in `config/local/` (git-ignored) with the board's address.
- **Open:** access point mode not run on the board yet; the board is flashed for the home network, so flash it again and rehearse before the demo (doc 10, Known Issues).

### S12: Demo plan (3D simulation) ✅ (needs S8c)
- **Goal:** `docs/10-demo-plan.md`: demo script tied to UC/REQ, demo data, rehearsals, backup recording.
- **Read:** `docs/10-demo-plan.md`, `docs/04-use-cases.md`, the S8 Handoff.
- **Done:** 0 errors; one full rehearsal logged.
- **Handoff:** `docs/10-demo-plan.md` filled (6/6 sections, 0 errors): 10-minute script (small example → 3D view `config/run.json --view --speed 60` → request list → baseline `--method nearest_car` → prepared comparison + optimality gap → `parity config/run-hil.json` → schema error), each step tied to UC-01..06 / NFR-01, 03, 07, 09; release = code at `fa4129b`. Rehearsal 1 logged (2026-12-20, all steps pass, ESP32 step via `--transport process`).
- **Open:** (1) record the 3D backup video before the demo day; (2) board step passed in S11b, reflash for the demo network; (3) on the demo seed `eta` W 23,862 s < `best_insertion` 23,992 s (said up front; 10-seed table still favours best_insertion); (4) UC-06 3a fixed after the card (user decision, 2026-12-20): closing the 3D window stops the run, output written up to that moment, exit 1, as the code, doc 06 and TC-038.

### S13: Conclusion (To Do 12) ✅ (needs S10, S10b, S11, S11b, S12)
- **Goal:** `docs/11-conclusion.md`.
- **Read:** `docs/11-conclusion.md`, `docs/02-SoW.md`, results.
- **Done:** 0 errors.
- **Handoff:** `docs/11-conclusion.md` filled (4/4 sections), 0 errors, 0 warnings. Waiting-time table recomputed from `results/evaluation/runs.json`; pytest rerun: 144 passed, 5 skipped. D-1..D-7 all meet their criteria; the final submission criterion (README Quick Start on a clean machine) does not yet.
- **Stated openly in the doc:** `best_insertion` moves the cars 19 to 88 % more floors than `nearest_car`; one of the baselines is better in 5 of 10 optimality-gap cases; the NFR-09 limit was chosen after the measurement.
- **Decision (user, 2026-12-21):** the conclusion does not discuss working hours (the brief does not ask for them); the SoW keeps its estimates (03a slide 12). **Open:** → S14.

### S14: Submission check ✅ (needs S13)
- **Goal:** close the "Open before submission" list of `docs/11-conclusion.md`: (1) fill the 6 empty sections of `README.md`, with a Quick Start tried on a fresh clone; (2) upload the algorithm to the class repo ASG_3OOP_Algortihms (To Do 5, Q&A 1; confirm the folder name and content with the user first); (3) record the 3D backup video; (4) flash the board for the demo network and rehearse. (3) and (4) need the user; if the timebox runs out, split them off.
- **Read:** `README.md`, `app/README.md`, `docs/10-demo-plan.md` (Known Issues), `docs/11-conclusion.md` ("Open before submission"), `TODO.md`.
- **Done:** `check_docs.py` reports `README.md` 9/9 and 0 errors; the Quick Start works on a fresh clone; the last To Do 5 box is ticked; the finished items are removed from "Open before submission" in doc 11.
- **Handoff:** (1) done: `README.md` 9/9; every command except `--view` run in PowerShell on a fresh clone (129 passed, 20 skipped there; 15 of the skips need the firmware core built for the PC). The clone exposed a failing test (CRLF in the CSVs), fixed with `.gitattributes`. No license chosen: the README says to ask before reuse.
- **(2) done (user decision, 2026-12-21: algorithm and simulator):** `Aviya_Cohen/` pushed to the class repo at `3207d4b`: `app/elevator_sim/` unchanged, `config/`, `schemas/`, `data/`, `results/`, its own README and `example.py`; no docs, tests or firmware. It is a copy: after a change to `app/elevator_sim/`, update it there too.
- **Split:** (3) and (4) → S14b.

### S14b: Demo day preparation ⬜ (last card, after S25; **belongs to assignment 3, must be done, on `main`**; needs S12, S11b; needs the user, the board and the demo network)
- **Goal:** record the 3D backup video (`python -m app.elevator_sim config/run.json --view --speed 60`); flash the board for the demo network (access point mode, never run on the board, or station mode); full rehearsal 2.
- **Read:** `docs/10-demo-plan.md`, `firmware/README.md`, the S11b and S12 Handoffs.
- **Done:** rehearsal 2 logged in doc 10 with the board on the demo network; the video plays on a second device; both items removed from "Open before submission" in doc 11.
- **Handoff:**

### S15: Classmate comparison and the reorder experiment ✅ (needs S13)
- **Goal:** compare our results with a classmate's on their building and requests; test a middle way between the direction rule and free reordering.
- **Read:** `results/evaluation/classmate-comparison.md`, `results/evaluation/reorder.md`, doc 07 ADR-6.
- **Done:** comparison and experiment recorded in results, ADR-6, doc 11; 0 errors.
- **Handoff:** Same car for all 251 requests; the classmate's 11 % lower W comes only from the stop order (64 passengers rode the wrong way; max 392 s against our 290 s). `app/elevator_sim/reorder.py` (PC only, not in REGISTRY) adds `reorder_bounded` / `reorder_free`: every insertion position, same Delta W; the engine takes an optional `planner`, and behaves as before without one. Result: no gain (at 20 calls/min W up to +7.5 %, max up to +74 %); ADR-6 keeps the direction rule. 155 passed, 5 skipped.
- **Decisions (user, 2026-12-22):** the direction rule stays; the balance between minimal W and realistic service is the core question → S16.
- **Open:** the classmate's files are in `data/classmate/` (no name), with `run-classmate.json` for `--extra`. The class repo copy `Aviya_Cohen/` predates the engine `planner` hook; update it only if the user asks.

### S16: Whole-route re-planning experiment ✅ (needs S15)
- **Goal:** a PC-only method that, on every new request, re-orders all stops not yet served (not only the new request's position), never against the direction of a passenger on board, and keeps stops whose doors are open first. It is scored with the doc 05 objective. Use a fast heuristic, for example re-insert the pending pickups one by one in the best order, or a few improvement passes. Measure W, max, p95 and wrong-way riders against `best_insertion` on the 80-run plan and on the classmate building (`--extra data/classmate/run-classmate.json`).
- **Read:** the S15 Handoff, doc 07 ADR-6 and "Route model", `app/elevator_sim/reorder.py`, `app/elevator_sim/route.py`, `app/elevator_sim/engine.py` (`ElevatorCar.assign`, `advance`), `tests/unit/test_reorder.py`, `results/evaluation/reorder.md`.
- **Done:** the method in `reorder.py` (or a sibling module), with tests (rule kept, every passenger arrives, default engine unchanged); results table in `results/evaluation/`; ADR-6 and doc 11 updated with the outcome; full pytest and `check_docs.py` at 0 errors. Stay PC only: no firmware or REGISTRY change unless the user decides it after seeing the results.
- **Handoff:** `app/elevator_sim/replan.py` (PC only, not in REGISTRY): `replan` takes out every movable waiting passenger and re-inserts them (3 orders + 1 improvement pass), never against a rider, keeps the doors-open stop first, and scores routes by the sum of estimated drop-off times. It needs each passenger's pickup and drop-off, so the allocator reads the engine cars (`attach`). The engine accepts a planner with `whole_route = True` that returns a new stop list. Fixed on the way: a passenger moved into the stop whose doors are open boards at once (`test_passenger_moved_into_the_open_stop_boards_at_once`). Result (`results/evaluation/replan.md`): 0 wrong-way riders, but W -1.0..+0.1 % at 10/min and +0.3..+3.0 % at 20/min; max about twice as long at 20/min; classmate building W +3.7 %, max 795 s against 290 s. Reason: Delta W has no term for the time already waited, so new calls keep moving a passenger back. ADR-6 and doc 11 updated; the direction rule stands. 163 passed, 5 skipped; check_docs 0 errors. Not committed.
- **Open:** future work in doc 11 is now "bound how long a passenger can be moved back" (age term or limit). The class repo copy `Aviya_Cohen/` does not have the new engine hook; update it only if the user asks.


### S17: Lower W under the direction rule: reassignment and a long-wait penalty ✅ (needs S16)
- **Goal:** two PC-only levers from the literature that keep the direction rule, each measured against `best_insertion` on the 80-run plan and the classmate building (W, max, p95, wrong way, wall s), and both together:
  - **(a) Reassign waiting passengers.** On every new request, the waiting passengers who have not boarded are offered again to all cars, and one moves only if W goes down. A passenger can no longer move once their car brakes for their floor (as in the KONE EDP paper: reassignment is allowed until the car starts to decelerate). Doc 11 already lists this as future work.
  - **(b) Long-wait penalty.** In `replan`, score each passenger by a growing function of the expected waiting time, for example W plus lambda times the sum of squared waits (as in Otis patent US 7,475,757), so that new calls stop pushing the same passenger back. Try 2-3 values of lambda; the result is still reported in W.
- **Read:** the S16 Handoff, `app/elevator_sim/replan.py`, `app/elevator_sim/engine.py` (`assign`, `_drop_plan`, `SimulationEngine._release`), `results/evaluation/replan.md`, doc 07 ADR-6.
- **Sources:** KONE, "The Elevator Dispatching Problem" (https://sal.aalto.fi/publications/pdf-files/ejor2016_public.pdf); US 7,475,757 "Elevator dispatching with balanced passenger perception of waiting"; Hiller and Tuchscherer, exact re-optimization on every new passenger (https://drops.dagstuhl.de/entities/document/10.4230/DagSemProc.09261.11), background only.
- **Done:** the methods in a PC-only module with tests (the rule is kept, every passenger arrives, the default engine is unchanged); a results table in `results/evaluation/`; ADR-6 and doc 11 updated (a new ADR if a method is adopted); full pytest and `check_docs.py` at 0 errors. No firmware or REGISTRY change unless the user decides it after seeing the results. Note: in a destination-dispatch system the passenger sees the assigned car, so reassignment needs a new display (an ADR-level decision).
- **Handoff:** `app/elevator_sim/reassign.py` (PC only, not in REGISTRY; `engine.py` untouched: `ReassignCar` / `ReassignEngine` are subclasses) has `reassign`, `replan_l<lambda>` and `both_l<lambda>` (lambda 0.005 and 0.02; 0.1 dropped after a pilot). A moving car that loses its stop brakes to the next floor with its doors closed.
  Result (`results/evaluation/reassign.md`, W at 10 / 20 calls/min against `best_insertion`): `reassign` -3.5 % / -7.1 %, but max +12..+52 % at 20/min; both with lambda 0.005 -4.0 % / -8.9 %, with a lower max in every scenario; 0 wrong-way riders. Classmate building: `reassign` -2.1 %, both +4.2 %. ADR-6 and doc 11 updated. 180 passed, 5 skipped; check_docs 0 errors.
- **Decision (user, 2026-12-22):** no reassignment: once a passenger has been given a car, it does not change. `best_insertion` stays the method; the experiment only shows what the promise costs. ADR-6 and doc 11 say so.

### S18: A better choice at call time: load-aware cost, stop order, and floor ranges ✅ (needs S17)
- **Goal:** lower W while every allocation stays final (user decision, S17: a passenger never changes car) and no rider goes the wrong way. PC only, each part measured alone and together against `best_insertion`:
  - **(a) Load-aware cost.** Today the cost is Delta W of the passengers already known. Add a price for the work the choice leaves to the car, because it also delays later calls, for example mu times the increase of the car's remaining route time. Try 2-3 values of mu.
  - **(b) Stop order.** (a) together with the whole-route re-planning and long-wait penalty of S17 (`replan_l0.005`), without reassignment.
  - **(c) Floor ranges.** Run the methods on the classmate building as it is and with both cars serving every floor. The ranges come from the building file (`served_floors`), not from the algorithm; in our building every car already serves all floors.
- **Known so far:** one unsaved check on the classmate building (251 requests). With ranges, 139 requests can only use E1: `best_insertion` W 25,473, max 290 s. Without ranges: `best_insertion` W 21,020 (-17.5 %), max 193 s; `replan_l0.005` W 20,077 (-21.2 %), max 257 s. (c) must reproduce these numbers.
- **Read:** the S17 Handoff and Decision, `app/elevator_sim/reassign.py`, `app/elevator_sim/replan.py`, `app/elevator_sim/allocation.py`, `results/evaluation/reassign.md`, `data/classmate/README.md`, doc 07 "Cost function", ADR-3 and ADR-6.
- **Done:** the methods in a PC-only module with tests (allocations final, no wrong-way rider, every passenger arrives, the default engine unchanged); mu chosen on other seeds than 1..10, then the 80-run plan and both versions of the classmate building; a results table in `results/evaluation/` with W, p95, max and wrong way; doc 07 (a new ADR if a method is adopted) and doc 11 updated; full pytest and `check_docs.py` at 0 errors. No firmware or REGISTRY change unless the user decides it after seeing the results. Present the building without ranges as a what-if, not as a fair comparison with the classmate's result, which was made with the ranges.
- **Handoff:** `app/elevator_sim/load_aware.py` (PC only, not in REGISTRY; `reassign.py` got an optional `mu`, 0 by default) has `load_m<mu>` and `replan_l0.005_m<mu>`; mu 0.5 and 1 come from pilots on seeds 11..15. Result (`results/evaluation/load-aware.md`, W at 10 / 20 calls/min against `best_insertion`): `load_m0.5` -3.6 % / -3.9 %, `load_m1` -1.1 % / -6.1 % with a lower max at 20/min in every scenario; re-planning adds at most 1.3 points. Weak spot: up-peak 10/min gets worse (+3.6 % / +13.5 %, 0/10 seeds).
  Classmate building: about 0 % with the ranges (139 of 251 requests can only use E1); the "Known so far" numbers are reproduced exactly; without ranges `load_m1` W 19,362. 0 wrong-way riders, no change of car. ADR-6 and doc 11 updated. 191 passed, 5 skipped; check_docs 0 errors.
- **Open (user decision):** keep `best_insertion`, or adopt the load-aware cost (new ADR, REGISTRY, firmware and parity run; the `alloc` message already has the data).

Cards S19 to S25 follow [PLAN-S19-S25.md](PLAN-S19-S25.md) (approved 2026-12-23). Each one starts only when the user asks for it.

### S19: Weighted objective and browser simulator: problem, requirements, ADR-7 (docs only) ✅ (needs S18)
- **Goal:** put the lecturer's clarification into the documents: the official goal is minimal W, also at the expense of the passenger in the cabin. Doc 05: W stays the objective; add the weights P_floor (floor wait) and P_cabin (time in the car) as an operating preference, show that only their ratio matters (so 0.5 / 0.5 equals 1 / 1), and make constraint 7 (direction rule) an option. Doc 07: ADR-7 (weights, detours allowed) supersedes the decision of ADR-6; keep the history of the experiments. Docs 02, 03, 04 and README: the browser simulator is in scope.
- **Read:** `.claude/sessions/PLAN-S19-S25.md`, the S18 Handoff, docs 02, 03, 04 (use-case list), 05, doc 07 "Cost function" and ADR-3 / ADR-6, README "Scope".
- **Done:** new requirements use the free IDs only (REQ-09, REQ-26..29, NFR-10; no feature F7); every new ID is in the traceability matrix as not yet tested; allocations stay final (REQ-21); `check_docs.py` at 0 errors.
- **Needs the user:** reads and approves the wording.
- **Handoff:** Doc 05: W stays the goal; weighted score J, proof that only the ratio matters, weights normalized to sum to 2; constraint 7 is an option (`allow_detour`). Doc 07: ADR-7 supersedes the ADR-6 decision; preset values are starting points; `best_insertion` stays official until the S20 gate.
  New IDs: REQ-09 (runs in the browser), REQ-26 (weights), REQ-27 (detour switch), REQ-28 (4 presets), REQ-29 (change during a run), NFR-10 (same results as Python), UC-07, D-8, M4, R-8, R-9. The 30 frames / s target is in the D-8 criterion, because only one NFR ID was free.
  `check_docs.py`: 0 errors, 2 expected warnings (REQ-09, REQ-26..29 have no component in doc 06 and no test case yet); each of S20 to S23 closes its own IDs in docs 06, 09 and the SRS matrix.
- **Decided (user):** switching detours off during a run keeps the planned stops; the direction rule applies to new requests only (UC-07, 3a). The M4 hours stay as a rough estimate.
- **Open:** doc 11 still describes the direction rule and D-1..D-7 as the final state (S24).

### S20: The `weighted` method in Python, tuning and results ✅ (needs S19)
- **Goal:** `app/elevator_sim/weighted.py`: minimize P_floor x (pickup - call) + P_cabin x (arrival - pickup) plus the S18 route-time price mu, over every insertion position; `allow_detour` decides whether a rider may be carried away from the target. Weights are normalized to sum to 2, each between 0.1 and 1. Per stop the score needs only the on / off counts, so the `alloc` message already has the data.
- **Read:** the plan file, the S19 Handoff, `reorder.py` (`candidate_insertions`, `route_ok`), `load_aware.py` (`route_end`), `allocation.py` (`stop_times`, `REGISTRY`), `engine.py` (`planner`, `assign`), `run.py`, `batch.py`, `gap.py`, `schemas/run-config.schema.json`, `results/evaluation/load-aware.md`.
- **Done:** run-file fields `floor_weight`, `cabin_weight`, `allow_detour`, `load_price`; the four presets of the plan with final values; tuning on seeds 11..15 only, including a mu that depends on the load (light up-peak is the weak spot of S18); then the 80-run plan and the classmate building against `best_insertion` and `load_m0.5` in `results/evaluation/weighted.md`, always with the unweighted W and the wrong-way count; tests: equal weights with mu 0 and no detours score a route like Delta W, 0.5 / 0.5 and 1 / 1 give identical runs, no detours means 0 wrong-way riders, every passenger arrives, no change of car; docs 07, 08, 09 updated; full pytest and `check_docs.py` at 0 errors.
- **Gate (user decision):** the method becomes the official one only if its W is below `best_insertion` at both loads. If detours do not help, report it and try whole-route re-planning without the direction rule (`replan.py`) before deciding. S15 showed that dropping the rule alone raised W in most heavy-load scenarios.
- **Handoff:** `weighted.py` (`WeightedAllocator`, `PRESETS`, `planner`), `weighted_eval.py`, run-file fields, TC-049..TC-052. The car's stop order comes from `planner(car, request, building state)`, called with the same snapshot as the allocation.
  Load price: mu = `load_price` (0.25) x people on board or waiting / cars, so it needs all cars of the snapshot. Final presets: 0.5 / 0.5, 1 / 0.6, 0.6 / 1, 0.5 / 0.5 (0.4 cost too much W).
  Result against `best_insertion`: Balanced -5.3 % (10/min) and -7.2 % (20/min), so the measured gate condition is met; Classic (no detours) -4.0 % and -6.2 %. Weak spots: light up-peak +1.3 %, classmate building only -0.6 %.
  For S21: `weighted` never sends a passenger to a full car (0 retries), so the full-car scenario needs `best_insertion` or `eta` to show a retry. For S25: a route can exceed 2N stops (longest measured: 22); the firmware, the loopback transport and `parity.py` still have three methods (`BOARD_METHODS`).
- **Decided (user, 2026-12-23):** `weighted` / Balanced is the official method. `config/run.json` uses it; the batch now has 4 methods (320 runs, `--jobs`), the gap has it too (4.7 % against 7.7 %; `--reuse-optimum` skips the search); docs 03 and 06 to 11 and the READMEs follow. The board and `config/run-hil.json` stay on `best_insertion` until S25.
- **Open:** the demo must be rehearsed again with the new default (doc 10).

### S21: JavaScript engine that matches Python ✅ (needs S20)
- **Goal:** `web/engine/`: `route.py`, `engine.py` and the methods as ES modules without any display code, plus a live request generator. GitHub Pages cannot run Python.
- **Read:** the plan file, the S20 Handoff, `route.py`, `engine.py`, `allocation.py`, `weighted.py`, `requests.py`, doc 06 "Algorithms and Data Structures", doc 08.
- **Done:** a Python script exports requests, boarding draws and the expected events; `node --test` compares every allocation exactly and every event time within 1e-6 s, for all presets and at least one full-car scenario; docs 06, 08, 09 updated; `check_docs.py` at 0 errors.
- **Handoff:** `web/engine/` (ES modules, no display code; import from `index.js`): `Building(config)`, `createAllocator(name, building, { settings: PRESETS.balanced })`, `SimulationEngine` (`addRequest`, `step`, `setAllocator`, `onEvent`, `snapshot`, `cars`), `LiveTraffic` (`until(t)`, `set`). Same class and event names as Python, camelCase fields.
  Parity: 18 committed cases (`python -m app.elevator_sim.export_web`), 6,274 allocations, 1,979 retries, time difference 0 s; a wider sweep of 212 runs also gave 0 s. After any change in `engine.py`, `route.py` or a method: change the port and export again. Run: `node --test "web/test/*.test.js"`.
  For S22: waiting passengers of a car are in `car.stops[].board`, riders in `car.passengers`; doors: `car.phase` and `car.phaseEnd`. `engine.passengers` keeps everyone who ever called, so an endless run grows slowly.
  For S23: `setAllocator` applies new settings to later calls only; `LiveTraffic` calls are frozen, so give the same ones to each copy in compare mode. "Full day" and the live metrics (W, wrong-way count) are not built. At overload a decision can take up to about 46 ms (65 stops per car), so a frame can be late.
- **Open:** REQ-28 stays a WARN in `check_docs.py` until S23.

### S22: 3D city scene in the browser ✅ (needs S21)
- **Goal:** `web/`: a street with several buildings (transparent floors, glowing cars, opening doors, waiting passengers in the colour of their car, light that follows the hour of the day), with orbit, zoom and click to focus. three.js is stored in the repository with its license (no CDN); drawing uses `InstancedMesh`.
- **Read:** the plan file, the S21 Handoff, `web/engine/`, `view3d.py` (what is shown), doc 06 §2.8.
- **Done:** runs from a local web server; at least 30 frames / s with 4 buildings of 20 floors and 4 cars, measured and written down; `web/README.md` (local run, code structure, license); doc 06 updated; `check_docs.py` at 0 errors.
- **Needs the user:** an opinion on the look.
- **Handoff:** `web/index.html` + `main.js` (page), `sim/world.js` (`World`, `BuildingSim`, `buildingConfig`), `scene/` (`CityScene`, `Tower`, `Street`, `layout.js`), three.js 0.188 in `vendor/three/`. SDD 2.11, EDD-WebView, TC-055, TC-056. Local run and address options: `web/README.md`.
  Measured: 60 frames / s (screen limit) with 4 x 20 x 4 and also with 6 x 60 x 8, about 3 ms of work per frame, on Intel UHD in headless Chrome. A real phone was not measured.
  For S23: to change one building, put a new `BuildingSim` in `world.sims` and call `scene.setBuildings(world.sims)` (the others keep running; the camera goes back to the street). Live changes: `sim.traffic.set(...)`, `sim.engine.setAllocator(...)`, `world.speed`, `world.paused`. For compare mode, give `BuildingSim` a shared traffic source: today each one makes its own.
  The page already has a time-of-day slider (light only, 60 x faster than the simulation) and building buttons; the texts are English only and live in `index.html` and `main.js`.
- **Decided (user):** the look is approved; people were made larger (`PERSON` in `layout.js`).

### S23: Live control panel, presets and compare mode ✅ (needs S22)
- **Goal:** everything can be changed during the run. City: 1..6 buildings, 5..60 floors, 1..8 cars (a structure change restarts only that building). Traffic: requests per minute; morning, noon, evening, inter-floor, or a full day. Algorithm: the two sliders (default 0.5 / 0.5), the four presets with a real-life explanation, and the switch "🚀 כולם מגיעים מהר יותר" (detours allowed). Compare mode: the same building and passengers side by side with different presets and live W, mean, floor wait, ride, max and wrong-way count.
- **Read:** the plan file (method, presets, switch text), the S22 Handoff, `web/`, `results/evaluation/weighted.md`.
- **Done:** traffic, weights, switch and presets change without a restart; pause, speed, an overload sign when the queue keeps growing, a link that keeps the settings, Hebrew and English; explanations agree with the measured results; user guide in `web/README.md`; doc 09 updated; engine tests and `check_docs.py` pass.
- **Needs the user:** an opinion on the panel.
- **Handoff:** `web/ui/` (`panel.js`, `texts.js` in both languages), `web/sim/` (`city.js` applies the panel's choices, `settings.js` limits + full day + link, `metrics.js` live figures + overload sign). SDD 2.11, EDD-WebView, TC-057..TC-059, user guide in `web/README.md`. REQ-28 has a component and tests now.
  Controls act on the building in view, or on all in the street view; in compare mode on the chosen copy. Live W counts passengers under way with their time so far, so copies compare fairly.
  The percentages in the preset texts are checked against `weighted.md` by `panel.test.js`: if the results change, the texts must follow. The detour switch saves about 1 % on average; its help text says so.
  For S24: link for a demo, for example `?b=20_4_noon_20_0.5_0.5_1&compare=0&c=0.5_0.5_1&c=0.6_1_0&speed=16&lang=he`. CI: `node --test "web/test/*.test.js"`; `panel.test.js` reads `results/evaluation/weighted.md`.
- **Open:** the user's opinion on the panel; a real phone and the clipboard button in a normal browser were not tested.

### S24: Publish on GitHub Pages ✅ (needs S23)
- **Goal:** `.github/workflows/pages.yml` runs the tests and publishes `web/`; a link and a picture at the top of `README.md`; `app/README.md` and docs 06, 09, 10, 11 updated.
- **Read:** the plan file, the S23 Handoff, `README.md`, docs 10 and 11, `web/README.md`.
- **Done:** the public link works on a computer and on a phone; the demo script uses it; `check_docs.py` at 0 errors.
- **Needs the user:** Settings → Pages → Source: GitHub Actions, and approval to push to `main` (the page will be public).
- **Handoff:** Public page <https://aviya1221.github.io/ASG3_OOP/>, published by `.github/workflows/pages.yml`: a push to `main` that changes `web/` runs the JavaScript tests, then publishes `web/` without `test/`. Pages source is set to GitHub Actions. TC-060 passed (computer: headless Chrome, 60 fps; phone: tried by the user). README has the link, a day-long animation and three ready scenes (`docs/images/`); doc 10 has a browser step at 7:30 (the ESP32 step moved to 8:45); doc 11 has D-8, M4, R-8, R-9.
  After the user's review of the S23 panel: the status card is small and can be folded, and a table sets floors and cars per building.
- **Open:** rehearse the new demo script (S14b); the frame rate on a phone was not measured.

### S25: The `weighted` method on the ESP32 ⬜ (**belongs to assignment 3, must be done, on `main`**; needs S20; needs the board connected by USB)
- **Goal:** `firmware/lib/alloc/` gets `weighted`; the weights, the switch and mu travel in `hello` (protocol version 3); `link.py` and `parity.py` follow. The board only chooses the car; the PC keeps the stop order. Until then the board stays on `best_insertion`.
- **Read:** the plan file, the S20 Handoff, `weighted.py`, `firmware/lib/alloc/`, `link.py`, `parity.py`, `firmware/README.md`, doc 06 (protocol).
- **Done:** 100 % parity with the PC on the host build and then on the board; docs 06, 09, 11 and `firmware/README.md` updated; `check_docs.py` at 0 errors. Mandatory (user, 2026-12-28): it may not be dropped.
- **Handoff:**

Cards S26 to S31 are the paper comparison in `final-project-assignment-3/` (user request, 2026-12-23). Working rule (user): the user takes part in every step. Explain in Hebrew, in full ordered parts, do one step, show the result, stop and wait for an answer. Commit on the branch `final-project`, never on `main`, which holds assignment 3 only (user, 2026-12-28); push only when the user asks.

### S26: Paper comparison: benchmark, our rule and Dynamic Zoning ✅ (needs S20)
- **Goal:** choose a paper to compare with, and get both methods running in one simulator.
- **Done:** published results reproduced; our rule and the rival implemented with tests; assumptions written down.
- **Handoff:** Rival: Dynamic Zoning (Chan, So & Lam), implemented from the PDF (kept local, not in Git). Arena: `liftsim` (Vallavaraj 2026) at a fixed commit, downloaded by `fetch.py`; 216 sampled runs of DCS and ETDQ equal the published ones exactly.
  `ours.py` = the DCS rule + our load price, no detours; with price 0 it is identical to DCS. `zoning.py` = equations 1 to 5, exact search, three rules for passengers between zones. 80 tests pass. No performance number has been looked at yet.
  All agreed assumptions, with English wording for the paper: `final-project-assignment-3/notes/experiment-assumptions.md`. Explanation the user approved: `notes/dynamic-zoning-explained.md`.
  Gemini's summaries of the paper had errors (equation 1 normalised, the 3/4 of equation 5 missing); trust the PDF only. Venue and year are not in the PDF and must be verified before citing.
- **Setup on a fresh clone:** in `final-project-assignment-3/`: `py -3.13 -m venv .venv`, install `requirements.txt`, run `fetch.py`. Tests: `.venv/Scripts/python -m pytest test_ours.py test_zoning.py`.

### S27: Pilot: settings for both methods ✅ (needs S26)
- **Goal:** on pilot passengers only (seed key 9999 plus a repetition number, never the official key 2027), choose (a) the rule for passengers between zones that suits Zoning best and (b) our load price from 0.1, 0.25, 0.5 and 1; then a first look at who leads, by building, pattern and load.
- **Read:** the S26 Handoff, `final-project-assignment-3/notes/experiment-assumptions.md`, `bench.py`, `ours.py`, `zoning.py`, and `passengers` in `test_ours.py`.
- **Rules:** up-peak and down-peak only (36 scenarios); measure RT900 with `summarise`, `T_END` 4500 s; write the selection rule down before looking at the numbers (lowest mean relative RT900); one load price for all scenarios, because our method does not know the traffic pattern.
- **Done:** `pilot.py` and its results file; tables shown to the user, losses included; the user chose both settings; the effect of rule (a) is written in the assumptions file.
- **Needs the user:** both choices, and whether to try an improvement (at most two tries, for example a soft preference for zones).
- **Handoff:** Settings (user, 2026-12-27): Zoning uses `between_zones="faster"`, our method uses `load_price=0.1` (now the default of `OurSim`). `pilot.py` has the modes `rules`, `compare` and `prices`; results in `results/pilot-*.csv`. A code review found two mistakes in `faster` that weakened Zoning (full cars, passengers left behind); fixed, with tests.
  First comparison with price 0.25 (5 repetitions): mean RT900 difference +0.1 %, a draw. Higher prices were worse. With 0.1: -5.2 % (between -0.4 and -8.2 % per repetition), 30 of 36 scenarios won; down-peak -20.1 %, up-peak +9.7 %. The order of the experiments is in `notes/pilot-log.md`.
  Weak spot: up-peak at load 1.15 and above (up to +148 %, B2 at 1.3), because our cars make about twice as many stops per trip. The second improvement try and the Zoning that detects the pattern (assumption 3) were dropped by the user.
  For S28: our method is slow in heavy load, so run in parallel (`run` in `pilot.py`), in the background. For S31: 0.1 is the lowest price tested, so the price may add little over DCS.

### S28: Protocol and official run ✅ (needs S27)
- **Goal:** freeze the settings in `PROTOCOL.md`, then run both methods on the official passengers (36 scenarios, 20 repetitions).
- **Read:** the S27 Handoff, the assumptions file, `bench.py`.
- **Done:** the user approved the protocol before the run; win rule fixed in advance: mean relative RT900 difference against Zoning with a paired bootstrap 95 % interval that excludes 0; wins and losses per scenario and waiting time (R600) reported too; results file committed.
- **Handoff:** `PROTOCOL.md` approved and committed before the run; `official.py` (`trial`, `run`, `report`) did the 1,440 runs once, in 5 minutes. Results: `results/official.csv` (tables: `official.py report`). The trial repeated 360 pilot runs exactly; 95 tests pass.
  Result: our method won by the fixed rule. Mean RT900 difference -4.3 % (95 % interval -5.3 to -3.2), 28 of 36 scenarios. Down-peak -20.1 % (18 of 18), up-peak +11.6 % (10 of 18). Wait R600 -12.7 %; passengers above 900 s: 0.06 % ours, 1.18 % Zoning.
  Losses: up-peak only, from load 1.0 in B2 and B3 and from 1.15 in B1; the largest is B2 at 1.3, +154.5 %. Always report morning and evening next to the overall number.
  Decisions (user): only the repetitions are resampled; bug fixes are logged in the protocol, not in the paper; all work is on the branch `final-project`.

### S28b: Why our method loses in heavy up-peak ✅ (needs S28; user request, 2026-12-28)
- **Goal:** explain with measurements from inside the runs why our method starts to lose to Zoning in the morning, and keep the numbers that the paper needs.
- **Read:** the S28 Handoff, `ours.py`, `zoning.py`, `official.py`, `external/liftsim/liftsim/` (the simulator).
- **Done:** the cause is measured, not guessed, and the user understood it; data file and script committed. The settings and the official results do not change.
- **Handoff:** `diagnose.py` repeats the official runs with a log of every lobby departure (1,440 of 1,440 equal the official results); data in `results/official-diagnosis.csv`, explanation and English wording in `notes/why-we-lose.md`.
  Cause: in the morning our cars leave the lobby with more target floors (B2 at 1.3: 6.6 against 3.6), so a round trip is longer (156 s against 109 s) and full cars take 99 people per 5 minutes while 111 arrive. The queue grows. In the evening Zoning loses because its top zone is overloaded (B2 at 1.3: RT900 337 s against 68 s in its best zone).
  Not proven: that repeated choices after a full car break the grouping. The analysis was made after the results were seen; say so in the paper.

### S29: Charts ✅ (needs S28)
- **Goal:** the 3D chart (load, floors, RT900; one surface per method, one panel per pattern) as PNG and interactive HTML, and a heat map of the difference per scenario.
- **Also:** one figure of the cause of the up-peak losses, by load: target floors per departure, round-trip time, people taken from the lobby against people arriving (user, 2026-12-28).
- **Read:** the S28 and S28b Handoffs and results, `notes/why-we-lose.md`; use the `dataviz` skill.
- **Done:** the user approved the charts; every value comes from the results file.
- **Handoff:** `charts.py` (page template `charts-page.html`) draws everything in `charts/` from the results files; all 36 scenarios equal `official.py report`. The user approved each chart: `rt900-surface.png` and `.html` (3D; the page works offline), `rt900-difference.png` (heat map), `uppeak-cause-b2.png` and `uppeak-cause-all.png` (cause).
  Decisions (user): blue = our method, orange = Zoning; every chart carries its own reading guide and the RT900 definition; heat map colour stops at 40 %; the paper shows the B2 cause chart, says that the pattern repeats in B1 and B3, and points to the full version in the folder.
  For the paper: the "fewer people taken" step explains the jump at 1.3, not every loss (B2 at 1.15: 98 against 99 people taken, still +25.5 %); at 1.3 in B1 Zoning cannot keep up either (75 of 83). Differences near the crossing (-1.0 to +2.4 %) are close to a draw.
  Load is a percentage of the calculated up-peak capacity, also in the evening: say so. The buildings differ in cars, car size and speed, not only in floors.

### S30: The paper against Dynamic Zoning 🚫 (stopped, replaced by S32 to S37)
- **Handoff:** On 2026-12-28 the user changed the direction: the paper compares our method with the algorithm of the paper that has a benchmark and public code (`liftsim`, Vallavaraj 2026), not with Dynamic Zoning, which has neither. The approved outline, abstract and charts were for the old comparison. Code, results and notes of S26 to S29 stay in Git; Zoning is at most mentioned in the literature review.

### S31: Short addition on the load price 🚫 (replaced by S32 to S34, where it is the main subject)

Cards S32 to S37 are the new paper comparison: our method against **DCS**. Same folder, same working rule and same branch as S26 to S31.

**Decided by the user (2026-12-28):** DCS is the method we compare with, and all passengers are equal. DCS-P0, the other rule of the same paper, is meant for passengers with access requirements and is outside our scope. The paper explains the difference between DCS and DCS-P0 in about two lines, in the detailed description of the algorithm, and then keeps to DCS.
**What this means:** without priority passengers DCS-P0 is identical to DCS, and our method with load price 0 is identical to DCS. Every difference in the results therefore comes from the load price. Say openly in the paper that DCS is the baseline of that study, not its new contribution.
**Wording for the paper (draft):**
> The study defines two rules. DCS gives each passenger to the car with the lowest sum of the passenger's own time to destination and the delay to the car's other passengers. DCS-P0 differs only for passengers with priority, such as wheelchair users: it ignores the delay that they cause to others, and it can move other passengers to another car to make room for them. Our problem has no priority passengers, and without them the two rules are identical, so we compare our method with DCS.

### S32: Protocol for ours against DCS ✅ (needs S29)
- **Goal:** fix the question, methods, scenarios, passengers, measures and rules before any new run.
- **Read:** `PROTOCOL.md`, `notes/experiment-assumptions.md`, `notes/pilot-log.md`, `bench.py`, `ours.py`.
- **Known before the run, must be declared:** on the published passengers (up-peak and down-peak, 36 scenarios) our method with price 0.1 has a mean RT900 3.9 % below DCS (95 % interval 3.5 to 4.3), 31 of 36 scenarios; up-peak -1.3 %, down-peak -6.5 %. DCS is ahead in heavy up-peak (up to +6.5 %, B2 at 1.15). Up to load 1.0 the gain tends to grow with the building.
- **Scale (user, 2026-12-28):** many buildings and many load prices; the submission date does not limit the plan for now.
- **To decide with the user:** a new passenger key, because the published streams were already seen; lunch traffic (Zoning was the reason to leave it out); larger buildings (proposal: up to 40 floors and 8 cars; the current board firmware is limited to 8 cars and 64 floors); the list of load prices (proposal: 0, 0.05, 0.1, 0.25, 0.5, 1, with 0.1 as the main setting).
- **Done:** protocol and assumptions approved by the user and committed before the run.
- **Handoff:** `PROTOCOL-DCS.md`, committed before the run (7aae805). The user approved the design (20 buildings, 8 load prices, two stages, 20 repetitions) and asked to run both stages without waiting; the user has not read the text yet, so go over it together.
  `core.cpp` with `fast.py` makes the choice of the car in C++, with the same choices as Python; `grid.py` is the experiment. `grid.py verify`: load price 0 equals the published DCS results in 1,080 of 1,080 runs, and C++ equals Python in 60 of 60 runs over the 20 buildings (127,303 choices).
  The search chooses the price by a fixed rule; section 9 of the protocol lists the patterns seen in it, before the check runs on new passengers. `core.dll` is not in Git; the build command is in `fast.py`.

### S33: Large-scale run ✅ (needs S32)
- **Goal:** run the approved protocol once and save every run in one results file.
- **Done:** the checks of the protocol pass; load price 0 equals DCS; losses are reported like wins.
- **Handoff:** Search (57,600 runs, 42 min) and check on new passengers (21,600 runs, 16 min), both without problems; `results/grid-search.csv.gz`, `results/grid-check.csv.gz`. Load price chosen by the rule: **0.15** (0.1 is almost the same). Summary, tables and wording for the paper: `notes/dcs-results.md`.
  Result of the check: mean RT900 5.2 % below DCS (5.0 to 5.4), wait R600 -14.4 %, 330 of 360 scenarios. Lunch and evening: 240 of 240. Morning: -4.6 % up to load 1.0, +9.3 % above it, largest loss +67 % (10 floors, 8 cars, 1.3).
  Six of the seven patterns written down before the check held; pattern 7 (where the largest losses are) did not. Price 0.25, the project's value, is better at low load and much worse in overloaded up-peak.
  Second review: the result was recomputed without `grid.py`, and 70 of 70 repeated runs of the original Python code were equal. Price 0 was compared with the original DCS on samples and on all published runs, not on every run of the grid.
  For S34: the results files also hold door openings, lobby trips, people and target floors per trip, and the number of choices. The mechanism is described but not isolated yet; no chart was made.

### S34: Patterns and the effect of the weight ✅ (needs S33)
- **Goal:** find what repeats over buildings, loads and traffic patterns, and explain with measurements how the load price causes it (stops per trip, round-trip time, wait against ride).
- **Read:** the S33 Handoff, `diagnose.py`, `charts.py`; use the `dataviz` skill.
- **Done:** the user approved the findings and the charts; what was found after seeing the results is marked as such.
- **Handoff:** Approved by the user on 2026-12-29. Texts with captions and wording for the paper: `notes/method-explained.md` (both methods, one real choice told to the end) and `notes/dcs-patterns.md` (reasons, regularities, directions for the summary). Numbers: `why.py report`, `lessons.py report`; charts: `charts_dcs.py`.
  Why ours wins: it adds a passenger to a planned trip where DCS starts a new one (up-peak, load 1.0: new trip in 5 % against 88 % of the different choices). Why it loses: when the cars already leave full, sharing only adds stops, and the price grows with the queue; with a limit on the price, +9.7 % above load 1.0 becomes -1.9 %. All seven predictions held on new passengers (key 4004).
  Decided: the method stays as it is; the limit is the explanation of the loss and, in the summary, a direction for further work. Regularities seen only after the results are marked so.
  Charts (user): one message each, simple enough that a reader really reads them; four are left (`dcs-example`, `dcs-overview`, `dcs-weight`, `dcs-queue`). `dcs-weight` shows the search stage and belongs before the results, as the answer to "why 0.15?".

### S35: Both methods on the ESP32 ✅ (needs S32, S36; needs the user and the board)
- **Goal:** the board chooses the car for DCS and for our method, and both runs are recorded in real time.
- **Decided (user, 2026-12-28):** the board runs our algorithm and the algorithm of the paper. It is therefore connected to `liftsim`, with the shared cost function on the board and the load price selecting the method; our own simulator does not contain the DCS of the paper.
- **Read:** `firmware/README.md`, `firmware/lib/alloc/`, `_plan` and `_alloc_dcs` in `external/liftsim/liftsim/sim.py`, `ours.py`, `core.cpp`, `fast.py`, `test_fast.py`.
- **Start from:** `core.cpp` is already a C++ copy of the shared cost function in 64-bit floats, checked against Python (`test_fast.py`); load price 0 is DCS. Its tables are sized for the PC (8,192 items per car, about 200 KB for each car) and must become much smaller for the board, which has about 300 KB of RAM. The present firmware holds the methods of our own simulator, not these.
- **Order (user, 2026-12-29):** S36 comes first, because its display is also what the recording shows.
- **Recording (proposal):** a screen recording of the display while the board chooses the cars, one simulated second per second, the same passengers once with DCS and once with our method; plus a few seconds of phone video with the board next to the screen.
- **To decide with the user:** which building and passengers to record. Proposal: 10 floors and 3 cars, lunch, load 0.5, which contains the example of `notes/method-explained.md`.
- **Done:** 100 % of the choices equal the PC for both methods; log, response times and video saved. This card does not replace S25.
- **Handoff:** The board runs `core.cpp` itself with small tables (47 KB): `final-project-assignment-3/firmware/` (its README has all commands); the load price selects the method. PC side: `board.py`. The board chose in 122 whole runs (the example and all 20 buildings, both methods): 242,191 choices, 0 different from the PC, RT900 equal in every run (`results/board-*.csv*`).
  Times for the paper: calculation 1 to 3.3 ms (median per run; slowest 4.3), question and answer over WiFi 5 to 9 ms (slowest 106). In these 60 scenarios ours is 5.2 % faster than DCS and better in 56, one run each: the conclusion rests on the 79,200 runs, the board shows that the methods work on real hardware.
  `live.py` shows both runs side by side while one board chooses for both; recording: `video/esp32-live.mp4`, with its choices and times in `results/board-live-*.csv.gz`. In these full runs passengers 1 and 2 need 33 and 52 s with DCS, 43 and 29 s with ours; the notes (36 and 57 s) change one choice only, so say so in the paper.
  The board now holds this firmware: flash `firmware/` of assignment 3 again before S25 and S14b. No phone video of the board was made (user: not necessary).

### S36: Run it on the customer's PC ✅ (needs S33)
- **Goal:** one command that repeats the results of the paper, and a page that shows both methods side by side on the same passengers.
- **For S35:** the same display must later be able to show a live run in which the board chooses the cars, at one simulated second per second. A good first run to show is the example of `notes/method-explained.md` (`lessons.py`: `EXAMPLE`, `both_runs`).
- **Done:** works from a fresh clone; the page draws recorded runs of the real simulator.
- **Handoff:** `demo.py` repeats 120 runs in plain Python and compares them with the saved results; `demo.py --full` builds `core.cpp` and repeats both stages. Instructions: `final-project-assignment-3/README.md`. On 2026-12-29 a fresh clone repeated all 79,200 runs in 79 minutes, equal in every column. The README clones from GitHub, so it works for the customer only after a push.
  `record.py` records runs made at that moment and puts them into `demo_page.html` (result: `build/demo.html`, one file, not in Git). Three tabs: the example, lunch 16x4 at 0.85, and our largest loss (morning, 10x8 at 1.3); the two hours play as films of about 36 s with a result screen. The user approved the design.
  Decided by the user: exact package versions; no copy of liftsim in our repository; the page is an illustration, the proof is the repeated experiment.
  For S35: `Recorded` in `record.py` collects flights, stops and boardings from any subclass of the simulator; the page now plays finished recordings only, a live run must feed it during the run. In a full DCS run the example's passengers need 33 and 52 s, not 36 and 57 s: in the notes only one choice differs.

### S37: The paper ✅ (needs S34, S35, S36)
- **Goal:** the paper in English, section by section with the user, in the structure that the lecturer gave:
  1. **Introduction:** an eye-catching illustration; the problem, well defined; a short literature review; the motivation (people do not like to wait); the structure of the paper at the end.
  2. **Technical chapter:** the environment (smart elevator, building); the algorithm in general terms; our conditions at a high level; the objective function.
  3. **The two methods:** each algorithm in detail, separately (DCS with the two lines on DCS-P0, then ours). The user wants this fuller than in the protocol: start from `notes/method-explained.md` and its example.
  4. **Experiments and results:** the simulator, the course of the experiment, buildings, elevator and load; how to run the results on the customer's PC; the process and experiment with the ESP32.
  5. **Summary:** conclusions from the comparison and a summary of the paper. The user wants here the regularities that repeated in the scenarios and what they suggest for a better method, including the limit on the price (draft: `notes/dcs-patterns.md`, section 5 and the last text).
- **Wording (user, 2026-12-29):** the pages and the video keep the word "car"; the paper explains it once, at its first use: a car is the cabin of an elevator.
- **Done:** all assumptions declared; every number comes from a results file; sources verified.
- **Handoff:** The paper is `paper/paper.pdf` (23 pages, 9 tables, 7 figures, 13 references), built from `paper/paper.md` by `paper/build_pdf.py`; `paper/paper-he.md` is the full Hebrew translation.
  Public in its own repository, https://github.com/aviya1221/final-project-assignment-3, with the whole history. This branch holds the same files.
  Found by the last outside review: liftsim plans a second stop for people who are just getting out. The check was repeated without it (`opening.py`, Section 4.1): 4.7 % instead of 5.2 %, same conclusions.
  Last check from a fresh public copy (2026-12-30): installation and `demo.py` by the README, 120 of 120 runs equal; 267 tests passed, 3 skipped (they need the code of assignment 3); the main numbers recomputed from the raw files; every link and reference opens.
  After a change of the text: change both language versions, run `build_pdf.py`, commit here, and publish the folder again with `git subtree split`.

---

## Recommended order
S0, S1, S2, S3, S6, S6b, S6c, S4, S5, S7, S9, S8, S8c, S10, S10b, S11, S11b, S12, S13, S14, S15, S16, S17, S18, S19, S20, S21, S22, S23, S24, S26, S27, S28, S28b, S29, S32, S33, S34, S36, S35, S37, S25, S14b

S26 to S37 are the final project (branch `final-project`); S30 and S31 were stopped. S25 and S14b come last, but they are part of assignment 3 and must be done: switch to `main` before starting them.
