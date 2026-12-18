---
created: 2026-12-07
updated: 2026-12-07
status: implemented
format: 2
---

# Plan page: PR links, separate large PRs and hidden done items

Three changes in Morning: a Notion review card leads to the PR on GitHub, large PRs of one feature get separate checkboxes, and done items go to the end of the list, hidden behind "Show done".

## Context

On the day plan a Notion card for a PR review in Priorities leads to Notion, not to the PR. Code review order groups two large PRs of one feature (in two repos) into one item with one checkbox, and the same PR is also in Priorities as the card:

> org Feature X: repo-a#412 first part · repo-b#413 second part (33 files) alice · 90 h. One feature in two PRs, no approval yet.

The user wants: a GitHub link on review cards (Notion as an extra link), separate checkboxes for large PRs, and done items at the end, hidden behind "Show done".

## Facts

- A review card item in Priorities has `url` and `source` (label "Notion") with the same Notion page address. Source: the day plan JSON in `~/.ai/worklog/plans/`
- Review cards from Inbox have the PR address in the URL property (URL = the source address). Source: `plugins/daily-workflow/skills/inbox/references/capture.md` lines 57, 88
- The item key is the section plus `url`, then `source.url`, then the title; the tick and the note hang on the key. Source: `plugins/daily-workflow/scripts/wl/plan.py` `item_url`, `item_key`
- Apply sets the Notion card to `Done (today)` for every ticked item whose URL is a Notion page; `mark_done` returns `item_url`. Source: `skills/morning/SKILL.md` apply step 2; `plan.py` `mark_done`
- Grouping PRs into one row is described only for bots ("group them in one line"). Source: `skills/morning/references/sources.md` lines 21-23, `plan-schema.md`
- `worklog github` gives `size` with `additions`, `deletions`, `files` and `small` (fewer than 10 files); Inbox skips small PRs by the same threshold. Source: `scripts/wl/github.py` line 89; `capture.md` line 50
- Today a ticked item stays in place, struck through and gray; the section counter shows `ticked/all`. Source: `scripts/wl/assets/plan.css` lines 90-98; `plan.js` `PlanSection.count`
- In the task lists the order can be changed by dragging; apply writes it into the JSON and into `manual_order`. Source: `plan-schema.md`

## Out of scope

- Changes to the Inbox page and to Notion cards (titles, properties).
- Bot PR groups: they stay one row.

## Decision log

<a name="d1"></a>
### D1: Where does the title of a review card get its GitHub link from?

Round 1 · from Q1 · topic: Review cards

**Chosen: A, url = the PR from the card's URL property, Notion in source** (recommended). Cards from Inbox have the PR address in URL. The title leads to the PR, and "Notion" at the end of the row to the card. No new JSON field.

Why: Recommended option accepted: the title leads to the PR, "Notion" at the end of the row to the card, no new JSON field.

<details>
<summary>Not chosen (1)</summary>

- **B, url = the PR, Notion as a separate link in links.** Notion stands right after the title next to the PR links, but mixes with them.

</details>

<a name="d2"></a>
### D2: Does ticking such an item still set the Notion card to `Done (today)`?

Round 1 · from Q2 · topic: Review cards

**Chosen: A, Yes, plan-apply also returns the Notion card address** (recommended). `done` gets `notion_url` (from `source.url`), the skill sets Done (today) by it. Behaviour as today.

Why: Recommended option accepted: a ticked review card still leaves Top, as today.

<details>
<summary>Not chosen (1)</summary>

- **B, No, only in the plan.** Simpler, but the card stays in Top and comes back tomorrow.

</details>

<a name="d3"></a>
### D3: What if the same PR is in Priorities (a Notion card) and in Code review order?

Round 1 · from Q3 · topic: Review cards

**Chosen: C, In both, one checkbox ticks both.** No duplicate ticking, but more logic on the page and in apply.

Why: The PR stays in the full review order and in the day's limit, and is ticked once. [D9](#d9) settles what exactly links the two items.

<details>
<summary>Not chosen (2)</summary>

- **A, Only in Priorities, Code review order skips it** (recommended). One item and one checkbox per PR; the card is in the day's limit anyway.
- **B, In both places.** Code review order is the full order, but the PR has to be ticked twice.

</details>

<a name="d4"></a>
### D4: When can PRs by people be one item in Code review order?

Round 1 · from Q4 · topic: PR groups

**Chosen: A, Small PRs of one feature yes, large ones always separate** (recommended). Large means not `size.small` (10+ files, the same threshold as in Inbox). Small ones can be ticked together; every large one has its own checkbox, and `reason` says what it goes with.

Why: Recommended option accepted: the `size.small` threshold is the same as in Inbox; every large PR has its own checkbox.

<details>
<summary>Not chosen (2)</summary>

- **B, Never: groups only for bots.** Every PR by a person is a separate item, also small ones.
- **C, The group stays, PRs as sub-items with checkboxes.** Like agenda points under a meeting: a feature heading, PRs below it with their own checkboxes. More changes to the render.

</details>

<a name="d5"></a>
### D5: When does an item go to the end and disappear?

Round 1 · from Q5 · topic: Done

**Chosen: A, Right after ticking on the page** (recommended). The list gets shorter at once. A mistaken tick is undone in "Show done".

Why: Recommended option accepted.

<details>
<summary>Not chosen (1)</summary>

- **B, Only after apply (done in the JSON).** Items ticked in the browser stay in place, struck through, until the prompt is pasted.

</details>

<a name="d6"></a>
### D6: Where is "Show done"?

Round 1 · from Q6 · topic: Done

**Chosen: A, At the end of every section: "Show done (3)"** (recommended). Shows how much is done in each list; expands only that section.

Why: Recommended option accepted.

<details>
<summary>Not chosen (1)</summary>

- **B, One switch for the whole page.** One click shows everything; in the header or in the bottom bar.

</details>

<a name="d7"></a>
### D7: Is the "Show done" state remembered?

Round 1 · from Q7 · topic: Done

**Chosen: A, No, after a reload done items are hidden again** (recommended). The plan always opens shortened; nothing more in localStorage.

Why: Recommended option accepted.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, in localStorage.** Whoever prefers to see everything sets it once.

</details>

<a name="d8"></a>
### D8: Which lists does it apply to?

Round 1 · from Q8 · topic: Done

**Chosen: A, All with checkboxes; agenda points stay under their meeting** (recommended). Priorities, Outside the limit, Code review, My PRs, Needs attention, Meetings, Tomorrow, Follow-ups and the daily points. An agenda point hides under its meeting, it does not move to the end of the section.

Why: Recommended option accepted.

<details>
<summary>Not chosen (1)</summary>

- **B, Only the task lists (the ones with drag and drop).** Meetings and daily points stay in place, struck through.

</details>

<a name="d9"></a>
### D9: What links the items that one checkbox ticks ([D3](#d3))?

Round 2 · from Q9 · topic: Review cards

**Chosen: A, The same PR url; a PR from a card never goes into a group** (recommended). Morning always gives the PR from a Priorities card as a separate item in Code review order with the same `url`. The pair is always one to one.

Why: Recommended option accepted: with the same `url` and no groups for such PRs, one tick always maps to exactly one other item.

<details>
<summary>Not chosen (2)</summary>

- **B, The same PR url; a group with that PR in links is not ticked.** Groups stay as they are; the card ticks only the item with the same `url`.
- **C, Groups too: the card ticks the whole group with that PR in links.** Less ticking, but it also ticks PRs the card is not about.

</details>

<a name="d10"></a>
### D10: How does the page know which items to tick together ([D9](#d9))?

After implementation · 2026-12-07 · topic: Review cards

**Choice:** The renderer adds `pr="…"` to a `<plan-item>` whose own `url` is a GitHub pull request (`https://github.com/<owner>/<repo>/pull/<n>`). Ticking or unticking one item does the same to every item with the same `pr`, so the prompt has one done line per item and apply marks each of them.

Why: Only the own `url` counts, never `source.url` or `links`, so a group or a shared source never ticks other items.

<a name="d11"></a>
### D11: How does apply find the Notion card of a done item ([D2](#d2))?

After implementation · 2026-12-07 · topic: Review cards

**Choice:** Every item in `done` gets `notion_url`: its own `url`, else its `source.url`, when it is on `notion.so`, `notion.site` or `notion.com`; otherwise empty. The skill sets Done (today) on `notion_url` instead of on the item URL.

Why: One rule covers normal cards (URL = card) and review cards (URL = PR, card in source).

<a name="d12"></a>
### D12: Does "to the end" change the order of the list ([D5](#d5))?

After implementation · 2026-12-07 · topic: Done

**Choice:** No, only on screen: the list is a flex column and a ticked item gets `order: 1`. The DOM, the order saved by drag and drop and the JSON keep their order; a ticked item has no grip. Without JS done items stay in place.

Why: Moving the DOM would count as a manual reorder and send an order line for every tick.

<a name="d13"></a>
### D13: What does the button count and say ([D6](#d6))?

After implementation · 2026-12-07 · topic: Done

**Choice:** Every ticked item in the section, agenda points and Deep Work included; "Show done (N)", "Hide done" while open, no button when nothing is ticked.

Why: The number matches the section counter.

<a name="d14"></a>
### D14: Where are [D1](#d1), [D4](#d4) and [D9](#d9) enforced?

After implementation · 2026-12-07 · topic: PR groups

**Choice:** In the Morning instructions (`SKILL.md`, `sources.md`, `plan-schema.md`): the agent writes the review card URL, the groups and the separate items. The renderer does not check them.

Why: The plan JSON is written by the agent; the renderer only shows it.
