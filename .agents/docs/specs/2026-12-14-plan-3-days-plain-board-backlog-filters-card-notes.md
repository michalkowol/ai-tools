---
created: 2026-12-14
updated: 2026-12-14
status: implemented
format: 2
---

# daily-workflow: a flat 3-day board with the backlog and filters on top, resolved cards in Done and a note on every card

The page of `/daily-workflow:plan-3-days` after its first use: less noise on the page, the backlog with filters above the days, resolved cards in Done by themselves and a note for AI on every card.

## Context

The 3-day board was used on real cards for the first time. The user's remarks after that use:

- The page looks a bit like AI slop. The reference is the skill `mk:ai-slop-remove`: cut what carries no information, do not repeat, no decoration.
- The filtering of the old board was liked, e.g. only PRs, only P1, P2.
- Cards that are already resolved (e.g. a merged PR) go to Done by themselves.
- A "backlog" with filtering is at the top.
- Every card can get a note for AI.
- Two lists of slop tells in UI as a second reference: the impeccable.style catalog and the post "10 tells of a slop ui".

What follows from the remarks alone, without a question:

- The cards outside the days are called Backlog and stand above the days, with the filters next to the name. Every card has a note field.
- Texts: no question as the heading, no paragraph of instructions, no hints next to options, every number in one place.
- Form: no label above the heading, no side stripe on a card and no coloured edge on a day. The card is the only box; a day and its zones are columns separated by space and a line. The time bar has no hatching.
- Type: no mono typeface, text of at least 12.5 px, gray text with a contrast of at least 4.5:1.
- Badges without information go: "fits", W on every Work card. P1 and anything over a limit are red text.

The decisions cover what has several sensible versions.

## Facts

### The look today

- The page heading is a question ("Where does every card go?") and a paragraph of three sentences with the capacity and time bar rules. Source: `scripts/wl/assets/plan3-components.js`, `build()`
- A day has six elements above its zones: the capacity pill, the time bar with the free time label, the bar caption, the Home counter, the deadline line and the note with the meetings. The same numbers are in several places: capacity in the pill, in the zone counters and in the bottom bar; time above the bar and under it. Source: `plan3-components.js`, `build()`, `refresh()`; `plan3-logic.js`, `summary()`
- The time bar has a segment per card, dark for the Heavy zone and hatched red past the free time. Source: `plan3-logic.js`, `timeBar()`; `plan3.css`, `.bar .seg`
- A card has up to eight pills: estimate, W / H, priority, deep, project, due date, status, PR. Symbols: 🍅 at the estimate and on the bar, 📅 at the due date, 📁 at the project, ★ at a highlight, ↗ as the link to Notion. Source: `plan3-components.js`, `fill()`
- Under the board there are two fields written as questions, each with a paragraph of explanation and a hint next to every option, and a note field with a description. Source: `plan3-components.js`, `renderAnswers()`, `LATER_TEXT`
- From the skill's list these fit: an opening that announces instead of saying, a question as a heading, the same information repeated, emoji and Unicode decoration, a bold option with a trailing remark. The skill is about text and keeps emoji that the author uses. 🍅 is the unit of the Estimate field in Notion (`2 x 🍅`). Source: `plugins/mk/skills/ai-slop-remove/SKILL.md`, Pass 1, 2, 4 and Guardrails; `skills/plan-day/references/gtd-rules.md`, Fields
- A mockup of the flat look on made-up cards: the backlog with filter buttons at the top, days as columns without frames, zones stacked or side by side, a card with the estimate on the right and one line of text, cards in Done with a reason, a note on a card, two lines of options under the board, a switch between the shared and a neutral style. No dragging. Source: `~/.ai/worklog/mockups/plan-3-days-look-2026-12-14.html`, outside the repo

### Lists of slop tells in UI

- The impeccable.style catalog has 68 tells in nine groups, each with its own page and a fix. It says that a finding is a reason to look closer: the task of the page and intentional design choices count. Source: https://impeccable.style/slop/, read 2026-12-14
- The same catalog describes three whole styles. One is "How Claude designs": beige paper, a serif headline and editorial labels. The tokens of the board (cream background, serif headings, uppercase mono labels) are copied from the html-spec style and shared with the Inbox page and the day plan page. Source: impeccable.style/slop/, "Whole sites"; `plan3.css`, header comment and `:root`
- Tells from the catalog that the board has today, with the fix from the page of the item:
  - a side stripe on a card (`border-left` of 3 px, 5 px in Heavy, red for P1): remove it when it carries no status or warning;
  - a thick coloured edge on a rounded box (a day: `border-top: 4px` with `border-radius: 12px`): a lighter border, or the background alone;
  - boxes inside boxes (a day, a zone in it, a card in the zone): flatten, use spacing, typography and lines;
  - a label above the heading (`.eyebrow` above `h1`): remove it, or work the useful words into the heading;
  - a hatched gradient (the part of the bar past the free time): a plain surface;
  - the same text several times in one box (🍅 and W on every card, the numbers of a day in three places): keep it once;
  - small interface text (10.5-12 px in labels, pills and captions): make it larger;
  - low contrast: the gray `#87867F` has 3.47:1 on the page background and 3.15:1 on the day background, and WCAG AA asks for 4.5:1 for regular text;
  - a cream palette: keep it when it belongs to the product, and choose the rest of the colours with the same care.

  Source: pages of the items `side-tab`, `border-accent-on-rounded`, `nested-cards`, `kicker-above-heading`, `repeating-stripes-gradient`, `repeated-container-text`, `undersized-ui-text`, `low-contrast`, `cream-palette`; `plan3.css`; contrast computed with the WCAG formula, 2026-12-14
- From the post "10 tells of a slop ui" these fit: emoji everywhere; badges that say nothing (the "fits" pill, the W, deep and Today pills); cards with a coloured edge; a mono typeface for everything that looks technical (labels, pills and counters); text that comes from the conversation with the model, not from the tool (the sentence "The colour is information only" and the hints next to the options repeat rules of the spec); a tool screen treated like a landing page (a slogan heading with a gray subtitle). Source: https://godobject.dev/blog/10-tells-of-slop/, read 2026-12-14; `plan3-components.js`, `build()`, `fill()`, `LATER_TEXT`
- The darker gray `#63625C` has 5.81:1 on the page background and 6.12:1 on white. Source: contrast computed with the WCAG formula, 2026-12-14

### Backlog and filters

- The cards outside the days are under the days today, as "Later", next to "Done / not relevant". The filters are in Later: a text field and four lists (category, priority, PR, weight). They hide only cards in Later. Source: `plan3-components.js`, `filters()`, `applyFilters()`; spec `2026-12-14-morning-runs-inbox-3-day-plan-and-day-plan`, D12
- The old board had the backlog above the days with the same set of filters as dropdown lists. By default the filters acted on the backlog only; the mode `filters="all"` hid the cards that did not match on the whole board. The example page used the default mode. Source: `notion/.agents/docs/specs/assets/local-components.js`, lines 34-37 and `_buildFilters` (untracked folder, read only); the example plan page, untracked
- A card with a Reminder on one of the days of the plan starts on that day. In the plan from real use every card started that way, so Later was empty and the filters had nothing to filter. Source: D5 of that spec; the plan in `~/.ai/worklog/plan-3-days/`, outside the repo
- The name `later` is in the data: `"at": "later"` and `{"later": "clear"}` in the prompt, `placed` and `later` in the plan JSON, the `later` attribute of the page. Source: `plan3-logic.js`; `scripts/wl/plan3.py`; `skills/plan-3-days/references/board.md`

### Resolved cards

- The 3-day plan skill does not read the state of PRs or tickets. A card starts by its Status and Reminder and reaches Done only when the user drags it there. Source: `skills/plan-3-days/SKILL.md`, Board; `plan3.py`, `start_place()`
- The CLI has the live state of PRs: `worklog inbox prs` (a list of URLs on stdin) returns for every PR `state` (`open`, `merged`, `closed`), `mine`, `approved_by`, `reviewed_by_me`, `my_review_at` and `trash` (`PR merged`, `PR closed`, `already reviewed by you`). The Inbox uses it for its proposals. Source: `scripts/wl/github.py`, `states()`; `skills/inbox/references/processing.md`, "PRs: live state and direct asks"
- `already reviewed by you` means: someone else's open PR, the user's last review is an approval or a request for changes, and GitHub has no new review request for the user. Before trashing such an entry the Inbox also searches Slack for a direct ask newer than `my_review_at`. Source: `github.py`, `review_state()`; `processing.md`, "PRs: live state and direct asks", steps 2-3
- A card knows its source: the URL field of a PR card is the address of the PR (`pr: true` in the plan JSON), and a deep focus card has a Jira ticket in its URL. The Atlassian connector gives the state of a ticket (`statusCategory`). Source: `board.md`; `gtd-rules.md`, Estimates and priorities; `skills/inbox/references/capture.md`, Jira sprint
- Inbox capture already decides whether a thread is answered: it opens a Slack thread once and drops the message when the user replied after it or added a reaction; an email thread is kept only when the user has not replied later in the thread. The key of such a card, kept in its URL field, is the thread permalink or the Gmail thread URL. Source: `capture.md`, Slack and Gmail
- Notion changes from the board come only from the pasted prompt. A card in Done gets Status Done. Source: `gtd-rules.md`, Rules for changes; D22 of that spec

### Notes for AI

- The board has one note field for the whole plan. The note can change only what the skill changes anyway: Status and Reminder of the cards on the board and the marked Deep Work blocks. Source: D24 of that spec; `skills/plan-3-days/SKILL.md`, Apply, step 4
- The day plan page has a note at every item (the "+ note" button). Such a note may change the Notion card of the item: any field and the status, the body is only appended. A clear note is carried out right away, an unclear or irreversible one after a question. The result of a note is stored in the JSON (`ai_notes`, `worklog plan-result`) and shown under the item. Source: `scripts/wl/assets/plan.js`; `skills/plan-day/SKILL.md`, Notes for AI and Apply

## Out of scope

- The capacity rules, the time bar, the Home counter and the deadlines as signals: they stay, only their form changes.
- Dragging, clicking a card and a zone, the keyboard.
- What `apply` sets in Notion for the days, Done and the cards outside the days, and the Deep Work windows.
- The extras rejected earlier: drop preview, list of changes and undo, day timeline, keys, postponed count, usual pace.
- The palette and the typefaces of the shared style, and the Inbox and day plan pages ([D4](#d4)).
- The board component in the other repo.

## Decision log

<a name="d1"></a>
### D1: How are the zones of a day laid out?

Round 1 · from Q1 · topic: Look

**Chosen: A, Stacked** (recommended). Heavy above Light, as today. Cards have the full width of the day.

Why: Recommendation accepted: the layout of a day stays. In both variants the page is flat: a title with the range of dates, days as columns without frames, the card as the only box, two lines of options under the board without questions and hints.

<details>
<summary>Not chosen (1)</summary>

- **B, Side by side.** As on the old board. A day is shorter, but the cards are half as wide and titles wrap to 2-3 lines.

</details>

<a name="d2"></a>
### D2: What does a card show besides the title, the estimate, the priority, the due date and the word Home?

Round 1 · from Q2 · topic: Look

**Chosen: A, PR and deep** (recommended). You filter by them (PR), and they put a card into the Heavy zone (deep).

Why: Recommendation accepted: only PR and deep are added. The estimate, the priority and the due date always stay, because the time bar counts estimates and the other two decide the order. Work is the default, so only a Home card is marked. Project and Status leave the card.

<details>
<summary>Not chosen (2)</summary>

- **B, Project.** The project name from Notion. Useful with many projects at once, otherwise it makes the line longer.
- **C, Status.** Today / In progress: says why the card stands on the first day.

</details>

<a name="d3"></a>
### D3: Where does 🍅 stay?

Round 1 · from Q3 · topic: Look

**Chosen: A, Once, at the time of the day** (recommended). `7.5 of 13 🍅` in the day header. A card has the bare number to the right of its title.

Why: Recommendation accepted: 🍅 is the unit of the estimate in Notion (`2 x 🍅`), so it stays, once per day. The other symbols (📅, 📁, ★, ↗) go in every variant: a due date is `due 16 Dec`, the link to Notion is a word.

<details>
<summary>Not chosen (2)</summary>

- **B, At every estimate.** As in Notion. The same sign is then a dozen times on the page.
- **C, Nowhere.** `7.5 of 13 pomodoros` in the day header, bare numbers on the cards.

</details>

<a name="d4"></a>
### D4: Palette and typefaces?

Round 1 · from Q10 · topic: Look

**Chosen: A, The shared style stays** (recommended). The background and the serif title as on the Inbox and day plan pages. Only the tells go: the mono typeface, uppercase labels, light gray text.

Why: Recommendation accepted: a cream background, a serif headline and editorial labels are, according to impeccable.style, the look of pages designed by Claude, but the board has them from the shared style of the Inbox page, the day plan page and html-spec, and the catalog advises keeping a cream palette when it belongs to the product. The board stays consistent with the other two pages.

<details>
<summary>Not chosen (2)</summary>

- **B, Neutral for the board only.** A white background and one sans-serif typeface. The board then looks different from the Inbox and the day plan.
- **C, Neutral for all three pages.** Consistent, but it also changes the Inbox and day plan pages, which are out of scope today.

</details>

<a name="d5"></a>
### D5: What do the filters act on?

Round 1 · from Q4 · topic: Filters

**Chosen: A, The whole board, cards that do not match are dimmed** (recommended). The layout and the counters do not change, and it shows at once where e.g. all PRs stand. A dimmed card can still be dragged.

Why: Recommendation accepted: the filter bar is at the backlog at the top and acts on every card of the board. In the plan from real use every card started on a day, so a filter on the backlog alone would have done nothing.

<details>
<summary>Not chosen (2)</summary>

- **B, The whole board, cards that do not match are hidden.** Cleaner, but days look empty while the counters and the bar still count the hidden cards.
- **C, The backlog only.** As on the old board. When cards start on the days, the filter has nothing to filter.

</details>

<a name="d6"></a>
### D6: What form do the filters have?

Round 1 · from Q5 · topic: Filters

**Chosen: B, Dropdown lists, as on the old board.** A search field and four lists: category, priority, PR, weight. One value per list, two clicks per filter.

Why: The form of the old board chosen instead of the recommended toggle buttons: a search field and four lists with one value each. The mockup shows the buttons; the page gets the lists, which dim the cards as decided in [D5](#d5).

<details>
<summary>Not chosen (1)</summary>

- **A, Toggle buttons** (recommended). PR, P1, P2, P3, P4, Work, Home, Heavy, Light and a search field. One click per filter, several at once (P1 and P2 together).

</details>

<a name="d7"></a>
### D7: Which cards start in Done?

Round 1 · from Q6 · topic: Done

**Chosen: A, PR merged or closed** (recommended). Every card whose URL field is a PR. `worklog inbox prs` gives the state, the same as in the Inbox.

**Chosen: B, Jira ticket in status Done** (recommended). Deep focus cards (the URL is a ticket). One Jira query for all such cards.

**Chosen: C, A review I have already given.** A card about reviewing someone else's PR when my review is newer than the last ask to me: the same rule by which the Inbox trashes an entry. Risk: the author fixed things and waits for another review.

**Chosen: D, A Slack thread or an email I have answered.** Needs reading the thread for every such card, and an answer does not always close the matter.

Why: All four signals chosen, also the two that were not recommended. The skill checks them before it builds the page, and a card in Done gets its reason, e.g. `PR merged`. The last two can be wrong; [D8](#d8) keeps that cheap, because the card can be dragged back before anything changes in Notion.

<a name="d8"></a>
### D8: How does a resolved card get to Done?

Round 1 · from Q7 · topic: Done

**Chosen: A, On the board, with the reason** (recommended). The card starts in Done with the reason next to it and can be dragged back. Notion changes only with the pasted prompt, as for every card in Done.

Why: Recommendation accepted: the board only proposes. The rule that Notion changes come from the pasted prompt stays without a new exception.

<details>
<summary>Not chosen (1)</summary>

- **B, Before the board, without asking.** The skill sets Status Done in Notion, the card is not on the board, and the answer lists what it closed. Fewer cards on the page, but it is a change in Notion without consent, a new exception to the rule.

</details>

<a name="d9"></a>
### D9: What may a note on a card change?

Round 1 · from Q8 · topic: Notes

**Chosen: A, That card in Notion, like a note on the day plan** (recommended). Any field and the status of the card, the body is only appended. A clear note is carried out right away with the prompt, an unclear or irreversible one after a question.

Why: Recommendation accepted: a card note follows the rules of the notes on the day plan page, so it reaches further than the note for the whole plan does today.

<details>
<summary>Not chosen (1)</summary>

- **B, Only Status and Reminder of that card.** Like today's note of the board. A note such as "change the estimate to 2" would not be carried out.

</details>

<a name="d10"></a>
### D10: Does the note for the whole plan stay?

Round 1 · from Q9 · topic: Notes

**Chosen: A, Yes** (recommended). One field under the board for things that are not about one card, e.g. "keep Thursday afternoon free".

Why: Recommendation accepted: the board has both, a note on every card and one note for the whole plan.

<details>
<summary>Not chosen (1)</summary>

- **B, No, only notes on cards.** One field fewer under the board.

</details>

<a name="d11"></a>
### D11: Is the place outside the days called Backlog in the data too?

After implementation · 2026-12-14 · topic: Backlog

**Choice:** Yes. A card line has `"at": "backlog"`, the rule line is `{"backlog": "clear"}`, the plan JSON stores `backlog`, and `worklog plan-3-days-apply` returns `backlog` and `backlog_rule`. The page format is 2. The old name `later` has no alias: a card line with it is reported in `unknown`.

Why: One name for one thing on the page, in the prompt and in the skill. A plan lives for three days and the page is rendered again on every run, so an alias would only keep the old name in the code.

<a name="d12"></a>
### D12: How does a resolved card reach the page, and what happens when the user takes it out of Done?

After implementation · 2026-12-14 · topic: Done

**Choice:** The skill sets `resolved` on the card in the plan JSON, with the reason as text: `PR merged`, `PR closed`, `already reviewed`, `Jira ticket Done`, `answered on Slack` or `answered by email`. The renderer starts such a card in Done, before the rules for Status and Reminder, and the card shows the reason in its line. A card taken out of Done is planned like any other, and after `apply` the page keeps it where the user put it, still with the reason.

Why: [D8](#d8) wants the card in Done with its reason and movable. One text field carries both the fact and the reason, and the place stored by `apply` already wins over the start place, so no second rule was needed.

<a name="d13"></a>
### D13: What exactly do the four checks of [D7](#d7) test?

After implementation · 2026-12-14 · topic: Done

**Choice:** Only the URL property of a card is checked; a card without one is never resolved. Pull request: `worklog inbox prs` returns `PR merged` or `PR closed`, own PRs too. Review: it returns `already reviewed by you` and the Slack search for direct asks finds none newer than the review; when that search fails, no card is resolved this way. Jira: every card whose URL is a ticket, deep focus or not, in one query with `statusCategory = Done`. Slack: the user wrote in the thread after the message the card links to; a reaction alone does not count. Gmail: the newest message of the thread is the user's. A source that cannot be read resolves nothing and goes to `missing_sources`. A resolved deep focus card does not ask for a Deep Work window.

Why: The first three reuse what the Inbox already does. For Slack the card links to one message, so a later message by the user is the answer; a reaction can mean "I will look". A Gmail card links to the whole thread, so the only safe test is who wrote last. A wrong guess costs one drag ([D8](#d8)), a failed source must not move cards.

<a name="d14"></a>
### D14: How does a card note travel from the page to Notion and back?

After implementation · 2026-12-14 · topic: Notes

**Choice:** The note is the field `note` on the card's line of the prompt; the note for the whole plan keeps its own line. `worklog plan-3-days-apply` stores card notes in `notes` of the plan JSON with an id and returns the new ones. The same text pasted again for the same card is neither stored nor returned. The skill carries a note out after the Status and Reminder of the board, so a note that names a Status or a Reminder wins over the place of the card. It may change only its own card; a note that asks for more is skipped with the reason. The results go back through the new command `worklog plan-3-days-result`. A note does not move the card on the board.

Why: [D9](#d9) says what a note may change, not how it is passed. The flow copies the day plan (`plan-apply` and `plan-result`), so a prompt pasted twice does nothing twice and the user sees what became of each note.

<a name="d15"></a>
### D15: How does the note look on a card?

After implementation · 2026-12-14 · topic: Notes

**Choice:** The card line has "add note" (or "edit note"). It opens a field on the card that closes when the focus leaves it or on Escape; the card cannot be dragged while the field is open. A written note stays on the card as `Note: …` and is kept in the browser until the prompt is pasted. After `apply` the card shows `Sent: …` with the result. The bottom bar counts the notes still to send. "Reset" puts the cards, the Backlog rule and the Deep Work windows back and keeps the notes.

Why: A field on every card all the time would be a second box in each card. Text cannot be selected inside a draggable element, so dragging pauses while the user writes. Reset is about where the cards stand; losing written notes with it would be a surprise.

<a name="d16"></a>
### D16: How does a day show that it is over its capacity without the pill and the coloured edge?

After implementation · 2026-12-14 · topic: Look

**Choice:** Each zone shows its count against the limit, e.g. `4 of 3`. The Light count is amber at one card over and red at two or more; the Heavy count is red at a third card. The time of the day and the part of the bar over the free time are red, and so is the Home count above two.

Why: The Context says that anything over a limit is red text, but the two levels of the Light zone are a capacity rule, and those are out of scope. So the first level keeps its own colour, as text: amber `#8A5A00`, which has a contrast above 4.5:1 on the page background.

<a name="d17"></a>
### D17: What is the order and the form of the line on a card?

After implementation · 2026-12-14 · topic: Look

**Choice:** Priority (only P1 is red), `Home`, `deep`, `PR`, the due date with the day of the week (`due Wed 16 Dec`, red with `late` or `not planned`), then in bold the reason the card is singled out and the reason it is resolved. A singled-out card also has a darker border instead of the ★. The estimate has `~` when it is assumed. After the text come "add note" and the word "Notion" as the link.

Why: [D2](#d2) and [D3](#d3) name the content, not the order. The days are named by the day of the week, so a due date with it can be matched to a column without counting; the example in [D3](#d3) had the date alone.

<a name="d18"></a>
### D18: Where does the text go that had its own boxes: the title, the state of the plan, the Deep Work notes, the summary?

After implementation · 2026-12-14 · topic: Look

**Choice:** The heading and the tab title are `3-day plan, Tue 15 to Thu 17 Dec`, with the month of the first day only when it differs. One line under the heading holds "Applied" with the time and the missing sources. Under the board there are two lines of options (the cards left in the Backlog, the Deep Work block) and the field for the note about the whole plan; the note of a Deep Work window is its tooltip and the note about the calendar is one line. The bottom bar says only what the prompt carries: the number of moved cards and of card notes.

Why: The Context asks for no question headings, no hints next to options and every number in one place. The counts per day were already in the days, so the bottom bar repeated them.

<a name="d19"></a>
### D19: What else do the filters show, and are they kept?

After implementation · 2026-12-14 · topic: Filters

**Choice:** While a filter is set, the bar says how many cards match (`4 of 19 match`) and has a "Clear" button; without a filter both are absent. The filters are not saved: a reload shows every card.

Why: Dimmed cards are spread over the whole board ([D5](#d5)), so the count tells whether the filter found anything. A filter is a way to look at the board, not a part of the plan, so it does not go into the browser storage or the prompt.
