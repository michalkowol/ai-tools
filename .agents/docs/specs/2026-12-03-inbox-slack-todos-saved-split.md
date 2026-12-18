---
created: 2026-12-03
updated: 2026-12-03
status: implemented
format: 2
---

# Inbox: Slack To-dos for tasks only, Saved for material

Capture, processing and the `knowledge` mode of daily-workflow stop treating Slack To-dos as one mixed source: To-dos are tasks, Saved is material worth keeping.

## Context

The user now uses two Slack lists on purpose: To-dos only for tasks (something to do or someone waiting on the user), Saved only for material (articles, recordings, explanations, decisions, PRs and tickets with content, also casual items worth keeping).

On 2026-12-03 the user cleaned up both lists by hand: 105 open and 641 completed to-dos moved to Saved, the rest was completed or cleared. To-dos is empty now and Saved holds about 750 messages. The plugin still treats Slack To-dos as one mixed source.

## Facts

### The plugin today

- Capture takes to-dos with the filter `is:todos after:<todos_after>`: messages from the last 30 days, whatever the cursor says. Every to-do is a candidate, also when it asks for nothing; processing decides what it is. Source: `skills/inbox/references/capture.md`, Slack 4; `scripts/wl/inbox.py` `TODOS_DAYS`, `start`
- Capture drops a to-do only when its thread shows that the user already dealt with it. Source: `capture.md`, To-dos
- The key of a to-do is the permalink from the search. The registry compares URLs with their query and fragment, because Slack thread permalinks differ only there; it keeps them for 30 days. Source: `scripts/wl/core.py` `normalize_url`; `inbox.py` `REGISTRY_DAYS`
- `worklog inbox check` returns `known` (registry), `knowledge` (stored in the base as knowledge: the to-do gets no card) and `new`. Source: `inbox.py` `check`; `knowledge.py` `stored_as_knowledge`
- Processing: a to-do is a task, `reading` (a bullet on the `[notion].reading_list` page, the card goes to Trash) or `reference` (an entry in a knowledge base file through `worklog knowledge add`, the card goes to Trash). Source: `skills/inbox/references/processing.md`
- The `knowledge` mode reads every to-do (`is:todos`, no date, every page) and the followed channels since the last run. Every new to-do is filed: knowledge to a topic file, requests to `requests.md`. Source: `skills/inbox/references/knowledge.md`; `SKILL.md`, Knowledge
- Ground rule: "Slack to-dos are only read: never complete or clear one". The only change capture makes without approval is the `notion` label on an email that got a card. Source: `skills/inbox/SKILL.md`, Ground rules and Capture 5
- Morning also reads `is:todos after:<since>`, as candidates for Needs attention. Source: `skills/morning/references/sources.md`, Slack 4
- `[slack]` in the config has only `channels` and `user_id`. The plugin uses no browser anywhere. Source: `config.example.toml`; `grep -rn playwright`
- daily-workflow is at version 0.7.0. The tests of `worklog inbox` and `knowledge` are in `tests/test_worklog.py` (among them the to-do day filter and `check` with `knowledge`). Source: `.claude-plugin/plugin.json`; `tests/test_worklog.py`
- The decisions of the spec that introduced to-dos (30 days, the `reading`/`reference` outcomes, the `knowledge` mode) are recorded there. Source: `.agents/docs/specs/2026-11-27-inbox-slack-todos-triage.md`
- A knowledge base entry has a summary (1-3 sentences) and a verbatim quote (1-2 sentences); an Inbox card body has a short quote. Ground rule: "Quote only verbatim and briefly". Source: `knowledge.md`, Entry lines; `capture.md`, Card; `SKILL.md`, Ground rules
- DM messages are deleted from Slack after 3 or 5 months. Source: the user's note on [D11](#d11)

### Slack API (tested on 2026-12-03, `slack_search_public_and_private`)

- `is:todos` returns open and completed to-dos mixed, with no state. Of the 20 newest, 8 were already completed, and two such to-dos became Inbox cards. Source: the user's test
- `is:saved` returns only what is in Saved right now; a new save and a removal show at once. A message is either in To-dos or in Saved: "Move to saved" removes it from `is:todos`. Source: the user's test
- Neither filter sees Slack Connect (external) channels, not even by keyword. Source: the user's test: 3 to-dos and 1 saved message in a shared channel
- Bot messages (e.g. alerts) come back only with `include_bots: true`. Source: the user's test
- The search stops paging (`page_limit_exceeded` around page 38 of 20 results), so a large Saved list cannot be read with one query. Source: the user's test
- The connector has no operation to read the state of a to-do or to change To-dos or Saved. Source: the tool list of the Slack connector

### Browser (Playwright MCP on the host, logged in to Slack)

- The view `https://app.slack.com/client/<team id>/to-dos` splits To-dos into the sections "In progress" (class `inProgressSection__…`) and "Completed"; the section headers are buttons with `aria-label` `In progress, N` and `Completed, N`. Source: the user's test
- A row is `[role=listitem]` with `id="<channel id>-<message ts>_<n>"`; items typed by hand or files have other ids. The permalink is `https://<workspace>.slack.com/archives/<channel>/p<ts without the dot>`. Source: the user's test
- Row actions: Mark complete (or Mark incomplete), Add reminder, Clear, More actions; the "⋮" menu has Move to saved, Open in Home, Open in split view, Open in new window and Clear. Source: the user's test
- The list is virtualised: reading it needs scrolling `[data-qa="later_todos_list_scroller"]`. Source: the user's test
- The browser sees Slack Connect channels, bot messages and the real In progress / Completed state. The Saved view was not tested. Source: the user's test
- The Playwright host is not always available: in this session the `playwright-host` server did not connect (ECONNREFUSED). Source: MCP state in the session of 2026-12-03

## Out of scope

- Moving entries already stored in the knowledge base and lines in `requests.md`.
- The manual clean-up of To-dos and Saved (done by the user on 2026-12-03).
- Sources other than Slack.

## Decision log

<a name="d1"></a>
### D1: Where does capture take tasks from To-dos from?

Round 1 · from Q1 · topic: Capture

**Chosen: B, API only.** Stays `is:todos`, `include_bots: true` is added. Completed to-dos still become cards (today 8 of the 20 newest), and Slack Connect is not visible. The fewest changes.

Why: Capture stays with `is:todos` plus `include_bots: true`, without the browser. Completed to-dos can still become cards and Slack Connect is not visible; in return capture does not depend on the Playwright host.

<details>
<summary>Not chosen (2)</summary>

- **A, Browser, API as fallback** (recommended). When the Playwright host is up and logged in, capture reads only the "In progress" section of the To-dos view. Otherwise `is:todos` with `include_bots: true`, as today. No completed to-dos, with Slack Connect and bots, but two paths to maintain.
- **C, Browser only.** Capture reads only the To-dos view. Without the Playwright host the source goes to `missing_sources` and no to-dos are captured. One path, but capture depends on a logged-in browser.

</details>

<a name="d2"></a>
### D2: Which to-dos from "In progress" does capture take?

Round 1 · from Q2 · topic: Capture · outcome: dropped

Why: The question was about the browser path, which is not built ([D1](#d1)). To-dos stay with the 30-day limit of today.

<details>
<summary>Options (2)</summary>

- **A, All open ones** (recommended). The "In progress" section is exactly the task list, so capture takes every open to-do whatever the age of the message. The registry and the Notion query drop those that already have a card. Old messages added to To-dos today reach the Inbox too.
- **B, The last 30 days, as today.** The same message age limit as in the API. Both paths behave the same, but an old message added to To-dos today does not reach the Inbox.

</details>

<a name="d3"></a>
### D3: What to report when the API captures to-dos and Slack Connect may be missing?

Round 1 · from Q3 · topic: Capture

**Chosen: A, An entry in missing_sources** (recommended). Every capture through the API adds `{"source": "Slack To-dos (Slack Connect)", "reason": "not visible to the API"}`, so the Inbox page and the answer say that some to-dos may have been missed.

Why: Recommended option accepted: every capture through the API records in `missing_sources` that to-dos from Slack Connect may have been missed.

<details>
<summary>Not chosen (2)</summary>

- **B, One sentence in the answer.** No entry on the page, only a short remark in the answer after capture.
- **C, Nothing.** The limit is described in the README and not repeated on every run.

</details>

<a name="d4"></a>
### D4: Does capture read Saved?

Round 1 · from Q4 · topic: Saved

**Chosen: A, No, Saved only for knowledge** (recommended). Capture reads only To-dos, so the Inbox is tasks. Saved goes to the knowledge base in the `knowledge` mode; articles and recordings are material there with a summary of the page (as to-dos today). The reading list in Notion gets nothing from Saved.

Why: Recommended option accepted: the Inbox holds tasks from To-dos, Saved goes only to the knowledge base in the `knowledge` mode.

<details>
<summary>Not chosen (2)</summary>

- **B, Yes, new saves as cards.** Capture also takes new messages from Saved and makes Inbox cards of them, and processing proposes only `reading` or `reference` for them. Articles reach the reading list, but every save is one more card to go through.
- **C, Yes, without cards.** Capture reads new messages from Saved and files them in the knowledge base right away, without a card and without asking. Fast, but nothing is reviewed on the Inbox page.

</details>

<a name="d5"></a>
### D5: Which outcomes can a card from Saved get?

Round 1 · from Q5 · topic: Saved · outcome: dropped

Why: Capture does not read Saved ([D4](#d4)), so there are no cards from Saved.

<details>
<summary>Options (2)</summary>

- **A, Only reading and reference** (recommended). Processing proposes `reading` or `reference`; the user can pick a task outcome by hand on the page.
- **B, Any outcome.** A card from Saved is like any other; the AI may also propose a task.

</details>

<a name="d6"></a>
### D6: Where does the knowledge mode take Slack messages from?

Round 1 · from Q6 · topic: Knowledge

**Chosen: A, Saved and channels** (recommended). The source of material is `is:saved` (with `include_bots: true`) plus the channels in `[slack].channels`. To-dos are tasks, so they are not read. Entries already in the base stay.

Why: Recommended option accepted: knowledge reads `is:saved` with `include_bots: true` and the followed channels; To-dos are no longer read.

<details>
<summary>Not chosen (1)</summary>

- **B, Saved, To-dos and channels.** As A, but To-dos are still read. Nothing is lost when someone saves material in To-dos, but tasks (to `requests.md`) and completed to-dos reach the base too.

</details>

<a name="d7"></a>
### D7: What about a message in Saved that is a request or a task?

Round 1 · from Q7 · topic: Knowledge

**Chosen: A, A line in requests.md** (recommended). As with to-dos today: the request goes to `requests.md` so that it is not lost. The list gets new lines only from Saved.

Why: Recommended option accepted: a request found in Saved goes to `requests.md` so that it is not lost.

<details>
<summary>Not chosen (1)</summary>

- **B, Skip it.** Saved holds no tasks by definition; a request in Saved is skipped and counted in the answer. `requests.md` keeps its existing lines.

</details>

<a name="d8"></a>
### D8: How to read the whole Saved list despite the search page limit?

Round 1 · from Q8 · topic: Knowledge · amended by [D21](#d21)

**Chosen: A, Ranges of message dates** (recommended). Every run reads the whole Saved list in ranges (e.g. by month, `is:saved after:… before:…`), each below the page limit, and `worklog knowledge check` drops the known ones. It also catches old messages saved later, at the cost of a few dozen calls per run.

Why: Recommended option accepted: every run reads the whole Saved list in ranges of message dates below the page limit, and `worklog knowledge check` drops the known ones.

<details>
<summary>Not chosen (2)</summary>

- **B, A cursor on the message date.** The first run reads in ranges, later runs only messages newer than the previous run. Fast, but an old message saved later never reaches the base.
- **C, The Saved view in the browser.** Reading the Saved list in the browser, scrolling to the first known message. Sees Slack Connect, but this view was not tested, and without the Playwright host ranges as in A are needed.

</details>

<a name="d9"></a>
### D9: May the plugin change To-dos and Saved in Slack?

Round 1 · from Q9 · topic: Rules

**Chosen: A, No, read only** (recommended). The rule stays without exceptions. After the card is processed the to-do stays in "In progress", so it comes back on every capture and is dropped by the registry and Notion; the user cleans To-dos up by hand.

Why: Recommended option accepted: the plugin only reads To-dos and Saved; the user cleans the lists up by hand.

<details>
<summary>Not chosen (2)</summary>

- **B, After an approved apply line.** When an apply line takes a card out of the Inbox (any outcome but Keep), apply changes the to-do the card came from in the browser. The pasted prompt is the consent, as for Trash. To-dos stays clean, but the plugin clicks in Slack for the first time.
- **C, Already at capture.** When capture creates a card, it marks the to-do as complete, like the `notion` label in Gmail. To-dos is empty at once, but without any consent for the card.

</details>

<a name="d10"></a>
### D10: What exactly happens to the to-do?

Round 1 · from Q10 · topic: Rules · outcome: dropped

Why: The plugin does not change To-dos ([D9](#d9)).

<details>
<summary>Options (3)</summary>

- **A, Mark complete** (recommended). Always only "Mark complete": the to-do moves to "Completed" and can be restored with "Mark incomplete". Nothing but that one to-do changes.
- **B, Move to saved for material.** The `reading` and `reference` outcomes move the to-do to Saved, any other outcome does "Mark complete". Saved then also collects material from the Inbox.
- **C, Clear.** The to-do is removed from the list. The cleanest, but it cannot be restored with one click.

</details>

<a name="d11"></a>
### D11: What key does a to-do have in the registry and the knowledge base?

Round 1 · from Q11 · topic: Registry

**Chosen: A, Permalink without the query** (recommended). For `…slack.com/archives/…` URLs the registry and the knowledge base compare the channel and `p<ts>`, without the query. Both sources give the same key, and entries already stored with `thread_ts` still match.

> Note: Remember to store the content if they are DMs, because after some time (3 or 5 months) they are deleted.

Why: Recommended option accepted: for `…slack.com/archives/…` URLs the registry and the knowledge base compare the channel and `p<ts>` without the query. The note adds a requirement: DM messages disappear after a few months, so their content has to be stored, not only the link; the details are in the round 2 questions.

<details>
<summary>Not chosen (1)</summary>

- **B, Permalink from the API.** For every row the browser asks the API for the permalink (a search by channel and time). The key as today, but one more call per to-do.

</details>

<a name="d12"></a>
### D12: What about an Inbox card whose message the user moved from To-dos to Saved?

Round 1 · from Q12 · topic: Registry

**Chosen: A, Nothing, separate** (recommended). The card lives in Notion like any other, and the `knowledge` mode files the message from Saved in the knowledge base. The same permalink can be a card and an entry in the base.

Why: Recommended option accepted: the card and the knowledge base entry live separately, the same permalink can be both.

<details>
<summary>Not chosen (2)</summary>

- **B, Knowledge skips such messages.** A message in Saved that already has a card (Inbox registry) does not reach the knowledge base. No duplicate, but material moved to Saved after capture does not reach the base.
- **C, Processing proposes reference.** When processing a card whose source is in Saved, the AI proposes `reference`. Needs a Saved check for every card from Slack.

</details>

<a name="d13"></a>
### D13: How does the browser know which Slack to open?

Round 1 · from Q13 · topic: Config · outcome: dropped

Why: The question was about the browser path, which is not built ([D1](#d1)).

<details>
<summary>Options (2)</summary>

- **A, \[slack\].team_id and workspace_url** (recommended). Two optional fields in `config.toml`. An empty `team_id` turns the browser path off. Explicit, but they have to be filled in once.
- **B, From the API permalinks.** The workspace URL from the search permalinks, the team id from the address after opening `app.slack.com/client`. No config, but guessing with several workspaces.

</details>

<a name="d14"></a>
### D14: How to tell that the Playwright host is not logged in?

Round 1 · from Q14 · topic: Config · outcome: dropped

Why: The question was about the browser path, which is not built ([D1](#d1)).

<details>
<summary>Options (2)</summary>

- **A, No list within a few seconds** (recommended). If `[data-qa="later_todos_list_scroller"]` does not appear after opening the To-dos view (e.g. within 15 s) or the address redirects to the sign-in, the browser path is skipped and recorded in `missing_sources`.
- **B, Ask and wait.** Capture asks the user to sign in on the host and waits for the answer. More precise, but capture no longer runs without stops.

</details>

<a name="d15"></a>
### D15: What about to-dos in Morning?

Round 1 · from Q15 · topic: Morning

**Chosen: A, No change** (recommended). Morning takes only fresh to-dos and checks the thread, so completed to-dos rarely get through. It does not depend on the browser.

Why: Recommended option accepted: Morning keeps reading fresh to-dos through `is:todos`.

<details>
<summary>Not chosen (2)</summary>

- **B, The same source as capture.** Morning uses the same path as capture (browser or API), with the same day filter.
- **C, No to-dos.** Morning stops reading To-dos; tasks reach the plan through the cards from the Inbox.

</details>

<a name="d16"></a>
### D16: How is the daily-workflow version bumped (0.7.0 today)?

Round 1 · from Q16 · topic: Version

**Chosen: A, 0.8.0** (recommended). Minor: new sources and changed behaviour of capture and knowledge, the plugin is before 1.0.

Why: Recommended option accepted: minor, the plugin is before 1.0.

<details>
<summary>Not chosen (2)</summary>

- **B, 1.0.0.** Major: what reaches the Inbox and the knowledge base changes.
- **C, 0.7.1.** Patch: the smallest step, but it suggests a fix.

</details>

<a name="d17"></a>
### D17: Which messages get their content stored, because they may disappear from Slack?

Round 2 · from Q17 · topic: Retention

**Chosen: A, DMs and group DMs** (recommended). The full content only for `im` and `mpim`. Channels keep the summary and the short quote, as today.

Why: Recommended option accepted: only DMs and group DMs are deleted after a few months (note on [D11](#d11)), so only they get the full content.

<details>
<summary>Not chosen (1)</summary>

- **B, Every Slack message.** The full content from channels too. Nothing depends on retention, but the files of the base grow several times.

</details>

<a name="d18"></a>
### D18: Where is the content of such a message stored?

Round 2 · from Q18 · topic: Retention

**Chosen: A, In the knowledge base entry** (recommended). An entry from Saved (and the `reference` outcome in the Inbox) gets the content of the message next to the summary. The base is local, so the content does not leave the Worklog.

**Chosen: B, In the requests.md line** (recommended). A request from a DM ([D7](#d7)) gets the content under its line, so it can be done after the message is gone.

**Chosen: C, In the Inbox card body.** A card from a to-do in a DM gets the content in its body instead of the short quote. The content then reaches Notion.

Why: All three places: a DM message that the user kept or that became a card stays readable after Slack deletes it, wherever it ended up. The Inbox card body is in Notion, so the content leaves the local Worklog there.

<a name="d19"></a>
### D19: How much content is stored?

Round 2 · from Q19 · topic: Retention

**Chosen: A, The message and the thread replies** (recommended). The verbatim text of the saved message and of the thread under it (author, time, text), without attachments. A question without its answer loses its meaning, so the thread too.

Why: Recommended option accepted: the verbatim message and its thread replies (author, time, text), without attachments. This is an exception to "Quote only verbatim and briefly" for DMs and group DMs.

<details>
<summary>Not chosen (2)</summary>

- **B, Only the saved message.** The verbatim text of one message. Less, but the answer in the thread is lost with the DM.
- **C, A longer summary.** No verbatim text, only a summary that can be understood without the thread, plus the quote as today.

</details>

<a name="d20"></a>
### D20: Which URLs are keyed without the query, and what about keys stored before?

After implementation · 2026-12-03 · topic: Registry

**Choice:** Every Slack message permalink (`slack.com` or `*.slack.com`, path `/archives/…`) loses its query and fragment in `core.normalize_url`, whatever the source: the to-dos, DMs, mentions and channels of capture and the entries of the knowledge base. Other URLs keep their query and fragment (Gmail threads). The registry and the knowledge base state normalize their stored keys again when they are loaded.

Why: `p<ts>` already names one message in every source, so one rule is simpler than a rule for to-dos only. Normalizing on load lets keys stored with `thread_ts` match without a migration; in the user's base 6 of 1007 keys turned out to be the same message stored twice.

<a name="d21"></a>
### D21: How are the ranges of message dates chosen?

After implementation · 2026-12-03 · topic: Knowledge · amends [D8](#d8)

**Choice:** Newest first (`sort = timestamp`), every page; when a range ends (no more pages or the page limit), the next one starts with the `before` timestamp parameter set to the time of the oldest message read so far (inclusive, the repeated message is skipped). The run stops when a range returns nothing older. No fixed months.

Why: The search takes `before` as a Unix timestamp, so ranges can follow the data instead of the calendar: no need to know the oldest save, and a busy month cannot exceed the page limit.

<a name="d22"></a>
### D22: What do the stored messages of a DM look like?

After implementation · 2026-12-03 · topic: Retention

**Choice:** A knowledge line gets `content`: `[{"author", "at", "text"}]` in thread order. A topic entry shows it last, under "Messages:", as a block quote with a bold "author, time" line per message and the text line by line; a request shows the same block quote indented under its bullet. An Inbox card body gets one paragraph per message, `Bob, 2026-11-21 10:42: <text>`, instead of the short quote. Attachments are left out, only their names may stay in the text. The `reference` outcome reads the thread again, or takes the messages from the card body when Slack no longer has them.

Why: [D18](#d18) and [D19](#d19) said where and how much, not the format. One field keeps the text plain and escaped like the rest of the base, and the card body is the last copy when a DM is gone before the card is processed.

<a name="d23"></a>
### D23: What does the knowledge mode say about Slack Connect?

After implementation · 2026-12-03 · topic: Knowledge

**Choice:** The answer after a run says that saved messages from Slack Connect channels are missing. There is no page, so there is no `missing_sources` entry.

Why: [D3](#d3) covered capture only; `is:saved` has the same blind spot.
