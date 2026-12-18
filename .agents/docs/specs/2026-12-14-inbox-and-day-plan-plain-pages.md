---
created: 2026-12-14
updated: 2026-12-14
status: implemented
format: 2
---

# daily-workflow: a plain look for the Inbox and day plan pages, like the 3-day board

The Inbox page and the day plan page get the text and type rules of the 3-day board: no mono typeface and no uppercase labels, readable gray text, no decorative labels and symbols. Their frames stay, and so does what the pages do.

## Context

The 3-day board got a plain look in the spec [about the flat board](2026-12-14-plan-3-days-plain-board-backlog-filters-card-notes.md). The Inbox page and the day plan were out of scope then. The user's question: should they not be simplified in their UI too. The answer from the review: yes, both carry the same tells that left the board.

What follows from the rules of the board without a question:

- Type: no mono typeface, text of at least 12.5 px, gray text `#63625C` instead of `#87867F`, no uppercase labels.
- No label above or next to the heading: "Inbox" next to the date and the line "date · work plan · normal" above the headline of the plan become plain text.
- The symbols ⏱, ↗ and → go. A link is a word.
- Instruction texts go: the hint in "Notes for AI", the sentence under the summary table of the Inbox (an entry that was not opened is marked in the table), the label "AI proposal" on every entry.
- A number stands in one place: the number of Inbox entries is at the progress bar, not a second time in the header.
- Deep Work in the day plan has no coloured border; it stays the first section.
- The counters at the sections of the plan (`0/4`) stay, because they carry information, as plain text.
- The progress bar of the Inbox stays: it shows the state of the entries and is used to move between them.
- The meetings above the day board are one line of text instead of pills.
- The background and the serif heading of the shared style stay, as decided for the board.

The decisions cover what has several sensible versions. The reference is the current 3-day board.

A mockup of both pages with a switch for every question from Q1 to Q12 (made-up data, outside the repo): `~/.ai/worklog/mockups/inbox-and-day-plan-look-2026-12-14.html`.

## Facts

### Day plan

- The list view of a full plan (made-up data, every section) has 13 white frames, 48 text elements in a mono typeface and 53 of 148 text elements smaller than 12.5 px (11 px and 12 px). Source: render in Chromium at 1440 px; `scripts/wl/assets/plan.css`
- 74 text elements have the colour `#87867F`: a contrast of 3.47:1 on the page background and 3.65:1 on white. The WCAG AA threshold is 4.5:1. Source: the same render; contrast calculation
- Uppercase labels: the line above the headline, the sub-headings "Yesterday", "Today", "Blockers" and "Note for AI". Pills: 10 of 7 kinds. A counter in a mono typeface stands at 11 section headings. Source: `plan.css`: `.eyebrow`, `h3`, `.req-l`, `.k`, `.cnt`
- The three acts of the day are three frames with the hours in a mono typeface and the accent colour. The Deep Work section has a 2 px border in the accent colour. Source: `plan.css`: `.act`, `plan-section.deep`
- The board view: four lanes with a coloured background and white cards in them; a hint under the name of three lanes; text in a dashed frame in an empty lane; the meetings as pills. Source: `plan.css`: `.lane`, `.drop`, `.pills`
- Earlier decisions about this look: sections as white cards, a sticky left column and the acts as small cards; a counter at the heading; gray lanes on the board and the meetings as pills. Source: specs `2026-11-27-briefing-plan-page-redesign` D1, D5, D6 and `2026-12-08-plan-page-kanban-board` D14, D15

### Inbox

- The entry view: "Inbox" in uppercase next to the date as the heading; "AI proposal" in uppercase on every entry; the line with the entry number and every field of a card in a mono typeface of 11.5-12 px; the fields are pills with a radius of 999 px. Source: render in Chromium at 1440 px; `scripts/wl/assets/inbox.css`, `inbox-components.js`
- The "2 minutes" block is a box with a border and a fill inside the frame of the entry, with an uppercase label and ⏱. Source: `inbox.css`: `.quick`; spec `2026-11-26-inbox-two-minute-rule` D1
- The PR marks are labels with a border and a fill in three colours. Source: `inbox.css`: `.mark`; spec `2026-12-11-inbox-pr-status-priorities-project` D7, D20
- "+ note for AI" has the colour `#87867F` at 75% opacity: a contrast of 2.5:1 on white. Source: `inbox.css`: `.note-add`; contrast calculation
- The summary: a table with uppercase headings, an instruction sentence, the whole prompt in a dark mono block under an uppercase label, then "Copy prompt". Source: `inbox-components.js`, the summary view
- The bottom bar has 8 buttons with their keys in key caps. Source: `inbox-components.js`, `inbox.css`: `.bar`, `kbd`

### Shared

- The 3-day board uses `#63625C` for gray text (5.81:1 on the page background, 6.12:1 on white), its smallest text is 12.5 px, it has no mono typeface, and the card is its only box. Source: `scripts/wl/assets/plan3.css`
- Each of the three style files has its own copy of the colours and typefaces; a shared file was rejected twice, so that the other page stayed untouched. Source: `inbox.css`, `plan.css`, `plan3.css`; specs `2026-11-23-inbox-one-entry-redesign` D9 and `2026-11-27-briefing-plan-page-redesign` D3

## Out of scope

- What the pages do: the outcomes and fields of the Inbox, the keyboard shortcuts, ticking, the notes for AI, dragging, the order of the lists, the prompt lines and `apply`.
- The JSON of both pages and the rules of the skills.
- The look of the 3-day board; with [D13](#d13) only its shared rules move to another file.
- The page background and the serif heading of the shared style.
- The style of html-spec and the pages of html-review and risk-review.
- Dark mode.

## Decision log

<a name="d1"></a>
### D1: How do the sections of the day plan look?

Round 1 · from Q1 · topic: Day plan

**Chosen: B, The frames stay.** Only the rest goes: the mono typeface, the uppercase labels, the light gray text. The sections are separated more clearly, but the page still consists of boxes.

Why: The frames chosen instead of the recommended flat sections: every section stays a white box. The mono typeface, the uppercase labels and the light gray text go, and the Deep Work section gets the same border as the others.

<details>
<summary>Not chosen (1)</summary>

- **A, Flat** (recommended). A section heading and rows separated by a line, no frames, like the days on the 3-day board. Space separates the sections.

</details>

<a name="d2"></a>
### D2: What about the left column: the headline of the day and the three acts?

Round 1 · from Q2 · topic: Day plan

**Chosen: A, The column stays, the acts as lines of text** (recommended). The hours in bold, the sentence under them, no frames. The shape of the day stays visible while scrolling.

Why: Recommendation accepted: the sticky left column stays; the three small frames and the mono hours go.

<details>
<summary>Not chosen (1)</summary>

- **B, One column.** The headline and the acts at the top of the page, the sections under them. A simpler layout, but the acts disappear after scrolling.

</details>

<a name="d3"></a>
### D3: Which labels on items stay (as plain words)?

Round 1 · from Q3 · topic: Day plan

**Chosen: A, Only those not visible elsewhere** (recommended). `deep`, the PR state (`changes requested`), the state of the Deep Work block and the state of a Notion change. `heavy` and `light` go, because the estimate says it; `recurring` goes, because the section "Outside the limit" says it.

Why: Recommendation accepted: a label stays when nothing else on the page says the same. The labels are plain words in the line under the title of an item; a PR state that needs action (`changes requested`) is red text.

<details>
<summary>Not chosen (2)</summary>

- **B, All.** Every label stays, only without the pill.
- **C, As A, plus heavy and light.** Useful for cards without an estimate.

</details>

<a name="d4"></a>
### D4: Where does 🍅 stay?

Round 1 · from Q4 · topic: Both pages

**Chosen: A, Day plan: once, Inbox: in the option names** (recommended). Day plan: the bare number on an item, the unit once, at the sum in the heading of "Today's tasks" (e.g. `2.75 🍅`). Inbox: `0.5 x 🍅` stays in the list and in the summary, because these are the names of the options in Notion.

Why: Recommendation accepted: the same rule as on the 3-day board, where the unit is named once. The number stands to the right of the title. A deep focus task without an estimate counts as one Deep Work block and shows `~4`, as on the board.

<details>
<summary>Not chosen (2)</summary>

- **B, Everywhere as in Notion.** `2 x 🍅` at every estimate on both pages.
- **C, Nowhere.** Bare numbers, also in the list of the Inbox. The list then no longer shows the names of the options in Notion.

</details>

<a name="d5"></a>
### D5: How do the lanes of the day board look?

Round 1 · from Q5 · topic: Day plan: board

**Chosen: B, The coloured backgrounds stay.** The colour tells the state (in progress, waiting, done). Only the hints go; the box in a box stays.

Why: The coloured lanes chosen instead of the recommended flat columns. The hints under the lane names go, and so does the text in an empty lane, which is an instruction too: the tinted area itself is the place to drop a card, as the mockup shows.

<details>
<summary>Not chosen (1)</summary>

- **A, As on the 3-day board** (recommended). A lane is a heading with the number of cards and a line, no background. The card is the only box. The hints and the texts of empty lanes go: the name of the lane tells the state.

</details>

<a name="d6"></a>
### D6: Does the day plan still have two views (List and Board)?

Round 1 · from Q6 · topic: Day plan: board

**Chosen: A, Both stay** (recommended). No change of habits. Both get the same plain look.

Why: Recommendation accepted: both views stay and follow the same rules.

<details>
<summary>Not chosen (2)</summary>

- **B, Only the board.** One look to maintain. The sections without cards (meetings, daily) stand under the board as today.
- **C, Only the list.** The day board goes together with the lanes In progress and Waiting.

</details>

<a name="d7"></a>
### D7: Does an Inbox entry have a frame?

Round 1 · from Q7 · topic: Inbox

**Chosen: B, The frame stays.** As today. The "2 minutes" block inside it then loses its own frame.

Why: The frame chosen instead of the recommended frameless entry; the summary keeps the same frame. How the "2 minutes" block looks inside it is settled in [D14](#d14).

<details>
<summary>Not chosen (1)</summary>

- **A, No frame** (recommended). The entry is the page: a 760 px column on the page background, white fields. The "2 minutes" block is no longer a box in a box.

</details>

<a name="d8"></a>
### D8: How do the fields of a card look (status, category, estimate, priority, dates, project)?

Round 1 · from Q8 · topic: Inbox

**Chosen: C, Fields with a name above each.** Easier to read for someone new, but every row of fields grows by one line.

Why: Named fields chosen instead of the recommended plain row: every field has its name above it (Status, Category, Estimate, Priority, Reminder, Due, Project), in the typeface of the page and with a small radius. The date fields no longer carry their name inside.

<details>
<summary>Not chosen (2)</summary>

- **A, Plain fields, like the filters on the 3-day board** (recommended). The typeface of the page, a small radius, all in one row.
- **B, The pills stay.** Only the typeface and the size of the text change.

</details>

<a name="d9"></a>
### D9: How does the "2 minutes" block look?

Round 1 · from Q9 · topic: Inbox · amended by [D14](#d14)

**Chosen: A, The only marked block of the page** (recommended). A thin olive border without a fill, the label in plain text ("Do it now, under 2 minutes"), no ⏱, two buttons. It still cannot be missed.

Why: Recommendation accepted for the content: the label in plain text, the action, two buttons, no ⏱ and no fill. The border did not fit the entry frame kept in [D7](#d7); [D14](#d14) settles it.

<details>
<summary>Not chosen (1)</summary>

- **B, A plain line.** A sentence in bold and two buttons, no border. The simplest, but only the bold type sets it apart.

</details>

<a name="d10"></a>
### D10: How do the PR marks and the asks from Slack look?

Round 1 · from Q10 · topic: Inbox

**Chosen: B, Labels with a border, no fill.** More visible, but more boxes.

Why: Outlined labels chosen instead of the recommended line of text: a mark is a label with a thin border and no fill, in the typeface of the page. The ask from Slack has a red border and red text, because someone waits; an approval has an olive border; a merged, closed or already reviewed PR a dark one. The links stay, without ↗.

<details>
<summary>Not chosen (1)</summary>

- **A, One line of text** (recommended). Like the reasons on the cards of the 3-day board: the ask from Slack in red (someone waits), the rest in bold. The links stay.

</details>

<a name="d11"></a>
### D11: What about the bottom bar of shortcuts?

Round 1 · from Q11 · topic: Inbox

**Chosen: A, It stays, the key as plain text** (recommended). The keyboard is the main way of working on this page. The buttons stay, the letter of the shortcut stands next to the name without a key cap.

Why: Recommendation accepted: the eight buttons stay; the key stands next to the name as gray text.

<details>
<summary>Not chosen (1)</summary>

- **B, Only Previous, Next and ?** The other shortcuts are in the help. Less on the screen, but the shortcuts have to be remembered.

</details>

<a name="d12"></a>
### D12: Does the summary show the text of the prompt?

Round 1 · from Q12 · topic: Inbox

**Chosen: A, No, only the button** (recommended). The table and "Copy prompt", as on the 3-day board and in the day plan.

Why: Recommendation accepted: the summary is the table and "Copy prompt", with the number of entries and cards next to the button.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, in a light block.** It shows what goes to the session, but that is a dozen lines of JSON.

</details>

<a name="d13"></a>
### D13: Where does the shared look of the three pages live?

Round 1 · from Q13 · topic: Code

**Chosen: A, One file base.css** (recommended). Colours, typefaces, fields, buttons and text tones in one file, copied next to every page. The files of the pages keep only the layout. It touches the 3-day board too, but only by moving rules.

Why: Recommendation accepted: all three pages now follow the same rules, so the earlier reason to copy the tokens per page (not to touch the other page) no longer holds.

<details>
<summary>Not chosen (1)</summary>

- **B, Three separate files, as today.** Less to move now, but the same colour in three places.

</details>

<a name="d14"></a>
### D14: The entry keeps its frame ([D7](#d7)) and the "2 minutes" block was chosen with a thin olive border ([D9](#d9)), while the option of D7 says the block loses its own frame. How does the block look inside the entry frame?

Round 2 · from Q14 · topic: Inbox · amends [D9](#d9)

**Chosen: A, Lines above and below** (recommended). As the mockup shows for these two answers: the label in plain text, the sentence with the action, two buttons, a thin line above the block and one below it. No box in a box.

Why: Recommendation accepted, asked in the session after round 1: inside the entry frame the block has no border of its own; a thin line above and below sets it apart. The rest of [D9](#d9) holds.

<details>
<summary>Not chosen (1)</summary>

- **B, An olive border inside the entry frame.** A thin olive border without a fill inside the frame of the entry. More visible, but a box in a box, like the PR marks of D10.

</details>

<a name="d15"></a>
### D15: How do the pages load `base.css`?

After implementation · 2026-12-14 · topic: Code

**Choice:** Every page style file starts with `@import url("base.css")`, and `base.css` is copied with the assets of each page. The markup of the Inbox page and of the 3-day board does not change, so their format numbers stay (1 and 2). The plan page is format 9, because the markup of its items changed.

Why: [D13](#d13) did not say how the file is loaded. Pages rendered earlier link only their own style file and share the assets folder with the new ones; with the import they keep their look after the next render. The computed styles of the 3-day board are the same before and after the move.

<a name="d16"></a>
### D16: Which other labels go with [D3](#d3), and how does the state of my pull request read?

After implementation · 2026-12-14 · topic: Day plan

**Choice:** Every kind of "Outside the limit" goes (`recurring`, `follow-up`, `calendar`, `agenda`). The state of my pull request is written as words: waiting for review, changes requested, CI failing, approved, CI pending. "changes requested" and "CI failing" are red.

Why: D3 named only `recurring`; the other kinds say the same as the name of the section, and the mockup showed the list without them. A failing CI on my own pull request needs my action, like requested changes.

<a name="d17"></a>
### D17: What does the sum in the heading of "Today's tasks" count?

After implementation · 2026-12-14 · topic: Day plan

**Choice:** Every task of the list, the done ones too; a deep focus task without an estimate counts as one Deep Work block (`[deep_work].target_minutes`). The sum does not change when an item is ticked.

Why: [D4](#d4) put the unit at the sum and did not say what it adds up. The sum is the planned load of the day; the counter next to it says how much is done.

<a name="d18"></a>
### D18: How do the short texts of the plan page read?

After implementation · 2026-12-14 · topic: Day plan

**Choice:** Under the headline one line says what the plan is: "Mon 23 Nov, work plan, after the daily, normal day". A section counter is "2 of 3" instead of "2/3", without a colour when everything is ticked. The line under a title joins its parts with a middle dot: the labels, the reason, the source as a link ("Jira", "calendar event"); a review reads "alice · waiting 26 h · reason".

Why: The Context asked for plain text and did not fix the wording. "2 of 3" is the form of the counts on the 3-day board and of the mockup; the date has the form of the board too.

<a name="d19"></a>
### D19: How do the notes for AI look on both pages?

After implementation · 2026-12-14 · topic: Both pages

**Choice:** As on the 3-day board. The control is the word "add note" ("edit note" once a note exists). A note that is not sent yet reads "Note: …"; a note the plan stores reads "Sent: … · result", with the result in bold, in red when it was not applied. The field has a placeholder ("Note for AI about this item"), and the keys (Enter saves, Shift+Enter starts a new line, Esc closes) are in its tooltip instead of a line of small text under it.

Why: No decision covered the notes. The label "Note for AI" in uppercase, the result pills and the hint under the field were the same tells that the Context removes elsewhere.

<a name="d20"></a>
### D20: Which texts keep the serif typeface?

After implementation · 2026-12-14 · topic: Both pages

**Choice:** Only the title of the page: the headline of the plan and "Inbox, Mon 23 Nov". The section headings of the plan, the Deep Work task and the titles of the cards of an Inbox entry are sans, in bold.

Why: The Context keeps the serif heading "as decided for the board", and on the board that is the title of the page only. The mockup showed the headings this way.

<a name="d21"></a>
### D21: What are the details of the named fields of [D8](#d8)?

After implementation · 2026-12-14 · topic: Inbox

**Choice:** The person of an Agenda card is named "Person", the file of a Reference card "File". The options of these two lists have no arrow in front. A date is cleared with the word "clear" next to the name of the field, shown only when a date is set. A field the user changed keeps a border in the accent colour.

Why: D8 listed the seven fields of a task; these two belong to other outcomes. The "×" inside the date pill had no place in a field with its name above it.

<a name="d22"></a>
### D22: Which key does a button of the bottom bar show, and how does the help list the keys?

After implementation · 2026-12-14 · topic: Inbox

**Choice:** One key per button, the letter: "Next j", "Previous k"; the last button is "Help ?". The arrow keys still work and are named in the help as words ("j or right arrow"). The help lists the keys in bold, without key caps.

Why: [D11](#d11) asked for the letter of the shortcut as plain text. The arrow signs next to the names would read as the symbols the Context removes.

<a name="d23"></a>
### D23: How does the summary show the cards, the entries that were not opened and the numbers at "Copy prompt"?

After implementation · 2026-12-14 · topic: Inbox

**Choice:** A card is its new title with what was set in gray under it. An entry that was never opened has "not opened" under its title; the page keeps this with its state in the browser, and for a state saved by the earlier page the entries up to the current one count as opened. Next to "Copy prompt" stands what the prompt carries: "4 entries, 5 cards", and "1 kept in the Inbox" when an entry has only Keep cards. Dates read day first ("today 23 Nov", "Tue 1 Dec"), as on the 3-day board.

Why: [D12](#d12) and the Context named these parts without their form. An entry with only Keep cards has no line in the prompt, so it is not counted as sent.

<a name="d24"></a>
### D24: How do the remaining controls and marks look?

After implementation · 2026-12-14 · topic: Both pages

**Choice:** Controls that were small boxes are words: "add card", "remove", "Show done (2)". Who changed a card title is gray text after it ("edited by you"). Links are dark with a light underline; the accent colour is left for the focus ring and a changed field. A checkbox is the browser's own, dark when ticked. "Copy prompt" is the dark button of the 3-day board and says "Copied: paste it into the session" on itself. The current entry on the progress bar is dark. A done card on the day board is struck through and gray instead of faded.

Why: No decision covered them, and each was a pill, a dashed box, a mono label or a colour the rules of the board do not have. A faded card would bring its text under the contrast of 4.5:1.
