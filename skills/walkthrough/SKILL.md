---
name: walkthrough
description: Make a step-by-step guide with real screenshots, as one HTML page, by running every step and recording what happened. Use when the user says /walkthrough, "screenshot guide", "step-by-step guide", "document how to install X", or wants a how-to that someone else can follow and check. Also writes up a vulnerability as a pentest finding with proof: "write up this finding", "reproduce this CVE", "proof of concept for the report". Not for how a procedure works as a diagram, use visual-process. Not for reviewing a change, use diff-review.
---

# walkthrough

Each step on the page shows the action, the real screenshot and a check. Every step that ran keeps its picture in view: a screenshot, or the few output lines around the result with the result marked. `ifnot` and `why` are always in view. Only the rest of a long output is closed, under **All N lines**. The step list is a sidebar, as in `diff-review`: « hides it and » brings it back. A window narrower than 760 px has no step list. The page starts in the light or dark theme of the system, and the ◐ button at the top right switches it.

You write `steps.json`. `capture.py` runs the steps in a new, empty work folder and records them. `build.py` makes the page and refuses when a capture is missing, failed or older than its step.

A guide that proves a vulnerability is the same page with a `finding` block on top. Read **Findings** before you write one.

Needs: macOS or Linux, Python 3.9+, Node 22+, Chrome (`--chrome <path>` when it is not in the macOS default place). Terminal screenshots load xterm.js from unpkg, so they need a network.

## Procedure

1. **Agree on the result.** One sentence: what the reader has at the end, and from which starting point.
2. **Read the source.** README, install script, config. Read every command before you run it: `capture.py` runs them as the user, with the real home folder. The empty work folder is not a sandbox.
3. **Keep the user's setup untouched.** Prefer a flag, a project file or a variable that keeps the change in the work folder. A step that changes files outside it, installs software, costs money or sends something needs the user's OK first. If they say no, make it a `manual` step.
4. **Write `steps.json`** in `.visuals/<name>/` at the project root. In a git repo where `git check-ignore -q .visuals` fails, append `.visuals/` to `.git/info/exclude`, never to `.gitignore`.
5. **Capture:** `python3 <this skill's folder>/capture.py steps.json`. On a failure, read the printed screen and fix the step. Never loosen a check to make it pass.
6. **Ask for what you cannot reach.** The run lists each step that waits for a screenshot. Ask the user for all of them in one message: what to open, what must be visible, which file name in `supplied/`. Then run step 5 again.
7. **Look at every PNG in `shots/`.** Secrets, names, account details and internal addresses must be masked. Add a `mask`, and capture again.
8. **Build:** `python3 <this skill's folder>/build.py steps.json index.html`. Screenshot the page and look at it.
9. **Hand over:** the path, how many steps ran, which came from the user, which are not verified, and what the run changed outside the work folder.

## steps.json

`example/` holds a complete guide that runs. Keys at the top: `title`, `result`, `steps`, and optional `finding`, `needs`, `versions` (`name`, `run`), `env`, `mask` (regexes), `undo` (`do`, `cmd`). Text fields accept `` `code` `` and `**bold**`.

Every step has `title`, `do`, `check.text`, `ifnot`, and one of these actions. `why` and `see` (a caption) are optional.

| `action.type` | Use | Fields | Check |
|---|---|---|---|
| `run` | a command that ends | `cmd`, `timeout` | `match` (regex), `exit` (default 0), or both |
| `tui` | a program that stays open: a server, an installer, a full-screen app | `cmd` to start, `send` for keys, `session`, `cols`, `rows`, `timeout` | `match` on the screen |
| `web` | a web page | `url`, `actions` (`{"click": css}`, `{"fill": css, "value": text}`), `session`, `width`, `height`, `mask_selectors` | `match` on the page text |
| `supplied` | a screen that only the user can reach | `file` in `supplied/`, `mask_boxes` | by eye: only `text` |

- A step without an action has `"manual": "<why nobody ran it>"`. The page marks it **not verified**.
- `tui` and `web` sessions stay open between steps. Leave out `cmd` or `url` to continue one.
- `send` takes text, `<enter>`, `<esc>`, `<tab>`, `<up>`, `<down>`, `<ctrl-c>`, `<ctrl-d>` and `<wait regex>`.
- `$WORK` is the work folder and `$SPEC_DIR` is the folder of `steps.json`. The commands get a short, clean environment, not your shell's.
- `match` must be text that appears only when the step worked. Text from the previous screen, or from the command that was typed, proves nothing.

**Markers** are numbers on the screenshot, with a `label` each. `tui`: `text` (regex, first hit). `web`: `selector`. `supplied`: `left` and `y` from 0 to 1. Use at most 4 per screenshot. When the reader must choose, add `"pick": true` to the marker of the correct choice: it becomes green and the other markers become grey. `pick` needs no new capture.

## Findings

Keys of `finding`, all text unless noted:

- Badges: `severity` (`Critical`, `High`, `Medium`, `Low` or `Info`), `software`, `affected` and `tested` (versions only, a few words). Optional: `rated_by` (who set the severity), `fixed` (without it the badge says "no fixed version"), `ids` (a list: CVE, CWE, the number in the report).
- Sections: `impact`, `fix`, `scope`. Optional lists: `conditions` (what the bug needs, one per line) and `refs` (addresses).

`example-finding/` is a complete one: a public curl CVE in a container without a network.

- **Use a local test copy by default**, in a container with `--network none` when the bug allows it. `scope` then says "local test copy".
- **A real target needs authorization first.** `scope` must name the engagement, the hosts and the test window, as the user gave them. If one is missing, ask. Never fill it in yourself. No script checks this: compare the host in every command with `scope` before a run.
- **Show each step that touches a real target, and get the user's OK before you run it.** `capture.py` runs all steps again each time, so every new capture needs that OK too. Use `manual` or `supplied` for a step that must not run twice.
- **Stop at the smallest proof that shows the bug**: a crash report, one harmless record, a version. No persistence, no bulk data, no denial of service, no hiding from detection.
- **Show the normal case, then the bug, then the fixed version** with the same command. When there is no fixed version to test, say so in `fix`.
- **A crash that is the proof is an expected result.** Set its `exit` and a `match` on the line that names the bug, not on any error.
- **Claim only what a step showed.** For the rest of `impact`, name the source. Put what the bug needs in `conditions`, above all when a default setup is safe.
- A finding on a real target is confidential. Add client names and hosts to `mask`. The `mask` does not change the text that you write or the commands on the page, so read those too.

## Masks

The run always masks the home folder, the user name, email addresses and common token formats. The box is part of the PNG, so nothing under it is in the file. It cannot know a customer name, a plan or an internal host: add those to `mask`. In a terminal, a match that wraps over two lines is missed. A supplied file is masked only by `mask_boxes` (`[left, top, width, height]`, 0 to 1). The original in `supplied/` stays unmasked, so never publish that folder.

## Writing

- Apply the `asd-ste100` skill to all visible text, in strict mode. Run its `scripts/ste-lint.py` on the text of the built page, without the code. If that skill is not installed, use short sentences in the active voice, with one instruction per sentence.
- One action per step. The reader does it, looks, and goes on.
- Write `do` for someone who has never seen the program. Name the button as the screen does.
- `ifnot` gives the likely failure and its fix. Prefer one that you saw during the capture.
- Say it when a flag exists only to keep the guide away from the reader's own settings.

## When you change a step

Change it in `steps.json`, capture again and build again. A changed action makes its own capture and all later ones stale, because earlier steps set up later ones.
