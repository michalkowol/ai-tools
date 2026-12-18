---
created: 2026-11-27
updated: 2026-11-27
status: implemented
format: 2
---

# Inbox: calendar date picker, the Calendar status and Reminder equal to Due Date

Three fixes to the Inbox page: no Reminder on the day of the Due Date; the Calendar status (plus Today and Today candidates) can be picked; dates are picked from a calendar, past dates included.

## Context

Three remarks from the user about the Inbox page of `/daily-workflow:inbox`:

1. When the Due Date and the Reminder are on the same day, setting the Reminder makes no sense.
2. The Calendar status cannot be picked.
3. Dates should be picked from a calendar, past dates included.

## Facts

- Page statuses: `done`, `next`, `waiting`, `agenda`, `someday`, `icebox`, `trash`, `keep`; the fields per status are in `FIELDS`. Source: `plugins/daily-workflow/scripts/wl/assets/inbox-logic.js` `OUTCOMES`, `FIELDS`
- Reminder and Due Date are a `<select>` from `dateOptions()`: the empty value, today and 14 days (Due Date: 30), plus the current value if it is outside the list. Source: `inbox-logic.js` `dateOptions`, `inbox-components.js` `renderFields`
- Switching to Waiting for without a Reminder sets the Reminder to today + 3 days. Source: `inbox-logic.js` `setField`
- AI rule: Reminder never in the past; Due Date only for a real deadline. Source: `skills/inbox/references/processing.md`
- Apply: an empty `reminder` / `due` clears the date; a missing field stays unchanged. Source: `processing.md`, Apply
- Top view: Reminder ≤ today or Due Date ≤ tomorrow. Source: `skills/briefing/references/gtd-rules.md`
- Calendar in Notion: "fixed appointments"; the briefing shows them outside the task limit. 11 cards: 9 with only a Reminder, 1 with only a Due Date, 1 with both dates, all with an Estimate, 4 with ♻️ Recurring. Source: `gtd-rules.md`; query on the GTD database, 2026-11-27
- In the last apply the user removed by hand the Reminder of a card where the AI had proposed Reminder = Due Date. Source: `~/.ai/worklog/inbox/2026-11-27-0639.json` and the pasted prompt
- The briefing saves the day plan as a Reminder on the day; Today candidates are "only for the current days". Source: `gtd-rules.md`

## Out of scope

- Times in dates (a Reminder with a time).
- The briefing plan page and the briefing rules.
- The AI rule "Reminder never in the past" stays; past dates only when picked by hand.

## Decision log

<a name="d1"></a>
### D1: What to do when the Reminder and the Due Date are on the same day?

Round 1 · from Q1 · topic: Dates

**Chosen: C, Only a rule for the AI.** Page and apply unchanged. The least code, but both dates can still be set to the same day by hand.

Why: Only a rule in `processing.md`: with a Due Date the AI does not propose a Reminder on the same day. Page and apply unchanged; both dates can be set by hand.

<details>
<summary>Not chosen (2)</summary>

- **A, AI does not propose it, the page and apply clear it** (recommended). Rule in `processing.md`: with a Due Date and no earlier Reminder, the Reminder stays empty. On the page, picking a Due Date equal to the Reminder clears the Reminder (with a message), and apply skips a Reminder equal to the Due Date. It cannot be set by mistake.
- **B, AI does not propose it, the page only warns.** Rule in `processing.md`, and the page shows a warning for equal dates without changing the fields. The decision stays with the user.

</details>

<a name="d2"></a>
### D2: Which fields does the Calendar status have on the page?

Round 1 · from Q2 · topic: Calendar

**Chosen: A, Like Next Actions** (recommended). Category, Estimate, Priority, Reminder, Due Date, Project. Matches the existing cards (Estimate and dates).

Why: Recommended option accepted: Calendar has the Next Actions fields (Category, Estimate, Priority, Reminder, Due Date, Project), like the existing cards.

<details>
<summary>Not chosen (1)</summary>

- **B, Without Estimate and Priority.** Category, Reminder, Due Date, Project, like Someday/Maybe. Simpler, but the existing cards have an Estimate.

</details>

<a name="d3"></a>
### D3: When does the AI propose Calendar instead of Next Actions?

Round 1 · from Q3 · topic: Calendar

**Chosen: A, When it can only be done from a given day** (recommended). A fixed date (a visit, an installation, signing a contract) or something that only makes sense from a date (check something in December). Reminder = that day, required: without a date the card stays Next Actions.

Why: Recommended option accepted: Calendar when something can only be done from a given day; Reminder = that day, without a date the card stays Next Actions.

<details>
<summary>Not chosen (2)</summary>

- **B, Only meetings and visits with a date.** Narrow: only events with a specific day. Everything else with a date stays Next Actions with a Reminder.
- **C, The AI never proposes it.** Calendar only by hand on the page.

</details>

<a name="d4"></a>
### D4: How to pick a date on the page?

Round 1 · from Q4 · topic: Date picker

**Chosen: B, Only the browser calendar.** A date field instead of the list, next to it an "×" button to clear. One mechanism, but "tomorrow" is always two clicks in the calendar.

Why: The browser date field replaces the list, with an "×" button to clear; no min, so past dates too.

<details>
<summary>Not chosen (2)</summary>

- **A, Shortcut list + "Pick date…"** (recommended). The list stays (today, tomorrow, next days), at the end "Pick date…" opens the browser calendar (`input type="date"`, no min, so past dates too). The quick picks stay, the calendar for the rest.
- **C, Own calendar popup.** A popup with a month grid and "today", "tomorrow", "+1 week", "none" buttons. The most convenient and consistent with the page look, but the most code.

</details>

<a name="d5"></a>
### D5: Add other missing statuses along the way?

Round 1 · from Q5 · topic: Calendar

**Chosen: A, Only Calendar** (recommended). The others are day planning states (briefing) or rare cases.

**Chosen: C, Today.** The card goes straight to today, bypassing the briefing.

> Note: Also Today Candidates

Why: Three statuses are added: Calendar, Today and (from the note) Today candidates. The "only" in option A does not exclude C and the note: A means Calendar here. Fields and AI proposals for Today and Today candidates in [D6](#d6) and [D7](#d7).

<details>
<summary>Not chosen (2)</summary>

- **B, Errands.** Things to run around town.
- **D, Projects.** An entry that turns out to be a project.

</details>

<a name="d6"></a>
### D6: Which fields do Today and Today candidates have?

Round 2 · from Q6 · topic: Today

**Chosen: A, Like Next Actions, Reminder = today** (recommended). The Next Actions fields; picking the status without a Reminder sets the Reminder to today (as Waiting for sets +3 days). The card also shows up in the Top view.

Why: Recommended option accepted: the Next Actions fields, and picking Today or Today candidates without a Reminder sets it to today.

<details>
<summary>Not chosen (1)</summary>

- **B, Like Next Actions, no automatic date.** The same fields, Reminder only by hand. The status itself says "today", the date is not needed.

</details>

<a name="d7"></a>
### D7: Does the AI propose Today or Today candidates?

Round 2 · from Q7 · topic: Today

**Chosen: A, No, only by hand** (recommended). The briefing plans the day (limit of 4 tasks); the AI in the Inbox proposes Next Actions with a Reminder today, as now.

Why: Recommended option accepted: Today and Today candidates only by hand on the page.

<details>
<summary>Not chosen (2)</summary>

- **B, Today candidates for urgent things today.** When something blocks someone or is due today, the AI proposes Today candidates; the briefing picks from them.
- **C, Today for urgent things today.** The AI sets Today straight away, bypassing the briefing.

</details>
