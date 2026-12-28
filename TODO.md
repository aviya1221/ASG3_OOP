# Ex3: Smart Elevator Allocation — Project TODO Checklist

Track progress across the 12 assignment To Do items. Tick each checkbox in the **same commit** that completes the task, after `python .claude/skills/lecturer-doc-check/scripts/check_docs.py` passes with 0 errors.

## To Do 1: Construct a repo
- [x] Adapt the `lecturer-doc-check`, `frequent-commit` and `session-handoff` skills and create the Ex3 documentation & folder skeleton
- [x] Fill in `README.md` Problem Statement and Scope summary
- [x] Fill in the formal Scope of Work in `docs/02-SoW.md` (Objectives, Deliverables `D-1..D-7`, In/Out of Scope, Milestones `M1..M3`, Acceptance Criteria, Risks & Roles)
- [x] Define functional requirements (`F0`..`F6`: `REQ-01`..`REQ-69`), measurable `NFR-nn`, data dictionary and initial traceability matrix in `docs/03-SRS.md`
- [x] Define actors, use-case diagram, use cases (`UC-01`..`UC-nn` with error flows), activity diagrams and user stories in `docs/04-use-cases.md`

## To Do 2: Define the optimization problem
- [x] Formulate the allocation problem in `docs/05-optimization-problem.md` (inputs and notation, decision variables, objective = total waiting time from call to arrival, constraints, online setting, evaluation metrics)

## To Do 3: High-level design (simulator + ESP32)
- [x] Complete Part A (SDD) in `docs/06-design.md`: context, decomposition (`SDD §2.n`), interfaces (PC ↔ ESP32 over BLE/WiFi), data, deployment, rationale, requirement allocation

## To Do 4: Low-level design
- [x] Complete Part B (EDD) in `docs/06-design.md`: class diagram with the main public methods and parameters of every class, `EDD-<Name>` component blocks, sequence and state diagrams

## To Do 5: Design the allocation method
- [x] Specify baselines, the proposed method, cost function, pseudocode, complexity / real-time budget and ESP32 constraints in `docs/07-allocation-method.md` (decisions as `ADR-n`)
- [x] Upload the algorithm to the class repo [ASG_3OOP_Algortihms](https://github.com/aviya1221/ASG_3OOP_Algortihms) under a `FirstName_LastName` folder (Q&A 1)

## To Do 6: Simulation parameters (JSON, agreed through the class)
- [x] Add the class-agreed JSON schema under `schemas/` and document every parameter in `docs/08-data-formats.md` (Simulation Parameters)
- [x] Add a default `config/simulation.json` that validates against the schema

## To Do 7: Time-based request list + auto-generator
- [x] Define the request list format (`time, src, target`, contract: `request_id,time_s,src,dst`) in `docs/08-data-formats.md`
- [x] Implement the request generator in `app/` that reads the simulation JSON and writes `data/requests/*.csv`

## To Do 8: Building simulation + allocation GUI
- [x] Implement the building / elevator simulation engine in `app/` (time-based, runs a request list through an allocation method)
- [x] Implement the allocation method(s) from `docs/07-allocation-method.md` behind one interface
- [x] Implement the allocation GUI as a 3D building view (also used for the demo)

## To Do 9: Testing strategy
- [x] Define the STP (including unit tests for every class in `docs/06-design.md`) and STD (`TC-001`..`TC-nnn` traced to `REQ`/`NFR`/`UC`) in `docs/09-STP-STD.md`
- [x] Implement the automated unit and integration tests

## To Do 10: Simulator output format
- [x] Define the output format (request-list format + allocation + one line per stop with elevator ID) in `docs/08-data-formats.md`
- [x] Make the simulator write it to `results/` and run the benchmark scenarios

## To Do 11: ESP32 implementation (BLE or WiFi)
- [x] Implement the allocation method on the ESP32 under `firmware/`
- [x] Implement the PC ↔ ESP32 link: the simulator sends each source-destination request and receives the allocation
- [x] Run a hardware-in-the-loop simulation and compare its output with the PC-only run

## Demo: 3D simulation (team decision, not an assignment To Do)
- [x] Write the demo script, demo data, rehearsals and backup plan in `docs/10-demo-plan.md`

## Weighted allocation and browser simulator (after the lecturer's clarification, not an assignment To Do)
Plan: [PLAN-S19-S25.md](.claude/sessions/PLAN-S19-S25.md); one ROADMAP card per item.
- [x] S19: weights and optional direction rule in the problem definition, requirements and ADR-7
- [x] S20: `weighted` method in Python, tuned and measured against `best_insertion`
- [x] S21: JavaScript engine that gives the same results as Python
- [x] S22: 3D city scene in the browser
- [x] S23: live control panel, presets and compare mode
- [x] S24: publish the simulator on GitHub Pages
- [ ] S25: `weighted` method on the ESP32, with 100 % parity

## Paper comparison (user request, not an assignment To Do)
Folder: `final-project-assignment-3/`; one ROADMAP card per item.
- [x] S26: benchmark reproduced, our rule and Dynamic Zoning running in one simulator
- [x] S27: pilot, settings for both methods
- [x] S28: protocol and official run
- [x] S28b: why our method loses in heavy up-peak
- [x] S29: 3D chart and heat map

S30 and S31 were stopped on 2026-12-28: the comparison is now with DCS of `liftsim`, not with Dynamic Zoning.
- [ ] S32: protocol for our method against DCS
- [ ] S33: large-scale run
- [ ] S34: patterns and the effect of the weight
- [ ] S35: both methods on the ESP32, with a recorded real-time run
- [ ] S36: one command and a side-by-side page for the customer's PC
- [ ] S37: the paper, in the lecturer's structure

## To Do 12: Conclusion
- [x] Summarize results, Plan vs. Actual against `docs/02-SoW.md`, retrospective and future work in `docs/11-conclusion.md`
