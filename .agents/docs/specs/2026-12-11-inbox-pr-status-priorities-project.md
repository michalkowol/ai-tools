---
created: 2026-12-11
updated: 2026-12-11
status: implemented
format: 2
---

# Inbox: PR state at processing, priorities, editable project and Today without a Reminder

Processing reads the live state of every PR: an approval lowers the priority, a direct ask on Slack raises it, a merged PR goes to Trash. Also the P4 priority, a project that can be edited on the page, and Today without a Reminder on today.

## Context

Inbox creates a PR card once and never checks the PR again. The card of a merged PR still gets a review proposal, and a PR that someone already approved has the same priority as a PR whose author is waiting. Five changes:

1. Processing checks the state of the PR. When someone already approved it, the priority drops (to P4, [D13](#d13)). When someone asked me directly on Slack, the priority is P1, also with an approval. Both are clearly visible in the card.
2. A merged PR gets the proposal Trash.
3. Picking Today does not add a Reminder on today.
4. Notion has a new priority, P4.
5. A project can be added to a card, but it cannot be edited on the page. It has to be editable.

## Facts

### PRs in the Inbox today

- `worklog github` returns only open PRs (queries with `is:open`): `review_requested`, `my_prs`, `team_repo_prs`. A merged PR is not in it. Source: `plugins/daily-workflow/scripts/wl/github.py`, `gather()`
- Every PR already has `review_decision`, `latest_reviews` (author, state, time), `review_requested`, `requested_from_me_directly` and `ci`. It has no PR state and no merge date. Source: `github.py`, `PR_FIELDS` and `slim()`
- "A PR is captured once; its card carries the state at capture time." Source: `skills/inbox/references/capture.md`, GitHub
- Processing reads the Inbox from Notion and does not refresh the PR state. It opens `worklog github` only for the size, when the card has no file count. Source: `skills/inbox/SKILL.md`, Process 1-3; `references/processing.md`, Proposal rules
- Priority: "one of P1, P2, P3. P1 for a review when the author is blocked." Reminder: "today for blocking items". Source: `references/processing.md:86` and the Reminder rule
- Small PRs waiting for review (fewer than 10 files): capture skips them, also on a direct request in GitHub, and processing proposes Trash. Source: `capture.md`, GitHub; `processing.md`; spec `2026-11-24-inbox-small-prs-and-pr-estimate.md`
- One candidate per thread, PR or email, keyed by the source URL. A Slack message that asks for a review and the PR itself are two candidates and two cards. Source: `SKILL.md`, Capture 3; `capture.md`, Card
- Capture drops a Slack thread when I replied after the message or added a reaction to it. Source: `capture.md`, Slack

### The page

- An entry shows "someone is waiting", the age, the original title with the source, the cards with their fields, the two-minute box and the reason line. It has no marks for the PR state. Source: `scripts/wl/assets/inbox-components.js`, `renderEntry()`
- Order of the entries: two-minute rule, then `waiting_on_me`, then entries with a Due Date, the rest oldest first. Source: `scripts/wl/inbox.py`, `order()`
- Picking Today or Today candidates on a card without a Reminder sets the Reminder to today. Source: `assets/inbox-logic.js`, `setField()`; spec `2026-11-27-inbox-dates-and-calendar.md`, D6
- The list of priorities on the page is `['P1', 'P2', 'P3']`; the Notion model in the skill also knows only P1, P2 and P3. Source: `assets/inbox-logic.js:18`; `skills/morning/references/gtd-rules.md:18` and `:39`
- The project is on the page only when the card has one, as a field without editing ("Change the project with a note for AI"). A card without a project shows no field. The project changes only through the note for AI. Source: `assets/inbox-components.js:334-336` and `:213`
- The page JSON has no list of projects. Processing fetches the Project options from the database schema only to propose a project. Agenda and the Reference file have lists in the JSON (`agenda_cards`, `knowledge_files`) and are choice lists on the page. Source: `SKILL.md`, Process 2; `processing.md`, Page JSON; `inbox-components.js`, `renderFields()`
- Rule: tags and projects only from existing options, never create a project. Source: `SKILL.md`, Ground rules; `gtd-rules.md`, Rules for changes

### Notion

- The Tags field already has the option P4. Source: the user's message, 2026-12-11

### GitHub and Slack

- `gh pr view <url> --json` has the fields `state`, `mergedAt`, `closed`, `closedAt`, `latestReviews`, `reviewDecision`, `reviewRequests`, `isDraft`, `author`. Source: field list of `gh pr view --json`, gh 2.45.0
- The PR state is OPEN, CLOSED or MERGED. `latestReviews` gives the last review of every person (APPROVED, CHANGES_REQUESTED, COMMENTED, DISMISSED). `reviewDecision` is APPROVED only when the branch rules are met. Source: GitHub GraphQL: `PullRequestState`, `PullRequestReviewState`, `PullRequestReviewDecision`
- A Slack search for the phrase `"<repo>/pull/<n>"` finds the messages with a link to that PR in DMs and in channels. A result gives the author, the time and the permalink, and the results are paged. Source: checked with the Slack connector, 2026-12-11
- The search does not see Slack Connect channels. Source: `capture.md`, Slack

## Out of scope

- Cards that already left the Inbox (Next Actions, Waiting for and others): their priority and status are not refreshed.
- The day plan (Morning) and its rules for PRs.
- Changes in GitHub and Slack: both sources are only read.
- The PR state between building the page and apply: apply uses what is on the page.
- The AI proposing a project that does not exist yet: it still proposes only existing options. A new project comes only from a name typed on the page ([D14](#d14)).

## Decision log

<a name="d1"></a>
### D1: What does "someone already approved" mean?

Round 1 · from Q1 · topic: Approval

**Chosen: A, At least one current approval by someone else** (recommended). The last review of that person is APPROVED. In a repo with two required approvals the priority drops after the first one.

Why: The request says "someone already approved", so the first approval by another person is enough. It is about other people's PRs that wait for my review.

<details>
<summary>Not chosen (1)</summary>

- **B, GitHub counts the PR as approved.** The review decision is APPROVED, so the PR has as many approvals as the branch requires. With two required, one approval changes nothing.

</details>

<a name="d2"></a>
### D2: What does an approval change besides the priority?

Round 1 · from Q2 · topic: Approval

**Chosen: A, The entry is no longer urgent** (recommended). No "someone is waiting", no place at the front of the queue and no Reminder on today. The author is no longer blocked by me.

Why: After an approval the author is not blocked by me, so the entry loses what marks a blocking item.

<details>
<summary>Not chosen (1)</summary>

- **B, Only the priority P3.** The order on the page and the Reminder as today.

</details>

<a name="d3"></a>
### D3: What counts as a direct ask on Slack?

Round 1 · from Q3 · topic: Slack

**Chosen: A, A DM or group DM to me** (recommended).

**Chosen: B, An @mention of me next to the link, in any channel** (recommended).

Why: Direct means addressed to me: a message with a link to the PR, from anyone but me, sent after the PR was opened. A post to a team channel is a request to the team.

<details>
<summary>Not chosen (1)</summary>

- **C, A post with the link in a followed channel, without a mention.** A request to the team, not to me. It raises every PR posted to such a channel to P1.

</details>

<a name="d4"></a>
### D4: When does Inbox look for the ask on Slack?

Round 1 · from Q4 · topic: Slack

**Chosen: A, At processing, for every PR waiting for review in the Inbox** (recommended). One search for the link per PR. It works for old cards, for asks sent after capture and for asks I already answered ("ok, will look"). A few more queries per run.

Why: A search at processing also finds asks that capture never sees; the cost is one search per PR waiting for review.

<details>
<summary>Not chosen (1)</summary>

- **B, Only at capture.** When a captured thread has a link to the PR, capture adds the ask to the PR card. No extra queries, but it misses later asks and the ones I answered, because capture drops such threads.

</details>

<a name="d5"></a>
### D5: The ask on Slack and the PR are two cards today. What happens to the Slack card?

Round 1 · from Q5 · topic: Slack

**Chosen: A, One card: the PR** (recommended). Capture creates no card for such a message, the ask is shown on the PR card. A Slack card that is already in the Inbox gets the proposal Trash with the reason "covered by the PR card".

Why: The ask and the PR are one thing to do. It applies to a message that only asks for a review of a PR that has its own card.

<details>
<summary>Not chosen (2)</summary>

- **B, Two cards, the Slack one to Trash.** Capture unchanged. Processing proposes Trash for the Slack card when the PR has a card in the same Inbox.
- **C, No change.** Both cards stay, each with its own proposal.

</details>

<a name="d6"></a>
### D6: A small PR (fewer than 10 files) that someone asked about directly on Slack?

Round 1 · from Q6 · topic: Slack

**Chosen: A, Exception: a card with P1** (recommended). When capture sees the ask in the captured messages, it creates the PR card despite the size. Processing does not propose Trash for a small PR with an ask.

Why: A direct ask wins over the small PR rule (D4 of `2026-11-24-inbox-small-prs-and-pr-estimate.md`, where every small PR went to the recurring code review card).

<details>
<summary>Not chosen (1)</summary>

- **B, No exception.** A small PR still has no card. The Slack message gets a normal card.

</details>

<a name="d7"></a>
### D7: Where are the approval and the Slack ask clearly visible?

Round 1 · from Q7 · topic: Page

**Chosen: A, Marks on the entry on the page** (recommended). Coloured marks under the entry title: "Approved by bob", "Asked on Slack by Alice" with a link to the message, "Merged". The reason for the priority is also in the reason line.

Why: The reason for the priority is visible at a glance where the entry is processed, and Notion keeps no state that goes out of date.

<details>
<summary>Not chosen (2)</summary>

- **B, Marks on the page and a line in the Notion card.** Like A, and apply appends a line to the card body, e.g. "Asked on Slack by Alice, 2026-12-10" with a link. It is visible later in Notion, but it is the state of the processing day.
- **C, Only the reason line.** The look of the page does not change.

</details>

<a name="d8"></a>
### D8: A PR closed without a merge?

Round 1 · from Q8 · topic: PR state

**Chosen: A, Trash, like a merged one** (recommended). There is nothing to review. Reason: "PR closed".

Why: A closed PR has nothing to review.

<details>
<summary>Not chosen (1)</summary>

- **B, The normal proposal.** A closed PR is sometimes reopened.

</details>

<a name="d9"></a>
### D9: An open PR that I already reviewed?

Round 1 · from Q9 · topic: PR state

**Chosen: A, Trash** (recommended). Reason: "already reviewed by you". The review is done, the card is out of date.

Why: The review is done. It applies when my last review is an approval or a request for changes and nobody asked me again; a comment alone does not count.

<details>
<summary>Not chosen (2)</summary>

- **B, Done.** The card goes to Done (today), although the review may be a few days old.
- **C, No change.** My review does not change the proposal.

</details>

<a name="d10"></a>
### D10: My own PRs in the Inbox?

Round 1 · from Q10 · topic: PR state

**Chosen: A, Only merged or closed → Trash** (recommended). The rest as today: the card carries the state from capture.

Why: Only the rule that was asked for applies to my own PRs (cards like "Fix failing CI…" or a PR waiting for review for more than a day).

<details>
<summary>Not chosen (1)</summary>

- **B, The proposal from the live state.** The reason for the card is gone (CI green, a review arrived) → Trash. An approval and green CI → two-minute rule: "Merge". More rules and a higher risk of a wrong proposal.

</details>

<a name="d11"></a>
### D11: What happens to the Reminder when Today is picked?

Round 1 · from Q11 · topic: Today

**Chosen: A, It is not set, and a Reminder on today is cleared** (recommended). Picking Today adds no Reminder. A Reminder equal to today's date, e.g. from the AI proposal, is removed. Other dates stay.

Why: The status Today already says when; a Reminder on today adds nothing, also when the AI proposed it.

<details>
<summary>Not chosen (1)</summary>

- **B, It is only not set.** A Reminder that the AI proposed for today stays, I clear it by hand.

</details>

<a name="d12"></a>
### D12: Does the same apply to Today candidates?

Round 1 · from Q12 · topic: Today

**Chosen: B, Yes, the same.** Both statuses without a Reminder on today.

Why: Both statuses follow one rule. With [D11](#d11) this replaces D6 of `2026-11-27-inbox-dates-and-calendar.md`, where picking Today or Today candidates without a Reminder set it to today.

<details>
<summary>Not chosen (1)</summary>

- **A, No, only Today** (recommended). Today candidates still gets a Reminder on today.

</details>

<a name="d13"></a>
### D13: When does the AI propose P4?

Round 1 · from Q13 · topic: P4

**Chosen: B, A PR with an approval gets P4 instead of P3.** P4 then means "someone else already covered it".

Why: P4 marks a review that someone else already covered, so it replaces the P3 of the request. The page has P4 in the list of priorities whatever the answer.

<details>
<summary>Not chosen (1)</summary>

- **A, Never on its own, I pick it by hand** (recommended). The AI proposes P1–P3 as today.

</details>

<a name="d14"></a>
### D14: How is the project changed on the page?

Round 1 · from Q14 · topic: Project

**Chosen: B, The list and typing a new one.** Like A, plus an own name, and apply creates the option in Notion. It changes the rule "never create a project".

Why: The project can be changed, removed or typed as a new name on the page. A name typed on the page is the one exception to "never create a project".

<details>
<summary>Not chosen (1)</summary>

- **A, A list of the existing projects** (recommended). The Project field is a list like Agenda: the options from Notion and "no project", shown also on a card without a project. Processing writes the options into the page JSON. A new project cannot be created.

</details>

<a name="d15"></a>
### D15: Where does the live state of a PR come from?

After implementation · 2026-12-11 · topic: PR state

**Choice:** From a new command, `worklog inbox prs`: the source URLs of the Inbox entries on stdin, one `gh pr view` per PR. It returns the state, the approvals, my own review, the size, the phrase for the Slack search, the reason for Trash and the marks for the page. The size also replaces `worklog github` as the fallback for the estimate of a card without a file count.

Why: No decision covered it. `worklog github` lists only open PRs, and one command keeps every rule that needs no judgement in code and under test.

<a name="d16"></a>
### D16: Which review of a person counts as their last one?

After implementation · 2026-12-11 · topic: Approval

**Choice:** The last approval, request for changes or dismissal. A comment after an approval does not cancel it, and a dismissed approval does not count. The PR author and I are never "someone else".

Why: [D1](#d1) and [D9](#d9) speak of the last review. GitHub keeps an approval valid after a later comment, and the list of latest reviews would show the comment instead.

<a name="d17"></a>
### D17: In what order do the PR rules apply?

After implementation · 2026-12-11 · topic: PR state

**Choice:** The first one that fits: merged or closed → Trash; already reviewed by me → Trash; a direct ask → P1, urgent, never Trash as a small PR; a small PR → Trash as before; an approval by someone else → P4, not urgent; otherwise as before.

Why: The decisions give single rules. A merged PR needs nothing whatever else is true, and the ask wins over the size ([D6](#d6)) and over an approval (the request).

<a name="d18"></a>
### D18: Does "nobody asked me again" include Slack?

After implementation · 2026-12-11 · topic: PR state

**Choice:** Yes. A PR I already reviewed stays a task when a direct ask on Slack is newer than my review.

Why: [D9](#d9) does not say where the new ask comes from; an ask on Slack after my review is an ask to look again.

<a name="d19"></a>
### D19: How is the direct ask searched, and which message counts?

After implementation · 2026-12-11 · topic: Slack

**Choice:** Two searches per open PR of someone else, for the phrase `"<repo>/pull/<n>"` since the PR was opened: one in DMs and group DMs, one with a mention of me in any channel. Every hit that is not from me counts, also one I already answered, and the newest one is shown. A failed search is reported as a missing source and the PRs are proposed without asks.

Why: [D3](#d3) and [D4](#d4) name what counts and when to search, not how. The link in a DM or next to a mention is the ask, so no judgement of the text is needed.

<a name="d20"></a>
### D20: Which marks are there, and how do they reach the page?

After implementation · 2026-12-11 · topic: Page

**Choice:** The entry in the page JSON has `marks`, shown right under the original title: "Approved by \<logins>" (olive), "Asked on Slack by \<name>" with a link to the message (clay), "Merged", "Closed" and "Reviewed by you" (dark). My own open PRs get no approval mark.

Why: [D7](#d7) gives three examples; the other two reasons for Trash need a mark too. An approval changes nothing for my own PRs ([D10](#d10)).

<a name="d21"></a>
### D21: How does capture treat a message that asks for a review?

After implementation · 2026-12-11 · topic: Slack

**Choice:** A message with a link to a PR among the DMs, group DMs and mentions of the capture window is a direct ask, also when I already replied to it. It gets no card when it only asks for the review and the PR gets a card in this capture or already has one (registry or Notion); its permalink is recorded so it is not looked at again. A message that asks for more, or about a PR without a card, is a candidate as before. At processing a Slack entry goes to Trash only when its PR has an entry in the same Inbox.

Why: [D5](#d5) and [D6](#d6) do not say what "has its own card" and "only asks" mean. A reply on Slack does not do the review, so the ask still counts.

<a name="d22"></a>
### D22: How does the project list work on the page and at apply?

After implementation · 2026-12-11 · topic: Project

**Choice:** Processing writes the existing options into the page JSON as `projects`, and the renderer drops a proposed project that is not in it. The list has "no project", the existing projects and "New project…", which asks for a name. A typed name that differs from an existing project only in case or spacing picks that project, and commas are removed. Apply creates the option only when Notion has none: first by setting it on the card, and when Notion rejects that, by a schema change that lists every existing option.

Why: [D14](#d14) allows a new project only from a typed name. Dropping unknown proposals keeps the AI from adding one, and a near duplicate would split one project in two.
