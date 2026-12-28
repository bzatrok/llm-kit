---
name: decision-audit
description: 'Keep a record of decisions in DECISIONS.md and show it as a timeline page: what was decided, when and why. Use when the user says /decision-audit, "record this decision", "log this decision", "decision history", "decision log", "what did we decide", "when did we decide". Not for collecting open decisions, use decision-page.'
---

# decision-audit

The record is `DECISIONS.md`. The page `DECISIONS.html` is built from it. Never write or edit the page by hand.

The record is at the git root, or in the current folder when there is no git.

## First run

Do this once, when there is no `DECISIONS.md`.

1. In a git repo, find out whether the repo is public (`gh repo view --json visibility`). If it is public, or you cannot find out and it has a remote, say that a push publishes the decisions and names. Ask before you create the file.
2. Without git, offer once to run `git init`. If the user declines, use a plain file.
3. Say where the file is, then create it with the line `# Decisions`.
4. In a git repo, commit the file.

## Record a decision

Add the entry at the end of the file.

```markdown
## D-007 · Login method
- Area: Sign-in
- When: 2026-03-04 14:05
- Decided by: Sam
- Source: decision page
- Options: A magic link; B password
- Picked: A magic link
- Why: No passwords to reset.
- Replaces: D-002
- Commit: a1b2c3d
```

- **Number**: one more than the highest number in the file.
- **Area**: the part of the product, one or two words. Reuse a name the file already has. It sets the colour of the line on the page.
- **When**: the date and time of the decision, from the `date` command or from the user.
- **Source**: `decision page`, `chat` or `meeting`.
- **Why**: the reason in the decider's words. If none was given, write `not given`. Never make one up.
- **Picked**: the option in words, not only its letter. The letter means nothing later.
- **Options**: leave the line out when no options were compared.
- **Replaces**: only when this entry changes an earlier one. Never edit the earlier entry.
- **Commit**: only in a git repo, the short hash of `HEAD` when you record.
- A value with more than one line continues with two spaces of indent.

Ask for a missing decider or date. Then, in a git repo, commit only this file: `git add DECISIONS.md && git commit -m "decisions: D-007 Login method" -- DECISIONS.md`. One round of entries is one commit. Never push.

## Show the timeline

```bash
python3 <this skill folder>/scripts/build.py DECISIONS.md
```

It writes `DECISIONS.html` beside the record, made for a shared screen. Each subject is one flat line from the old decision to the new one, with the reason at the right. The page opens on the changed decisions, or on all of them when none has changed. **Changed** and **All** switch between the two, and Search looks in all. Click a decision for the full entry. The arrow keys step through the decisions. If it lists problems, correct the record and run it again. Give the user the file path. Do not commit the page.

## Answer a question about the past

Read `DECISIONS.md` and answer with the entry number, date and reason. If there is no entry, say so.
