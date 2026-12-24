# llm-kit

Public repo of Claude Code skills, mods and plugins. One folder per item.

## Layout
- `skills/<name>/SKILL.md` — agent skills. No personal names, client names, local paths or real figures from private work: this repo is public.
- `mods/` — function-hook plugins; rules and commands in `mods/CLAUDE.md`.
- `plugins/` — standard Claude Code plugins (empty so far).
- `scripts/` — checks for the skills.
- `.handovers/` — handover log for work on this repo.

## Commands
```bash
python3 scripts/check-skills.py    # skills, README rows, private paths in skills/ and mods/
python3 scripts/test-triggers.py   # which skill starts per example request; uses your Claude account
claude plugin validate mods/<mod>
claude plugin test mods/<mod>
```

## Skill rules
- The description says what the skill does, then "Use when"; 520 characters at most.
- Every skill has a row in the README; 170 characters at most.
- A skill folder with a `SOURCE.md` is an unchanged copy from another author: do not edit its text.

## Workflow
- Work on a branch and merge through a PR, also for small changes.

## Checks
- Before every commit: `python3 scripts/check-skills.py` must exit 0 (unenforced; no hook yet).
- After changing a skill description: run `scripts/test-triggers.py`.
