---
created: 2026-11-22
updated: 2026-11-22
status: implemented
format: 2
---

# Inbox: capture into Notion and fast processing

A new skill in `daily-workflow`: collect in one place (status Inbox in the Notion ✅ GTD database) everything from Slack, GitHub and Gmail that should land in the inbox, then process those cards as fast as possible.

## Context

The briefing reads Slack, GitHub and Gmail, but only to plan the day: nothing of it stays in the GTD system. Things that need action are spread over several apps. Goal: one place (status Inbox in Notion ✅ GTD) that receives everything it should, followed by fast GTD processing of the cards, so the Inbox ends up empty.

## Facts

### Plugin

- The plugin has two skills, `briefing` and `worklog`, sharing the CLI `scripts/worklog.py` with commands such as `dates`, `github`, `render-plan`. Source: `plugins/daily-workflow/scripts/worklog.py`
- `worklog github` already returns `review_requested`, `team_repo_prs` and `my_prs`. Source: `skills/briefing/references/sources.md`
- The briefing already has the Slack queries (DMs, channels, mentions, `is:saved`) and the Gmail query, plus the rule "a reply or a reaction = handled". Source: `sources.md` sections Slack and Gmail
- The config has `[notion].view_inbox`, but no skill uses it. Source: `config.example.toml`
- Per-run state fits into `~/.ai/worklog/state/`. Source: README, Worklog layout
- `render-plan` renders a fixed HTML template from JSON, without JavaScript, escapes text and prints the `open …` command for the host. Source: `scripts/wl/plan.py`
- The spec components store answers in `localStorage` and generate a prompt to copy. Source: `.agents/docs/specs/assets/global-components.js`
- A page opened on the host through `file://` cannot write a file into `~/.ai/worklog`. A downloaded file lands in the host's Downloads, outside the container. Source: browser model, README (`open` command on the host)

### Notion

- Status has the value Inbox; a card without Status, Category or Estimate lands in the Inbox view. Source: `gtd-rules.md`
- Current rule: never change Notion without consent, never create new projects, tags and projects only from existing options. Source: `gtd-rules.md` Rules for changes
- The card URL field is available in SQL as `userDefined:URL`; SQL mode has an hourly limit. Source: `gtd-rules.md` Connection

### Connectors

- Slack search has no unread filter; the connector has no tool to mark messages as read. It has `slack_send_message_draft` and `slack_add_reaction`. Source: Slack MCP tool descriptions
- Gmail is not signed in in this session (only `authenticate` is available). Source: MCP tool list

## Out of scope

- Changes to the briefing: capture runs manually only ([D2](#d2)).
- Jira as an Inbox source ([D3](#d3)).
- Draft replies and reactions in the sources ([D10](#d10), [D14](#d14)).
- Sending messages, emails or PR comments.
- The GTD model in Notion (statuses, fields).

## Decision log

<a name="d1"></a>
### D1: How to split the skill?

Round 1 · from Q1 · topic: Shape

**Chosen: A, One inbox skill with two modes** (recommended). `/daily-workflow:inbox` captures and immediately proposes the processing, `/daily-workflow:inbox process` only processes. One place for the rules and the state.

Why: One place for the source rules and the cursor state. Capture flows straight into processing, and `process` is enough when only processing is needed.

<details>
<summary>Not chosen (2)</summary>

- **B, Two separate skills.** E.g. `capture` and `process`. Clearer names, but duplicated source and Notion rules.
- **C, A step in the briefing.** The briefing captures into the Inbox first. Fewer commands, but the briefing gets longer and the inbox cannot be run on its own during the day.

</details>

<a name="d2"></a>
### D2: When does capture run?

Round 1 · from Q2 · topic: Shape

**Chosen: A, Manually** (recommended). Only the command. Full control, no background cost.

Why: Full control and no background token cost.

<details>
<summary>Not chosen (2)</summary>

- **B, Manually + at the start of the briefing.** The briefing captures first (without processing), then plans with the full picture.
- **C, Periodically (/loop or schedule).** The Inbox is always fresh, but it runs without the user and costs tokens.

</details>

<a name="d3"></a>
### D3: Which sources to capture?

Round 1 · from Q3 · topic: Sources

**Chosen: A, Slack: DMs, group DMs and mentions** (recommended).

**Chosen: B, Slack: followed channels from \[slack\].channels** (recommended). Only threads that want something from the user, not every post.

**Chosen: C, Slack: saved items (is:saved, To-dos)** (recommended).

**Chosen: D, GitHub: PRs waiting for my review** (recommended).

**Chosen: E, GitHub: my PRs that need action** (recommended). Changes requested, failing CI.

**Chosen: F, Gmail: important email** (recommended).

Why: Everything that can ask something of the user during the day. Jira stays out, because sprint tickets reach Notion through the briefing and would create duplicates.

<details>
<summary>Not chosen (1)</summary>

- **G, Jira: new tickets assigned to me.** They usually arrive through the sprint anyway, easy to duplicate.

</details>

<a name="d4"></a>
### D4: What does "unread" mean on Slack?

Round 1 · from Q4 · topic: Sources

**Chosen: A, Since the last capture, without my reply or reaction** (recommended). A cursor with the time of the last run in `~/.ai/worklog/state/`. A message drops out if the user replied in the thread or added any reaction (the same rule as in the briefing).

Why: The connector has no read state, so a cursor plus the briefing rule (reply or reaction = handled) is the closest approximation.

<details>
<summary>Not chosen (2)</summary>

- **B, Time window (since the last workday).** No state, but with several runs a day the same items come back (only deduplication stops them).
- **C, Everything in the window, including replied ones.** Nothing is missed, but a lot of noise to process.

</details>

<a name="d5"></a>
### D5: What is "important email"?

Round 1 · from Q5 · topic: Sources

**Chosen: A, Primary, unread, with a request or question to me** (recommended). As in the briefing: `in:inbox category:primary is:unread`, without GitHub/Jira notifications; the model judges whether someone wants something.

Why: The same query as the briefing, without notification mail. The model keeps only mail where someone wants something.

<details>
<summary>Not chosen (2)</summary>

- **B, Gmail's Important label.** `is:important is:unread`. Simple, but Gmail also marks newsletters as Important.
- **C, Starred only.** Full control, but needs manual starring in Gmail.

</details>

<a name="d6"></a>
### D6: How to avoid duplicates?

Round 1 · from Q6 · topic: Cards

**Chosen: C, Both.** The registry as a fast filter, the URL in Notion as the final check.

Why: The local registry quickly filters known items, and the URL check in Notion also catches cards added by hand and works after processing.

<details>
<summary>Not chosen (2)</summary>

- **A, By the source URL in the card's URL field** (recommended). Before creating, check whether any card (not only in the Inbox) has the same link to the message, PR or email. Also works after processing.
- **B, Local registry in the Worklog.** A file with the IDs of captured items. Faster, but does not know about cards added by hand.

</details>

<a name="d7"></a>
### D7: How many cards per item?

Round 1 · from Q7 · topic: Cards

**Chosen: A, One card per thread / PR / email** (recommended). Each card is one decision during processing.

Why: Each card is one decision during processing.

<details>
<summary>Not chosen (2)</summary>

- **B, One card per person or channel.** Fewer cards, but one card can hold several different actions.
- **C, Like A, but bot PRs in one card.** Renovate and similar grouped, the rest separate.

</details>

<a name="d8"></a>
### D8: Does creating cards in the Inbox need consent?

Round 1 · from Q8 · topic: Cards

**Chosen: A, No consent, only new cards with status Inbox** (recommended). The Inbox is unprocessed by definition, so creating cards there is a safe exception. No edits of existing cards without consent.

Why: The Inbox by definition holds unprocessed items, so creating cards there is a safe exception to the consent rule. Existing cards are never changed without consent.

<details>
<summary>Not chosen (1)</summary>

- **B, A list to approve before creating.** Consistent with the current rule, but in practice it is processing twice.

</details>

<a name="d9"></a>
### D9: What does a card contain?

Round 1 · from Q9 · topic: Cards

**Chosen: A, Action title + short quote + link** (recommended). E.g. "Reply to Alice about the API contract"; the body holds a short verbatim quote, author, time, channel. Source URL in the URL field. Category Work, English.

Why: An action title speeds up processing, and the quote and the link give the context without opening the source.

<details>
<summary>Not chosen (1)</summary>

- **B, Raw title from the source.** PR title / email subject / start of the message. Less interpretation, slower to process.

</details>

<a name="d10"></a>
### D10: Should anything change in the sources after capture?

Round 1 · from Q10 · topic: Cards

**Chosen: A, No** (recommended). The plugin never sends anything. Slack cannot mark messages as read anyway.

Why: The plugin never sends anything, and Slack cannot mark messages as read anyway.

<details>
<summary>Not chosen (1)</summary>

- **B, Emoji reaction on Slack.** E.g. 📥 on the captured message, visible to everyone in the channel. Replaces the cursor from Q4.

</details>

<a name="d11"></a>
### D11: What should processing look like?

Round 1 · from Q11 · topic: Processing

**Chosen: B, HTML page with a form.** All cards at once, answers pasted back as a prompt like in the specs. Fast review of many cards, but switching windows.

Why: All cards are visible at once, which is faster for a large Inbox. Answers come back as a pasted prompt like in the specs. Details in [D17](#d17)–[D21](#d21).

<details>
<summary>Not chosen (2)</summary>

- **A, AskUserQuestion, 4 cards per round** (recommended). Each question is one card, the AI proposal is the first option (Recommended), the rest are alternatives. Enter, Enter, Enter.
- **C, Table in the chat.** Proposals in a table, the user answers "ok" or corrections like "3: someday".

</details>

<a name="d12"></a>
### D12: What does the AI propose for a card?

Round 1 · from Q12 · topic: Processing

**Chosen: A, Full classification** (recommended). Status, Estimate, priority, Reminder / Due Date, optionally Project from existing options. Approved with one click.

Why: One-click approval only works with a full proposal. A card without Estimate falls back into the Inbox view.

<details>
<summary>Not chosen (1)</summary>

- **B, Status only.** Faster to read, but a card without Estimate falls back into the Inbox view (rule from gtd-rules).

</details>

<a name="d13"></a>
### D13: Which GTD outcomes are available for a card?

Round 1 · from Q13 · topic: Processing

**Chosen: A, Done now (two-minute rule) → Done** (recommended).

**Chosen: B, Next Actions with a Reminder** (recommended).

**Chosen: C, Waiting for with a follow-up date** (recommended).

**Chosen: D, Append to a person's Agenda card** (recommended). The topic goes into the body of the person's card, the Inbox card is archived.

**Chosen: E, Someday/Maybe or Icebox** (recommended).

**Chosen: F, Trash (archive the page)** (recommended).

Why: The standard GTD outcomes. Creating projects stays forbidden by the existing rule.

<details>
<summary>Not chosen (1)</summary>

- **G, Projects (new project).** The current rule forbids creating projects.

</details>

<a name="d14"></a>
### D14: What happens on "done now"?

Round 1 · from Q14 · topic: Processing

**Chosen: A, Only mark it Done (today)** (recommended). The user does it in Slack / GitHub / Gmail.

Why: The user acts in the source app; the plugin sends and drafts nothing.

<details>
<summary>Not chosen (1)</summary>

- **B, The agent prepares a draft reply.** A draft in Slack (`slack_send_message_draft`) or Gmail, nothing is sent. Faster, but longer processing.

</details>

<a name="d15"></a>
### D15: Which cards to process?

Round 1 · from Q15 · topic: Processing

**Chosen: A, The whole Inbox view** (recommended). Including cards added by hand and from the phone. Inbox zero.

Why: Inbox zero includes cards added by hand and from the phone.

<details>
<summary>Not chosen (1)</summary>

- **B, Only the cards from this capture.** Faster, but manual cards stay.

</details>

<a name="d16"></a>
### D16: In what order are cards shown?

Round 1 · from Q16 · topic: Processing

**Chosen: A, Blocking others first** (recommended). Someone is waiting (a direct question, a review), then cards with a deadline, then the rest, oldest first.

Why: Unblocking others first, then deadlines, then the rest oldest first.

<details>
<summary>Not chosen (2)</summary>

- **B, Chronologically.** Oldest first, predictable.
- **C, Grouped by source.** Slack, PRs, email. Easier to keep the context.

</details>

<a name="d17"></a>
### D17: How do the answers from the page get back into the session?

Round 2 · from Q17 · topic: HTML page

**Chosen: A, Prompt to copy** (recommended). Like in the specs: a Copy button, paste into the session. Answers in `localStorage`, so a page reload keeps them. Works through `file://`.

Why: The only option that works from `file://` on the host without moving files or running a server.

<details>
<summary>Not chosen (2)</summary>

- **B, Downloaded JSON file.** Less text in the chat, but the file lands in the host's Downloads and has to be moved into the container.
- **C, Local HTTP server in the container.** Saved with one click, but needs an exposed port and a background process.

</details>

<a name="d18"></a>
### D18: What can be changed on a card on the page?

Round 2 · from Q18 · topic: HTML page

**Chosen: A, GTD outcome + fields prefilled with the AI proposal** (recommended). A radio with the outcome ([D13](#d13)), below it Estimate, priority, Reminder / Due Date, Project prefilled with the proposal and editable. A text note.

Why: The proposal makes approval one click, and editable fields allow corrections without writing notes.

<details>
<summary>Not chosen (2)</summary>

- **B, GTD outcome only.** The AI sets the fields, corrections only through the note. Faster, less control.
- **C, Accept / reject the proposal.** Fastest, but every correction goes through the note.

</details>

<a name="d19"></a>
### D19: Who renders the page?

Round 2 · from Q19 · topic: HTML page

**Chosen: A, CLI with a fixed template** (recommended). The skill writes a JSON with the cards and proposals, a new command `worklog render-inbox` produces the HTML (like `render-plan`). Content from Slack and email is escaped, the look is always the same.

Why: Escaping untrusted source content and a stable form need a fixed template, the same pattern as `render-plan`.

<details>
<summary>Not chosen (1)</summary>

- **B, The model writes HTML every time.** No new code, but a risk of injecting source content and an inconsistent look.

</details>

<a name="d20"></a>
### D20: Apply the pasted answers immediately?

Round 2 · from Q20 · topic: HTML page

**Chosen: A, Yes, the form is the consent** (recommended). After pasting, the agent changes the cards and shows a short summary. Cards without an answer stay in the Inbox.

Why: Filling in the form is an explicit approval, so the consent rule for Notion changes is met.

<details>
<summary>Not chosen (1)</summary>

- **B, A summary to confirm first.** An extra safeguard, but the same thing a second time.

</details>

<a name="d21"></a>
### D21: What about cards that do not follow the Notion rules?

Round 2 · from Q21 · topic: HTML page

**Chosen: A, A rename proposal in the form** (recommended). The AI proposes a better title as an editable field, applied together with the outcome.

Why: Manual cards often have vague titles; a proposed action title is approved in the same click.

<details>
<summary>Not chosen (1)</summary>

- **B, Leave titles alone.** Processing only changes fields, the title stays.

</details>

<a name="d22"></a>
### D22: How long to keep the local registry of captured items?

Round 2 · from Q22 · topic: Registry

**Chosen: A, 30 days, then prune** (recommended). Older items drop out through the cursor from [D4](#d4) anyway, and the file does not grow.

Why: The cursor already excludes older items, so 30 days is enough as a fast filter ([D6](#d6)).

<details>
<summary>Not chosen (1)</summary>

- **B, Forever.** Full history in the Worklog git, the file grows.

</details>
