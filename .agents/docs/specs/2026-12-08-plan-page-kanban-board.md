---
created: 2026-12-08
updated: 2026-12-08
status: implemented
format: 2
---

# Day plan as a kanban board

The Morning plan page gets a board view: the plan lists stacked on the left, In progress and Waiting in the middle, Done on the right. Cards are dragged between columns.

## Context

The Morning day plan is a long list of sections with checkboxes. Based on a mockup (generated outside the repo from the user's plan) the user wants a board view:

- on the left, stacked: Code review, Today's tasks (with Deep Work), My pull requests and Needs attention, Outside the limit (with Follow-ups);
- in the middle, stacked: In progress and Waiting (work in progress, but waiting, e.g. for an agent session or a conversation), with a "waiting for" field;
- on the right: Done;
- a card is dragged between columns and lands where it is dropped; columns grow with their cards and push the ones below down;
- every card has a tag (kind, state or section name), a linked title, a source link, PR links and a description.

## Facts

- The page is light DOM custom elements: `plan-page`, `plan-section name`, `plan-item key label [url] [pr] [done]`; the renderer writes the content, `plan.js` adds the checkboxes, counters, notes and the prompt bar. Source: `scripts/wl/plan.py` docstring, `scripts/wl/assets/plan.js` header
- The item key is the section + URL (or the text); ticks, notes and the order live in localStorage under the file name until the apply prompt is pasted. Source: `plan.py` `item_key`; `plan.js` `PlanLogic.storageKey`, `orderKey`
- Sortable lists: priorities, outside_limit, code_review, my_prs, needs_attention, tomorrow_prep, follow_ups; apply writes the order and `manual_order`. Source: `plan.py` `SORTABLE`, `reorder`, `apply_lines`
- Prompt lines: `key` with `done` and `note`, and `order` with `keys`; `worklog plan-apply` applies them and re-renders the page. Source: `plan.py` `apply_lines`; `skills/morning/SKILL.md` apply
- Items with the same `pr` are ticked together; ticked items go to the end of the list and are hidden behind "Show done". Source: `plan.js` `PlanLogic.twins`, `PlanSection.count`; spec [2026-12-07-plan-page-review-links-and-done](2026-12-07-plan-page-review-links-and-done.md)
- Deep Work is a single `deep_work` object, not a list; Resolved and Notion changes are information without checkboxes. Source: `plan.py` `render`
- The plan JSON has no "in progress" or "waiting" state field today. Source: `skills/morning/references/plan-schema.md`
- The post-daily update rewrites the plan and keeps `done`, `manual_order` and the order. Source: `plan-schema.md` lines 95-105
- An item the JSON marks done has a disabled checkbox in the list ("Marked done in the plan"); the prompt can only mark items done. Source: `plan.js` `PlanItem` lines 210-214, `PlanLogic.lines`

## Out of scope

- Changes to how Morning picks tasks and splits them into sections.
- Carrying the In progress and Waiting state over to Notion or Jira.

## Decision log

<a name="d1"></a>
### D1: How does the board relate to the current list?

Round 1 · from Q1 · topic: View

**Chosen: A, A List / Board switch on the same page** (recommended). One file, shared localStorage, notes and "Copy prompt" bar. The chosen view is remembered in localStorage.

Why: One file and shared localStorage: ticks, notes and the prompt work the same in both views.

<details>
<summary>Not chosen (2)</summary>

- **B, The board replaces the list.** Less code to maintain, but the sections without cards (For the daily, After the daily, Resolved…) have to fit somewhere.
- **C, A separate file next to it (plan-…-board.html).** The list stays untouched, but two files and two tick states to keep in sync.

</details>

<a name="d2"></a>
### D2: Which view opens by default?

Round 1 · from Q2 · topic: View

**Chosen: B, List.** No change to the current habit; the board is switched on by hand.

Why: The list stays the default, the board is switched on with the switch; the chosen view is remembered ([D1](#d1)).

<details>
<summary>Not chosen (1)</summary>

- **A, Board** (recommended). The board is the main view of the day; the list for an overview of the whole plan.

</details>

<a name="d3"></a>
### D3: What happens to the sections that are not board columns?

Round 1 · from Q3 · topic: View

**Chosen: A, Meetings as pills at the top, the rest below the board** (recommended). As in the mockup; everything on one page, the agenda and the daily sections can still be ticked below the board.

Why: Everything stays on one page; the agenda and the daily sections can still be ticked below the board.

<details>
<summary>Not chosen (1)</summary>

- **B, Meetings at the top, the rest only in the list view.** A clean board, but For the daily and the agenda need a view switch.

</details>

<a name="d4"></a>
### D4: Where is it stored that a card is in In progress or in Waiting?

Round 1 · from Q4 · topic: Card state · amended by [D13](#d13)

**Chosen: A, In the plan JSON through the apply prompt** (recommended). Like ticks: localStorage until the prompt is pasted, then a `status` field (`in_progress` / `waiting`) and the "waiting for" text in the JSON. Survives a re-render and the post-daily update.

Why: The same flow as ticks, so the state survives a re-render and the post-daily update.

<details>
<summary>Not chosen (1)</summary>

- **B, Only in localStorage.** No changes to the JSON and apply, but the post-daily update and a new render know nothing about it, and another browser does not see it.

</details>

<a name="d5"></a>
### D5: Does Morning on the next day take the cards from In progress and Waiting into account?

Round 1 · from Q5 · topic: Card state

**Chosen: A, Yes, as candidates for today with the same state** (recommended). Started work and what you are waiting for do not drop off the plan; Morning reads yesterday's JSON.

Why: Started work and waiting do not drop off the plan from one day to the next.

<details>
<summary>Not chosen (1)</summary>

- **B, No, every day from scratch.** Simpler; Morning plans from the sources as it does now.

</details>

<a name="d6"></a>
### D6: Can a card be moved between the columns on the left (e.g. from Today's tasks to Outside the limit)?

Round 1 · from Q6 · topic: Dragging

**Chosen: A, No, on the left only reordering within its own column** (recommended). Column = plan section, and the card key (section + URL) does not change. A card from In progress, Waiting and Done can only be put back into its own column.

Why: A column on the left is a plan section, so the card key does not change and the split into sections stays with the AI.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, moving it changes the section in the JSON.** More freedom, but it changes the key, and the AI lays out the sections by the day's limits.

</details>

<a name="d7"></a>
### D7: Does the card still have a checkbox?

Round 1 · from Q7 · topic: Dragging

**Chosen: B, No, dragging only.** A cleaner card, but no way to tick without a mouse.

Why: On the board a card is ticked by dragging it to Done; the checkbox stays in the list view.

<details>
<summary>Not chosen (1)</summary>

- **A, Yes, the checkbox ticks the same as dropping into Done** (recommended). Works from the keyboard and on a phone; ticking the checkbox moves the card to Done.

</details>

<a name="d8"></a>
### D8: Does the order of the cards in Done, In progress and Waiting go into the JSON?

Round 1 · from Q8 · topic: Dragging · amended by [D16](#d16)

**Chosen: A, No, only localStorage until the reload** (recommended). The card lands where you drop it; the order of these columns means nothing to the AI, so it does not go into the prompt.

Why: The order of these columns means nothing to the AI; the card lands where you drop it, until the reload.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, as an order line in the prompt.** The order survives a re-render, but more prompt lines and a new field in the JSON.

</details>

<a name="d9"></a>
### D9: What about two cards of the same PR (a card in Today's tasks and the same PR in Code review)?

Round 1 · from Q9 · topic: Cards

**Chosen: A, They move together, one card in the middle and in Done** (recommended). Moving one moves both, like the shared ticking today; In progress, Waiting and Done show one card instead of two.

Why: The same work shown once; consistent with ticking items with the same `pr` together.

<details>
<summary>Not chosen (1)</summary>

- **B, Two independent cards.** Simpler, but the same work twice on the board.

</details>

<a name="d10"></a>
### D10: Does a card on the board have the note for AI button?

Round 1 · from Q10 · topic: Cards

**Chosen: A, Yes, as in the list** (recommended). The same note under the same key in both views.

Why: The same note under the same key in both views, without switching.

<details>
<summary>Not chosen (1)</summary>

- **B, No, notes only in the list view.** A smaller card, but a view switch for every note.

</details>

<a name="d11"></a>
### D11: Is Done collapsed?

Round 1 · from Q11 · topic: Cards

**Chosen: A, No, always expanded** (recommended). As in the mockup; the column grows with its cards.

Why: As in the mockup: the column grows with its cards.

<details>
<summary>Not chosen (1)</summary>

- **B, Collapsed with a counter, like "Show done".** A shorter page in the afternoon, but a dropped card disappears from view.

</details>

<a name="d12"></a>
### D12: Can a card the JSON already marks done be dragged out of Done?

Round 2 · from Q12 · topic: Dragging

**Chosen: A, No, it is locked in Done** (recommended). Like the disabled checkbox in the list; it can only be reordered within Done. Cards ticked since the last apply can be dragged out.

Why: Matches the list view, and apply stays one-way.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, apply removes done.** A mistake can be undone after apply, but the prompt and apply get a new "not done" line, and the Notion card stays Done.

</details>

<a name="d13"></a>
### D13: What is the field called ([D4](#d4))?

After implementation · 2026-12-08 · topic: Card state · amends [D4](#d4)

**Choice:** `progress` (`in_progress` or `waiting`) with `waiting_for`, on object items of the board's lists. Prompt line: `{"key", "label", "progress", "waiting_for"}`, `progress: ""` moves the card back into its list. Apply drops both from a done item and prints the moved cards as `progress`.

Why: `deep_work.status` already means scheduled, proposed or none.

<a name="d14"></a>
### D14: How are the left columns built?

After implementation · 2026-12-08 · topic: View

**Choice:** Four gray columns stacked: Code review; Deep Work and Today's tasks; My pull requests and Needs attention; Outside the limit and Follow-ups. The plan sections themselves move into them with their own headings (no extra column title), the cards are their items. An empty list keeps a drop area. The section counters and checkboxes are hidden on the board; In progress, Waiting and Done show the number of cards.

Why: Moving the sections keeps keys, notes and the list order working as in the list view.

<a name="d15"></a>
### D15: Where do the meetings go on the board ([D3](#d3))?

After implementation · 2026-12-08 · topic: View · amends [D3](#d3)

**Choice:** As pills (time and title) above the board, and the Meetings section also stays below the board with the agenda points.

Why: Agenda points can only be ticked in that section.

<a name="d16"></a>
### D16: How long does the order inside In progress, Waiting and Done last ([D8](#d8))?

After implementation · 2026-12-08 · topic: Dragging · amends [D8](#d8)

**Choice:** It is kept in localStorage per plan file, so it also survives a reload; it never goes into the prompt.

Why: localStorage that is cleared on reload would be the same as no storage.

<a name="d17"></a>
### D17: Where is the chosen view remembered and how does a drag end?

After implementation · 2026-12-08 · topic: View

**Choice:** The view in one localStorage key for every plan (`daily-workflow:plan-view`), the switch at the top of the header. A card dropped outside a column it may go to returns to where it was; on the board the whole card is the handle.

Why: The view is a habit, not a property of one day; returning the card avoids moves by accident.
