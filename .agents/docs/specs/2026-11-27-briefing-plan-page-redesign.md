---
created: 2026-11-27
updated: 2026-11-27
status: implemented
format: 2
---

# Briefing plan page: html-spec style and web components

The day plan page (`~/.ai/worklog/plans/*.html`) gets the look of an html-spec spec and is built from web components, like the Inbox page.

## Context

The user does not like the style of the plan page from `/daily-workflow:briefing`. It should look similar to an html-spec spec and use web components, like the Inbox page after its redesign. The current look, on the same fictional plan:

<img src="assets/images/2026-11-27-briefing-plan-page-redesign-1.webp" width="560" alt="">

## Facts

- The page is built from `plans/YYYY-MM-DD[-home].json` in `plan.py` `render()`: concatenated HTML with the classes `.top`, `.acts`, `li.chk`, `.k`, `.t`, `.deep-box`; every value is escaped, only http(s) links. Source: `plugins/daily-workflow/scripts/wl/plan.py`
- `plan.css` has its own tokens (`--bg`, `--ink`, `--line`), sans-serif section headings, and the page header on a gray band. Source: `scripts/wl/assets/plan.css`
- `plan.js` is an IIFE without components: `PlanLogic` (tested with `node --test`) and the wiring of the `.cbx` checkboxes and the "Copy done" bar. The `localStorage` keys and the `done` prompt format stay unchanged. Source: `scripts/wl/assets/plan.js`, `tests/plan_logic.test.js`
- Inbox uses light DOM custom elements with an `h()` helper and its own CSS with the html-spec tokens. Source: `scripts/wl/assets/inbox-components.js`, `inbox.css`
- `render-plan` and `render-inbox` copy the assets on every render (`plan.copy_assets`). Source: `plan.py`, `inbox.py`
- Home mode uses the same page, without the work sections. Source: `skills/briefing/SKILL.md`

## Out of scope

- The plan content, the JSON schema and the briefing rules.
- Checkbox keys, `localStorage` and the `done` mode.
- Alpine.js and other JS dependencies.
- Dark mode.

## Decision log

<a name="d1"></a>
### D1: Which look for the plan page?

Round 1 · from Q1 · topic: Look

**Chosen: Other.**

> Note: Combine versions B and C

Why: The sticky side column from C and the sections as white cards from B. Details of the combination in [D6](#d6).

<details>
<summary>Not chosen (3)</summary>

- **A, Document like a spec** (recommended). 760 px column, serif headings, items split by rules like the Decision log, Deep Work with a vertical bar like a quote. Closest to html-spec, the fewest decorations. <img src="assets/images/2026-11-27-briefing-plan-page-redesign-2.webp" width="560" alt="">
- **B, Sections as white cards.** Every section is a white card with a border like the Inbox card, Deep Work in a card with a clay border, the three acts of the day as small cards. Sections are separated more clearly, but more borders. <img src="assets/images/2026-11-27-briefing-plan-page-redesign-3.webp" width="560" alt="">
- **C, Side column with the day.** Header and the three acts of the day in a sticky left column, lists on the right. The shape of the day is always visible, but it needs a wide window (on a narrow screen the column drops to the top). <img src="assets/images/2026-11-27-briefing-plan-page-redesign-4.webp" width="560" alt="">

</details>

<a name="d2"></a>
### D2: How to build the page from web components?

Round 1 · from Q2 · topic: Components

**Chosen: A, Content elements, JS only adds interaction** (recommended). Python writes `<plan-page>`, `<plan-section>`, `<plan-item key url kind …>` with the text inside (light DOM, styled by CSS). JS adds the checkboxes, the counter and the "Copy done" bar. The page is readable even without JS, escaping stays in Python.

Why: Recommended option accepted. Escaping stays in Python, the page is readable without JS, and JS only adds the checkboxes, counters and the bar.

<details>
<summary>Not chosen (2)</summary>

- **B, Like Inbox: the app draws everything.** Content elements are hidden, `<plan-app>` draws the whole page in JS. Consistent with Inbox, but without JS the page is empty and more logic moves to JS.
- **C, JSON in the page, JS draws.** Python embeds the plan as `<script type="application/json">`, a component builds the page from it. The simplest Python renderer, but escaping and safe links move to JS.

</details>

<a name="d3"></a>
### D3: A shared style for the plan and Inbox?

Round 1 · from Q3 · topic: Assets

**Chosen: B, Tokens copied into plan.css.** As Inbox does today. Inbox unchanged, but the same tokens in two files.

Why: Inbox stays unchanged; the html-spec tokens are copied into `plan.css`, as in `inbox.css`.

<details>
<summary>Not chosen (1)</summary>

- **A, Shared base.css** (recommended). A new `assets/base.css` with the html-spec tokens and primitives (`.eyebrow`, `.tag`, `.btn`, typography), copied to `plans/assets/` and `inbox/assets/`. One place for the colors, but the change touches Inbox too.

</details>

<a name="d4"></a>
### D4: What about the old pages in `plans/`?

Round 1 · from Q4 · topic: Compatibility

**Chosen: A, render-plan re-renders every plan** (recommended). `worklog render-plan` renders every `plans/*.json` in the folder again (the JSON is the source of truth, it takes milliseconds). Old pages always look like the new ones.

Why: Recommended option accepted. The JSON is the source of truth, so every plan render refreshes the old pages too.

<details>
<summary>Not chosen (2)</summary>

- **B, New asset names.** New files (e.g. `plan-components.js`), the old `plan.css`/`plan.js` stay in the plugin. Old pages keep working the old way, but dead code stays.
- **C, Do nothing.** Only today's plan matters; old pages may break.

</details>

<a name="d5"></a>
### D5: What else to add along the way?

Round 1 · from Q5 · topic: Look

**Chosen: A, Counter next to the section** (recommended). "2/3" next to the section heading, counts the ticked items.

Why: Recommended option accepted: a counter of ticked items next to the section heading, no section list and no collapsing.

<details>
<summary>Not chosen (3)</summary>

- **B, Section list at the top.** Links to the sections under the header, useful for a long plan.
- **C, Collapse finished sections.** A section with everything ticked collapses to its heading.
- **D, Nothing.** Only the new look and components.

</details>

<a name="d6"></a>
### D6: Which combination of B and C?

Round 2 · from Q6 · topic: Look

**Chosen: B, Only the header and the acts in the column.** Left column as in C, Deep Work as the first card on the right. A simpler column, but Deep Work disappears after scrolling. <img src="assets/images/2026-11-27-briefing-plan-page-redesign-5.webp" width="560" alt="">

Why: Both variants: a sticky left column with the header and the three acts of the day as small cards (from B), sections as white cards on the right, the counter from [D5](#d5) next to the section heading. On a narrow screen (below about 1100 px) the left column drops to the top of the page. The simpler column was picked: Deep Work stays the first card on the right.

<details>
<summary>Not chosen (1)</summary>

- **A, Deep Work and the section list in the column** (recommended). The left column also holds the Deep Work card and the list of sections with counters as links. The day's progress and the most important block are always visible without scrolling; only lists on the right. <img src="assets/images/2026-11-27-briefing-plan-page-redesign-6.webp" width="560" alt="">

</details>
