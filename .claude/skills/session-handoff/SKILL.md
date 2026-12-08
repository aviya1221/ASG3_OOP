---
name: session-handoff
description: Tells the user when to stop the current conversation and open a new one, and gives the exact prompt to paste there. Ex3 (smart elevator allocation) work runs one ROADMAP card per session (.claude/sessions/ROADMAP.md). Use it when a card's "Done" criterion is met, when the work starts drifting beyond the current card's scope, when the card's timebox is hit, when the conversation is getting long (many file reads, large outputs, or after a context summary), when a card is blocked waiting on the lecturer or the class (e.g. the agreed JSON schema), and whenever the user asks "what next", "should I open a new chat" or wants the next session prompt.
---

# Session Handoff (`session-handoff`)

The user works on Ex3 one topic per session, to keep scope and token use under control. Cards: `.claude/sessions/ROADMAP.md` (one card per To Do item, more when a card is split). A `PLAN.md` next to it holds the detailed plan once it exists.

## When to tell the user to open a new session
Say it explicitly (do not just hint) when any of these happens:
1. **Card done:** the card's "Done" criterion is met → close (below) → new session for the next card.
2. **Scope drift:** the request or the work moves into another card's topic, or into something no card covers → stop. Suggest a new card (or the existing card that fits) and give its prompt. Do not continue in this session.
3. **Timebox:** the card's timebox is used up, or the card turns out to be bigger than one session → write a partial Handoff, split the card in ROADMAP (`S8` → `S8a`/`S8b`), and give the prompt for the remainder.
4. **Heavy context:** the conversation has been summarized, or has gone through many large reads or outputs → finish the current atomic step, write a Handoff, and suggest continuing the same card in a fresh session.
5. **Blocked:** the card waits on an answer from the lecturer or on a class decision (for example the class-agreed simulation JSON, To Do 6) → mark it ⏸ and move to the next ready card.

Do not suggest a new session in the middle of an uncommitted change. Finish the step and commit first.

## Closing steps (before handing off)
1. Commit everything with the `frequent-commit` skill. Documentation goes through `lecturer-doc-check` first.
2. Tick the matching `TODO.md` item, if the card completed one.
3. In ROADMAP: set the card's status emoji (✅ / 🔄 / ⏸) and fill in its **Handoff** (5 lines max: what exists now, with file paths; key decisions; open issues; anything the next card must know). Commit this too.

## Choosing the next card and the prompt
Run:
```
python .claude/skills/session-handoff/scripts/next_session.py
```
(Add `--done S<n>` if ROADMAP is not updated yet.) It reads the statuses and dependencies, follows the "Recommended order", and prints the next ready card plus the prompt.

## What to show the user
A short block, in the user's language:

```
✅ S<n> is done (or: 🔄 paused / ⏸ blocked: <reason>)
👉 Open a new session and paste:

Read .claude/sessions/ROADMAP.md and do card S<m> only. Read only the files listed in the card's "Read" field and the Handoffs of the cards it depends on.

💡 Model: <strong for design/code cards (S3, S4, S5, S7, S8, S10, S11) | cheaper (/model) for docs-only cards (S1, S2, S6, S9, S12, S13)>
Also ready: <other ready cards, if any>
```

For a split or a resumed card, add one line to the prompt: `Continue from the card's Handoff; do not redo finished parts.`
