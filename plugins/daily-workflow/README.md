# daily-workflow

Personal Claude Code plugin with six parts that share one local Worklog:

- **Work Logger**: hooks write a Technical Checkpoint after every response and after git, PR, test and Jira events,
  without any LLM. A detached headless Haiku call turns them into Worklog Entries every 15 minutes of work and before
  compaction. `/daily-workflow:worklog` forces it now.
- **Morning**: `/daily-workflow:morning` is the one command for the start of the day. It runs the Inbox, the 3-day
  plan and the day plan one after another and goes on after each prompt you paste back. In the background it extends
  the knowledge base.
- **Inbox**: `/daily-workflow:inbox` captures unanswered Slack messages, Slack to-dos, PRs waiting for review,
  own PRs that need action, important email and your open sprint tickets into the Notion GTD Inbox, then renders
  the whole Inbox as an HTML page that shows one entry at a time with the AI proposal already chosen. PRs under 10 changed files waiting for review get no card:
  a recurring code review card in Notion covers them.
- **Knowledge**: `/daily-workflow:knowledge` keeps a local knowledge base: md files built from Slack Saved and from
  the followed channels. Run it once to build the base; after that Morning extends it every day.
- **3-day plan**: `/daily-workflow:plan-3-days` shows the Notion cards of this week on a board with the next three
  working days. You drag every card, or several at once, to a day, into Later or into Done (cards that are already resolved,
  e.g. a merged PR, start there), can write a note for AI on any card and can add cards that are not in Notion
  yet; the pasted prompt sets the Reminders and Statuses in Notion, creates the new cards, carries out the notes
  and creates the Deep Work blocks.
- **Day plan**: `/daily-workflow:plan-day` builds the plan for today before the daily from the cards the board put
  on today, `update` corrects it from the daily transcript and moves the Deep Work block, `home` plans home tasks.

## Setup

### Connectors

- Notion: install [makenotion/claude-code-notion-plugin](https://github.com/makenotion/claude-code-notion-plugin).
- Sign in to the claude.ai connectors used by the plans and the Inbox: Google Calendar, Gmail, Slack, Atlassian.
- `gh` needs the token described in the `ai` README (`repo`, `read:org`).

### Config

The first hook creates `~/.ai/worklog` as a local git repo with `config.toml` from
[config.example.toml](config.example.toml). Fill in `[worklog].jira_project_keys`,
`[github].team_repos`, `[slack].channels`, the `[notion]` IDs of your GTD database and views, `[jira].base_url`,
and check `[workday]` (the 3-day board counts the free time of a day between its hours) and `[deep_work]`. For the "Reading list" outcome of the Inbox create an empty page in Notion and put its URL
into `[notion].reading_list`. `[knowledge].dir` is the folder of the knowledge base.

## Usage

| Command | What it does |
|---|---|
| `/daily-workflow:worklog` | checkpoint and summary of this session now, prints the new entries |
| `/daily-workflow:worklog today`, `… jira PROJ-1234` | read the Worklog |
| `/daily-workflow:morning` | the Inbox, the 3-day plan and the day plan in this order; after each pasted prompt the next step starts by itself; the knowledge base is extended in the background |
| `/daily-workflow:plan-3-days` | the board with the cards of this week and the next three working days, `open …` command for the host |
| `/daily-workflow:plan-3-days apply …` | the prompt copied from the board: sets Status and Reminder of the cards in Notion, creates the cards added on the board, carries out the notes written on cards and creates or moves the Deep Work blocks |
| `/daily-workflow:plan-day` | day plan: catch-up of unsummarized sessions, sources, today's tasks from the board, `open …` command for the host |
| `/daily-workflow:plan-day update` | after the daily: reads `~/.ai/worklog/meetings/<date>*.txt`, corrects the plan, creates or moves the Deep Work block |
| `/daily-workflow:plan-day home` | home tasks from Calendar and Notion, no work sources, no calendar block |
| `/daily-workflow:plan-day apply …` | the prompt copied from the plan page: marks the ticked items done (Notion cards get Done (today)), carries out the notes for AI, keeps the order of the lists you rearranged and the cards you moved to In progress or Waiting on the board |
| `/daily-workflow:inbox` | capture into the Notion Inbox, then the processing page with a proposal for every Inbox card |
| `/daily-workflow:inbox process` | only the processing page, no capture |
| `/daily-workflow:inbox apply …` | the prompt copied from the processing page: applies the answers to Notion |
| `/daily-workflow:knowledge [days]` | builds or extends the knowledge base from the whole Slack Saved list and the followed channels |

### Morning

`/daily-workflow:morning` runs three steps in a fixed order, because each one reads from Notion what the one before
it set: the Inbox (new cards, sprint tickets among them), the 3-day plan (which day every card is done), the day
plan (today). It stops twice, at the Inbox page and at the board; paste the prompt of the page into the same
session and the next step starts. A step with nothing to show (an empty Inbox, no card for the board) is skipped.

At the same time a background agent extends the knowledge base: Saved messages of the last 30 days and what is new in
the followed channels, and once a week the whole Saved list, because Slack cannot filter by the day a message was
saved. Its short result (entries per file, new requests with links, failures) comes with the first answer after it
finishes, and a failure stops nothing. Without a knowledge base Morning only names the command that builds it.

The chain is remembered only by the session: after a compaction, or when you paste a prompt into another session,
run the next step by hand with its own command. Every step also works alone.

### 3-day plan

The board (`open ~/.ai/worklog/plan-3-days/2026-12-15.html`) starts with the Backlog (the cards not processed yet),
then has one column per day with a Heavy zone (2 🍅 or more, or a deep focus card: a sprint ticket) and a Light
zone and Later (the cards not for these days) as the last column, and Done below. A card starts on the first day when it is in Today or In progress, on the day of its Reminder
when that is one of the three days, otherwise in the Backlog; ♻️ Recurring, Agenda, Waiting for and Calendar cards
are not on the board. Drag a card to a zone, to Later or to Done.

To move several cards at once, draw a box around them with the mouse, starting at any empty place, and drag one of
them. Cmd/Ctrl+click adds or removes a single card, Esc or a click on an empty place clears the selection.

Cards that are already dealt with start in Done, with the reason on them: the PR is merged or closed, the Jira
ticket is Done, you already gave the review and nobody asked you again, or you answered the Slack thread or the
email. This is a proposal: nothing changes in Notion before you paste the prompt, and you can move a card out of
Done.

The filters stand next to the Backlog (search in the title, category, priority, PRs, weight) and act on the whole
board: the cards that do not match are dimmed where they stand.

The page is plain on purpose. The card is the only box; it shows the title, the estimate as a number, and one line
with the priority, `Home`, `deep`, `PR` and the due date. A day holds 2 heavy + 3 light, 1 + 5 or 0 + 7 cards: each
zone shows its count against the limit (`4 of 3`), amber at one light card over and red beyond. It is information
only; an overloaded day is accepted as it is. Next to the name of a day stands its time, the 🍅 of the Work cards
against the free time between the meetings (`7.5 of 13 🍅`), with a bar under it. Home cards are counted apart,
with a limit of two a day. A card planned after its Due Date is marked `late`, a card in the Backlog or in Later although
it is due `not planned`, and a day says how many cards are due on it.

Every card can get a note for AI ("add note"), e.g. "change the estimate to 2" or "move to Waiting for". A note may
change its own card in Notion; after the prompt is applied, the card shows the note with its result.

"Add card" next to the Backlog adds a card that is not in Notion yet: a title, and when needed an estimate (none by
default), a category (Work) and a priority. The card starts in the Backlog, is planned like any other and can be
edited and deleted on the page. The pasted prompt creates it in Notion with an action title made from the typed
one, and with the Status and Reminder of its place; from then on it is a card of the board with its Notion link.

Under the board: what happens to the cards in Later (by default they lose the Reminder and go to Next Actions, so
their priority decides when they come back; a note on a card wins over this choice), which free windows become Deep Work blocks, and a note
for AI about the whole plan. "Copy prompt" in the bottom bar copies one line per card; pasting it is the consent,
and it is applied at once: Status Today and a Reminder for the first day, Next Actions and a Reminder for the other
days, Done, the rule for Later, the new cards, the notes on cards, and the Deep Work events with the marker from `[deep_work]`. Cards left in the
Backlog do not change; the bottom bar shows how many there are. The moves, the added cards and the notes stay in the browser until then.

### Day plan

Today's tasks are exactly the cards with Status Today or In progress, or with a Reminder on today: the board
decides, the day plan picks nothing and proposes no Reminders. When the board planned a Deep Work block for today,
the day plan shows it and picks no other window; `update` may move it.

Drop the daily transcript into `~/.ai/worklog/meetings/` with the date in the name, e.g. `2026-11-23-daily.txt`.
Open the plan on the host with the printed command, e.g. `open ~/.ai/worklog/plans/2026-11-23.html`. The headline and
the calendar of the day stay in a left column, the sections are white frames with a "2 of 3"
counter. The calendar is a day column of 60 px per hour, from the start to the end of the workday (`[workday]`) and
wider when an event is outside it: the meetings and the Deep Work block are blocks as high as they are long, events
that overlap stand side by side, an invitation without an answer has a dashed border and a "?", a line marks the
current time, past events are gray and the free windows are named with their length. There is no Meetings section: a
click on a block opens a popover with the hours, the note, an "Open in Calendar" button and the agenda, whose
points can be ticked (the block shows `1/3`); a meeting takes a note for AI but has no checkbox. In home mode work
events are drawn as "Busy", without titles. An item is its title and one line of text under it: `deep`, the state of a PR, of the Deep Work block or of
a Notion change as plain words, then the reason and the source. An estimate is a bare number to the right of the
title; the 🍅 stands once, at the sum in the heading of Today's tasks (`6.75 🍅`). Every item of a section has a checkbox and, on
hover, an "add note" link for a note for AI in free text (e.g. "set the reminder to 1 Dec", "move to Waiting for");
the last section holds one more field for a note about the whole plan. Resolved and Notion changes are information,
so they are plain rows without checkboxes and notes. An item that names several PRs, e.g. a
group of Renovate PRs in the review order, links to each of them separately. In the task lists the items can be
reordered: drag the handle that shows on hover to the left of an item, or focus it and press the arrow keys. Ticks,
notes and the order are kept in the browser, and "Copy prompt" in the bottom bar copies a prompt that marks the
ticked items done in the plan and in Notion, carries out the notes and writes the new order into the plan, so
`update` keeps it. The page then shows every note with its result.

The List / Board switch at the top of the header turns the page into a board (the choice is remembered, List is the
default): the plan lists stacked on the left (Code review; Deep Work and Today's tasks; My pull requests and Needs
attention; Outside the limit and Follow-ups), In progress and Waiting in the middle, Done on the right, and the
calendar of the day as a column to the left of it. The board shows nothing else: the daily update and the other
sections are only in the List view. The lanes are tinted areas, the cards white boxes in
them. Drag a card to where you want it: into Done to tick it, into In
progress or Waiting (with a "waiting for" text) to mark where it stands, back into its own list or up and down in it.
A card only goes back into its own list, and a card already done in the plan stays in Done. "Copy prompt" sends the
moves like the ticks, so the plan, `update` and the next morning keep them.

### Inbox

The inbox page works the same way (`open ~/.ai/worklog/inbox/2026-11-23-0930.html`). Each entry starts with the AI
proposal; `j` or the right arrow accepts it and moves on, so only change what is wrong: click a field (each has its
name above it) or the title, `e` Done, `#` Trash, `+` adds a card (an entry can become several cards), `n` a note for
AI, `z` resets the entry, `?` help. The bar at the bottom names the same shortcuts. After the last entry the summary
lists every entry with its cards, marks the entries that were never opened, and "Copy prompt" copies the prompt to
paste into the session. Progress survives a page reload.
Capture creates new Inbox cards without asking. Every other Notion change comes from the pasted prompt.

Capture also reads the open sprints in Jira: every open ticket assigned to you from a project in
`[worklog].jira_project_keys` that has no Notion card yet becomes an Inbox entry, proposed as Next Actions with
Estimate None and the ticket link. So a ticket has its card before the days are planned.

Processing reads the state of every PR in the Inbox again, and marks under the entry title show it. A merged or
closed PR and a PR you already reviewed get the proposal Trash. A PR that someone else approved drops to P4 and
is no longer urgent. A PR that someone asked you about directly on Slack (a DM, a group DM or a mention next to
the link) is P1 with a link to the message, also when it is small or already approved; the message itself gets
no second card. The project of a card is a list on the page: pick another one, "no project", or "New project…"
and type a name, which the pasted prompt creates in Notion. Picking Today or Today candidates sets no Reminder
and clears one on today.

Slack To-dos and Saved: keep tasks in To-dos and material in Saved. Capture takes the to-dos whose message is at
most 30 days old (the search is `is:todos`; Slack has no API for them, so completed ones cannot be told apart,
to-dos typed by hand are not found and to-dos in Slack Connect channels are not visible, which every capture
reports). Saved is never captured. On the page a to-do is a task like any other entry, or one of two outcomes with nothing to do: "Reading list" appends a bullet with the
link to one Notion page, "Reference" appends an entry to a file of the knowledge base. Both move the Inbox card to
Trash. Nothing is ever changed in Slack.

The knowledge base (`open ~/.ai/worklog/knowledge`) is a folder of md files: topic files with one entry per
source (date, summary, a short quote, the source and its links, with a summary of public pages behind them) and
`requests.md`, a list of the requests and tasks found in Saved. `/daily-workflow:knowledge` reads the whole
Saved list (in ranges of message time, because the search stops paging after a few hundred results) and the
followed channels (`[slack].channels`: the last 30 days the first time, or the number of days given,
then only what is new), proposes the list of files on the first run and waits for your approval, and later adds
only what is not in the base yet; when an entry fits no file, it creates a new one and names it in the answer. Summaries are in English, quotes in the
original. Slack deletes DMs after a few months, so an entry, a request or an Inbox card from a DM keeps the
verbatim text of its thread. Links to company systems are never fetched. Capture creates no card for a to-do the
base already holds as knowledge.

## Worklog layout

```
~/.ai/worklog/                          local git repo, no remote
  checkpoints/YYYY-MM-DD/<session>.jsonl  Technical Checkpoints, one file per session
  state/sessions/<session>.json           written by the session's hooks only
  state/cursors/<session>.json            summary cursor, written by the summarizer only
  entries/YYYY-MM/<session>.jsonl         Worklog Entries, one file per session
  days/YYYY-MM-DD.md                      generated day view
  plans/YYYY-MM-DD[-home].json|html       day plans
  plans/assets/                           plan page style and components and base.css, copied on every render
  plan-3-days/YYYY-MM-DD.json|html        3-day plans, named after their first day
  plan-3-days/assets/                     board style and components and base.css, copied on every render
  inbox/YYYY-MM-DD-HHMM.json|html          inbox processing pages
  inbox/assets/                           page style and components and base.css, copied on every render
  state/inbox.json                        inbox cursor and 30-day registry of captured URLs
  knowledge/<topic>.md, requests.md       knowledge base: topic files and the list of requests
  knowledge/README.md, .state.json        its index; the sources already in the base, the channel windows and the last full read of Saved
  meetings/                               daily transcripts
  config.toml
  locks/, logs/                           per-session locks and logs (not committed)
```

Every file has a single writer, so parallel sessions in separate containers never share a lock.

## How it works

- Hooks (`hooks/hooks.json`) call `scripts/worklog.py hook <Event>`. All run async except `SessionEnd`.
- `Stop` records the turn: user prompts read from the transcript byte range since the last checkpoint,
  `last_assistant_message`, git state, repo, worktree (from `git rev-parse --git-dir`, since `cwd` is always
  `/workspace`) and the Jira key from the branch or worktree name.
- When 15 minutes passed since the last entry (`Stop`) or before compaction (`PreCompact`), the hook starts
  `worklog.py summarize` detached. It calls `claude -p` with Haiku, no tools, no MCP, hooks disabled and a JSON
  schema.
- `SessionEnd` only writes the final checkpoint: the container stops with the session. The catch-up at the
  start of the day plan (`summarize --all`) picks it up.
- Logs: `~/.ai/worklog/logs/worklog.log`, `summarizer.log`.

## Tests

```
python3 -m unittest discover -s plugins/daily-workflow/tests
```

The unittest run also runs `tests/inbox_logic.test.js`, `tests/plan_logic.test.js` and `tests/plan3_logic.test.js`
with `node --test` (skipped without `node`). The page assets live in `scripts/wl/assets/`: `base.css` (the look the
three pages share: colours, typefaces, fields, buttons, links and text tones; every page style file imports it and
adds layout only), `inbox-logic.js` (pure logic, no DOM), `inbox-components.js`, `inbox.css`, `plan.js` / `plan.css`
for the day plan page, and `plan3-logic.js` (pure logic), `plan3-components.js`, `plan3.css` for the 3-day board.
