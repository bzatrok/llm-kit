---
name: visual-delta
description: 'Show what changed in something you can see (a screen, a layout, a model, a game, a floor plan) as one HTML page: a picture of the real thing, a labelled pin at each new, gone or changed place, a before/after switch and a list. Use when the user says /visual-delta, "visualize the delta", "show me before and after", "show the differences on a picture", or wants the visible result of a change. Not for reading code changes, use diff-review. Not for choosing between options, use decision-page.'
---

# visual-delta

Make ONE page from `template.html` in this folder. The reader sees in one look where a thing changed, and under it what each change is.

**When not to use it.** One change goes in the chat, with one picture. A change that nobody can see (a refactor, a speed-up) goes in the chat as a short list or a small table.

## 1. Find the delta

Take it from evidence, in this order, and never from memory alone:

1. What the user named: two branches, two versions, two files, two pictures, a plan and what was built.
2. Nothing named: the work of this session. In a repository, read `git diff` against the branch point, and the uncommitted changes.
3. Still unclear which two states: ask that one question.

Turn it into 3 to 12 items a person would notice, not files or functions. Each item is one of:

| Kind | Mark | It needs |
| --- | --- | --- |
| `add` | + green | `now` |
| `drop` | − red | `was`, and what takes its place, if anything |
| `change` | ~ blue | `was` and `now` |
| `same` | white | only a name; at most five, so that the reader finds their way |

## 2. Get the picture

The picture is the real thing, in this order: a render of the project's own model, a screenshot of the running thing, an existing plan or photo, a drawing made for this page.

- One view that holds most of the places. For something with an inside, take the wall off: a straight side view without perspective, transparent background, about 2400 px wide.
- Bright enough that dark parts stand out from the ground colour.
- For a system or a flow, draw it as plain boxes in an SVG file and use that as the picture.
- No sensible picture: set `photo: null`. The page is then the list and the pairs.

Find each place by measuring. Look at the picture, or project the coordinates from the code: for a straight side view it is `(x - left) / width`. Never guess a place.

**Pairs.** Where a change can be seen up close, add the same view before and after: same camera, same size, same light. To get "before", run the old version in a separate worktree or take an old picture. No "before" to be had: show "after" alone and leave out `was`. Never fake one.

## 3. Fill in the template

Copy `template.html` and change only the `D` block, the `<title>`, the `claude:search` text and `--ground`.

- `--ground` is the subject's own colour, as a flat field. Put `--on` to `#fff` on a dark one. It must not be close to the green, red or blue of the marks.
- Names of at most four words: they stand in the labels. The script places the labels, so do not position them.
- `was` and `now`: one sentence each, what the reader sees or does, no code names.
- `note`: what is not checked, a number, or a source.
- `foot`: what kind of picture it is and what was not verified.
- Apply the `asd-ste100` skill to all visible text.

## 4. Check and give it

Take a screenshot at 1500 x 1100 and at 400 x 850 with a headless browser, and look at both:

- Each pin sits on its part. This is the mistake that happens most.
- No label is cut off or covers another, and no line runs through a label that is not its own.
- The switch shows the right set. Open the page with `#was` and `#now` at the end of the address: `drop` is missing after, `add` is missing before.
- More labels than fit in one row stand in two, and then a line can pass behind another label. Shorten names or drop `same` items until they fit.

Keep the page private: an artifact with its pictures beside it, or a local file. Give the link first, then the changes in one or two sentences. If the user answers with choices to make, go on with decision-page.
