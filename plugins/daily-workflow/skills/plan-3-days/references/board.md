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
     "category": ["Work"], "estimate": "None", "priority": "P1", "deep": true, "project": "Orders API",
     "status": "Next Actions", "reminder": "2026-12-15", "due": "2026-12-16", "pr": false, "highlight": ""}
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
- `next_day`: the next working day after the plan, offered for the cards left in Later. Without it the page does
  not offer that rule.
- `cards[].id` is the Notion page id, `url` the Notion page. `category`: `["Work"]`, `["Home"]` or both (both
  counts as Work). `estimate`: the Notion value (`"2 x 🍅"`, `"None"`). `priority`: `P1`–`P4` or empty.
- `cards[].deep`: a deep focus card (`gtd-rules.md`). It is heavy whatever its estimate; without an estimate it
  counts as one block of `[deep_work].target_minutes` on the time bar, shown as `~4 🍅`.
- `cards[].status` and `reminder`: what the card has in Notion. `apply` compares them with where the card stands
  and then overwrites them with what it asked for. `due`: the Due Date; `pr`: the card is about a pull request;
  `highlight`: the reason the user wanted the card singled out (★ on the page).
- Where a card starts: the first day for Status Today and In progress, the day of its Reminder when that is one of
  the days, otherwise Later. Heavy zone for a deep focus card or an estimate of 2 x 🍅 or more, otherwise Light.
- `deep_work`: leave it out when there is nothing to ask. `windows[].id` is any short id; `recommended` windows are
  ticked on the page. `note` on a window is shown after it, `deep_work.note` under the question.
- Written by `worklog plan-3-days-apply`: `placed` (`{"<id>": {"at": "2026-12-15" | "later" | "done", "zone":
  "heavy" | "light"}}`, which then wins over the start place), `later` (`clear`, `next_day` or `keep`),
  `deep_work.chosen` (window ids), `note` (the note for AI) and `applied_at`.

## The page

- Every day is a column with a Heavy and a Light zone. The pill says `fits` or how many cards are over (`1 heavy +
  2 light over`); the border is green, orange (one light card over) or red.
- The time bar above the zones: one segment per Work card (dark for the Heavy zone), the tick is the free time, a
  segment that starts after it is hatched red. Under it: the planned 🍅 and what is left or over.
- `Home 1/2 light`: the Home cards of the day and their 🍅; red above two. They are not on the time bar.
- `📅 2 due this day`: the cards due that day, and how many of them are not planned in time. A card planned after
  its Due Date has a red `late` mark; a card left in Later that is due by the day after the plan `not planned`.
- Later (with filters: title, category, priority, PRs, weight) and Done / not relevant are under the days.
- A card is dragged, or clicked (Enter) and then a zone is clicked. The moves, the answers and the note stay in
  the browser until "Copy prompt" at the bottom is pasted into the session. "Reset" puts every card back.
- Two questions under the board: what happens to the cards left in Later (no Reminder and Next Actions, the
  default; a Reminder on `next_day`; no change) and which Deep Work windows to use (several can be ticked; none
  means no block). Then a field for a note for AI.

## Prompt lines

```
/daily-workflow:plan-3-days apply plan-3-days/2026-12-15.json
{"id": "<page id>", "title": "…", "at": "2026-12-15", "zone": "heavy"}
{"id": "<page id>", "title": "…", "at": "later"}
{"id": "<page id>", "title": "…", "at": "done"}
{"later": "clear"}
{"deep_work": ["w1"]}
{"note": "keep Thursday afternoon free"}
```

One line for every card of the board. `deep_work` is there only when the page asked; an empty list means no block.
`note` only when the user wrote one that the JSON does not store yet.
