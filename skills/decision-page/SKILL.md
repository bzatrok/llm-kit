---
name: decision-page
description: 'Build one HTML page that collects a round of decisions from one person: a card per decision with pictures, options to tap, a suggested pick and a note field, and one line of answers to paste back. Also a catalog of items to comment on. Use when about three or more decisions are open, or fewer that need pictures side by side, or the user says "decision page", "decision html", "feedback page", "component catalog", "show me the options as a page". Not for reviewing a code change, use diff-review.'
---

# decision-page

Produce ONE HTML page from `template.html` in this folder. The reader scrolls it once, taps an option per decision, writes notes where they want, taps **Copy answers and notes** and pastes one line back in the chat (`1B, 2A` plus one `label: note` line per note).

**When not to use it.** One open question goes in the chat, with its context. A page costs the reader a context switch, so use it from about three decisions up, or from the first one that needs pictures side by side.

## What the page holds

1. **Top**: title, who asks, the date, what the round is about, where to paste the line. Two or three sentences.
2. **A card per decision** (`<section>`): a large label (`1`, `2`, or a letter), the question as the heading, one line of fact, the pictures, the options, a note field.
3. **A catalog** (optional, `<div class="cat">`): small cards in a grid, one picture and a note field each, no options. For "show me everything and let me comment".
4. **The sidebar**, fixed at the left: "Copy answers and notes", the answer line so far, "Take all suggested picks", and a list of all questions and items. The list shows the pick beside each question. The script builds the list from the sections, so do not write it by hand. On a screen narrower than 760 px the sidebar is a bar at the bottom, without the list.

## Content rules

- **Labels are the answer.** The label in the card, in the picture caption and in the copied line is the same string (`3B`). Labels run on across rounds; never reuse one for a new question. Say at the top which labels are new.
- **The page shows only what is open.** When an answer comes back, take that card off the page and list it in one line at the top ("Answered: 1 is B, 2 is A"). The reader must never scroll past a question they already answered. Keep the storage key when you only remove cards, so notes on the open ones survive.
- **Two to four options**, each one line in plain words. Mark exactly one as `<i>Suggested</i>` when you have a recommendation, and say why in the card text, not in the button.
- **Every picture has a caption and alt text** that say which option it shows and what kind of picture it is: a render of the real thing, a mock, or a drawing. A stretched or faked picture is named as such.
- **State what you did not check** in the card, in one sentence. A number without a source is left out.
- **Plain text.** Apply the `asd-ste100` skill to all visible text, in strict mode, and run its `scripts/ste-lint.py` on the text of the page. Standard labels, no slogans. The page is read once, often on a phone or a tablet.
- **The note field is always there**, also on a card with options: the best answers arrive as "B, but ...".

## Layout rules (each one comes from a page that failed)

- **No picture taller than the screen.** Pictures get `max-height: min(66vh, 760px)` with `object-fit: contain`. A picture at full card width on a wide monitor fills the whole window and the reader sees one tank and no question.
- **Pictures sit side by side when there is room**: a grid with `auto-fit` and a minimum column of about 460 px, so two columns on a laptop beside the sidebar and one on a phone. Options that are compared belong in one row.
- **Tap a picture to see it full screen** (a `<dialog>`; tap again or Escape closes). So the grid may show them small.
- **Catalog cards go in their own grid** (minimum about 340 px), three across on a laptop.
- **Tap targets are at least 48 px high**, with a gap between them.
- **The sidebar and the bar must not cover content**: the body has left padding as wide as the sidebar, and on a phone bottom padding as high as the bar on its tallest wrap.
- **Headings are short.** The `<h2>` of a card is also its text in the sidebar, so a heading of more than about six words wraps there.
- **Check it before you send it**: take a screenshot at about 1500 x 900 and at about 400 x 850 with a headless browser, and look at both. The first screen must show the title and at least the first question with its pictures.

## Behaviour (already in the template)

- State lives in `localStorage` under one key per page. **Change the key** (`decision-page-CHANGE-ME`, two places) and raise it when a new round replaces the questions, or old picks show up on new questions.
- A second tap on a picked option clears it.
- The sidebar marks the card the reader is at, and the « button hides the sidebar. That choice holds for all decision pages in the browser.
- "Take all suggested picks" fills only the questions with no answer yet.
- The copied text is the answer line, then one line per note (`label: text`). Every `data-q` on an option or a textarea is part of it, in page order.
- The two `window.claude?.hot` lines keep state across live reloads where that host API exists; they do nothing elsewhere.

## Steps

1. List the decisions: label, question, options, your pick, the pictures each needs. Drop any you can settle yourself.
2. Make the pictures. Same view, same size and same lighting across the options of one question. JPEG, about 1600 px on the long side.
3. Copy `template.html`, fill it, set the storage key, delete the parts you do not use.
4. Screenshot it at both sizes and fix what you see.
5. Give the reader the link or the file first, then the list of labels, then: "tap, copy, paste the line here".
6. When the line comes back: add each answer to `DECISIONS.md` as the `decision-audit` skill says (format, first run, commit), with the note word for word, before you act on it. An answer with a note that changes the option ("B, but smaller") is a new instruction, not option B.

## Where the page lives

Any place the reader can open on their devices: a private hosted page, or the file itself with the pictures beside it. Keep the page private to the reader unless they ask to share it. Keep the generator inputs (the HTML and the pictures) where the next round can find them, because the next round updates the same page.
