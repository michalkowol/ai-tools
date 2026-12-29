---
created: 2026-12-29
updated: 2026-12-29
status: implemented
format: 2
---

# daily-workflow: a Later group and selecting many cards on the 3-day board

Cards put off beyond the next 3 days get their own group, so only the cards not processed yet stay in the Backlog. Many cards can be selected and moved at once, and a new card can be added during the planning.

## Context

Planning means going through all cards of the Backlog. A card that is not done and does not fit in the next 3 days has no place of its own today: it stays in the Backlog on top, looks like one not processed yet and is read several times.

Cards are moved one by one, also when several go to the same place. During the planning things also come to mind that are not on the board yet.

Assumed without a question: a card in Later with a close deadline has the same red mark “not planned” as in the Backlog, and the filters dim the cards in Later too. Dragging one of the selected cards moves all of them. Esc and a click on an empty place clear the selection.

## Facts

### The board today

- A card stands on one of the days, in the Backlog or in Done. There are no other places. Source: `plugins/daily-workflow/scripts/wl/assets/plan3-logic.js`, `places`; `plugins/daily-workflow/scripts/wl/plan3.py`, `apply_lines`
- A card without a Reminder on one of the three days and without the status Today or In progress starts in the Backlog. Source: `plugins/daily-workflow/skills/plan-3-days/SKILL.md`, Board 8
- One card can be selected. A click on a zone moves it there, and dragging works for one card. Source: `plugins/daily-workflow/scripts/wl/assets/plan3-components.js`, `select`, `target`, `move`
- A click on a card that lies in a zone selects that card, it does not move the previous one. To move it, an empty place of the zone has to be hit. Source: `plugins/daily-workflow/scripts/wl/assets/plan3-components.js`, `cardNode`
- The filters dim the cards that do not match on the whole board and show the number of matching ones. Source: `plugins/daily-workflow/scripts/wl/assets/plan3-components.js`, `applyFilters`
- The bar at the bottom is fixed to the window. It has the summary of the changes, Reset and Copy prompt. Source: `plugins/daily-workflow/scripts/wl/assets/plan3.css`, `.bottom`
- A card belongs to Heavy from 2 🍅 or when it is deep focus. Source: `plugins/daily-workflow/scripts/wl/assets/plan3-logic.js`, `kind`
- “Add card” next to the name of the Backlog opens a form: title, estimate, category, priority. The card stands in the Backlog, and the prompt creates it in Notion. Source: [2026-12-16-plan-3-days-add-cards.md](2026-12-16-plan-3-days-add-cards.md), D1, D2 and D6; installed version 0.17.0
- A button in every place of the board was rejected then as several more buttons on a flat page. Source: [2026-12-16-plan-3-days-add-cards.md](2026-12-16-plan-3-days-add-cards.md), D1
- The skill carries out the note on a card after setting the Status and the Reminder, so it wins over the place of the card. Source: `plugins/daily-workflow/skills/plan-3-days/SKILL.md`, Notes on cards

### Notion

- The rule for the Backlog is `clear` (the default), `next_day` or `keep`. An In progress card in the Backlog does not change under any of them. Source: `plugins/daily-workflow/scripts/wl/plan3.py`, `_target`
- The board takes cards with a Reminder or a Due Date up to today + 6 days, and cards with the status Today, Today candidates or In progress. Source: `plugins/daily-workflow/skills/plan-3-days/SKILL.md`, Board 2
- Only the cards of the current plan have a Reminder. Source: `plugins/daily-workflow/skills/plan-day/references/gtd-rules.md`, Reminder horizon
- Every plan is a separate file named after its first day and remembers in `placed` where the cards stood. Source: `plugins/daily-workflow/scripts/wl/plan3.py`, `apply_lines`; `plugins/daily-workflow/skills/plan-3-days/SKILL.md`, Board 8

### Mockup

- The mockups use the real code and style of the board with made-up cards. Selecting and moving were checked in Chromium in every variant. The HTML files were deleted after the implementation; their screenshots are in the options below. Source: `.agents/docs/specs/assets/images/2026-12-29-plan-3-days-later-and-multi-select-*.png`

## Out of scope

- The Inbox and the day plan pages.
- Which cards get on the board.
- A shared note for AI for many selected cards.

## Decision log

<a name="d1"></a>
### D1: Where does the new group stand and what does it look like?

Round 1 · from Q1 · topic: Later group

**Chosen: C, A fourth column next to the days.** Closest to the Backlog, so the drag is the shortest. The day columns are narrower, and the group does not stand above Done but next to the days. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-later-c.png" width="580" alt="Variant C: Later as the fourth column">

Why: The group stands close to the Backlog, so a card has a short way to go. Narrower day columns are the accepted cost.

<details>
<summary>Not chosen (3)</summary>

- **A, A separate section above Done** (recommended). Looks like the Backlog and Done: full width, full cards. Exactly the place from the request. With many cards Done moves further down. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-later-a.png" width="580" alt="Variant A: the Later section above Done">
- **B, Next to Done, half and half.** Two columns under the days, both visible at once. A shorter page, but only two cards in a row per group. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-later-b.png" width="580" alt="Variant B: Later next to Done">
- **D, A compact strip above Done.** Cards with only the title and the estimate, because they are already processed. The least space, but the priority, the deadline and the note are not visible. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-later-d.png" width="580" alt="Variant D: a compact Later strip above Done">

</details>

<a name="d2"></a>
### D2: What is this group called?

Round 1 · from Q2 · topic: Later group

**Chosen: A, Later** (recommended). Short, fits on a button.

Why: A short name fits in the heading of the narrower column.

<details>
<summary>Not chosen (2)</summary>

- **B, Not in these 3 days.** Says exactly what it means, but is long on a button and in the bar.
- **C, Next Actions.** The name of the status the card gets in Notion. The cards of the second and the third day have this status too, so it can mislead.

</details>

<a name="d3"></a>
### D3: How is a single card quickly put off from the Backlog?

Round 1 · from Q3 · topic: Later group

**Chosen: B, No shortcut on the card.** You select the card and choose the place, the same way as for many cards. Fewer words on the card, one click more.

Why: Later stands next to the days, so a drag is enough. The card gets no new words.

<details>
<summary>Not chosen (1)</summary>

- **A, The word “later” on the card** (recommended). Appears on hover, next to “add note”. One click and the card leaves the Backlog. It is in the mockup.

</details>

<a name="d4"></a>
### D4: How are many cards selected?

Round 1 · from Q4 · topic: Selecting

**Chosen: D, Drawing a box with the mouse.** Fast for cards next to each other, weak for scattered ones. It starts only in an empty place, and a tight grid has little of it. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-select-d.png" width="580" alt="Variant D: a box around cards">

Why: A box takes several neighbouring cards in one move. What a click does and where the box starts is settled in [D14](#d14) and [D15](#d15).

<details>
<summary>Not chosen (3)</summary>

- **A, Every click adds a card** (recommended). A click selects, a second click deselects, Esc clears. Nothing new on the page and no keyboard needed. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-select-a.png" width="580" alt="Variant A: three cards selected by clicking">
- **B, Cmd/Ctrl and Shift.** As in Finder: Cmd adds, Shift takes a range, a plain click leaves one. Familiar, but the page does not show it. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-select-b.png" width="580" alt="Variant B: a range with Shift and one card with Cmd">
- **C, A checkbox on the card.** It is visible at once that many can be selected. Adds a mark to every card and a small target to hit. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-select-c.png" width="580" alt="Variant C: checkboxes on the cards">

</details>

<a name="d5"></a>
### D5: How are the selected cards moved?

Round 1 · from Q5 · topic: Selecting

**Chosen: C, Only dragging and a click on a zone.** The fewest new elements. Later and Done need scrolling, and in a full zone it is hard to hit an empty place. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-move-c.png" width="580" alt="Variant C: only the count of selected cards at the bottom">

> Note: Remove the click on a zone altogether (I only use drag)

Why: Cards are moved only by dragging. The click on a zone goes away, and with it moving a card with Enter on the keyboard, because it worked the same way.

<details>
<summary>Not chosen (3)</summary>

- **A, A bar at the bottom with keys 1-5** (recommended). The bar is always on the screen, so no scrolling is needed. Key 4 puts the selected cards into Later. The digits add a little text to the buttons. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-move-a.png" width="580" alt="Variant A: a bar with key numbers">
- **B, A menu at the last card.** Close to the mouse, but it covers the cards below, so it gets in the way of selecting more. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-move-b.png" width="580" alt="Variant B: a menu under the last clicked card">
- **D, A bar at the bottom without keys.** As A, but with the mouse only. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-move-d.png" width="580" alt="Variant D: a bar with buttons only">

</details>

<a name="d6"></a>
### D6: Into which zone go the cards moved to a day from the bar or the menu?

Round 1 · from Q6 · topic: Selecting · outcome: dropped

Why: The question was about the bar and the menu, which will not exist. A drop on a zone puts the cards into that zone.

<details>
<summary>Options (2)</summary>

- **A, Each by its estimate** (recommended). From 2 🍅 and deep focus to Heavy, the rest to Light. One button per day.
- **B, Separate Heavy and Light buttons.** Full control, but six day buttons instead of three.

</details>

<a name="d7"></a>
### D7: Do the filters get a “Select N in Backlog” button?

Round 1 · from Q7 · topic: Selecting

**Chosen: C, No.** Less on the page, you select cards by hand.

Why: The filters only dim cards. Cards are selected with the box.

<details>
<summary>Not chosen (2)</summary>

- **A, Yes, only cards from the Backlog** (recommended). Cards already planned stay in place. The button is visible only with a filter on. It is in the mockup.
- **B, Yes, cards from the whole board.** Also lets you move for example all PRs to another day, but it is easy to move something already arranged.

</details>

<a name="d8"></a>
### D8: What happens in Notion to a card in Later?

Round 1 · from Q8 · topic: Notion

**Chosen: B, The choice under the board applies to Later.** It stays possible to set the Reminder to the next day, but then these cards come back in the next plan.

> Note: The note for AI is the most important

Why: The three options under the board stay and now apply to the cards in Later. What the note means is settled in [D13](#d13).

<details>
<summary>Not chosen (1)</summary>

- **A, Next Actions without a Reminder** (recommended). The same as the default today. In line with the rule that only cards of the current plan have a Reminder.

</details>

<a name="d9"></a>
### D9: What about cards that are still left in the Backlog?

Round 1 · from Q9 · topic: Notion

**Chosen: A, Nothing changes in them** (recommended). The bar at the bottom shows how many are left. The cards keep their Status and Reminder, so they come back in the next plan. A new card added on the page is created as Next Actions without a Reminder.

Why: The Backlog means “not processed yet”, so the prompt does not touch the cards left in it.

<details>
<summary>Not chosen (2)</summary>

- **B, The same as Later.** You do not have to process everything, but an overlooked card silently loses its Reminder.
- **C, The choice under the board, as today.** Three options stay to choose from. The most control and the most on the page.

</details>

<a name="d10"></a>
### D10: What about an In progress card moved to Later?

Round 1 · from Q10 · topic: Notion

**Chosen: A, Next Actions without a Reminder** (recommended). You put it off on purpose, so it is no longer in progress and leaves today's day plan.

Why: A card put off on purpose is no longer in progress. For In progress cards this decision comes before the choice under the board ([D8](#d8)).

<details>
<summary>Not chosen (1)</summary>

- **B, It stays In progress.** The status does not change, but the card comes back on the first day of the next plan.

</details>

<a name="d11"></a>
### D11: Where does a card from Later start in the next plan?

Round 1 · from Q11 · topic: Later group

**Chosen: B, Always in the Backlog.** Simpler and nothing gets hidden, but you judge the same card in every plan.

Why: Simpler: the previous plan is not read and no card hides in Later.

<details>
<summary>Not chosen (1)</summary>

- **A, In Later, until the deadline is close** (recommended). When the Due Date is at the latest the day after the plan, the card starts in the Backlog. The skill reads the previous plan from the disk for this.

</details>

<a name="d12"></a>
### D12: Where is a card added from, when something comes to mind during the planning?

Round 2 · from Q12 · topic: Adding a card

**Chosen: C, No change.** The current button at the Backlog is enough. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-r2-add-c.png" width="580" alt="Variant C: the form at the Backlog">

Why: “Add card” at the Backlog already covers the need.

<details>
<summary>Not chosen (2)</summary>

- **A, A button on the bottom bar** (recommended). The bar is always on the screen, and the form opens right above it. The card goes to the Backlog, as today. The button at the Backlog goes away. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-r2-add-a.png" width="580" alt="Variant A: the form above the bottom bar">
- **B, A button in every day and in Later.** The card is created right in place, in the zone of its estimate. Less dragging, but four more buttons. The button at the Backlog stays. In a narrow column the form is cramped. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-r2-add-b.png" width="580" alt="Variant B: the form in the column of a day">

</details>

<a name="d13"></a>
### D13: What does it mean that the note for AI is the most important?

Round 2 · from Q13 · topic: Notion

**Chosen: A, The note on a card wins over the choice** (recommended). For example “Reminder on Monday” on a card in Later works, even when clearing the Reminders was chosen under the board. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-r2-note-a.png" width="580" alt="Variant A: a note on a card in Later">

Why: The note says what to do with this one card, so it is more precise than a choice for the whole group. It also wins over [D10](#d10).

<details>
<summary>Not chosen (2)</summary>

- **B, As A, and “add note” is always visible in Later.** Today these words appear only on hover. In Later they would be visible at once, because the note is needed there the most. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-r2-note-b.png" width="580" alt="Variant B: add note visible on the cards in Later">
- **C, It is about the note for the whole plan.** The field “Note for AI about the whole plan” stands first under the board and wins over the choice for Later. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-r2-note-c.png" width="580" alt="Variant C: the note for the plan above the choice">

</details>

<a name="d14"></a>
### D14: What does a click on a card do?

Round 2 · from Q14 · topic: Selecting

**Chosen: A, A click does nothing, Cmd/Ctrl+click adds or removes** (recommended). An accidental click changes nothing, and a card from another place can be added to the box.

Why: Without the click on a zone, selecting one card with a plain click has no use. Cmd/Ctrl+click reaches the scattered cards the box cannot take.

<details>
<summary>Not chosen (2)</summary>

- **B, A plain click adds or removes.** No keyboard, but an accidental click changes the selection.
- **C, Nothing, only the box selects.** The simplest. You move scattered cards in turns.

</details>

<a name="d15"></a>
### D15: Where can the box be started?

Round 2 · from Q15 · topic: Selecting

**Chosen: A, From every empty place** (recommended). The margins of the page, the headings and the gaps between cards. The gaps in the Backlog grow from 6 to 12 px, so they are easier to hit. At some window widths one card fewer fits in a row because of that. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-r2-start-a.png" width="580" alt="Variant A: a box started in a gap">

Why: No key to remember; one card fewer in a row is the accepted cost.

<details>
<summary>Not chosen (1)</summary>

- **B, Also from a card, with the Shift key.** The box can be started anywhere, and the gaps stay small. The key has to be remembered. <img src="assets/images/2026-12-29-plan-3-days-later-and-multi-select-r2-start-b.png" width="580" alt="Variant B: a box started on a card">

</details>

<a name="d16"></a>
### D16: How does the rule for Later travel from the page to Notion?

After implementation · 2026-12-29 · topic: Notion

**Choice:** The prompt has the line `{"later": "clear"}` instead of `{"backlog": …}`, a card line can have `"at": "later"`, the plan JSON stores the rule in `later`, and `worklog plan-3-days-apply` returns `later` and `later_rule`. The page format is 3. The old `backlog` line of a page made before is ignored, and the cards in its Backlog do not change.

Why: The rule is no longer about the Backlog ([D8](#d8), [D9](#d9)), so the old name would mislead.

<a name="d17"></a>
### D17: What happens when the same prompt is pasted again for an In progress card in Later?

After implementation · 2026-12-29 · topic: Notion

**Choice:** Nothing changes. The plan JSON marks the card with `put_off`, until it is planned for another place.

Why: After the first prompt the card is a Next Actions card, so without the mark a second one would give it the Reminder of the rule `next_day`, against [D10](#d10).

<a name="d18"></a>
### D18: What does a card added on the page get when it is put into Later?

After implementation · 2026-12-29 · topic: Notion

**Choice:** Next Actions, with a Reminder only under the rule `next_day`. Under “leave as they are” it has no Reminder.

Why: It has no earlier Status or Reminder to keep, the same as a new card left in the Backlog ([D9](#d9)).

<a name="d19"></a>
### D19: How does the box work in detail?

After implementation · 2026-12-29 · topic: Selecting

**Choice:** It selects every card it touches, in every place of the board, also the dimmed ones. A new box replaces the selection. Dragging a card that is not selected moves only that card, and every move clears the selection. Cards dropped on a zone all go into that zone.

Why: No decision covered it. Cards from another place are added with Cmd/Ctrl+click ([D14](#d14)).

<a name="d20"></a>
### D20: What does the bottom bar show?

After implementation · 2026-12-29 · topic: Selecting

**Choice:** “3 selected” while cards are selected, without a “clear” link; otherwise “8 left in Backlog” first, then the new and moved cards and the notes.

Why: Esc and a click on an empty place already clear the selection. The number of cards left in the Backlog comes from [D9](#d9).

<a name="d21"></a>
### D21: How do the columns fit next to each other?

After implementation · 2026-12-29 · topic: Later group

**Choice:** The space between the columns is 24 px instead of 32. Later has the heading of a day, no zones and no limit, and is as high as the highest day. Only the Backlog has the wider gaps of 12 px between cards.

Why: Four columns need the width ([D1](#d1)), and a high column is an easy target for a drag. [D15](#d15) names the gaps of the Backlog only.
