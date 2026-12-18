---
created: 2026-12-15
updated: 2026-12-15
status: implemented
format: 2
---

# daily-workflow: a rendered day calendar on the day plan page

The day plan page draws today's calendar: the meetings and the Deep Work block as blocks on an hour grid, as in a calendar app. A click on a block opens a popover with the details of the event. The Meetings section and the three acts of the day go away.

## Context

The day plan shows the day as text: three acts in the left column and the list of meetings in the Meetings section. To see how long a meeting is and where the free time is, the calendar has to be open next to the plan. The user asked for a rendered calendar on the day plan and for a few mockups. The model is the day column of a calendar app and its event popover.

The decisions in short: the calendar stands in the left column in place of the three acts ([D1](#d1), [D2](#d2)). The Meetings section goes away and its content moves into a popover that a click on an event opens ([D3](#d3), [D11](#d11)). The board view holds the day column and the board only ([D4](#d4)).

What follows from the current rules of the page and from the decisions, without a question:

- The renderer (`plan.py`) draws the calendar from the plan JSON: from `meetings` and `deep_work`. The drawing is readable without JS. JS adds what depends on the current time ([D9](#d9)) and opens the popover ([D11](#d11)); the renderer writes the content of the popover into the HTML next to the block.
- The page does not connect to Google Calendar and changes nothing in it. It shows the state of the last run of the plan; `update` refreshes the calendar, so the drawing changes after the daily.
- The Deep Work block is drawn once, from `deep_work`: `scheduled` as a block, `proposed` on the Deep Work tint with a dashed border (it is not in the calendar yet), `none` not at all. A `meetings` row that is the same block is not drawn a second time.
- Events that overlap stand side by side.
- Declined events are not drawn.
- One popover is open at a time. It opens beside the block with an arrow pointing at it, and below the block when there is no room beside it. A click outside it, Esc or a second click on the block closes it. A block can be opened from the keyboard.
- The popover of a meeting shows the title, the day, the hours and the length, in words the state of an invitation that waits for an answer, the meeting's note (`note`), the agenda points with checkboxes, one "add note" link for the meeting ([D14](#d14)) and the "Open in Calendar" button in the header ([D16](#d16)). Sent notes for AI and their results stand in the popover, as they stood under the row in the Meetings section.
- The popover of the Deep Work block ([D17](#d17)) shows the task with its links, the hours, the state of the block, its note and the button. A `proposed` block has no event yet, so its popover has no button.
- An agenda point in the popover has the same key as it has in the Meetings section today, and the meeting keeps its key for the note for AI. Stored ticks and notes keep working, and the "Copy prompt" bar counts the changes made in the popover like the changes made in the lists. A note already stored for an agenda point is still shown under that point.
- The counter on a block ([D15](#d15)) counts the points ticked on the page or marked done in the plan, and changes when a point is ticked.
- The calendar and the popover are the same in the list view and in the board view. In the board view the "Copy prompt" bar stays, because it sends the moves of the cards.
- In home mode the plan stores work events as busy time: the hours without the title, so no title of a work event gets into the home plan. A "Busy" block has no popover.
- The new fields in `meetings` (the event URL, the response state, the busy marker) are optional; the implementation names them. `deep_work` already holds the URL of its event as `event_url`. Older plans, rendered again on every `render-plan`, get a calendar from the fields they have: without the URL the popover has no button, without the response state the event is drawn as accepted. The `timeline` field of older plans is skipped.
- The day plan skill and its references (`plan-schema.md`, `sources.md`) write the new fields and stop filling `timeline`.
- Below 1100 px the left column moves to the top of the page, and the calendar with it.
- Event titles, notes and agenda points are data: they are escaped like the rest of the plan.
- The plan page format goes from 9 to 10, and the plugin version goes up.

Mockups (made-up data, outside the repo): round 1 with a switch for every question from Q1 to Q12 in `~/.ai/worklog/mockups/day-plan-calendar-2026-12-15.html`, round 2 with the popover in `~/.ai/worklog/mockups/day-plan-calendar-popover-2026-12-15.html`. The second one opens with the decided options.

## Facts

### The day plan page

- The list view is two columns: a sticky left one (300 px) and the sections in white frames on the right (up to 760 px), with a 40 px gap. Below 1100 px the left column moves to the top. Source: `plugins/daily-workflow/scripts/wl/assets/plan.css`: `plan-page`, `.rail`
- The left column holds the List / Board switch, the headline of the day, the line with the date and the mode, and at most three acts from `timeline`. It has the height of the window and its own scrolling. Source: `scripts/wl/plan.py` `render()`; `plan.css`: `.rail`, `.acts`
- The Meetings section is a list of items "start–end title" with the note and the agenda points under it; an item and an agenda point can be ticked and can get a note for AI. Source: `plan.py` `render()`, function `meeting`; `skills/plan-day/references/plan-schema.md`
- JS gives every meeting and every agenda point a checkbox and an "add note" link (a note for AI). A ticked meeting or agenda point stays ticked in the plan only; nothing changes outside it. The key of an agenda point is made of the start time and the title of the meeting and the text of the point. Source: `plan.py`: `Checks`, `item_key`, `render()`; `plan.js`, the comment at the top; `skills/plan-day/SKILL.md`, Apply, step 2
- In the board view the meetings are one line of text "Meetings: …" above three columns `minmax(300px, 1.3fr) minmax(280px, 1fr) minmax(260px, .9fr)`; the board uses the full width of the window. Source: `scripts/wl/assets/plan.js`, the board construction; `plan.css`: `.meetline`, `.bcols`
- In the board view the sections that are not on the board stand below it: Meetings, For the daily, After the daily, Prep for tomorrow, Resolved, Notion changes and Notes for AI. Source: `plan.js`: `BOARD_LEFT`, `buildBoard()`
- The page is static HTML from `worklog render-plan`, page format 9. Every render also re-renders all the other `plans/*.json`. Source: `plan.py`: `PAGE_FORMAT`; `plan-schema.md`, introduction

### Data

- `meetings[]` has the fields `start`, `end` (HH:MM), `title`, `note`, `agenda`. It has no event URL, no response state and no all-day marker. Source: `plan-schema.md`, the JSON example
- `deep_work` has `status` (`proposed`, `scheduled`, `none`), `task`, `start`, `end` and `event_url`. Source: `plan-schema.md`, Field notes
- The stored plans are not consistent: in some the Deep Work block is also in `meetings`, in some only in `deep_work`. Meetings that overlap do occur. Source: stored plans in `~/.ai/worklog/plans/`; only the structure was checked, no content is copied to the repo
- The shortest meeting in the schema example is 15 minutes long (Daily 09:10–09:25). Source: `plan-schema.md`, the JSON example
- The plan fetches the calendar once, from today 00:00 to tomorrow 24:00. Only today's events are classified, tomorrow's serve "Prep for tomorrow". Source: `skills/plan-day/references/sources.md`, Google Calendar
- Free time is counted between `[workday].start` and `[workday].end` (09:00 and 17:30 in the example), outside the meetings. The Deep Work block is at least `[deep_work].min_minutes` (90) long. Source: `plugins/daily-workflow/config.example.toml`; `sources.md`
- By default the calendar connector returns regular events, "out of office", "focus time" and events from Gmail. Working location and birthdays come only on request. Source: the definition of the `list_events` tool of the Google Calendar connector, the `eventType` parameter
- In home mode the single calendar also holds work events; the plan uses them as busy time only. Source: `skills/plan-day/SKILL.md`, Home mode
- Home mode is started with the `home` argument of the day plan skill (`/daily-workflow:plan-day home`). The result is a separate file `plans/<today>-home.json` with `mode: "home"`, rendered the same way. Source: `skills/plan-day/SKILL.md`, Modes and Home mode

### Look

- The shared look of the pages: one sans-serif typeface, text from 12.5 px, gray text with a 4.5:1 contrast, red and amber only as the colour of text that needs attention. Source: `scripts/wl/assets/base.css`, the comment at the top
- The left column with the acts as lines of text and the coloured tints of the board lanes (`#F0EEE6`, `#F6E6DE`, `#ECE7DA`, `#E9EDE3`) are decisions of 14 December; the Deep Work section lost its coloured frame then. Source: spec [2026-12-14-inbox-and-day-plan-plain-pages](2026-12-14-inbox-and-day-plan-plain-pages.md), Context, D2 and D5; `plan.css`: `.lane`
- The 3-day board shows the meetings as text under the day and free time as a bar 4 px high. It does not draw an hour axis. Source: `skills/plan-3-days/references/board.md`; `scripts/wl/assets/plan3.css`: `.bar`

### Model and mockups

- The model: the day column of a calendar app. An hour grid, blocks as high as the event is long with the title and the hours, a light tint with a darker bar on the left, a red line at the current time, icons for recurring events and for a missing answer, a Deep Work block several hours long. Source: a screenshot given in the session; untracked, with real data, not copied to the repo
- The model of the popover: a window beside the event block with an arrow pointing at the block. Inside it the title, the date and the hours, and the description of the event. Source: the second screenshot given in the session (`dymek.jpg`); untracked, with real data, not copied to the repo
- The mockup of four layouts (A column on the left, B column on the right, C strip, D list with free windows) and of the other questions of round 1, checked in Chromium at 1440 px. With the scale fitted to a window 1000 px high a 7–21 day gets about 39 px per hour and short events lose their hours. Source: `~/.ai/worklog/mockups/day-plan-calendar-2026-12-15.html`, outside the repo
- The mockup of the popover with the decisions of round 1 applied, a switch for every question from Q13 to Q17 and the views List, Board and Home, checked in Chromium at 1440 px. The popover opens beside the block in the board view too; with two overlapping events it covers the neighbouring block. Source: `~/.ai/worklog/mockups/day-plan-calendar-popover-2026-12-15.html`, outside the repo

## Out of scope

- Changing the calendar from the page: dragging, creating and moving events, answering invitations from the popover. Only the skill creates and moves the Deep Work block, as before.
- All-day events: the calendar does not show them ([D9](#d9)).
- Placing the tasks of "Today's tasks" into hours. Tasks have no hours.
- A live connection between the page and Google Calendar.
- The 3-day board: it stays with the list of meetings and the time bar.
- A week view.
- Links to video calls on events.
- The Inbox page.

## Decision log

<a name="d1"></a>
### D1: Where does the calendar stand in the list view, and in what form?

Round 1 · from Q1 · topic: Layout

**Chosen: A, Day column in the left column** (recommended). An hour grid under the headline of the day, in the sticky left column (300 px). The shape of the day stays in view while the sections scroll. The column gets tall: a 9–18 day is 540 px.

Why: The shape of the day stays in view the whole time the sections scroll, and the right column is left for the lists.

<details>
<summary>Not chosen (3)</summary>

- **B, Day column on the right.** A separate sticky column (250 px) to the right of the sections; the left column stays as it is. Three columns need a window of about 1350 px; in a narrower one the calendar moves to the top of the page.
- **C, Horizontal strip above the sections.** The hours from left to right in the first frame on the right. Low (about 80 px), but the titles of short meetings do not fit (the beginning stays, the full title is in the tooltip) and the strip scrolls out of view.
- **D, List with free windows, no drawing.** The Meetings section becomes a Calendar section: rows in time order with rows of free time between them. No time scale and the least work, but it is not a drawing of the calendar.

</details>

<a name="d2"></a>
### D2: What happens to the three acts of the day in the left column?

Round 1 · from Q2 · topic: Layout

**Chosen: A, They go away, the calendar replaces them** (recommended). The acts say in words what the calendar draws. Without them the left column with a 9–18 day fits a window about 750 px high. The `timeline` field leaves the plan, the headline of the day stays.

Why: The acts say in words what the calendar draws, and without them the column with a 9–18 day fits the window. The `timeline` field leaves the plan: the skill does not fill it and the renderer does not show it.

<details>
<summary>Not chosen (2)</summary>

- **B, They stay above the calendar.** The sentences say what each part of the day is for, which the drawing does not. The column grows by about 150 px and has to be scrolled on a laptop.
- **C, They stay below the calendar.** The calendar comes first, the acts are read after scrolling the column.

</details>

<a name="d3"></a>
### D3: What happens to the Meetings section?

Round 1 · from Q3 · topic: Layout

**Chosen: Other.**

> Note: Remove the Meetings section altogether. \
> A click on an event shows its details in a popover (see dymek.jpg): the agenda and checkboxes, and a button on the right to open it in the calendar.

Why: The Meetings section goes away in both views. What it held (the hours, the title, the meeting's note, the agenda points with checkboxes) moves into the popover of the event, so the meetings are on the page once. [D11](#d11) describes the popover, [D13](#d13) to [D17](#d17) settle its details.

<details>
<summary>Not chosen (2)</summary>

- **A, Stays as it is** (recommended). The calendar is the drawing, the list stays the place for the agenda, ticking and notes for AI. The meetings are then on the page twice.
- **B, Only meetings with an agenda or a note stay.** A shorter list. A meeting without an agenda and without a note is on the calendar only, so it cannot be ticked and no note for AI can be added to it.

</details>

<a name="d4"></a>
### D4: The calendar in the board view?

Round 1 · from Q4 · topic: Layout

**Chosen: A, Day column to the left of the board** (recommended). A fourth column (240 px) before the lists; the "Meetings: …" line goes away. The board has the full width of the window, so there is room.

> Note: On the board keep only the calendar and the kanban. Remove Meetings, For the daily and the other sections; the details are in "List".

Why: The board has the full width of the window, so the day column fits. The board view shows the day column and the board columns only. Everything that stands below the board today (For the daily, After the daily, Prep for tomorrow, Resolved, Notion changes, Notes for AI, the "Missing sources" and "Generated" lines) is in the list view only.

<details>
<summary>Not chosen (2)</summary>

- **B, Horizontal strip above the board.** In place of the "Meetings: …" line. It takes no width from the columns, but the titles of short meetings do not fit.
- **C, No calendar.** The board stays as it is, with the "Meetings: …" line. The calendar is in the list view only.

</details>

<a name="d5"></a>
### D5: Which days does the calendar show?

Round 1 · from Q5 · topic: Range

**Chosen: A, Today only** (recommended). The day plan is about today. Tomorrow is in "Prep for tomorrow" and on the 3-day board.

Why: The day plan is about today, and one column leaves the titles the full width.

<details>
<summary>Not chosen (1)</summary>

- **B, Today and tomorrow.** A second, narrower column (or a second strip) with tomorrow's events. The plan already fetches tomorrow's calendar, but in the left column the titles then get about 120 px each.

</details>

<a name="d6"></a>
### D6: Which hours does the calendar show?

Round 1 · from Q6 · topic: Range

**Chosen: A, The workday, widened to the events** (recommended). From `[workday].start` to `[workday].end`, rounded to whole hours. An earlier or later event widens the range. An empty day has the same grid as a full one.

Why: The grid shows the whole workday, so a free morning and afternoon show too, and no event falls outside the drawing.

<details>
<summary>Not chosen (2)</summary>

- **B, From the first event to the last.** The shortest drawing, but its height changes every day, and a free morning or afternoon does not show.
- **C, Fixed 7–20.** Always the same grid, usually with empty hours at both ends (780 px at 60 px per hour).

</details>

<a name="d7"></a>
### D7: What scale does the hour grid have?

Round 1 · from Q7 · topic: Range

**Chosen: A, Fixed: 60 px per hour** (recommended). 15 minutes is one line of text (15 px), so the shortest meeting has a readable title. When the window is too low, the column scrolls.

Why: At 60 px per hour a 15-minute meeting holds one line of text and does not overlap the next one.

<details>
<summary>Not chosen (1)</summary>

- **B, Fitted to the height of the window.** The whole day always fits the window. In a low window an hour has less than 60 px, and short meetings overlap the next one or lose their hours.

</details>

<a name="d8"></a>
### D8: What do the event blocks look like?

Round 1 · from Q8 · topic: Look

**Chosen: C, A tint and a bar on the left, as in calendar apps.** As on the screenshot from the session: a gray bar on a meeting, a bar in the accent colour on Deep Work. The coloured edge that Deep Work lost with the plain look comes back.

Why: The block looks as it does in the calendar app the model comes from. Only the bar of the Deep Work block has the accent colour, so the colour still means one thing: time for work.

<details>
<summary>Not chosen (2)</summary>

- **A, A tint without a border, like the board lanes** (recommended). A meeting on a gray tint (`#E8E6DE`), the Deep Work block on the tint of the "In progress" lane (`#F6E6DE`). The colour only says what is time for work.
- **B, White with a gray border.** Like the cards and the section frames. Deep Work has a dark border and a bold title. No colour, but many lines when there are many meetings.

</details>

<a name="d9"></a>
### D9: What else does the calendar show?

Round 1 · from Q9 · topic: Look · amended by [D20](#d20)

**Chosen: A, A line at the current time** (recommended). A line in the accent colour, moved by JS, only on the page of today's plan.

**Chosen: B, Past events grayed out** (recommended). The title in gray text and a lighter tint. Also today only and only with JS.

**Chosen: C, Free windows with their length** (recommended). A gap of 30 minutes or more within the workday holds a text, e.g. "1 h free". It shows at once where a task fits.

Why: The "now" line, the graying of past events and the free windows show what the list of meetings did not say. All-day events are not shown, so the plan stores no marker for them.

<details>
<summary>Not chosen (1)</summary>

- **D, All-day events** (recommended). One line of text above the grid ("All day: …"). Without this option all-day events are not shown.

</details>

<a name="d10"></a>
### D10: What about an event I have not answered (no answer, or "maybe")?

Round 1 · from Q10 · topic: Data

**Chosen: A, Drawn with a dashed border** (recommended). No tint, with a "?" after the title: it shows that the time may be taken and that the invitation waits for an answer. The plan stores a new field with the response state on the meeting.

Why: It shows that the time may be taken and that the invitation waits for an answer. The plan stores the response state on the meeting in a new, optional field.

<details>
<summary>Not chosen (2)</summary>

- **B, Drawn like the others.** No new field. It does not show which invitations are waiting.
- **C, Not drawn.** The calendar shows only what is accepted. A free window may turn out to be taken.

</details>

<a name="d11"></a>
### D11: What does a click on an event do?

Round 1 · from Q11 · topic: Data

**Chosen: Other.**

> Note: A click on an event shows its details in a popover (see dymek.jpg): the agenda and checkboxes, and a button on the right to open it in the calendar.

Why: A click opens a popover beside the block with the details of the event: the agenda with checkboxes and a button that opens the event in Google Calendar. The title of the block is not a link. The button needs the event URL, so the plan stores it on the meeting in a new, optional field; without the URL the popover has no button. It is the same note as in [D3](#d3).

<details>
<summary>Not chosen (3)</summary>

- **A, Opens the event in Google Calendar** (recommended). The title is a link, as on the other items of the plan. The plan stores a new field with the event URL on the meeting; without the URL the block is not clickable.
- **B, Scrolls to the row in the Meetings section.** It links the drawing with the list (agenda, note). It works only for meetings that have a row in the list, and only with JS.
- **C, Nothing.** The calendar is a drawing only. The full title and the hours are in the tooltip.

</details>

<a name="d12"></a>
### D12: The calendar in home mode?

Round 1 · from Q12 · topic: Data

**Chosen: A, Yes, work as "Busy" without titles** (recommended). Home events with titles, work events as "Busy" blocks with a border only. In line with the rule of home mode.

> Note: How do I turn on Home mode?

Why: In line with the rule of home mode: work events are busy time only. The note is a question and does not change the choice: home mode is the `home` argument of the day plan skill, which writes a separate plan and a separate page.

<details>
<summary>Not chosen (2)</summary>

- **B, Yes, everything with titles.** The same drawing as in work mode.
- **C, No calendar in home mode.** The home plan page stays as it is.

</details>

<a name="d13"></a>
### D13: Does the meeting itself have a checkbox?

Round 2 · from Q13 · topic: Popover

**Chosen: A, No, only the agenda points** (recommended). The calendar grays out a meeting that is over by itself (D9), so a checkbox on the meeting adds nothing. The `done` field stored on meetings is no longer used.

Why: The calendar already grays out a meeting that is over, and a tick on a meeting changed nothing outside the plan.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, next to the title in the popover.** As today. A ticked meeting is grayed out on the calendar also before its time, e.g. when it was cancelled.

</details>

<a name="d14"></a>
### D14: Where in the popover can a note for AI be written?

Round 2 · from Q14 · topic: Popover

**Chosen: B, On the meeting only.** One note per popover. A remark about an agenda point has to be described in words.

Why: One note per popover keeps the popover simple, and a remark about an agenda point fits into the note of its meeting. Agenda points lose the "add note" link.

<details>
<summary>Not chosen (2)</summary>

- **A, On the meeting and on every agenda point** (recommended). As today. The note knows which point it is about, and a sent note with its result stands under its row. A popover with a long agenda has many links.
- **C, No notes in the popover.** The simplest popover. A remark about a meeting goes into the note for the whole plan and has to name the meeting.

</details>

<a name="d15"></a>
### D15: How does a block on the calendar show that the meeting has an agenda?

Round 2 · from Q15 · topic: Popover

**Chosen: A, A counter after the title, e.g. "1/3"** (recommended). The ticked points and all points. It shows which meetings are worth opening and how many points are left. In a narrow block the counter takes room from the title.

Why: Without the Meetings section the agenda shows only in the popover. The counter says which meetings have one and how many points are left.

<details>
<summary>Not chosen (1)</summary>

- **B, Nothing.** The block has the title and the hours only. To check whether a meeting has an agenda, it has to be clicked.

</details>

<a name="d16"></a>
### D16: Where in the popover does the "Open in Calendar" button stand?

Round 2 · from Q16 · topic: Popover

**Chosen: A, In the header, to the right of the title** (recommended). Always in the same place, also with a long agenda. The title has less width and wraps more often.

Why: The button is in the same place whatever the length of the agenda, and it is on the right, as the note in [D11](#d11) asks.

<details>
<summary>Not chosen (1)</summary>

- **B, At the bottom of the popover, on the right.** The title has the full width. With a long agenda the button is lower.

</details>

<a name="d17"></a>
### D17: What does a click on the Deep Work block show?

Round 2 · from Q17 · topic: Popover

**Chosen: A, A popover with the details and the button** (recommended). The task, the hours, the state of the block and the note, plus the "Open in Calendar" button. Ticking and the note for AI stay in the Deep Work section only.

Why: The Deep Work block behaves like every other block, and ticking and the note for AI stay in one place, the Deep Work section.

<details>
<summary>Not chosen (2)</summary>

- **B, A popover with a checkbox and a note for AI.** The same as in the Deep Work section, in a second place. Both checkboxes tick together, like two cards of one PR.
- **C, No popover, the click opens the event.** The Deep Work block is a link to the calendar. It behaves differently from the other blocks.

</details>

<a name="d18"></a>
### D18: What are the new fields of `meetings` called, and which values do they take?

After implementation · 2026-12-15 · topic: Data

**Choice:** `event_url` is the address of the event, for the "Open in Calendar" button. `response` is the user's answer to the invitation: `needs_action` and `tentative` are drawn with the dashed border and the "?" (the popover says "not answered" or "answered maybe"), `declined` is not drawn, any other value or no field is an accepted event. The spelling of the Calendar API (`needsAction`) is read the same way. `busy: true` marks a work event in home mode, written with its hours only.

Why: The context left the names to the implementation. `event_url` already names the same thing on `deep_work`. Both spellings of the answer are read, so an invitation without an answer is not drawn as accepted when the plan copies the value as the calendar gives it.

<a name="d19"></a>
### D19: What is the key of a meeting that has an event URL?

After implementation · 2026-12-15 · topic: Data

**Choice:** The section and the event URL (`meetings|<event_url>`), by the rule every item of the page follows. A meeting without the URL keeps the key made of its start time and its title. The key of an agenda point does not change.

Why: No decision covered it. The key rule of the page already reads `event_url`, and with the URL a note for AI stays with its meeting when `update` moves or renames it. A note sent before the plan had the URL is still shown, in the Notes for AI section.

<a name="d20"></a>
### D20: Where are the free windows named in home mode?

After implementation · 2026-12-15 · topic: Look · amends [D9](#d9)

**Choice:** In all the hours the calendar shows, not only within the workday. In work mode the rule of [D9](#d9) stays: within the workday.

Why: The workday in the config is the time of work. A home plan is about the hours around it, so with the rule of [D9](#d9) a free evening would never be named.

<a name="d21"></a>
### D21: How is an event with incomplete hours drawn?

After implementation · 2026-12-15 · topic: Data

**Choice:** An event without an end, or with an end equal to its start, is drawn 30 minutes long. An event whose end is earlier than its start runs past midnight and is cut at the end of the day. An event without a start time in the form `HH:MM` is not drawn.

Why: No decision covered it. A plan written by an older version of the skill still gets a drawing, and the calendar stays within today ([D5](#d5)).

<a name="d22"></a>
### D22: Which `meetings` row is the Deep Work block, so that it is not drawn a second time?

After implementation · 2026-12-15 · topic: Data

**Choice:** A row that carries `deep_work: true`, has the same `event_url` as `deep_work`, or has the same hours as the block. It is left out only when the block itself is drawn (`scheduled` or `proposed`).

Why: The context says the row is not drawn twice, but not how it is recognised, and the stored plans mark it in no single way. The three signs cover the marker the 3-day board uses for the block, a block whose hours changed since, and a row that has only the title and the hours.

<a name="d23"></a>
### D23: What title does the Deep Work block have on the calendar?

After implementation · 2026-12-15 · topic: Look

**Choice:** The event title from `[deep_work].event_title` and the task, e.g. "Deep Work: PROJ-1234 event validation". Without a task it is the event title alone.

Why: No decision covered it. It is the title the skill gives the event in the calendar, so the block reads the same on the page and in the calendar app.
