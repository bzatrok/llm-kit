# decision-audit: design

Status: approved.

## Intent
Look back at what was decided, when, and why. The reader can be a product owner, in a folder with or without git.

## Goals
- One record of every recorded decision in a project.
- A timeline to read it on a shared screen.
- The decision page still shows only open questions.

## Non-goals
- No automatic capture of everything said in chat.
- No import of older decisions from handover logs or git history.
- No server, account or database.

## Approaches
- A (picked): a shared record file and a new `decision-audit` skill. Costs two skills to maintain.
- B: a History view inside `decision-page`. Mixes old and open questions; no history without a page.
- C: rebuild from git and handover logs on demand. The reason is often missing; fails without git.

## Record
`DECISIONS.md` at the git root, or in the current folder without git. Entries are added at the end and never edited.

    ## D-007 · Login method
    - When: 2026-12-27 14:05
    - Decided by: <name>
    - Source: decision page | chat | meeting
    - Options: A magic link; B password
    - Picked: A
    - Why: <the reason, in the decider's words where there is one>
    - Replaces: D-002      (only when it changes an earlier decision)
    - Commit: a1b2c3d      (only in a git repo; HEAD at the time of recording)

A missing reason is written as "not given". It is never invented.

## First run
The first run of `decision-page` or `decision-audit` that finds no `DECISIONS.md` sets it up:
- Say where the file will be, then create it.
- In a git repo: commit it. Each later round of entries is its own commit, containing only that file. Never push.
- Without git: offer once to run `git init`. If declined, keep the plain file and leave out `Commit:`.
- If the repo has a public remote, say that pushing will publish the decisions and names, and ask before creating the file there.

## Changes
- `decision-page`, step 6: append each answer to `DECISIONS.md` in the format above.
- New `decision-audit` skill:
  - record a decision made elsewhere, when the user asks;
  - build `DECISIONS.html`, a lightweight timeline page, from the file.
- The timeline, for a shared screen: one flat line per subject, from the old decision to the new one, with the reason at the right. Colour per area (`Area:` field). It opens on the changed decisions, or on all when none has changed; a switch shows all. Click for options and reason; arrow keys step through; search. It replaced a Gantt chart, after a comparison of four designs.
- `handover-workflow`, `project-context`: their decision lines cite the entry number.
- README row.

## My calls
- A standard-library Python script turns the file into the page, so no entry is dropped or reworded.
- The format and the append rule live in `decision-audit`; the other skills point to it.

## Checks
- `python3 scripts/check-skills.py` exits 0; `python3 scripts/test-triggers.py` after the new description.
- A sample record renders; screenshots at desktop and phone width.
