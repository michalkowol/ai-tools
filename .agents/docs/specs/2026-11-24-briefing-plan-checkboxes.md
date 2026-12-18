---
created: 2026-11-24
updated: 2026-11-24
status: implemented
format: 2
---

# Briefing plan: checkboxes saved in localStorage

The day plan page (`~/.ai/worklog/plans/*.html`) gets checkboxes next to its items. The state is saved in `localStorage`, so it survives a page reload.

## Context

The day plan from `/daily-workflow:briefing` is read-only today. The user wants to tick off on it what they have done during the day, without going back to the session for every item. The state must survive a page reload.

## Facts

- The page is built from `plans/YYYY-MM-DD[-home].json` by `worklog render-plan`; every value is escaped, only http(s) links are kept, the CSS is inline, there are no scripts. Source: `plugins/daily-workflow/scripts/wl/plan.py`
- Lists are rendered by one function `items()` as `<ol><li>`; agendas and the daily sections by `bullets()` as `<ul>`. Source: `plan.py:67-76`
- Items usually have a `title` and `source.url` (tasks) or `url` (PRs). Source: `plan.py` `titled()`, `review()`; `skills/briefing/references/plan-schema.md`
- `briefing update` after the daily renders the same file again. Source: `skills/briefing/SKILL.md`
- The page is opened from `file://` on the host (`open …`); localStorage works for `file://` in Chrome and Safari. Source: `worklog.py` `host_path`, the Inbox page uses localStorage the same way

## Out of scope

- Changes to the plan content and to the briefing rules outside the "done" mode.
- Alpine.js and other JS dependencies.
- Syncing between browsers or devices.
- The Inbox page.

## Decision log

<a name="d1"></a>
### D1: What does "adding a checkbox" mean?

Round 1 · from Q1 · topic: Scope

**Chosen: A, Ticking off plan items** (recommended). Every list item has a checkbox that can be ticked as done.

Why: Recommended option accepted. The checkboxes are for ticking off items the plan already has.

<details>
<summary>Not chosen (1)</summary>

- **B, Ticking off + own items.** Like A, plus an "+ add item" field at the bottom of a section where you add your own tasks with a checkbox (also in localStorage, they do not go to Notion).

</details>

<a name="d2"></a>
### D2: Which sections have checkboxes?

Round 1 · from Q2 · topic: Scope

**Chosen: A, Tasks to do** (recommended). Today's tasks, Outside the limit, Code review order, My pull requests, Needs attention, Prep for tomorrow, Follow-ups.

**Chosen: B, Meeting agenda.** Agenda points in Meetings, to tick off topics already discussed.

**Chosen: C, Deep Work.** One checkbox next to the Deep Work block.

**Chosen: D, Every item on the page.** Also For the daily, After the daily, Resolved and Notion changes, which are information, not tasks.

Why: All options picked: every item on the page has a checkbox, including the meeting agenda, the Deep Work block and the information sections.

<a name="d3"></a>
### D3: What happens to a ticked item?

Round 1 · from Q3 · topic: Look

**Chosen: A, Struck through and grayed, stays in place** (recommended). The plan order does not change, what is done stays visible.

Why: Recommended option accepted. The plan order does not change.

<details>
<summary>Not chosen (2)</summary>

- **B, Moves to the end of the section.** Unfinished items are always on top, but the list jumps on click.
- **C, Disappears, a "show done" toggle.** The cleanest view, but done items have to be revealed.

</details>

<a name="d4"></a>
### D4: How is an item recognised after the plan is rendered again?

Round 1 · from Q4 · topic: Storage

**Chosen: A, By the item content** (recommended). Key = section + the item URL (or the title when there is no URL). A tick survives an update even when the item moves. Changing a title without a URL loses the tick.

Why: Recommended option accepted. A tick survives `briefing update`, because the key does not depend on the position in the list.

<details>
<summary>Not chosen (1)</summary>

- **B, By the list position.** The simplest, but after an update ticks land on the wrong items.

</details>

<a name="d5"></a>
### D5: Do ticks go back to Notion?

Round 1 · from Q5 · topic: Storage

**Chosen: B, A "Copy done" button.** The page builds a prompt `/daily-workflow:briefing done …` with the ticked Notion cards, you paste it into the session and the skill sets Done (today). More work: a new skill mode.

Why: Ticks go back to Notion through a prompt pasted into the session; details in [D7](#d7)–[D10](#d10).

<details>
<summary>Not chosen (1)</summary>

- **A, No, local only** (recommended). The checkboxes are a handy list for today. Statuses in Notion are changed as before.

</details>

<a name="d6"></a>
### D6: Where does the checkbox script live?

Round 1 · from Q6 · topic: Technique

**Chosen: B, Assets like the Inbox.** A JS file in the plugin, copied to `plans/assets/` on render. Consistent with the Inbox, but the page is now several files.

> Note: (if you need to do something complicated and it makes the code easier, you can also use https://alpinejs.dev/)

Why: The script and the style are plugin assets copied on render, like the Inbox. Alpine.js is not needed: checkboxes, localStorage and building the prompt are a few dozen lines of plain JS in light DOM (like `inbox-components.js`), without a dependency that would have to sit locally in the assets for `file://`.

<details>
<summary>Not chosen (1)</summary>

- **A, Inline in the page** (recommended). A small script in `<script>` next to the CSS in `plan.py`. The page stays one file, old plans get it too after a re-render.

</details>

<a name="d7"></a>
### D7: What goes into the "Copy done" prompt?

Round 2 · from Q7 · topic: Copy done

**Chosen: B, Every ticked item.** The prompt holds every ticked item; the skill changes the Notion cards and only lists the rest in the answer. A longer prompt with no extra effect.

Why: Every ticked item goes into the prompt: Notion cards get Done (today), the rest is listed in the answer and, per [D9](#d9), marked done in the plan JSON.

<details>
<summary>Not chosen (1)</summary>

- **A, Only items with a Notion card** (recommended). Ticked items whose link leads to a Notion card (tasks, Deep Work, Follow-ups). The skill sets their Status to `Done (today)`. Reviews, PRs, the agenda and the information sections are ticked off only locally.

</details>

<a name="d8"></a>
### D8: Is the pasted prompt enough consent to change Notion?

Round 2 · from Q8 · topic: Copy done

**Chosen: A, Yes, like apply in the Inbox** (recommended). Ticking and pasting is the consent; the skill sets Done (today) without asking and answers with a short summary.

Why: Recommended option accepted. The same consent model as the Inbox apply.

<details>
<summary>Not chosen (1)</summary>

- **B, The skill asks again.** Shows the list of changes and waits for "yes", like the changes in the morning briefing. Safer, one more step.

</details>

<a name="d9"></a>
### D9: After "done", does the plan remember ticks outside localStorage too?

Round 2 · from Q9 · topic: Copy done · amended by [D11](#d11)

**Chosen: A, Yes, in the plan JSON** (recommended). The skill writes `done: true` to the items in `plans/<date>.json` and renders the page again. The items are ticked in another browser too and after localStorage is cleared.

Why: Recommended option accepted. The JSON stays the source of truth for what was done.

<details>
<summary>Not chosen (1)</summary>

- **B, No, localStorage only.** The plan JSON does not change. Simpler, but the state lives in one browser only.

</details>

<a name="d10"></a>
### D10: Where is the "Copy done" button?

Round 2 · from Q10 · topic: Look

**Chosen: A, A bar at the bottom** (recommended). A sticky bar appears when at least one Notion card is ticked: "N done · Copy done". Like the shortcut bar in the Inbox.

Why: Recommended option accepted. With [D7](#d7) the bar appears when at least one item is ticked.

<details>
<summary>Not chosen (1)</summary>

- **B, A section at the end of the page.** A "Done today" section with the list and the button under Notion changes. Does not cover content, but needs scrolling.

</details>

<a name="d11"></a>
### D11: How are plain-text items (agenda points, daily bullets) marked done in the plan JSON?

Round 3 · topic: Copy done · amends [D9](#d9)

**Chosen: A, Their keys in a top-level done_items list.** Plain strings cannot carry `done: true`, so `worklog plan-done` adds their keys to `done_items`; object items still get `done: true`.

Why: Found during implementation: converting the strings to objects would change the plan schema the briefing writes. The rest of [D9](#d9) stays.
