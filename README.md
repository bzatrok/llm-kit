# llm-kit

Skills, mods and plugins for [Claude Code](https://claude.com/claude-code), one folder per item.

| Folder | What | How to load |
|---|---|---|
| `skills/` | Agent skills (`SKILL.md` + references) | Copy or symlink a folder into `~/.claude/skills/` |
| `mods/` | Function-hook plugins that change Claude Code's interface (status bands, panes, slash commands) | Set `CLAUDE_CODE_PLUGIN_DIRS=<repo>/mods` in `~/.claude/settings.json` |
| `plugins/` | Standard Claude Code plugins | `claude plugin install <path>` |

## Skills

### Visualize

Each skill makes one HTML page. If you do not know which skill to use, start with `explain`. The `visual-*` skills in this table need the `explain` folder next to them.

| Skill | What it does |
|---|---|
| `explain` | Selects the `visual-*` skill that fits the subject. If two skills fit, it offers both. |
| `visual-explain` | Teaches a concept or mechanism step by step, beside a graphic that stays in view. |
| `visual-explain-3d` | Shows a concept in continuous 3D. You move through it with Next, Back and a scrubber. |
| `visual-map` | Shows how the parts of a system connect, and in which direction the data moves. |
| `visual-process` | Shows the steps, decisions, inputs, outputs and states of a procedure. |
| `visual-render` | Draws a real system as an animated isometric figure. It reads the system from its own config or code. |
| `walkthrough` | Makes a how-to guide or a security finding with real screenshots. It runs, records and checks every step, and masks private details. |

### Decide and review

| Skill | What it does |
|---|---|
| `discuss` | Discusses a subject with you in short turns, one question at a time, until you stop it. |
| `research` | Compares the options for a real-life decision against captured evidence, and writes an HTML report. |
| `decision-page` | Makes a page of open decisions. You tap your answers, then paste one line back into the chat. |
| `decision-audit` | Records decisions in `DECISIONS.md` and shows them as a timeline: what was decided, when and why. |
| `diff-review` | Makes a review page from a git diff, with explanations. You comment on lines, then paste one feedback text back into the chat. |
| `visual-delta` | Shows what changed in something you can see: a picture with a pin at each new, gone or changed place, and a before/after switch. |

### Learn

| Skill | What it does |
|---|---|
| `teach` | Teaches a topic over many sessions, with a mission, records, spaced review and graded practice. |
| `learn` | Teaches by conversation. It uses the same records as `teach`. |

### Run a project

| Skill | What it does |
|---|---|
| `project-context` | Keeps `PROJECT_CONTEXT.md`: the intent, the stakeholders, the invariants, and what is deliberately unfinished. |
| `handover-workflow` | Writes and executes handover documents, so that a session with no context can do planned work. |
| `teamwork` | Splits work across subagents and OpenCode agents, with Claude as the lead. |
| `source-port` | Rebuilds a native program that you own, from its binary, as source code that compiles. |

### Everyday

| Skill | What it does |
|---|---|
| `asd-ste100` | Rewrites English text in short, clear sentences that have one meaning. Most skills here use it for the text they write. |
| `marktplaats` | Sells your items on Marktplaats through Chrome. You approve every message before it sends the message. |

## Mods

See `mods/CLAUDE.md`: `cockpit`, `context-bar`, `handover-report`, `tldr`.

Previously published as `ClaudeMods` and `llm-skills`; both are archived and point here.
