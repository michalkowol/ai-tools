# 3-day plan JSON (`plan-3-days/YYYY-MM-DD.json`, named after the first day)

The JSON is the source of truth. `worklog render-plan-3-days <file>` renders the board page next to it (declarative
markup for the components in `plan-3-days/assets/`, copied from the plugin on every render) and prints the
`open ~/.ai/worklog/plan-3-days/….html` command for the host. All text is plain text: the renderer escapes it and
keeps only `http(s)` links.

```json
{
  "v": 1,
  "date": "2026-12-14",
  "generated_at": "2026-12-14T18:40:00+01:00",
  "days": [
    {"date": "2026-12-15",
     "meetings": [{"start": "09:10", "end": "09:30", "title": "Daily"},
                  {"start": "10:30", "end": "14:30", "title": "Deep Work", "deep_work": true}],
     "note": "office day"},
    {"date": "2026-12-16", "meetings": [{"start": "09:30", "end": "10:30", "title": "Retro"}]},
    {"date": "2026-12-17", "meetings": []}
  ],
  "next_day": "2026-12-18",
  "cards": [
    {"id": "notion-page-id", "url": "https://www.notion.so/…", "title": "PROJ-1234 Cursor pagination for the orders API",
     "category": ["Work"], "estimate": "None", "priority": "P1", "deep": true,
     "status": "Next Actions", "reminder": "2026-12-15", "due": "2026-12-16", "pr": false, "highlight": "",
     "resolved": ""},
    {"id": "notion-page-id-2", "url": "https://www.notion.so/…", "title": "Review org/shop#412",
     "category": ["Work"], "estimate": "0.5 x 🍅", "priority": "P2",
     "status": "Today", "reminder": "2026-12-15", "pr": true, "resolved": "PR merged"}
  ],
  "deep_work": {
    "note": "A block already stands on Tue 15 Dec 10:30–14:30; a window chosen on that day moves it.",
    "windows": [{"id": "w1", "date": "2026-12-16", "start": "10:30", "end": "13:00", "recommended": true,
                 "note": "the longest morning window before the deadline"}]
  },
  "missing_sources": [{"source": "Google Calendar", "reason": "connector not signed in"}]
}
```

## Field notes

- `date`: the day the plan was made. `generated_at`: when; the page forgets the moves kept in the browser when it
  changes, so a plan made again starts from Notion.
- `days`: the days of the plan in order, usually three. `meetings` have `start` and `end` as `HH:MM`; the page lists
  them under the day. `deep_work: true` marks an event that carries `[deep_work].event_marker`: it is time to work,
  so it is not taken off the free time. `note` is free text after the meetings.
- Free time of a day: `[workday].start` to `[workday].end` minus the meetings, as 🍅 of 30 minutes. `free_minutes`
  on a day replaces the computed value (0 for a Saturday or a day with no work time).
- `next_day`: the next working day after the plan, offered for the cards in Later. Without it the page
  does not offer that rule.
- `cards[].id` is the Notion page id, `url` the Notion page. `category`: `["Work"]`, `["Home"]` or both (both
  counts as Work). `estimate`: the Notion value (`"2 x 🍅"`, `"None"`). `priority`: `P1`–`P4` or empty.
- `cards[].deep`: a deep focus card (`gtd-rules.md`). It is heavy whatever its estimate; without an estimate it
  counts as one block of `[deep_work].target_minutes` in the time of its day, shown as `~4` on the card.
- `cards[].status` and `reminder`: what the card has in Notion. `apply` compares them with where the card stands
  and then overwrites them with what it asked for. The page does not show them. `due`: the Due Date; `pr`: the
  card is about a pull request; `highlight`: the reason the user wanted the card singled out (a darker border and
  the reason on the card).
- `cards[].resolved`: why the card is already dealt with (`PR merged`, `PR closed`, `already reviewed`,
  `Jira ticket Done`, `answered on Slack`, `answered by email`; "Resolved cards" in `SKILL.md`). Leave it out or
  empty for every other card. The card starts in Done and shows the reason.
- Where a card starts: Done when it is resolved, the first day for Status Today and In progress, the day of its
  Reminder when that is one of the days, otherwise the Backlog; never Later. Heavy zone for a deep focus card or an estimate of
  2 x 🍅 or more, otherwise Light.
- `deep_work`: leave it out when there is nothing to ask. `windows[].id` is any short id; `recommended` windows are
  ticked on the page. `note` on a window is shown after it, `deep_work.note` under the question.
- Written by `worklog plan-3-days-apply`: `placed` (`{"<id>": {"at": "2026-12-15" | "backlog" | "later" | "done", "zone":
  "heavy" | "light"}}`, which then wins over the start place), `later` (the rule: `clear`, `next_day` or `keep`),
  `deep_work.chosen` (window ids), `note` (the note for AI about the whole plan), `applied_at` and `notes`: the
  notes on cards, `{"id": 1, "card": "<id>", "text": "…", "result": "", "at": "…"}`, oldest first.
  `worklog plan-3-days-result` fills in `result` (`applied: …`, `skipped: …` or `failed: …`). Never write `notes`
  by hand. `put_off` on a card marks one that was In progress when it was put into Later.
- Cards added on the page: `worklog plan-3-days-apply` keeps the ones that are not in Notion yet in `new_cards`
  (`{"new": "new-…", "title": "…", "category": ["Work"], "estimate": "None", "priority": "", "at": "backlog",
  "zone": "light", "status": "Next Actions", "reminder": "", "result": ""}`). `worklog plan-3-days-result` moves a
  created card into `cards` with its Notion `id` and `url`, the title it got and `new` (the id the page gave it),
  and stores `result` (`failed: …`) on one that could not be created. Never write `new_cards` by hand.

## The page

The page is flat: the card is the only box, the days are columns without one, and a number stands in one place.

- On top the Backlog: the cards not processed yet, with the filters next to its name (search in the title, and
  lists for the category, the priority, PRs and the weight). A filter acts on every card of the board: the cards
  that do not match are dimmed where they stand and can still be moved. While a filter is set, the page says how
  many cards match and offers "Clear".
- Under it one column per day. Next to the name of the day its time, once and with the unit: `7.5 of 13 🍅` is
  the estimates of the Work cards against the free time between the meetings. The bar under it shows the same;
  the part over the free time is red, and so is the text. Then one line with `Home 1 of 2` (the Home cards, red
  above two; they are not in the time of the day) and `2 due, 1 not in time` (the cards due that day), and the
  meetings.
- A day has a Heavy and a Light zone, each with its count against the limit (`2 of 2`, `4 of 3`). The Light count
  is amber at one card over and red at two or more; the Heavy count is red at a third card.
- A card: the title with the estimate as a bare number (`~4` when it is assumed), and one line of text: the
  priority (P1 is red), `Home`, `deep`, `PR`, the due date (`due Wed 16 Dec`, red with `late` when the card is
  planned after it and with `not planned` when it stands in the Backlog or in Later although it is due by the day after the
  plan), the reason it is singled out and the reason it is resolved. Then "add note" and the link to Notion. The
  project and the Status are not shown.
- A note for AI on a card: "add note" opens a field on the card; the note stays on it as `Note: …` until the
  prompt is pasted. After `apply` it is shown as `Sent: …` with its result.
- "Add card" next to the name of the Backlog opens a form: the title, and lists for the estimate (no estimate by
  default), the category (Work) and the priority (none). "Add" puts the card into the Backlog and leaves the form
  open for the next one; Escape or "Close" closes it. Such a card shows `new`, counts like any other card (the time
  of its day, the zone, the Home counter, the filters) and has "edit" and "delete" until `apply` creates it in
  Notion. After that the page shows the card from Notion, with the title it got and its link. A card that could
  not be created stays, with `not created: …`.
- Later is the last column, next to the days: the cards that are not done and not for these days. It has no zones and
  no limit.
- Done is under the days. A resolved card starts there with its reason and can be moved out like any other.
- A card is moved only by dragging it to a zone, the Backlog, Later or Done. Several cards go at once: a box drawn
  with the mouse from any empty place selects the cards it touches (a new box replaces the selection), Cmd/Ctrl+click
  adds or removes one card, and dragging a selected card moves them all, into the zone they are dropped on. A plain
  click on a card does nothing; Esc or a click on an empty place clears the selection. The bottom bar shows how many
  cards are selected, otherwise how many are left in the Backlog and what the prompt carries. The moves, the cards
  added on the page, the notes and the answers stay in the browser until "Copy prompt" at the bottom is pasted into
  the session. "Reset" puts every card back where the page had it (a card added on the page into the Backlog) and
  keeps the notes and the added cards.
- Under the board: what happens to the cards in Later (no Reminder and Next Actions, the default; a Reminder on
  `next_day`; no change; an In progress card always becomes Next Actions without a Reminder), which Deep Work windows to use (several can be ticked; none means no
  block), and a field for a note for AI about the whole plan.

## Prompt lines

```
/daily-workflow:plan-3-days apply plan-3-days/2026-12-15.json
{"id": "<page id>", "title": "…", "at": "2026-12-15", "zone": "heavy"}
{"id": "<page id>", "title": "…", "at": "2026-12-16", "zone": "light", "note": "change the estimate to 2"}
{"id": "<page id>", "title": "…", "at": "backlog"}
{"id": "<page id>", "title": "…", "at": "later"}
{"id": "<page id>", "title": "…", "at": "done"}
{"new": "new-…", "title": "…", "estimate": "None", "category": "Work", "at": "2026-12-16", "zone": "light"}
{"new": "new-…", "title": "…", "estimate": "2 x 🍅", "category": "Home", "at": "backlog", "priority": "P2", "note": "…"}
{"later": "clear"}
{"deep_work": ["w1"]}
{"note": "keep Thursday afternoon free"}
```

One line for every card of the board; `note` on a card line is the note for AI about that card. A card added on
the page has `new` (the id the page gave it) instead of `id`, the `estimate` as the Notion value, the `category`
(`Work` or `Home`) and the `priority` when it has one. `deep_work` is
there only when the page asked; an empty list means no block. The last line is the note for the whole plan, only
when the user wrote one that the JSON does not store yet. A page of an older format sends the rule as
`{"backlog": …}`: it is ignored and the cards in its Backlog do not change, so make the plan again.
