# llm-kit

Skills, mods and plugins for [Claude Code](https://claude.com/claude-code), one folder per item.

| Folder | What | How to load |
|---|---|---|
| `skills/` | Agent skills (`SKILL.md` + references) | Copy or symlink a folder into `~/.claude/skills/` |
| `mods/` | Function-hook plugins that change Claude Code's interface (status bands, panes, slash commands) | Set `CLAUDE_CODE_PLUGIN_DIRS=<repo>/mods` in `~/.claude/settings.json` |
| `plugins/` | Standard Claude Code plugins | `claude plugin install <path>` |

## Skills

| Skill | What it does |
|---|---|
| `teamwork` | Claude as lead splitting work across Claude subagents and OpenCode agents: routing, sizing, briefs, monitoring, review |
| `project-context` | Keeps a `PROJECT_CONTEXT.md` per repo: intent, stakeholders, invariants, what is deliberately unfinished |
| `handover-workflow` | Writes and executes handover docs so a cold-start session can carry out planned work |
| `source-port` | Rebuilds a native program you own as compiling source from its shipped binary |
| `research` | Researches a real-life decision against captured evidence and ends in an HTML report |
| `discuss` | Talk a thing through: short turns, one question at a time, stays on until you stop it |
| `teach` | Teaching workspace over many sessions: mission, learner profile, glossary, resources, a spaced review queue and a learning record per topic; practice is graded in the terminal |
| `learn` | Learn by talking, inside an existing `teach` workspace: tutor-led back-and-forth, predict-before-reveal, records written at close instead of HTML lessons |
| `explain` | Router over the five `visual-*` skills: agrees with the user in 1–2 lines what the page shows, then picks the format from the subject, offers two when two fit, obeys an explicit request |
| `visual-explain` | One scrollytelling HTML explainer per concept: sticky SVG or Three.js graphic driven by prose steps, animated tokens and self-drawing paths, a collision check script and a fresh-eyes review |
| `visual-explain-3d` | One 3D explainer per concept in a readable one-screen player: a continuous timeline stepped with Next/Back and a scrubber (scroll as an option), shader cross-sections, additive beams and particles computed from one shared model, an observer inset and frozen-moment screenshots |
| `visual-render` | One animated isometric figure of a real system read from its own config or code, built on the Anatomy kit: an inventory with sources first, then a machine or crafted modules, tokens on the real paths, outcomes as places |
| `visual-map` | One static HTML map per system: ELK auto-layout, animated dashed edges showing data direction, click-to-focus, collapsible groups for large systems and named flows traced end to end |
| `visual-process` | One HTML process diagram per procedure, lifecycle or attack chain: steps and decisions laid out by ELK, inputs and outputs as chips beside each step, a state rail for the subject, named paths that play end to end with the view following |
| `decision-page` | One HTML page per round of decisions: a card per decision with labelled pictures, tap options with the suggested pick marked, a note field, and one copied line of answers to paste back; also a catalog grid to comment on |
| `diff-review` | One HTML page per git diff for review: one row per diff block that says what the code did up to now, why it changes and what changes, word meanings on hover, comments on a code line or a block, and one "Copy all feedback" text that the reader pastes back to the agent |
| `walkthrough` | One HTML page per how-to: every step is run and recorded, with the real screenshot or output, numbered markers, a check and a fix for the likely failure; private details are masked in the image, and steps that nobody ran are marked |
| `marktplaats` | Sell-and-check-up workflow for Marktplaats via the Chrome extension; every outgoing message is approval-gated |
| `stackoverflow` | Practice pre-LLM problem solving: a simulated search results page of Q&A threads that are each a little off from your case, rendered as one local HTML page from JSON, so you find the pattern yourself |

## Mods

See `mods/CLAUDE.md`: `cockpit`, `context-bar`, `handover-report`, `tldr`.

Previously published as `ClaudeMods` and `llm-skills`; both are archived and point here.
