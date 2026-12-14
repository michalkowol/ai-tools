# Plan JSON (`plans/YYYY-MM-DD.json`, home mode: `plans/YYYY-MM-DD-home.json`)

The plan JSON is the source of truth. `worklog render-plan <file>` renders the fixed HTML page
(light DOM web components), copies `base.css`, `plan.css` and `plan.js` into `plans/assets/`, re-renders every other
`plans/*.json` so old pages match the shared assets, and prints the `open ~/.ai/worklog/plans/….html` command for the
host. Every field is optional;
empty lists and empty sections are not rendered. All text is plain text: the renderer escapes it, and
only `http(s)` URLs become links. Write in English.

```json
{
  "v": 1,
  "date": "2026-11-23",
  "mode": "work",
  "stage": "morning",
  "generated_at": "2026-11-23T08:47:12+01:00",
  "headline": "Meetings bookend the day, the middle is yours.",
  "day_class": "normal",
  "timeline": [
    {"range": "9:00 – 11:00 AM", "note": "Daily at 9:10, then review the two waiting PRs."},
    {"range": "11 AM – 2 PM", "note": "Open stretch for PROJ-1234."},
    {"range": "2 PM onward", "note": "Architecture sync at 3, light tasks around it."}
  ],
  "priorities": [
    {"title": "PROJ-1234 event validation", "kind": "deep", "estimate": "", "url": "https://…",
     "why": "Sprint slot ends Wednesday, integration tests left (Worklog).",
     "source": {"label": "Jira", "url": "https://…"}}
  ],
  "outside_limit": [
    {"title": "Morning code review", "kind": "recurring", "note": "", "url": "https://…"}
  ],
  "deep_work": {"status": "proposed", "task": "PROJ-1234 event validation",
                "start": "11:00", "end": "13:00", "note": "Created after the daily.", "event_url": ""},
  "code_review": [
    {"title": "Batch processing for events", "repo": "org/shop", "number": 412, "url": "https://…",
     "author": "alice", "waiting": "26 h", "reason": "Direct request, author blocked on it, small diff."},
    {"title": "Renovate", "repo": "org/shop", "author": "renovate", "waiting": "20-60 h", "reason": "Bot PRs, block nobody.",
     "links": [{"label": "#420 TypeScript v7", "url": "https://…"},
               {"label": "#418 recharts v3", "url": "https://…", "note": "CI failing"}]}
  ],
  "my_prs": [
    {"title": "Retry policy", "url": "https://…", "state": "changes-requested", "note": "2 comments from Bob.",
     "progress": "waiting", "waiting_for": "Bob's second review"}
  ],
  "needs_attention": [
    {"title": "Answer Carol about the API contract", "text": "Asked in #team-proj yesterday at 16:40 whether …",
     "source": {"label": "in #team-proj", "url": "https://…"}}
  ],
  "resolved": [
    {"title": "Staging outage", "text": "Closed by Dave at 18:10, root cause DNS.", "source": {"label": "in #alerts", "url": "https://…"}}
  ],
  "meetings": [
    {"start": "09:10", "end": "09:25", "title": "Daily", "note": "", "agenda": []},
    {"start": "15:00", "end": "15:30", "title": "1:1 Alice", "note": "Agenda card", "agenda": ["Promotion plan"]}
  ],
  "tomorrow_prep": [{"title": "Agenda for the planning", "text": "You run it at 10:00 …", "source": {"label": "on your calendar", "url": ""}}],
  "follow_ups": [{"title": "Ping Erin about the contract", "text": "Waiting for since Thursday …", "source": {"label": "Notion", "url": "https://…"}}],
  "daily_update": {"yesterday": ["…", {"text": "Reviewed the import PRs", "links": [{"label": "#412", "url": "https://…"}, {"label": "#415", "url": "https://…"}]}],
                   "today": ["…"], "blockers": ["…"]},
  "post_daily": {"plan_changes": ["…"], "team_blockers": ["…"], "needs_help": ["…"], "agreed": ["…"], "decisions": ["…"]},
  "notion_changes": [{"card": "Retry policy follow-up", "change": "Reminder 2026-11-24 (moved off today at the daily)", "status": "proposed", "url": "https://…"}],
  "ai_notes": [{"id": 1, "key": "follow_ups|https://…", "label": "Ping Erin about the contract", "text": "set the reminder to 1 Dec", "result": "applied: Reminder 2026-12-01", "at": "2026-11-23T10:12:00+01:00"}],
  "manual_order": ["priorities"],
  "missing_sources": [{"source": "Gmail", "reason": "connector not signed in"}]
}
```

## Field notes

- `mode`: `work` or `home`. `stage`: `morning` or `post-daily`.
- `day_class`: `heavy` (≥ 5 h of meetings or a cluster of 3+ back to back), `normal`, `open` (at most one short meeting). Computed from today's calendar only.
- `headline`: one sentence that names either the one thing that makes today distinct or the shape of the day, never both.
- `timeline`: exactly three acts, each a time range and one specific sentence from the calendar. No act repeats a list item.
- `priorities[].kind`: `deep`, `heavy` or `light`, from the card (`gtd-rules.md`). The list holds exactly the cards
  the 3-day board put on today (`SKILL.md` step 4), with no limit on their number. The page shows only `deep`, as a
  word under the title.
- `priorities[].estimate`: the Notion value (`"2 x 🍅"`, `"None"` or empty). The page shows the bare number next to
  the title and the sum of the list, with the unit, in the heading. A `deep` task without an estimate counts as one
  Deep Work block of `[deep_work].target_minutes` and shows `~4`.
- `outside_limit[].kind`: `recurring`, `follow-up`, `calendar` or `agenda`. The page does not show it.
- `deep_work.status`: `proposed` (morning with a daily today and no block yet), `scheduled` (the block planned on the 3-day board, or an event created or moved by the day plan), `none` (no deep focus task or no window of `min_minutes`). Always `none` or absent in home mode.
- `code_review`: ordered, first = review first. `waiting` is a human duration.
- `my_prs[].state`: `waiting-review`, `changes-requested`, `ci-failing`, `approved`, `pending-ci`. The page shows it
  as words; `changes-requested` and `ci-failing` in red, because the next step is yours.
- `notion_changes[].status`: `proposed`, `applied` or `rejected`. Empty in the morning plan; only `update` and home mode propose changes.
- `missing_sources`: one line per source that did not respond.
- `links` (on any object item, in every section): the PRs the item names, as `{"label", "url", "note"}`. The page
  shows each as a separate link right after the title, `note` in parentheses after its link, then the text and the
  source of the item: `Title: #412 batch import · #415 retry policy (CI failing)`. Fill it wherever an item names
  more than one PR. `label` is `#number` and a few words (`repo#number` for a PR from another repo than the item's),
  `url` the address of the PR, `note` only what stands out (e.g. `CI failing`). Do not repeat in the title, text or
  reason what the links already say. An item's own `url` still makes its title a link.
- A Notion card about reviewing a PR (in `priorities` or elsewhere): `url` is the PR from the card's URL property,
  `source` is `{"label": "Notion", "url": "<card>"}`. The title leads to the PR, "Notion" at the end of the row to the
  card. The same PR is also a separate `code_review` item with the same `url` (never inside a group): the page ticks
  both with one checkbox.
- A group of PRs in `code_review` (bot PRs, or small PRs of one feature, see `sources.md`) is one item with `repo`, a short `title` that stays the same
  all day (e.g. `Renovate`) and every PR in `links`. It has no `number` and no `url`, so the heading
  (`org/shop Renovate`) is plain text and only the PRs are links. It has one checkbox and one note for the whole group.
- Agenda points and the points of `daily_update` and `post_daily` are strings. A point that names more than one PR
  is an object instead: `{"text": "…", "links": […]}`. Both forms have the same key (the text).
- `done` (on any object item) and `done_items` (top level, keys of plain-text items such as agenda points and daily
  bullets): written only by `worklog plan-apply` from the page's "Copy prompt" prompt. Keep them when rewriting the
  plan (`update`), so ticked items stay ticked.
- `ai_notes` (top level): the notes for AI the user wrote on the page, written only by `worklog plan-apply` (the
  note, with an empty `result`) and `worklog plan-result` (`applied: …`, `skipped: …` or `failed: …`). `key` is the
  item key, or `plan` for the note about the whole plan; `text` is the note (an item's own `note` field is plan text,
  not a note for AI). The page shows them under their items. Keep them when rewriting the plan.
- The page shows every list in the order of the JSON. In the task lists (`priorities`, `outside_limit`,
  `code_review`, `my_prs`, `needs_attention`, `tomorrow_prep`, `follow_ups`) the user can reorder the items by drag
  and drop; `worklog plan-apply` then writes the lists in that order and names them in `manual_order` (top level).
  Keep `manual_order` and the order of the items in those lists when rewriting the plan (`update`); new items go
  where they fit.
- `progress` (on an object item of `code_review`, `deep_work`, `priorities`, `my_prs`, `needs_attention`,
  `outside_limit` or `follow_ups`): `in_progress` or `waiting`, with `waiting_for` (free text) for `waiting`. Where the
  card stands on the board view of the page (the middle column), written only by `worklog plan-apply` from the page's
  prompt; a done item has none. Keep both when rewriting the plan (`update`). The next morning plan carries them over,
  see `SKILL.md` step 4.
- `resolved` and `notion_changes` are information: the page shows them as plain rows, with nothing to tick or
  note.
- The page puts a checkbox and an "add note" link on every other item. A ticked item (on the page or `done` in the
  JSON) goes to the end of its list and is hidden; "Show done (N)" at the end of the section shows the hidden ones
  until the page is reloaded. An agenda point stays under its meeting. Items whose own `url` is the same pull request
  are ticked together. The item key is the section plus the item URL
  (`url`, `source.url` or `event_url`), or its title when there is no URL, so ticks and notes kept in the browser
  survive a re-render. Keep titles and
  URLs stable between the morning plan and `update`.
- The List / Board switch turns the page into a board: the task lists on the left (each card only moves within its
  own list), In progress and Waiting in the middle, Done on the right. Dropping a card into Done ticks it; In progress
  and Waiting set `progress`. A card the JSON marks done stays in Done.
