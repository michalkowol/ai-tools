# Capture: sources and cards

`<since>`, `<since_epoch>` and `<todos_after>` come from `worklog inbox start`. The user's Slack ID is in the Slack
search tool description ("Current logged in user's user_id is …") or `[slack].user_id`. Run the sources in parallel.

## Slack

The connector has no unread state and cannot mark messages as read. "Unread" means: newer than the cursor and not
answered by the user. Use `slack_search_public_and_private` with `after = <since_epoch>` (the Unix timestamp
parameter, not the day filter) and `sort = timestamp`. Page through results until none are left.

1. DMs and group DMs: `channel_types = "im,mpim"`, messages not from the user.
2. Mentions anywhere: keywords `["<@USER_ID>"]`, all channel types.
3. Followed channels: for every channel in `[slack].channels`, filters `in:<channel>`. Keep only threads that ask
   the user something, need their decision, or are addressed to a group the user belongs to and nobody answered.
   Announcements and FYI posts are not inbox items.
4. Slack To-dos: filters `is:todos after:<todos_after>` and `include_bots: true` (alerts and other bot messages
   are returned only with it), without the `after` timestamp parameter: the to-dos whose message is at most 30
   days old, whatever the cursor says. Older to-dos stay in Slack. Capture never reads Saved: the user keeps
   material there, and only `/daily-workflow:knowledge` reads it.

Before keeping a message from 1-3, open its thread once (`slack_read_thread`). Drop it when the user replied after
it or added any reaction to it. Several messages in one thread make one candidate: the thread permalink is the key.

Review asks: a message from 1 or 2 (a DM, a group DM or a mention) with a link to a GitHub PR is a direct ask to
review it, also when the user already replied to it.

- When the message only asks for the review and the PR has its own card (it gets one in this capture, or
  `worklog inbox check` or Notion already know its URL), the message is not a candidate: the PR card is the one
  thing to do, and processing shows the ask on it. Record the thread permalink with `worklog inbox record`, so it
  is not looked at again.
- When the PR has no card and gets none (it does not wait for the user's review), or the message asks for more
  than the review (a question, a decision), the message is a candidate as usual.
- Posts in followed channels (3) without a mention are requests to the team, not direct asks.

To-dos (4):

- The user keeps only tasks in To-dos (something to do, or someone waiting on the user), so every to-do in the
  window is a candidate. When one asks nothing of the user after all (an article, a piece of information),
  processing still decides what it is.
- The key is the permalink the search returns for the saved message. The registry compares Slack permalinks
  without the query, so `?thread_ts=…` does not matter. A to-do in a thread that is already a candidate from 1-3
  is the same candidate.
- The search returns completed to-dos too and cannot filter by state. Drop a to-do only when its thread shows that
  the user already dealt with it (their later reply closes the ask).
- Spell the filter exactly `is:todos`. Slack silently ignores a modifier it does not know and then returns the
  newest messages of the whole workspace; if the results are clearly not the user's saved messages, report the
  source as failed instead of capturing them. To-dos typed by hand without a message are not returned.
- The search does not see Slack Connect (external) channels, so their to-dos are never captured. Every capture
  that read To-dos adds `{"source": "Slack To-dos (Slack Connect)", "reason": "not visible to the API"}` to
  `missing_sources` of the page JSON and says so in the answer.
- `worklog inbox check` lists under `knowledge` the URLs that the knowledge base already stores as knowledge
  ([knowledge.md](../../knowledge/references/knowledge.md)): such a to-do gets no card. A to-do the base lists as a request still gets one.

## GitHub

`worklog github`:

- `review_requested`: every PR waiting for the user's review (direct or team). Skip drafts unless requested
  directly. Bot PRs are separate cards too.
- Small PRs: skip every `review_requested` PR with `size.small` (fewer than 10 changed files), also on a direct
  request in GitHub. The user's recurring code review card (it links to `github.com/pulls/reviews`) covers them. Do
  not record their URLs, so a PR that grows past the threshold gets a card in a later capture, and never change the
  recurring card. Count them for the answer: "N small PRs left for the code review card".
- The one exception: a small PR that someone asked the user about directly on Slack (Review asks above, among the
  messages of this capture) gets its card like a large one, and its URL is recorded.
- `my_prs`: PRs with `review_decision` `CHANGES_REQUESTED`, `ci` `failing`, or waiting for review for more than a day. Own PRs
  always get a card, whatever their size.

The PR URL is the key. A PR is captured once; its card carries the state at capture time.

## Jira sprint

Atlassian connector, `searchJiraIssuesUsingJql`:

- `assignee = currentUser() AND sprint in openSprints() AND statusCategory != Done ORDER BY priority DESC, updated DESC`
- Keep every ticket of a project in `[worklog].jira_project_keys`: all of them, not only the first or the ones in
  progress. With an empty list keep every ticket.
- The ticket URL `<[jira].base_url>/browse/<KEY>` is the key. A ticket that already has a card (any Status) is
  dropped by the duplicate check, so a ticket reaches the Inbox once: several at the start of a sprint, then one
  at a time.
- Capture reads Jira only: it never comments on a ticket, moves or assigns it.
- If the connector fails, the source goes to `missing_sources` and capture continues.

## Gmail

- `in:inbox category:primary -label:notion`, no time window: read mail that is still in the inbox counts too. For
  Gmail the `notion` label replaces the cursor.
- Keep a thread only when someone asks the user something or needs their action, and the user has not replied later
  in the thread. Skip GitHub, Jira, calendar and other notification mail, newsletters and receipts.
- The thread URL `https://mail.google.com/mail/u/0/#all/<thread id>` is the key.
- After the Notion card is created, add the label `notion` to the thread (create the label first if it does not
  exist). Also label threads skipped because they already have a card in Notion. Change nothing else on the mail:
  read/unread, archive, star and other labels stay.
- If the connector cannot add the label, still create the cards and report it: in the answer and as
  `{"source": "Gmail label", "reason": "…"}` in `missing_sources` of the page JSON. Duplicates are then caught by the
  registry and the URL lookup in Notion.

## Duplicates

1. `worklog inbox check` with the JSON list of candidate URLs: `known` were captured in the last 30 days,
   `knowledge` are stored as knowledge in the knowledge base (only to-dos are dropped for that).
2. For `new`: one `notion-query-data-sources` SQL query on `userDefined:URL` over the whole data source (any status).
   If SQL mode is over its hourly limit, rely on the registry and say so in the answer.

## Card

One card per thread, PR, email or sprint ticket.

- Name: an action in English, verb first, with the person and the subject: "Reply to Alice about the API contract",
  "Review org/shop#412 batch processing", "Fix failing CI on Retry policy PR". A sprint ticket is named by its key
  and summary: "PROJ-1234 Cursor pagination for the orders API".
- The processing proposes its own action title later (`processing.md`), so a capture title only has to be
  recognisable.
- Status `Inbox`, Category `Work`, URL = the source URL. No Estimate, tags, dates or project: that is processing.
- Body, plain paragraphs:
  - source line: `Slack DM from Alice, 2026-11-23 10:42` / `#team-proj, thread by Bob` / `Slack to-do: #team-proj,
    message by Bob, 2026-11-20` / `PR org/shop#412 by alice, waiting 26 h, 7 files (+120/−30)` (PRs always end with
    the size from `size`) / `Email from Carol <carol@…>, 2026-11-23 09:10` / `Jira PROJ-1234, In Progress, sprint
    "Sprint 42" 2026-11-16 – 2026-11-27` (the status, the sprint and its dates; the ticket's own start and due
    dates when it has them)
  - a short verbatim quote (one or two sentences) of the ask; for a to-do that asks nothing, of what it says; for
    a sprint ticket the first sentence of its description, if any
  - for a to-do in a DM or group DM instead of the quote: the messages (below)
  - the link again, and for a to-do the links from the message
- Messages of a DM to-do: Slack deletes DMs and group DMs after a few months, and then the link leads nowhere. A
  card made from a to-do in a DM or group DM keeps the verbatim text of the saved message and of every reply in its
  thread (`slack_read_thread`), one paragraph per message: `Bob, 2026-11-21 10:42: <text>`. No attachments, only
  their names. This is the one exception to "quote briefly".
- A to-do that is not a request gets a title that names it instead of an action: "Article: retry patterns for event
  consumers", "Note: staging deploys are frozen until Monday".
