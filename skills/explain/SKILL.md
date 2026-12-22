---
name: explain
description: 'Turn any subject into one HTML page without choosing the format yourself: picks the visual-* skill that fits, or offers two when two fit. Use when the user says /explain, "explain this visually", "visualize this", "show me how X works", "draw this", "make a diagram of X", or names a concept, flow, process, system or codebase they want to see rather than read about. Not for a git diff, use diff-review. Not for a how-to with screenshots, use walkthrough.'
---

# explain

A router. It decides which of the five `visual-*` skills fits the subject, then invokes that skill with the Skill tool. It passes the approved statement and the user's request through unchanged. It builds nothing itself. Two subjects leave the five: a git diff goes to `diff-review`, and a how-to that the reader follows on their own machine goes to `walkthrough`.

## 0. Agree on what to show

Before you route, write in 1–2 lines what the page will show, and get the user's OK. The statement also decides the skill. A wrong subject gives a wrong page in any format.

- **Form:** "**Shows:** <what is on screen, in the user's nouns>. **Answers:** <the one question the reader gets answered>."
- **Name the subject, not the work around it.** "The request path from the internet to the API gateway, with DDoS protection and the WAF at each hop" is a subject. "How we checked that DDoS protection is on" is the work that found it. Show the work only when the user asks for it.
- **After a conversation, look for the result.** When the request follows earlier work, the subject is usually a result already in the conversation: a path, a diagram, a list, a table. Quote it or point to it in the statement.
- **Always ask, even when the prompt looks clear.** A clear-looking prompt is where the wrong subject slips through. Use AskUserQuestion: your statement first, marked recommended. Add one or two real alternatives that read the request in a different way. The user can correct through "Other".
- **Refine until approved.** If the user corrects the statement, rewrite it and ask again. You may read sources to write a better statement. Do not write a model, a step list or a page before approval.
- **Use it.** Put the approved statement in the page intro and in the handover. Every later choice (subject, flows, paths, steps, what you leave out) must serve it.
- **One ask only.** Ask for the statement and, if two skills fit, for the format, in the same AskUserQuestion call.

## 1. Explicit request wins

If the user names a format, use it and skip steps 2 and 3 (never step 0): "scrollytelling", "steps" → `visual-explain`; "3D", "scrubbable", "effects", "camera" → `visual-explain-3d`; "map", "architecture diagram", "stack", "data flow" → `visual-map`; "process", "procedure", "runbook", "flowchart", "lifecycle", "states", "attack chain", "kill chain" → `visual-process`; "render", "isometric", "draw my <system>", "Anatomy" → `visual-render`; "screenshots", "step-by-step guide", "how to install X" → `walkthrough`. Saying `/visual-<x>` is also explicit.

## 2. Otherwise classify the subject

Ask three questions about the subject, in order.

**Is it a procedure people carry out, a lifecycle one thing goes through, or a chain an attacker moves along (a runbook, a patch or incident procedure, an approval flow, an order or ticket status flow, how an exploit reaches code execution or root)?** Then `visual-process`, with or without source. The tell: you can name one subject whose state changes (for an exploit, the attacker's access), and the steps have inputs, outputs and conditions that can stop them. "How does this CVE work" is an attack chain, not a mechanism for `visual-explain`, unless the reader wants the bug itself, such as a memory layout or a protocol frame.

**Is it a real system with source at hand (config, code, infra files in the repo or pasted)?**

| Reader wants | Skill |
|---|---|
| to see how the parts connect and which way data moves, or the system is large (10+ parts) | `visual-map` |
| a crafted figure of this one setup, every module traceable to a line in the source | `visual-render` |

**Otherwise it is a concept, protocol, mechanism or flow to learn step by step.**

| Subject | Skill |
|---|---|
| abstract flow, protocol, algorithm, handshake, state machine, anything that reads as boxes and arrows | `visual-explain` (2D SVG) |
| physical machine or spatial mechanism with discrete steps | `visual-explain` (Three.js mode) |
| continuous phenomenon that is not a machine: optics, fields, waves, orbits, relativity, time, anything that needs light, particles or a moving camera | `visual-explain-3d` |

Signals that tip toward `visual-explain-3d` over `visual-explain`: the explanation only works if the reader sees motion between the steps, or the subject has no natural rest state.

## 3. One fit → go. Two fits → offer

- One clear fit: say in one line which skill and why, then invoke it. Do not ask about the format.
- Two fit about equally (common pairs: `visual-map` vs `visual-render` for a real system, `visual-map` vs `visual-process` for a pipeline that is both parts and steps, `visual-explain` vs `visual-explain-3d` for a mechanism): ask with AskUserQuestion, two options, the recommended one first, one sentence each on what the reader gets. Then invoke the pick.
- Nothing fits (the subject is data, not a mechanism or system): say so and suggest `dataviz` or a plain written answer instead.
- The subject is a git diff, a branch or a PR that the user wants to check and comment on: invoke `diff-review`. It is a review page, not one of the five formats.
- The subject is a how-to that the reader follows on their own machine (install, set up, configure): invoke `walkthrough`. It runs every step and shows the real screen. To see how a procedure works, without doing it, stay with `visual-process`. If you cannot tell which one the user wants, offer both.

## 4. Hand off

Invoke the chosen skill via the Skill tool. Put the approved statement first in `args` ("Approved: Shows: … Answers: …"), then the user's original request. From there the chosen skill owns the work: its file layout, review steps and screenshots apply, not anything here. Every `visual-*` skill also follows `RESEARCH.md` in this folder: a claim ledger and raw sources before the model, and a truth check with `check-claims.py` and a fresh-eyes review before the hand-over. Whichever skill builds the page, its text follows the **Prose** rules of `visual-explain`, including ASD-STE100.

**Where the page goes.** The visual skills save to `.visuals/<name>/` at the project root, with one exception: inside a learning vault. That is the case when the caller (for example `learn`) names an output folder, or when the working directory or the subject sits in a domain folder of an Obsidian vault (a folder `<Domain>/` with a hub note `<Domain>.md` whose properties have `kind: hub`). Then save to `<Domain>/_Files/visuals/<name>/`, with the same `sources/`, `build/` and `SOURCES.md` inside, and skip the `.git/info/exclude` step: the vault is the store and stays in git. Obsidian hides dot folders, so a `.visuals/` folder in a vault is never seen. Pass this folder to the chosen skill in `args`.
