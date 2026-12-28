---
created: 2026-12-28
updated: 2026-12-28
status: implemented
format: 2
---

# risk-review: a table of next steps, a page without Intent, Evidence and Review record

The answer in the session ends with a table of what I have to do now and a list of the next pages to open. Three sections leave the page: Design, the diff and the prompt stay.

## Context

After a review or after `apply` it is not visible at once what to do next and which page to open next. The page starts with Intent and Evidence, but I read Design and go on to the code, so these sections and the Review record only take up space.

Settled in the request: the session always gives the next steps, preferably as a table, and a list of the next `open` commands. The sections Intent, Evidence and Review record leave the page together with their links in the side panel. Design stays as it is, with the diagrams and the check questions; the only addition is the paragraph from [D9](#d9).

The spec changes earlier decisions:

- D7, D8, D9, D16 and D44 in [2026-12-10-risk-based-code-review](2026-12-10-risk-based-code-review.md): Intent at the start of the page, the sources of the intent, Evidence and the Review record.
- The decisions about the layout of Evidence and the Review record in [2026-12-11-risk-review-evidence-layout-and-long-paths](2026-12-11-risk-review-evidence-layout-and-long-paths.md).
- D14 in [2026-12-22-risk-review-diagrams-hover-viewed](2026-12-22-risk-review-diagrams-hover-viewed.md): the place of Viewed files in the Review record.

## Facts

### The answer in the session

- The queue ends with one line per PR and a separate `open …` block for every PR. There is no table and no order. Source: `plugins/risk-review/skills/review/SKILL.md`, Queue, step 6
- After `apply` the session gives the `gh api` command and then the link to the review in the state `PENDING`. It says nothing about other PRs. Source: `SKILL.md`, Apply, step 4
- The script knows the number of lines to read, the CI state and the `open` command of a PR, and writes the comments to send to `payload-v<N>.json`. Source: `plugins/risk-review/scripts/risk_review.py`, `cmd_start`, `cmd_render`, `cmd_payload`
- Viewed, acceptances and comments are only in the localStorage of the browser. The session sees of them only what is in the pasted prompt. Source: `plugins/risk-review/README.md`, Folder
- The prompt exists only when there are comments. A review without comments therefore ends without a trace in the session. Source: D44 in the spec of 2026-12-10

### The page

- The order: header, Intent, Evidence, Design, the groups of the diff, comments on the whole review, Review record, Prompt. Source: `plugins/risk-review/assets/review.js:1209`
- The header already has one or two sentences about the whole change (`summary`), independent of Intent. Source: `review.js`, `header`
- CI, behaviours without a test and weak tests are shown only in Evidence. Source: `review.js`, `evidenceBox`
- The side panel shows the progress ("N of M left") independently of the Review record. Source: D12 in `2026-12-21-risk-review-comment-markers-in-file-list.md`
- AI findings have their own `evidence` field (the proof of the bug). It is not the Evidence section and it stays. Source: `risk_review.py`, `clean_findings`
- The script treats the description of the change as written when the LLM file has any of the parts intent, evidence, design. Source: `risk_review.py`, `OVERVIEW`, `needs_overview`
- Intent, Evidence and the Review record are also in the descriptions of the plugin, the skill and the marketplace and in both READMEs. Source: `plugin.json`, `SKILL.md`, `marketplace.json`, `README.md`, `plugins/risk-review/README.md`

## Out of scope

- The html-review plugin.
- Levels, groups, risk colours and the rest of the Design section.
- Approving and publishing a review by the skill: I still do this in GitHub.

## Decision log

<a name="d1"></a>
### D1: When does the table of next steps appear? An example row: `org/shop#412` · "Add filters" · "Review: 120 lines to read, 2 AI findings".

Round 1 · from Q1 · topic: Next steps

**Chosen: A, At the end of every answer of the skill** (recommended). After the review of the queue, after the review of one PR, after `apply` and after `gh api` was run. It is always clear what comes next.

Why: The request is to always get the next step, so no answer of the skill ends without it.

<details>
<summary>Not chosen (1)</summary>

- **B, Only after the review of the queue and after apply.** Less text for a single PR, but after sending the comments I have to remember the next step myself.

</details>

<a name="d2"></a>
### D2: Which PRs are in the table?

Round 1 · from Q2 · topic: Next steps

**Chosen: A, The whole queue, only PRs that wait for my move** (recommended). One row per PR with one next step. After `apply` for one PR the rest of the queue is visible too. Needs a few reads from GitHub for every answer.

Why: The table is a list of things to do; a PR without a step for me would only make it longer.

<details>
<summary>Not chosen (2)</summary>

- **B, The whole queue, also PRs without a step for me.** The full picture, with skipped and finished ones. The table is longer and the step to take is harder to find.
- **C, Only the PRs the answer is about.** The cheapest. After `apply` it is not visible which PR is next.

</details>

<a name="d3"></a>
### D3: How is the list of the next `open` commands shown? Today every PR has its own block with the command. In a terminal a long path in a table cell wraps and is hard to copy.

Round 1 · from Q3 · topic: Next steps

**Chosen: A, Under the table, a separate block for every command, in the order of the table** (recommended). I copy one page at a time. The number of the table row stands above the block.

Why: I open one page at a time, and a command in its own block copies without line breaks.

<details>
<summary>Not chosen (2)</summary>

- **B, Under the table, one block with all commands.** The shortest. Pasting the whole block opens all pages at once.
- **C, As a column of the table.** Everything in one place, but long commands wrap.

</details>

<a name="d4"></a>
### D4: In what order are the PRs?

Round 1 · from Q4 · topic: Next steps

**Chosen: A, Started ones first, then from the shortest read** (recommended). At the top the PRs with comments to send or publish. The rest ascending by the number of "Read line by line" lines.

Why: Finishing what is started and then the short reads clears the queue fastest.

<details>
<summary>Not chosen (2)</summary>

- **B, Started ones first, then from the one waiting longest.** Authors wait less, but a large PR can block the start of the list.
- **C, Started ones first, then from the riskiest.** I read the most important ones with a fresh mind. Small PRs wait longer.

</details>

<a name="d5"></a>
### D5: Does the page show the next step too? The page is static: it does not know the other PRs and does not see what happened in GitHub.

Round 1 · from Q5 · topic: Next steps

**Chosen: A, No, only the session** (recommended). One source, always current. The page keeps the "Copy prompt" button.

Why: Only the session can read the current state of the queue.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, one line in the Prompt section.** For example "Paste the prompt into the session" after copying, or "No comments: approve the PR in GitHub" with a link when everything is reviewed.

</details>

<a name="d6"></a>
### D6: What happens to the CI result when there is no Evidence?

Round 1 · from Q6 · topic: Removed sections

**Chosen: A, Only in the table in the session, when CI is red** (recommended). The page stays clean, and I know before opening it that the build fails.

Why: A red build matters when choosing what to do next, not while reading the code.

<details>
<summary>Not chosen (2)</summary>

- **B, One line in the page header, when CI is red.** Visible while reading. The state is from the time of the review, so it can be out of date.
- **C, It goes away completely.** The simplest. I check the CI state in GitHub.

</details>

<a name="d7"></a>
### D7: What happens to behaviour changes without a test and to weak tests? Today they are only in Evidence.

Round 1 · from Q7 · topic: Removed sections

**Chosen: A, An AI finding at the line, when the missing test is a real risk** (recommended). An ordinary `risk` finding with evidence that I accept or reject. Small gaps do not reach the page.

Why: A gap that matters appears where I read the code and can go to the author like any other finding.

<details>
<summary>Not chosen (1)</summary>

- **B, They go away completely.** The least content. I learn about gaps in the tests only by reading the code.

</details>

<a name="d8"></a>
### D8: Does the AI still read the intent of the change (PR description, ticket, spec)?

Round 1 · from Q8 · topic: Removed sections

**Chosen: A, Yes, as context for Design and the findings** (recommended). Without its own section. The AI knows what the change is meant to do, so it describes it better and finds more bugs.

Why: Only the section goes away; the knowledge behind it still improves Design and the findings.

<details>
<summary>Not chosen (2)</summary>

- **B, Only the PR description and the linked issues.** Faster, without looking for the ticket and the spec.
- **C, No.** The cheapest. Design describes only what is visible in the code.

</details>

<a name="d9"></a>
### D9: Where does the information go that the diff does not do what it was meant to, or does more?

Round 1 · from Q9 · topic: Removed sections

**Chosen: A, A short paragraph at the start of Design, only when they differ** (recommended). I read Design anyway, so I will not miss it. When everything matches, there is nothing.

Why: Design is the part I always read, and a change that matches its intent needs no text about it.

<details>
<summary>Not chosen (2)</summary>

- **B, A question to the author in the AI findings.** Ready to send at once, but a finding has to belong to a file.
- **C, Nowhere.** The page describes only what is in the diff.

</details>

<a name="d10"></a>
### D10: Does the Review record go away from the prompt too? Today the prompt holds a list of the files read, skimmed, accepted and left, and the session repeats it in one line.

Round 1 · from Q10 · topic: Removed sections

**Chosen: A, Yes, it goes away everywhere** (recommended). The prompt holds only comments. The progress is visible in the side panel ("N of M left").

Why: The record is not used. The accepted cost: the session does not know how far the reading got, so the table cannot say it.

<details>
<summary>Not chosen (1)</summary>

- **B, The prompt keeps one line with the number of files left to review.** The table can then say "finish reading: 3 files". The session has no other source for this.

</details>

<a name="d11"></a>
### D11: What is the "Accept N files on evidence" button of the Skip level called? Without the Evidence section the name refers to something that is not on the page.

Round 1 · from Q11 · topic: Removed sections

**Chosen: A, "Accept N files without reading"** (recommended). Says directly what the click does.

Why: The name matches what the click does.

<details>
<summary>Not chosen (1)</summary>

- **B, No change.** Fewer changes, but the name is misleading.

</details>

<a name="d12"></a>
### D12: Who works out the table of next steps?

After implementation · 2026-12-28 · topic: Next steps

**Choice:** A new read-only command `risk_review.py next <root>`. It reads the queue, my reviews and the CI state from GitHub and the pages in the workspace, and prints the rows in order; the agent only formats them.

Why: The order and the state of a PR are the same every time and can be tested, and the agent does not repeat several `gh` calls per PR.

<a name="d13"></a>
### D13: Which next steps are there?

After implementation · 2026-12-28 · topic: Next steps

**Choice:** Four, in this order: `finish` (a pending review to publish in GitHub), `send` (a payload that was not posted), `read` (a page to review), `review` (no page yet, or new commits). A PR has the first one that applies. `finish` and `send` are the "started" ones of [D4](#d4).

Why: The session cannot see what was read on a page, so only a payload and a pending review show that a review was started.

<a name="d14"></a>
### D14: Which PRs outside the queue are in the table?

After implementation · 2026-12-28 · topic: Next steps

**Choice:** A PR reviewed by its URL or `owner/repo#n`, while it is open and I have not submitted a review since the version on the page was made. PRs opened by bots are never in the table.

Why: Such a PR is not among the review requests in GitHub, so it would disappear from the table right after its review.

<a name="d15"></a>
### D15: Which commands stand under the table besides `open`?

After implementation · 2026-12-28 · topic: Next steps

**Choice:** Also the `gh api` command of comments not posted yet and `/risk-review:review <PR>` for a PR without a current page. A pending review has a link in the table instead of a command.

Why: Every row that needs a command has it ready to copy.

<a name="d16"></a>
### D16: Where are the numbers of a page kept for the table?

After implementation · 2026-12-28 · topic: Next steps

**Choice:** `render` writes the number of lines to read and of AI findings to `review.json`. A page rendered by an older version has no numbers; its row leaves them out and stands after the other pages to read.

Why: The table does not need to open the page, and existing pages still work.

<a name="d17"></a>
### D17: What does the LLM file hold for a diff that differs from its intent?

After implementation · 2026-12-28 · topic: Removed sections

**Choice:** The field `design.mismatch`, shown in a frame above the text of Design. The fields `intent` and `evidence` of older LLM files are ignored.

Why: A separate field keeps the paragraph visible and out of the page when there is nothing to say.
