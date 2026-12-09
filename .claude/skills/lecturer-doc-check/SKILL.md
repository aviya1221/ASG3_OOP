---
name: lecturer-doc-check
description: Verifies that changes to the Ex3 (End-to-End design of a smart elevator system) assignment documents do not contradict the lecturer's definitions (lectures 02a and 03a) or the Ex3 assignment brief. It checks structure, wording rules, IDs, traceability, which content belongs in which document, the optimization-problem objective, public methods per class, and the request-list / simulator-output / JSON data formats. Use it whenever you create, edit, fill in, restructure or review README.md, TODO.md, anything under docs/ (SoW, SRS, use cases, optimization problem, design, allocation method, data formats, STP/STD, demo plan, conclusion), app/README.md, firmware/README.md, config/, schemas/, data/requests/ or results/, even for a one-line edit, and always before committing document changes. Also use it when the user asks whether a document follows the lecturer or the assignment, or wants a teammate's document changes reviewed.
---

# Lecturer document check (Ex3: Smart Elevator Allocation)

The assignment is graded against the lecturer's definition of each document and the Ex3 assignment requirements, so every change must stay consistent with them. The definitions live in the repository, which means this check never depends on memory:

- **The hidden block at the top of each document file** (`<!-- LECTURER GUIDELINES ... -->`). It holds the lecturer's definition for that document (or, for Ex3-specific documents, the exact To Do wording from the brief): required sections, wording rules and examples. Its last part, "FOR OUR PROJECT", holds team conventions for Ex3.
- **[docs/README.md](../../../docs/README.md)**: the document chain, the shared ID scheme (`D-n`, `REQ-nn`, `NFR-nn`, `UC-nn`, `SDD §2.n`, `EDD-<Name>`, `ADR-n`, `TC-nnn`, `R-n`), the feature ranges `F0`..`F6`, and the UML map.
- **The Ex3 assignment brief**: `I2SE_Exe3.docx (1).md` in the project folder (Problem statement, Features, the 12 To Do items, Q&A). It is kept local only (gitignored), so a fresh clone does not have it; ask the user for it if it is missing.

A change contradicts the lecturer when it does any of the following:

- drops a required section, or renames or reorders it beyond recognition
- puts content in the wrong document (algorithm detail in the SRS, a sequence diagram outside `docs/06-design.md`)
- breaks a wording rule (a requirement that is not "The system shall...", or is not measurable)
- breaks traceability (a duplicate ID, or a reference to an ID that does not exist)
- changes the objective away from the brief's: minimize the overall waiting time, from calling an elevator until reaching the destination
- violates the Ex3 data contracts: request list `time, src, target` (To Do 7), named `request_id,time_s,src,dst` by the class contract (`docs/CONTRACT.md`); output = request-list format + allocation + a line per stop with the elevator ID (To Do 10), named `...,elevator_id,event,floor` by the contract; simulation parameters in JSON agreed through the class (To Do 6), schema `schemas/elevator-contract.schema.json`
- edits or deletes a guideline block itself

## Workflow

### 1. Find what changed

From the repository root:

```bash
git status --short
git diff            # unstaged
git diff --cached   # staged
```

For a teammate's work, diff their commits: `git diff <base>..HEAD -- README.md TODO.md docs app/README.md firmware/README.md config schemas`.
When you write a document section yourself, run this check after writing it and before you report it done or commit it.

### 2. Run the automatic checks

```bash
python .claude/skills/lecturer-doc-check/scripts/check_docs.py
# Or with explicit Python 3.13 path on Windows if python is not on PATH:
& "C:\Users\Hod Cohen\AppData\Local\Programs\Python\Python313\python.exe" .claude/skills/lecturer-doc-check/scripts/check_docs.py
```

(Use `py` instead of `python` on Windows if `python` is missing.) The script prints `ERROR`, `WARN` and `INFO` lines with `file:line` and the lecturer rule behind each one. It exits with code 1 if there is any ERROR. It covers:

- guideline blocks unchanged (compared against `guidelines.lock.json`)
- required sections present, in the lecturer's order (`README.md`, `02-SoW.md`, `03-SRS.md`, `04-use-cases.md`, `05-optimization-problem.md`, `06-design.md`, `07-allocation-method.md`, `08-data-formats.md`, `09-STP-STD.md`, `10-demo-plan.md`, `11-conclusion.md`)
- IDs: defined once, no dangling references, REQ numbers inside their feature's range (`F0`..`F6`, `REQ-01`..`REQ-69`; no `F7`, physical sensors are out of scope)
- requirement wording: "shall", weak words (including "optimal", "smart" and "real-time" without a number), measurable NFRs, a priority, several requirements in one
- use-case fields, user stories with Given / When / Then
- test-case fields, and every test verifies a requirement or use case
- the objective in `05-optimization-problem.md` mentions waiting / travel time and has a formula
- every class in the `06-design.md` class diagram shows at least one public method (To Do 4)
- combined SDD + EDD sections and `EDD-<Name>` component blocks in `docs/06-design.md`; `ADR-n` in `docs/07-allocation-method.md`
- SoW deliverables (`D-n`), acceptance criteria, in/out-of-scope lists, and vague deliverables
- Mermaid diagram type versus document (UML map)
- traceability gaps, requirement allocation to components, and unit-test coverage of classes from `06-design.md`
- data files: `data/requests/**/*.csv` header is exactly `request_id,time_s,src,dst` (ERROR); `results/**/*.csv` header is exactly `request_id,time_s,src,dst,elevator_id,event,floor` (ERROR); every JSON under `config/`, `schemas/`, `data/`, `results/` parses (ERROR); `config/*.json` files with a `building` key validate against the class schema, and files with a `simulation_config` key against `schemas/run-config.schema.json` (ERROR; INFO if `jsonschema` is not installed)

ERROR lines are real contradictions. WARN lines are heuristics, so read the text before acting on one, because a WARN can be a false positive (for example "simple" inside a quoted algorithm name). Sections that are still empty are reported as not started, not as errors.

**When the class-agreed JSON schema arrives** (To Do 6): put it in `schemas/`, document it in `docs/08-data-formats.md`, and update `REQUEST_COLUMNS` / `ELEVATOR_COLUMNS` at the top of `check_docs.py` if the agreed column names differ. Schema validation of `config/*.json` can then be added to `check_data_files()`.

### 3. Review the meaning

The script cannot judge meaning. For each changed file:

1. Read its guideline block.
2. Read the changed text, plus enough around it to judge consistency.
3. Go through that document's part of [references/checklist.md](references/checklist.md), and the cross-document checks at the end of it.

Focus on the diff, but remember the lecturer's third rule: keep documents current. A new requirement eventually needs a use case, a component and a test, so mention what else must be updated.

### 4. Report

Use this format, in the user's language (for Hebrew: plain Hebrew, with English only for IDs and file names):

```
Lecturer check: <files checked>
Result: consistent | <n> contradictions, <n> warnings

CONTRADICTION  docs/03-SRS.md:57
  What: REQ-23 "The system shall choose the optimal elevator" is not measurable.
  Lecturer: 02a slide 6, "optimal" is not verifiable without a metric.
  Fix: "The system shall assign each request to the elevator with the lowest estimated arrival time at the target floor (cost function in docs/07-allocation-method.md)."

WARNING  docs/04-use-cases.md:40
  What: UC-05 has no alternative flows.
  Lecturer: 02a slide 7, use cases include branches and errors.
  Fix: add 3a. "No reply from the ESP32 within 200 ms: the simulator falls back to the PC allocator and logs the event."
```

Always name the lecturer source (lecture + slide, or "assignment brief, To Do n") so the reader can verify it.

### 5. Fix

- **Your own change:** fix it before finishing, then run the script again until there are no ERRORs.
- **Someone else's text** (a teammate's commit, text the user wrote): report it and propose the fix. Apply it only if the user agrees, because it's their content.
- **Guideline blocks are read-only.** If one was edited or deleted, restore it from git (`git log -p -- <file>` shows the original) rather than bending it to fit the content. Change one only when the lecturer publishes new definitions and the user asks for it, then run the script with `--update-lock`.
- **The lecturer wins.** If a "FOR OUR PROJECT" note or a TODO item disagrees with the lecturer's definition or the brief, follow the lecturer and point out the conflict.
- **Commits:** don't commit document changes while there are ERRORs. The commit history is graded, so commit each fix as its own small commit and tick the matching TODO.md checkbox in the same commit.
