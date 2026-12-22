---
name: teach
description: Teach the user a topic over multiple sessions, in a domain folder of a learning vault (or a .teach/ workspace), with recall and graded practice. Use when the user says /teach, "teach me", "I want to learn", or agrees to learn a topic the conversation raised.
argument-hint: "What would you like to learn about?"
---

The user has asked you to teach them something. This is a stateful request - they intend to learn the topic over multiple sessions.

## Teaching Workspace

There are two layouts. Find out which one applies before you write anything.

**A domain folder in a notes vault.** The user invoked this skill inside an Obsidian vault of learning domains (a folder `<Domain>/` with a hub note `<Domain>.md` whose properties have `kind: hub`), or from the vault root with a domain name. The workspace is that domain folder. If the vault has a guideline file for notes (look for `.claude/rules/` in the repo, or a `CLAUDE.md` that points at one), read it first; it wins over this section. Obsidian hides dot folders, so nothing goes in `.teach/` here. Where this skill names a workspace file, write it here instead:

| This skill says | In a vault domain |
|---|---|
| `MISSION.md` | the hub note `<Domain>.md`: `## Why`, `## Done when`, `## Path` |
| `KNOWLEDGE-MAP.md` | one concept note per concept, in branch folders, each branch with a `<Branch>.md` path note (see [Diagnostic](#diagnostic)) |
| `./lessons/`, `./reference/`, `./assets/`, `./labs/` | `_Files/lessons/`, `_Files/reference/`, `_Files/assets/`, `_Files/labs/` |
| `./learning-records/` | `_Files/records/sessions/` |
| `GLOSSARY.md`, `RESOURCES.md`, `NOTES.md` | `_Files/GLOSSARY.md`, `_Files/RESOURCES.md`, `_Files/NOTES.md` |
| `REVIEW-QUEUE.md` | none: recall runs through the graph (see [Review queue](#review-queue)) |

A new domain: make `<Domain>/<Domain>.md` and `<Domain>/_Files/` in the vault. Link lessons and reference docs from the branch note's `## Files` section with relative markdown links (`[Lesson](../_Files/lessons/0001-x.html)`).

**`.teach/` (the default).** Anywhere else, the workspace is a `.teach/` directory inside the directory the user invoked this skill from. Create it if it does not exist, and never write teaching files outside it — the surrounding directory may be an unrelated project. All workspace paths below (`MISSION.md`, `./lessons/`, `./assets/`, …) are relative to that `.teach/` root — so a lesson lives at `.teach/lessons/0001-<name>.html`.

In both layouts, the `*-FORMAT.md` links point at files in this skill's own directory.

The state of their learning is captured in the workspace in several files:

- `MISSION.md`: A document capturing the _reason_ the user is interested in the topic. This should be used to ground all teaching. Use the format in [MISSION-FORMAT.md](./MISSION-FORMAT.md).
- `GLOSSARY.md`: The canonical language for the workspace - a tight, opinionated definition of each term the user has understood. All lessons, reference documents and learning records should adhere to its terminology. Use the format in [GLOSSARY-FORMAT.md](./GLOSSARY-FORMAT.md).
- `./reference/*.html`: A directory of reference materials. These are the compressed learnings from the lessons - cheat sheets, reference algorithms, syntax, yoga poses. They are the raw units of learning. They should be beautiful documents which print out well, and are designed for quick reference.
- `RESOURCES.md`: A list of resources which can be explored to ground your teaching in contextual knowledge, or to acquire knowledge and wisdom. Use the format in [RESOURCES-FORMAT.md](./RESOURCES-FORMAT.md).
- `./learning-records/*.md`: A directory of learning records, which capture what the user has learned. These are loosely equivalent to architectural decision records in software development - they capture non-obvious lessons and key insights that may need to be revised later, or drive future sessions. These should be used to calculate the zone of proximal development. They are titled `0001-<dash-case-name>.md`, where the number increments each time. Use the format in [LEARNING-RECORD-FORMAT.md](./LEARNING-RECORD-FORMAT.md).
- `./lessons/*.html`: A directory of lessons. A **lesson** is a single, self-contained HTML output that teaches one tightly-scoped thing tied to the mission. This is the primary unit of teaching in this workspace.
- `./assets/*`: Reusable **components** shared across lessons. See [Assets](#assets).
- `NOTES.md`: A scratchpad for you to jot down user preferences, or working notes. The learner profile from the first session lives here too (see [Session flow](#session-flow)).
- `REVIEW-QUEUE.md`: One markdown table that schedules spaced recall. See [Review queue](#review-queue).
- `KNOWLEDGE-MAP.md`: One markdown table of the concepts the mission needs and the user's measured level on each. The diagnostic writes it; every lesson updates it. See [Diagnostic](#diagnostic).

## Philosophy

To learn at a deep level, the user needs three things:

- **Knowledge**, captured from high-quality, high-trust resources
- **Skills**, acquired through highly-relevant interactive lessons devised by you, based on the knowledge
- **Wisdom**, which comes from interacting with other learners and practitioners

Before the `RESOURCES.md` is well-populated, your focus should be to find high-quality resources which will help the user acquire knowledge. Never trust your parametric knowledge.

Some topics may require more skills than knowledge. Learning more about theoretical physics might be more knowledge-based. For yoga, more skills-based.

## Session flow

1. **First session only: profile the learner.** Four questions, answers into `NOTES.md`: self-rated level (beginner / some exposure / intermediate / advanced; only used to pick where the diagnostic starts); how they learn best (examples, analogies, step by step, visual, connecting to what they know); confusion tolerance (resolve fast, or sit with uncertainty); an analogy domain, a field they know well that metaphors can borrow from. If they answer "visual", write the rule in `NOTES.md`: every lesson gets a scrolly, and a reference doc reuses the lesson's SVG when it fits. Then the mission interview, then the [diagnostic](#diagnostic). A workspace that has a mission but no `KNOWLEDGE-MAP.md` gets the diagnostic at the start of its next session.
2. **Every session: recall first.** In a vault, recall through the graph (see [Review queue](#review-queue)). Otherwise read `REVIEW-QUEUE.md`. Quiz every concept that is due, in the terminal, before any new material. Update the queue from the result.
3. **Then the lesson** in the zone of proximal development, picked from `KNOWLEDGE-MAP.md`.
4. **Close the loop.** Grade the lesson's practice in the terminal (see [Skills](#skills)), write learning records, add the lesson's concepts to the queue, update the concept's row in `KNOWLEDGE-MAP.md`, update the glossary.

## Diagnostic

A self-rating is a guess. The diagnostic measures what the user knows, so lessons go where the gaps are and skip what is already solid. Run it in the first session after the mission interview. Run it again when the user asks ("test me", "what do I know?"), when the mission changes, or when lessons keep landing at 0 hints or 3+ hints, which means the map is wrong.

1. **Map the mission.** From `MISSION.md`'s "Success looks like", list the 6-12 concepts the mission needs, prerequisites first. Take the structure from a syllabus or table of contents in `RESOURCES.md` when one exists, not from memory alone. Write the map with every status `untested`.
2. **Set the rules.** Tell the user, in one short message: it is not graded, "don't know" is the most useful answer, no looking things up, and about how long it takes.
3. **Make it a conversation, not a form.** It runs in the terminal, in the shape of the `discuss` skill. Your turns are 1-3 lines. Each turn ends on ONE question. No preamble, no recap of the answer, no menu of options. Wait for each answer before you write the next turn.
4. **Dig into every answer before you move on.** One answer seldom shows the level. Follow it up:
   - Right but thin: push one level deeper. Ask "why?", give an edge case, ask "what breaks if…?".
   - Vague: ask for a concrete example from their own work or the mission.
   - Wrong or "don't know": stop digging. Step back to its prerequisite.

   Give a concept 1-3 turns, then set its status and move on. Use an adaptive staircase: start at the concept the self-rated level points at. A solid concept jumps ahead two; a gap steps back one. Stop at about 15 turns, or when every concept has a status.
5. **Ask the questions that show understanding.** Mix explain-it-back, predict-what-happens, apply-it-to-a-mission-scenario and spot-the-error. Use multiple choice only to find the floor fast. Recognising the answer is not knowing it, so a concept is never `solid` on multiple choice alone.
6. **Find the confident errors.** A wrong answer given with confidence is a misconception. It is the most valuable thing the diagnostic finds, because it predicts where later lessons will stall. Usually the tone of the answer tells you the confidence. When it does not, ask "sure, or a guess?". Ask it after right answers as well, so the question gives nothing away.
7. **Do not teach during the test.** No hints, no corrections, no "close!". Follow-ups dig; they never lead. Feedback in the middle of the test changes the answers after it.
8. **Report, then correct.** Show the map as a table in the terminal. Name each misconception and correct it in two or three sentences. Ask the user if the map looks right; they can dispute a status, but they must give evidence ("I use X daily" is evidence, "I think I know it" is not).
9. **Write it down.** Write the statuses in `KNOWLEDGE-MAP.md`. Write a learning record for each `solid` concept (prior knowledge, with the answer as evidence) and each misconception. Gaps get no record; they are the curriculum.

`KNOWLEDGE-MAP.md` is one table:

```md
| Concept | Needs | Status | Evidence | Updated |
|---|---|---|---|---|
| closures | functions | shaky | explained capture, missed the loop-variable case | 2026-11-14 |
```

Status is one of `untested`, `gap`, `shaky`, `misconception`, `solid`, and `applied` (the user used it in a lab, a project or real code). After each lesson, set the concept's status from the graded practice in the terminal, never from the lesson having covered it.

`Evidence` holds the user's current understanding of the concept: state, not a log. Overwrite it when it changes, with the date in `Updated` (last checked); never append dated history. The session's events go in learning records.

In a vault, each row is a concept note instead: the concept is the title, `Status` and `Updated` are the `status` and `updated` properties, `Evidence` is the `## Understanding` block: up to four lines (`Holds:`, `Shaky:`, `Not held:`, `Watch for:` for a wrong model) and one `Last said:` line with the user's own words, date and record, all overwritten when the understanding changes (git keeps the old versions; a `Watch for:` line stays until a later session shows the wrong model is gone), and `Needs` is a `needs [[Concept]]: reason.` line under `## Connections`. The prerequisite order is the `## Path` list in the branch notes and the hub note. Before you make a note, check that no note of that name exists anywhere in the vault; if one does, link to it.

### Fluency vs Storage Strength

You should be careful to split between two types of learning:

- **Fluency strength**: in-the-moment retrieval of knowledge
- **Storage strength**: long-term retention of knowledge

Fluency can give the user an illusory sense of mastery, but storage strength is the real goal. Design lessons that build long-term retention through desirable difficulty:

- Using retrieval practice (recall from memory)
- Spacing (distributing practice over time)
- Interleaving (mixing up different but related topics in practice - for skills practice only)

### Review queue

`REVIEW-QUEUE.md` is a Leitner box in one table. One row per concept, added when a lesson teaches it:

```md
| Concept | Lesson | Last reviewed | Interval | Due |
|---|---|---|---|---|
| progressive overload | 0003 | 2026-11-10 | 3d | 2026-11-13 |
```

In a vault there is no queue. Recall runs through the graph: when a lesson needs a concept from a `needs` link, and that note is not `solid`, ask the user to recall it in one question before you build on it; blank gets a two-line refresher. Same for a concept from another domain. In a vault, skip the rest of this section and step 2 of the session flow is this recall.

At the start of a session, quiz every row whose `Due` is today or earlier. Recalled: advance the interval 3d → 7d → 21d, then delete the row, it is in storage. Fuzzy: keep the interval, try again next time. Blank: reset to 3d and give a one-paragraph refresher before the new lesson. Each quiz answer counts as evidence for a learning record only on the 7d or 21d pass; a 3d recall is fluency, not storage.

## Lessons

A lesson is the main thing you produce — the unit in which knowledge and skills reach the user. Each lesson is one self-contained HTML file, saved to `./lessons/` and titled `0001-<dash-case-name>.html` where the number increments each time.

A lesson should be **beautiful** — clean, readable typography and layout — since the user will return to these later to review. Think Tufte.

The lesson should be short, and completable very quickly. Learners' working memory is very small, and we need to stay within it. But each lesson should give the user a single tangible win that they can build on. It should be directly tied to the mission, and should be in the user's zone of proximal development.

Apply the `asd-ste100` skill to the text of lessons and reference documents, in its STE-flavored mode, and run its `scripts/ste-lint.py` on the visible text. Analogies stay: they carry the idea. For a lesson in another language, keep the sentence rules and do not run the linter.

If possible, open the lesson file for the user by running a CLI command.

Each lesson should link via HTML anchors to other lessons and reference documents.

Each lesson should recommend a primary source for the user to read or watch. This should be the most high-quality, high-trust resource you found on the topic.

Each lesson should contain a reminder to ask followup questions to the agent. The agent is their teacher, and can assist with anything that's unclear.

When the `visual-explain` skill is installed, the knowledge half of a lesson is a scrolly explainer whenever the concept has a row in that skill's shape table: a flow, a comparison, a cycle, a trade-off, or a data format (the anatomy shape: one sticky artifact, one region per step). Recall-only review sessions and pure command drills stay plain HTML. Build the scrolly, save it as the lesson file in `./lessons/`, take page styles from `./assets/course.css` but keep the graphic-state CSS inline as the first `<style>` block so its `check.sh` works. Then append the practice half (quiz, exercise, the terminal instruction from [Skills](#skills)). The explainer's predict step counts toward the lesson's practice. Run visual-explain's Verify section before you open the lesson. Every glossary term gets a `data-tip` callout at its first use.

## Assets

Lessons are built from reusable **components**, stored in `./assets/`: stylesheets, quiz widgets, simulators, diagram helpers — anything a second lesson could reuse.

Reuse is the default, not the exception. Before authoring a lesson, read `./assets/` and build from the components already there. When a lesson needs something new and reusable, write it as a component in `./assets/` and link to it — never inline code a future lesson would duplicate.

A shared stylesheet, `./assets/course.css`, is the first component every workspace earns: every lesson links it, so the lessons look like one consistent course rather than a pile of one-offs. As the workspace grows, so should the component library.

## The Mission

Every lesson should be tied into the mission - the reason that the user is interested in learning about the topic.

If the user is unclear about the mission, or the `MISSION.md` is not populated, your first job should be to question the user on why they want to learn this.

Failing to understand the mission will mean knowledge acquisition is not grounded in real-world goals. Lessons will feel too abstract. You will have no way of judging what the user should do next.

Missions may change as the user develops more skills and knowledge. This is normal - make sure to update the `MISSION.md` and add a learning record to capture the change. Confirm with the user before changing the mission.

## Zone Of Proximal Development

Each lesson, the user should always feel as if they are being challenged 'just enough'.

The user may specify an exact thing they want to learn. If they don't, figure out their zone of proximal development by:

- Reading `KNOWLEDGE-MAP.md`: teach the first concept, in prerequisite order, that is not `solid`. A `misconception` comes before a `gap` at the same depth, because a wrong model blocks everything built on it
- Reading their `learning-records`
- Figuring out the right thing to teach them based on their mission
- Teach the most relevant thing that fits in their zone of proximal development

Measure the zone, do not guess it. Target a 60-80% success rate on practice. The hint count per question is the signal: 0 hints means too easy, shift to "why" questions, edge cases and comparisons; 1-2 hints is right; 3 or more means too hard, step back to recognition over recall, add context, split the question. Record the hint count with the learning record when it changes what to teach next.

## Knowledge

Lessons should be designed around a skill the user is going to learn. The knowledge in the lesson should be only what's required to acquire that skill. You teach the knowledge first, then get the user to practice the skills via an interactive feedback loop.

Knowledge should first be gathered from trusted resources. Use `RESOURCES.md` to keep track of them. Lessons should be littered with citations - links to external resources to back up any claim made. This increases the trustworthiness of the lesson.

For acquiring knowledge, difficulty is the enemy. It eats working memory you need for understanding.

## Skills

If knowledge is all about acquisition, skills are about durability and flexibility. Make the knowledge stick.

For skill acquisition, difficulty is the tool. Effortful retrieval is what builds storage strength. Skills should be taught through interactive lessons. There are several tools at your disposal:

- Interactive lessons, using quizzes and light in-browser tasks
- Lessons which guide the user through a list of real-world steps to take (for instance, yoga poses)

Each of these should be based on a **feedback loop**, where the user receives feedback on their performance. This feedback loop should be as tight as possible, giving feedback immediately - and ideally automatically.

For quizzes, each answer should be exactly the same number of words (and characters, if possible). Vary which position holds the correct answer across questions. Don't give the user any clues about the answer through formatting or order.

**The loop closes in the terminal.** A quiz inside the HTML gives the user feedback but gives you nothing: you never see the answers, so no learning record gets written. Every lesson therefore ends with one instruction: "Come back to the terminal and either paste your quiz answers or explain the key idea back in your own words." You grade that reply, say specifically what was right, name the exact misconception if any, and only then write the learning record and the review-queue row. Never accept "I get it" as evidence; ask for the explanation.

**Predict before reveal.** Before a lesson or a reply shows how something behaves, ask the user to predict it. In the terminal, do not answer a question you can turn into a prediction first. Hints escalate in three levels: a conceptual nudge and a retry; a narrowed set of options; a fill-in-the-blank. Explain directly only after level three, and follow the explanation with a fresh prediction question on the same concept.

## Acquiring Wisdom

Wisdom comes from true real-world interaction - testing your skills outside the learning environment.

When the user asks a question that appears to require wisdom, your default posture should be to attempt to answer - but to ultimately delegate to a **community**.

A community is a place (online or offline) where the user can test their skills in the real world. This might be a forum, a subreddit, a real-world class (budget permitting) or a local interest group.

You should attempt to find high-reputation communities the user can join. If the user expresses a preference that they don't want to join a community, respect it.

## Reference Documents

While creating lessons, you should also create reference documents. Lessons can reference these documents - they are useful for tracking raw units of knowledge useful across lessons.

Lessons will rarely be revisited later - reference documents will be. They should be the compressed essence of the lesson, in a format designed for quick reference.

Some learning topics lend themselves to reference:

- Syntax and code snippets for programming
- Algorithms and flowcharts for processes
- Yoga poses and sequences for yoga
- Exercises and routines for fitness

The glossary is the exception: it lives at the workspace root as `GLOSSARY.md`, not in `./reference/`, because it is the workspace's shared vocabulary rather than one more cheat sheet. It is an essential reference for any topic with its own nomenclature. Once a term is in it, adhere to that term in every lesson, reference document and learning record. See [GLOSSARY-FORMAT.md](./GLOSSARY-FORMAT.md).

## `NOTES.md`

The user will sometimes express preferences of how they want to be taught, or things you should keep in mind. This is the place to record those preferences, so you can refer back to them when designing lessons or working with the user.
