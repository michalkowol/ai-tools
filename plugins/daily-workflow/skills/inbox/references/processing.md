# Processing: page JSON, proposal and apply

## Page JSON (`~/.ai/worklog/inbox/YYYY-MM-DD-HHMM.json`)

The JSON is the source of truth for apply. `worklog render-inbox <file>` turns it into declarative markup next to it
(`<inbox-app>`, `<inbox-entry>`, `<inbox-card>`) and copies the components and the style from the plugin into
`inbox/assets/`. All text is plain text: the renderer escapes it and keeps only `http(s)` links. The renderer orders
the entries, so their order in the file does not matter.

```json
{
  "v": 2,
  "date": "2026-11-23",
  "generated_at": "2026-11-23T09:31:04+01:00",
  "captured": {"created": 7, "skipped": 3},
  "agenda_cards": [{"id": "notion-page-id", "name": "Alice"}],
  "knowledge_files": [{"file": "event-pipeline.md", "title": "Event pipeline"}],
  "projects": ["Hiring", "Platform"],
  "entries": [
    {
      "id": "notion-page-id",
      "url": "https://www.notion.so/…",
      "title": "Review org/shop#412 PROJ-1234: Batch processing for events",
      "source": {"label": "PR org/shop#412 by alice", "url": "https://github.com/org/shop/pull/412"},
      "age": "4 d",
      "created_at": "2026-11-19T10:00:00+01:00",
      "waiting_on_me": true,
      "marks": [{"kind": "asked", "text": "Asked on Slack by Alice", "url": "https://example.slack.com/archives/D1/p1"}],
      "why": "Alice asked in a DM on 2026-11-22 and nobody approved yet; she waits 4 days.",
      "two_minute": "",
      "cards": [
        {"outcome": "next", "title": "Review Alice's batch processing (shop#412)", "category": ["Work"],
         "estimate": "1 x 🍅", "priority": "P1", "reminder": "2026-11-23", "due": "", "project": "", "agenda": "",
         "file": ""}
      ],
      "result": ""
    }
  ],
  "missing_sources": [{"source": "Gmail", "reason": "connector not signed in"}]
}
```

- `title`: the current Notion title, shown as "Original: …". `url`: the Notion page. `source`: from the URL field and
  the card body; `null` for entries added by hand.
- `knowledge_files`: the files of the knowledge base (`file` and `title` from `worklog knowledge files`), the choices
  for the Reference outcome. Empty when the base does not exist yet.
- `projects`: the names of the existing Project options from the data source schema, the choices of the project
  list on the page. The renderer drops a proposed `project` that is not in this list.
- `marks`: the PR state and a direct ask on Slack (`kind`: `approved`, `asked`, `merged`, `closed`, `reviewed`;
  `text`; optional `url`), shown as outlined labels right under the original title (red for `asked`). Empty or
  missing for other entries. Rules in "PRs: live state and direct asks".
- `cards`: the proposal, at least one. Card 1 is always the original page, the others become new cards. Every card has
  a `title`, Trash and Keep too; if card 1 has none, the renderer shows the original title.
- `waiting_on_me`: someone is blocked on the user (a direct question, a review request, a requested change). These
  entries go first, then entries whose first card has a due date, then the rest oldest first (`created_at`).
  Two-minute entries (`two_minute`) come before all of them, in the same order among themselves.
- `why`: one line for the whole entry; for a split it says why.
- `two_minute`: one sentence with the concrete action when the entry meets the two-minute rule (e.g. "Reply 'yes,
  keep the optional field' in the DM"), otherwise empty. The page shows it under "Do it now, under 2 minutes" with a
  button that opens the source, and these entries go first.
- `result`: empty until `apply`, then e.g. `applied: Next Actions + 1 created`, `failed: <reason>`.
- The old format (top-level `cards` with one `proposal` each) is rejected; run `process` again.

## PRs: live state and direct asks

A PR card carries the state of the capture day, so read the state again before proposing.

1. Pipe the source URLs of all Inbox entries as a JSON list into `worklog inbox prs`. It keeps the GitHub PR URLs
   and returns per PR: `state` (`open`, `merged`, `closed`), `mine`, `approved_by` (people other than the user whose
   last approval or request for changes is an approval), `reviewed_by_me`, `my_review_at`, `size`, `created_epoch`,
   `slack_phrase`, `trash` and `marks`. A PR listed in `errors` is proposed as before, without marks.
2. Direct asks on Slack, for every PR with `state` `open` that is not `mine`, small ones too. Two searches with
   `slack_search_public_and_private`, both with `after = <created_epoch>` and `include_context: false`, paged to the
   end:
   - keywords `["\"<slack_phrase>\""]`, `channel_types = "im,mpim"`: the link in a DM or a group DM;
   - keywords `["\"<slack_phrase>\"", "<@USER_ID>"]`, all channel types: a mention of the user next to the link.

   Drop the user's own messages. Every other hit is a direct ask, also one the user already answered. A post with
   the link in a channel without a mention is a request to the team, not a direct ask. Keep the newest ask: who,
   when and the permalink. When the search fails, add `{"source": "Slack asks for PRs", "reason": "…"}` to
   `missing_sources` and propose without asks.
3. The proposal is the first rule that fits:

   | PR | Proposal |
   |---|---|
   | `trash` is `PR merged` or `PR closed`, own PRs too | `trash`, with that reason in `why` |
   | `trash` is `already reviewed by you` and no direct ask is newer than `my_review_at` | `trash`, with that reason in `why` |
   | someone else's PR with a direct ask | P1, `waiting_on_me` true, Reminder today; never trashed as a small PR |
   | someone else's small PR without an ask | `trash`, "small PR, covered by the code review card" (rule below) |
   | someone else's PR with `approved_by` | **P4**, `waiting_on_me` false and no Reminder on today: the author is not blocked by the user |
   | every other PR, and every open PR that is `mine` | as before |

   `why` names the reason in words: "Bob already approved, so it does not block Alice", "Alice asked in a DM on
   2026-11-22".
4. `marks` of the entry: the `marks` of the PR as returned, and for a direct ask
   `{"kind": "asked", "text": "Asked on Slack by Alice", "url": "<permalink>"}`.
5. An entry whose source is a Slack message that only asks for a review of a PR with its own entry in this Inbox:
   propose `trash` with the reason "covered by the PR card (shop#412)". A message that asks for more than the
   review keeps its own proposal.

## Proposal rules

| Outcome | When | Notion change |
|---|---|---|
| `done` | takes under two minutes and the user can do it right now (a short reply, an approval) | Status `Done (today)` |
| `next` | the user has to do it | Status `Next Actions`, Reminder on the planned day |
| `calendar` | the user has to do it, but only on or from a given day (a fixed appointment, a visit, signing a contract, something that only makes sense from a date) | Status `Calendar`, Reminder = that day |
| `today_candidates` | only picked by the user on the page, never proposed | Status `Today candidates` |
| `today` | only picked by the user on the page, never proposed | Status `Today` |
| `waiting` | the next step is someone else's | Status `Waiting for`, Reminder = the follow-up day |
| `agenda` | a topic to raise with one person who has an Agenda card | append to that card, trash this one |
| `reading` | material to read, watch or try later (an article, a recording, a tool, a document), nothing else to do | append a bullet to the Reading list page, trash this card |
| `reference` | information worth keeping (an agreement, an explanation, a how-to, an answer), nothing to do | append an entry to a knowledge base file, trash this card |
| `someday` | maybe later, no commitment | Status `Someday/Maybe` |
| `icebox` | parked, keep for reference | Status `Icebox` |
| `trash` | no action and nothing to keep (FYI, already handled, noise) | move the page to Trash |
| `keep` | not enough information to decide | no change, stays in the Inbox |

- Two-minute rule: judge every entry. When the user can finish it right now in under two minutes (a short reply, an
  approval, a yes/no answer, a quick lookup), set `two_minute` to the exact action and propose `done` for its card.
  Not for reviews above 0.25 x 🍅 or for work that waits on someone else.
- Title: always propose an action title for every card, Trash and Keep included (the page shows it, struck
  through for Trash, and it is ready when the user switches the status), not only when the current one is vague: verb first, what and for whom,
  about 60 characters, the PR reference in parentheses, e.g. `Review Alice's batch processing (shop#412)`,
  `Approve vitest security bump (web#175)`.
- Title language follows the entry: captured entries in English; entries the user added by hand in another language
  keep it (e.g. a Polish card gets a Polish action title).
- Split: when the title or body holds several independent actions, one card per action. Card 1 is the main action.
- Estimate and priority as in `gtd-rules.md`: light ≤ 1 x 🍅, heavy ≥ 2 x 🍅, `None` for work tracked in Jira and for
  Agenda; one of P1, P2, P3. P1 for a review when the author is blocked. P4 only for a review of a PR that someone
  else already approved ("PRs: live state and direct asks"); the user can pick P4 on any card.
- PR estimate from the changed files in the source line (`7 files (+120/−30)`): 1–3 files 0.25 x 🍅, 4–9 0.5 x 🍅,
  10–19 1 x 🍅, 20–39 2 x 🍅, 40+ 3 x 🍅. Without a file count, take `size` from `worklog inbox prs`.
- Sprint ticket (source line `Jira PROJ-1234, …`): `next`, Category `Work`, Estimate `None`, no priority, Reminder
  on the first day of the ticket's slot in the sprint and Due Date on the last. The title stays the ticket key and
  summary instead of an action: the 3-day board and the day plan show the card as the deep focus task, and the
  ticket URL in the URL field is what makes it one (`gtd-rules.md`). Never `trash` or `done` by a size or
  two-minute rule.
- Small review PR (someone else's PR waiting for the user's review, fewer than 10 files): propose `trash` with the
  reason "small PR, covered by the code review card". Own PRs (the user is the author) are never trashed by this
  rule, and neither is a PR with a direct ask on Slack.
- Reminder: today for blocking items, otherwise the day it makes sense, never in the past. Due Date only for a real
  deadline stated in the source. With a Due Date, never propose a Reminder on the same day (the Top view already
  shows the card the day before the Due Date); leave it empty or pick an earlier day to start.
- Calendar: propose `calendar` instead of `next` only when the action can only be done on or from a known day, and
  set the Reminder to that day. Without such a day the card stays `next`.
- Today and Today candidates: never propose them; the 3-day board plans the days. When the user picks one of them, the page
  sets no Reminder and clears a Reminder on today: the status already says when. Other dates stay.
- Category: `Work` for captured entries; for entries added by hand judge from the content (`Home`, or both).
- Project only from existing options (`projects`), empty when nothing fits; never propose a new one. On the page the
  project is a list: the user picks another one, "no project", or "New project…" and types a name.
- Agenda: `agenda` is the exact name of an Agenda card from `agenda_cards`, or empty when unsure.
- Slack to-dos (source line `Slack to-do: …`) are tasks: the user keeps material in Saved, which capture does not
  read. A request or a task gets a task outcome as any other entry. A to-do that is material after all is one of
  the two other things. Material the user wants to read or watch later is `reading`. Information to remember is
  `reference`. Other entries can be `reading` or `reference` too when they fit.
- `reading` and `reference`: the title names the material or the information, it is not an action ("Retry patterns
  for event consumers", "Staging deploys are frozen until Monday"). No Estimate, priority, dates or project.
- Reference: `file` is the knowledge base file the entry belongs to, one of `knowledge_files`. When none fits,
  propose a new file name (lower-case words with dashes, `.md`): the page marks it "new file" and choosing it is the
  approval to create it. Empty when unsure.

## Fields per status

The page shows, and the apply line carries, only these fields (plus `title`, except for Trash and Keep):

| Status | Fields |
|---|---|
| `done` | category, estimate, priority, reminder, due |
| `next`, `calendar`, `today_candidates`, `today` | category, estimate, priority, reminder, due, project |
| `waiting` | category, priority, reminder, due, project |
| `agenda` | agenda |
| `reading` | none |
| `reference` | file |
| `someday`, `icebox` | category, reminder, due, project |
| `trash`, `keep` | none |

## Apply

The prompt from the page: `/daily-workflow:inbox apply <file>`, then one line per entry with at least one non-Keep
card. Look up the entry by `id` in the page JSON, ignore unknown ids.

```json
{"id": "<page id>", "outcome": "next", "title": "…", "category": ["Work"], "estimate": "1 x 🍅", "priority": "P1", "reminder": "2026-11-23", "due": "", "project": "", "note": ""}
{"id": "<page id>", "cards": [{"outcome": "keep"}, {"outcome": "next", "title": "…", "category": ["Home"], "…": "…"}], "note": "shared note"}
```

- Single card: apply it to the original page. Split (`cards`): card 1 applies to the original page, every other card
  is created with `notion-create-pages` in the data source: Name, Status per the table above, the fields of the line,
  Category, the URL copied from the original, and a body with a link back to the original card. A card
  `{"outcome": "keep"}` changes nothing: in place 1 the original stays in the Inbox, elsewhere no card is created.
- Properties (`notion-update-page`, `update_properties`): Name = `title`, Status, Category, Estimate,
  Tags = the priority plus the card's existing ♻️ Recurring tag if it has one, Reminder, Due Date, Project. Empty
  `reminder` / `due` clear the date; never fill an empty date with a default. Fields missing from the line stay as
  they are.
- Project: a `project` that is not an option in Notion is a name the user typed on the page, and the line is the
  consent to create it. Fetch the data source schema first. When an option differs only in case or spacing, use
  that option. Otherwise set the Project to the new name with `notion-update-page`; if Notion rejects the unknown
  option, add it with `notion-update-data-source`: `ALTER COLUMN "Project" SET SELECT(…)` with every existing option
  and its colour plus the new one (an option left out of the list is deleted, so build the list from the schema
  fetched right before), then set it. Report every created project in the answer. Never create a project for any
  other reason: not from a note and not from a proposal.
- Title changed: append a line `Original title: <old title>` to the page body.
- The body: only append (`insert_content` at the end), never `replace_content` or rewrite. The user's notes, the
  captured source line, quote and link always stay.
- `agenda`: append one bullet to the body of the Agenda card named in `agenda` (the card title, the note if any, a
  link to the source or the card), then move the Inbox card to Trash. Empty `agenda`: skip the card and report it.
- `reading`: append one bullet to the end of the page in `[notion].reading_list`: the title as a link to the
  material (the first link in the source message, or the source itself when it has none), one sentence on why to
  read it, and the source (`from #team-proj, Bob, 2026-11-20`, linked to the message when it differs from the
  material). Then move the Inbox card to Trash. Empty `reading_list`: skip the card, leave it in the Inbox and
  report that the page address is missing in the config.
- `reference`: build one knowledge entry from the card and its source (format and the rules for threads and linked
  pages in [knowledge.md](../../knowledge/references/knowledge.md)): `file` from the line, `url` = the source URL, and for a file that does not exist yet a
  file line first. A source in a DM or group DM also gets `content`: the messages of its thread, read again with
  `slack_read_thread`, or taken from the card body when Slack no longer has them. Pipe it into
  `worklog knowledge add`, then move the Inbox card to Trash, also when `add` skipped
  the entry because the URL is already in the base. Empty `file` or a rejected entry: skip the card and report it.
- `trash`: `notion-delete-pages` with `user_confirmed: true` (the pasted line is the user's explicit request); the page
  can be restored from Trash.
- `note`: a correction or context for every card of the entry (e.g. "project Hiring", "no project", "this is about
  PROJ-1234"). Apply it on top of the fields. If it contradicts the fields, apply nothing for that entry and report it.
- After every line, set the entry's `result` in the page JSON, then re-render once at the end.
