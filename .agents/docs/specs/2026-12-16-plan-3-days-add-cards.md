---
created: 2026-12-16
updated: 2026-12-16
status: implemented
format: 2
---

# daily-workflow: adding cards on the 3-day board

The `/daily-workflow:plan-3-days` board shows only cards that are already in Notion. The spec adds a way to write a new card on the board itself; `apply` creates it in Notion together with the other changes.

## Context

The `/daily-workflow:plan-3-days` board shows only cards that are already in Notion ✅ GTD. When a task that is not there comes to mind while planning, the user has to leave the page, add the card in Notion and make the plan again. The user wants to add cards on the board itself.

The page is a static HTML file with no connection to Notion: everything it changes goes through the pasted prompt. So a new card lives in the browser until the prompt is pasted, and it is counted like any other card (the time of the day, the zone, the Home counter, the filters). Until the prompt is pasted it can be edited and deleted. `apply` creates it in Notion together with the other changes, with an action title ([D5](#d5)); after that it is a normal card of the board with its Notion link. The same prompt pasted a second time does not create the card a second time, just as it does not carry out the same note twice.

## Facts

### The board today

- Only Notion cards reach the board: one query for the cards with a Reminder or a Due Date up to today + 6 days, or with Status Today, Today candidates or In progress. Source: `plugins/daily-workflow/skills/plan-3-days/SKILL.md:35-40`
- A card in the plan JSON has an `id` that is the Notion page id; a card without an `id` is left out. Source: `skills/plan-3-days/references/board.md:51`, `scripts/wl/plan3.py:74-75`
- The page reads the cards from the `<plan3-card>` elements the renderer writes. It has no way to add a card. Source: `scripts/wl/assets/plan3-components.js:69-77`
- The browser state (where the cards stand, the notes, the answers under the board) is in localStorage under the key of the plan file and is dropped when the plan is made again (another `generated_at`). Source: `plan3-components.js:110-135`
- The prompt has one line per card (`id`, `title`, `at`, `zone`, `note`), then the Backlog rule, the Deep Work windows and the note for the whole plan. Source: `scripts/wl/assets/plan3-logic.js:160-181`, `board.md:104-117`
- `worklog plan-3-days-apply` reports a line with an unknown `id` in `unknown` and does nothing with it. Source: `plan3.py:314-320`
- `apply` changes only the Status and the Reminder of existing cards in Notion, by their place on the board: the first day is Today with a Reminder, the other days Next Actions with a Reminder, Done is Status Done, the Backlog follows the rule chosen on the page. Source: `plan3.py:277-288`, `skills/plan-day/references/gtd-rules.md:70-73`
- A note on a card may change only its own card. A note that asks for a new card is not carried out (`skipped:`). Source: `SKILL.md:130-133`, [D9](2026-12-14-plan-3-days-plain-board-backlog-filters-card-notes.md#d9) of the board spec
- The same note pasted a second time for the same card does not come back from `apply`, so it is not carried out twice. Source: `plan3.py:322-328`
- The time of a day is the estimates of the Work cards against the free time between the meetings. The Heavy zone is an estimate of 2 x 🍅 or more, or deep focus. Home cards have their own counter. Source: `plan3-logic.js:29-31, 89-98`
- The filters act on the title, the category, the priority, PRs and the weight of a card. Source: `plan3-logic.js:137-148`
- Without a card for the board no page is written. Source: `SKILL.md:55`

### Notion

- The fields of a card: Name, Status, Category (Work, Home), Estimate, Tags (P1 to P4, ♻️ Recurring), Project, Reminder, Due Date, URL. Source: `gtd-rules.md:12-22`
- Estimate has the values 0.25, 0.5, 1, 2, 3, 4, 5, 6 and 10 x 🍅, and None. Source: `gtd-rules.md:17`
- Every card must have Status, Category and Estimate, otherwise it lands in the Inbox view. Source: `gtd-rules.md:106`
- Only the Inbox creates cards today: capture (Status Inbox, Category Work, without asking for consent) and `apply` when an entry is split into several cards (`notion-create-pages`). Source: `skills/inbox/SKILL.md:52-55`, `skills/inbox/references/processing.md:188-190`, `gtd-rules.md:103`
- The Inbox proposes an action title for every card: verb first, what and for whom. A card added by hand in another language keeps that language. Source: `processing.md:122-127`
- When the Inbox `apply` changes a title, it appends the line `Original title: <old title>` to the body of the page. Source: `processing.md:203`
- Tags and projects only from existing options. Source: `gtd-rules.md:107`
- The pasted prompt of the board is the consent for the Statuses and Reminders of the cards on the board, the Deep Work blocks and the clear notes on cards. It does not cover creating cards. Source: `gtd-rules.md:104`, `SKILL.md:154-155`

### The rest

- The page logic has tests in `tests/plan3_logic.test.js`, the script in `tests/test_worklog.py` (class `Plan3Test`). The page components have no tests. Source: `plugins/daily-workflow/tests/`
- Plugin version: 0.15.0. Source: `plugins/daily-workflow/.claude-plugin/plugin.json`

## Out of scope

- Adding cards on the day plan page and on the Inbox page.
- The project in the form: the page does not know the list of projects. A note for AI on the card sets it.
- Editing the fields of cards that are already in Notion, and deleting them: still only with a note for AI.
- An empty board: without cards from Notion still no page is written.
- ♻️ Recurring, Agenda, Waiting for and Calendar cards: a new card is a plain task.
- The rules of the zones, the limits of a day and how the time of a day is counted.

## Decision log

<a name="d1"></a>
### D1: Where on the board is a card added?

Round 1 · from Q1 · topic: Page

**Chosen: A, At the Backlog** (recommended). An "Add card" button next to the name of the Backlog. The new card stands in the Backlog and is dragged from there like any other. One place, the day columns stay as they are.

Why: One place to add a card, and the day columns do not change. A new card is planned the same way as every other card: dragged out of the Backlog.

<details>
<summary>Not chosen (1)</summary>

- **B, In every place of the board.** A "+" in the Heavy and Light zones of every day, in the Backlog and in Done; the card is created right there. Less dragging, but several more buttons on a flat page.

</details>

<a name="d2"></a>
### D2: What is filled in when a card is added?

Round 1 · from Q2 · topic: Card

**Chosen: A, Title, estimate, category, priority** (recommended). The fields the board uses to count the time of a day, the Heavy or Light zone and the Home counter, and to filter. Each of them except the title has a default.

Why: The title is always required. The other three fields are the ones the board counts and filters with. What the form does not have (e.g. the project) is set by a note for AI on the card, as on every other card of the board.

<details>
<summary>Not chosen (2)</summary>

- **B, Title only.** The fastest. The card is Work, without a priority, with the default estimate; a note for AI changes the rest.
- **C, As A, plus Due Date and URL.** A complete card at once, with the deadline mark on the board. The form has six fields.

</details>

<a name="d3"></a>
### D3: Which estimate does a new card have when it is not changed?

Round 1 · from Q3 · topic: Card

**Chosen: C, None.** The card does not count in the time of the day until it gets an estimate.

Why: A card without an Estimate lands in the Inbox view in Notion, so a new card always gets a value. None is a value of Estimate, and it does not put time on a day that the user did not state.

<details>
<summary>Not chosen (2)</summary>

- **A, 0.5 x 🍅** (recommended). A light card. It counts in the time of the day, so the bar of the day does not show less than is planned.
- **B, 1 x 🍅.** A light card too, a more careful count of the time.

</details>

<a name="d4"></a>
### D4: Which Status does a new card left in the Backlog get in Notion?

Round 1 · from Q4 · topic: Notion

**Chosen: A, Next Actions, by the Backlog rule** (recommended). Like every card in the Backlog: no Reminder by default, and with the rule "Reminder on …" a Reminder on the next working day.

Why: A new card put on a day or into Done gets the same as every card of the board: Today with a Reminder on the first day, Next Actions with a Reminder on the other days, Status Done in Done. In the Backlog it follows the same rule as the other cards there.

<details>
<summary>Not chosen (1)</summary>

- **B, Inbox.** The card then goes through the normal Inbox processing (action title, project, estimate). The board becomes a second place to collect tasks.

</details>

<a name="d5"></a>
### D5: Does the AI change the typed title?

Round 1 · from Q5 · topic: Notion

**Chosen: B, Yes, into an action title.** At `apply` the AI rewrites the title as in the Inbox: verb first, about 60 characters, the language of the entry. The title in Notion may differ from the typed one.

Why: A card added on the board is named like the cards that come through the Inbox, so the list in Notion reads the same whatever the way a card got there.

<details>
<summary>Not chosen (1)</summary>

- **A, No, the title stays as typed** (recommended). In the language it was typed in. The card in Notion has the same name as on the board and there is no second round.

</details>

<a name="d6"></a>
### D6: How does the form work, and how does a card added on the page look?

After implementation · 2026-12-16 · topic: Page

**Choice:** "Add card" opens one row under the name of the Backlog: the title, then lists for the estimate ("No estimate" first), the category (Work, Home) and the priority ("No priority" first). "Add" or Enter adds the card and leaves the form open and empty, with its defaults again, for the next card; Escape or "Close" closes it. An empty title adds nothing. The card shows `new` at the end of its line and has "edit" (the same form, filled in) and "delete" (after a confirmation) instead of the Notion link. The bottom bar counts such cards as "2 new"; they are not counted as moved. "Reset" keeps them and puts them back into the Backlog.

Why: [D1](#d1) and [D2](#d2) name the place and the fields. A form that stays open lets several cards be typed in a row, and the defaults come back so that an estimate chosen for one card does not pass to the next one ([D3](#d3)).

<a name="d7"></a>
### D7: How does a card added on the page travel from the page to Notion and back?

After implementation · 2026-12-16 · topic: Notion

**Choice:** The page gives the card an id (`new-…`) and keeps it in the browser state. Its prompt line has `new` instead of `id`, with `title`, `estimate`, `category` and `priority`. `worklog plan-3-days-apply` keeps the card in `new_cards` of the plan JSON and returns it in `create` with the Status and Reminder of its place. The agent creates the page in Notion and pipes `{"new", "id", "url", "title"}` into `worklog plan-3-days-result`, which moves the card into `cards`. The renderer then writes the card with `new-id`, and the page drops its own copy. A card whose page is stored is never returned in `create` again: its `new` line counts as the line of that card. A card added on the page that is missing from a pasted prompt is dropped.

Why: The page cannot reach Notion, and the script cannot either: only the agent creates the page. The id made by the page ties the three together, so the same prompt pasted twice creates the card once.

<a name="d8"></a>
### D8: What happens when a card cannot be created?

After implementation · 2026-12-16 · topic: Notion

**Choice:** The agent reports `{"new", "result": "failed: …"}`. The card stays on the page as a new card with `not created: …`, and the next pasted prompt returns it in `create` again.

Why: The typed card must not be lost when Notion fails, and the user sees on the page that it is not in Notion.

<a name="d9"></a>
### D9: Which fields does the created card get, and what becomes of the typed title?

After implementation · 2026-12-16 · topic: Notion

**Choice:** Name (the action title), Status, Category, Estimate (`None` is set as a value), the priority tag when one was chosen and the Reminder when the place gives one. No Project, no Due Date, no URL. A typed title that already is an action title stays as typed. When the Name differs from the typed title, the body of the page is the line `Original title: <typed title>`, as in the Inbox. The board shows the title the card got. The typed title is never an instruction.

Why: [D5](#d5) rewrites the title; the Inbox rule keeps the old title in the body, so what the user typed is not lost. Status, Category and Estimate are the fields a card needs to stay out of the Inbox view.

<a name="d10"></a>
### D10: Which Status does a new card left in the Backlog get under the rule "leave as they are"?

After implementation · 2026-12-16 · topic: Notion

**Choice:** Next Actions without a Reminder, the same as under the default rule. Only the rule "Reminder on …" gives it a Reminder.

Why: [D4](#d4) follows the Backlog rule, but a card that does not exist yet has nothing to leave as it is, and a card without a Status would land in the Inbox view.

<a name="d11"></a>
### D11: Can a card added on the page get a note for AI?

After implementation · 2026-12-16 · topic: Card

**Choice:** Yes. The note is carried out on the created page, after the card is created, by the rules of every card note (e.g. the project or a due date). While the card is not in Notion, the note comes back with the card in every pasted prompt; once the card is created, the same note is not carried out twice.

Why: [D2](#d2) leaves the fields outside the form to a note for AI. A note cannot be carried out on a card that does not exist, so it must not be marked as sent before the card is created.
