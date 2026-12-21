---
created: 2026-12-21
updated: 2026-12-21
status: implemented
format: 2
---

# risk-review: a file tree with comment markers, group tabs and a Comments tab

The file list at the side of the risk-review page shows at a glance which files have LLM findings or my comments, as GitHub does: a comment icon in a directory tree, the groups as tabs, and a Comments tab that lists every finding and comment.

## The chosen layout

```
[ Files (11) ]  Comments (7)
[ Production 7 • ][ Test 2 • ][ Other 2 ]
5 of 7 left in Production · LLM: 4 waiting · You: 1

Read line by line (4)
▾ shop/src/main/java/shop
  ▾ auth
     ●  Permissions.java           [c]  +12/−0
  ▾ orders
     ✓  OrderMapper.java                +5/−1
     ·  RefundPolicy.java               +22/−0
     ·  RefundService.java         [c]  +40/−3
Skim (2)
▾ web/src/ui
     ✓  RefundButton.tsx           [c]  +8/−2      (grey: everything handled)
     ·  RefundDialog.tsx                +15/−4
Skip (1)
collapsed on the page; with comments:
▾ web/src/generated
     ·  client.ts                  [c]  +120/−80
```

```
Files (11)  [ Comments (7) ]
[ Waiting ] All
(whole review)
  you        Proposed split of this change: …
shop/src/main/java/shop/orders/RefundService.java
  you   L40  Rename `amt` to `amount`.
  bug   L42  Refund is sent twice when the retry fires…
  q     L57  Why does the retry not reuse the idempotency key?
```

`[c]` is the comment icon: clay when something waits for me, grey when everything is handled. `•` on a group tab: something waits in that group. The interactive mockup with every variant that was considered: `mockups/2026-12-21-risk-review-file-list-playground.html` (local, not in git).

## Context

On the risk-review page the file list at the side is for navigation and progress. It does not show in which files the LLM reported findings (bug, risk, question), and my comments show only as a small count of unsent ones. Finding them means scrolling through the diff. I want a clear marker in the list.

## Facts

- The file list is `sideList()`: group, level, and in it a row per file with a mark (`✓` viewed, `●` changed, `·` the rest), the path, a count and `+add/−del`. Source: `plugins/risk-review/assets/review.js:804-833`
- The count next to a file is the number of unsent comments on that file (`openCount`), accepted LLM findings included; style: mono 11px, clay. Source: `review.js:135`, `:828`; `review.css:104`
- The LLM findings of a file (`f.findings`) have the kind `bug`, `risk` or `q` and a state in the browser: none (waiting), `accepted`, `rejected`. An accepted finding becomes a comment with `origin: "llm"`. Source: `review.js:150-184`
- The kind tags already have colours: bug `#B4492F`, risk clay, q `#6A7FA0`. Source: `review.css:87-90`
- Skip files are not listed, only a line "collapsed on the page" or "accepted". Source: `review.js:822`
- The list is redrawn after every change to a file (`refresh`), so markers can follow an accept, a reject and a new comment. Source: `review.js:960-968`
- The list shows the end of the path with an ellipsis at the start, the full path in `title`. Source: `review.css:101`
- The list is flat today: the full path on one line in every level, no folders. Source: `review.js:822-829`
- The interactive mockup with every variant: `mockups/2026-12-21-risk-review-file-list-playground.html` (local, not in git). Source: session
- The new "Files changed" page on GitHub shows markers in the file tree for files with comments, errors or warnings, and collects comments in a Comments panel next to the diff, with a resolved / unresolved filter and search. The look of the marker (icon, count) is not described. Source: GitHub changelog 2025-06-26, 2026-02-19, 2026-03-19
- The first set of mockups (tags with counts, dots in two colours, a bar with a second line, filters) was too dense for me. Source: user's message in the session

## Out of scope

- GitHub threads (existing PR review comments) in the file list.
- Changes to the notes under the diff lines.

## Decision log

<a name="d1"></a>
### D1: Which marker variant?

Round 1 · from Q1 · topic: Look

**Chosen: A, Icon in the tree and a Comments tab** (recommended). Like GitHub: one comment icon next to a file (clay when something waits, grey when handled), and next to the Files tab a Comments tab with the findings by file. The most code of the four.

Why: Picked in the interactive mockup: the icon in the tree (clay: something waits, grey: handled) and a Comments tab next to Files, as on GitHub.

<details>
<summary>Not chosen (3)</summary>

- **B, Only the icon in the tree.** The same icon, no panel. Findings are read in the diff.
- **C, Only a dot when something waits.** A small clay dot next to a file with an LLM finding without a decision or an unsent comment of mine. It disappears when handled; handled ones are not visible.
- **D, Only the Comments tab.** The file tree unchanged, the findings listed in the Comments tab.

</details>

<a name="d2"></a>
### D2: Which LLM findings are marked?

Round 1 · from Q2 · topic: What counts

**Chosen: A, Waiting strong, handled muted** (recommended). Waiting ones in full colour; when I accepted or rejected all of them, the marker is grey. It shows where the LLM found something and what is still left.

Why: In the mockup "Handled findings: muted": it shows where the LLM found something and what still waits.

<details>
<summary>Not chosen (2)</summary>

- **B, Only waiting ones.** The marker disappears after the decision. The list shows only the work left.
- **C, All of them, without a difference.** A plain count of all findings. Handled ones cannot be told apart.

</details>

<a name="d3"></a>
### D3: Which of my comments are marked?

Round 1 · from Q3 · topic: What counts

**Chosen: A, Unsent strong, sent muted** (recommended). Comments already copied in a prompt stay as a grey marker, so I know where I wrote something.

Why: The same rule as for LLM findings ("Handled findings: muted"): sent comments stay as a grey icon.

<details>
<summary>Not chosen (1)</summary>

- **B, Only unsent ones, as today.** The marker disappears after the prompt is copied.

</details>

<a name="d4"></a>
### D4: Is the file list a directory tree as on GitHub?

Round 1 · from Q7 · topic: Tree

**Chosen: A, A tree in every level** (recommended). Groups and levels stay, in every level the files are in a collapsible tree; folders with one child are joined into one path. The reading order by risk stays, but the same folder can repeat in several levels.

Why: Picked in the mockup: the levels stay, and each holds a directory tree with collapsible folders.

<details>
<summary>Not chosen (2)</summary>

- **B, One tree as on GitHub.** One tree of the whole change, the level as a letter R / S / — next to the file. Closest to GitHub, but the split into groups and levels that the review relies on goes away.
- **C, A flat list as today.** No tree; the path on one line, cut at the start.

</details>

<a name="d5"></a>
### D5: The groups (Production, Test, Other) as tabs above the file list?

Round 1 · from Q8 · topic: Tree

**Chosen: A, Group tabs** (recommended). A Production / Test / Other switch with the number of files and a clay dot when something waits in the group. The list shows one group, so it is short; a click also scrolls the diff to the group. The progress of other groups shows only through the dot.

Why: Picked in the mockup: Production / Test / Other tabs with a dot when something waits in the group.

<details>
<summary>Not chosen (1)</summary>

- **B, Headers one below the other, as today.** Every group on one list. The whole change is visible, the list is long.

</details>

<a name="d6"></a>
### D6: What does a click on a group tab do to the diff?

Round 2 · from Q9 · topic: Tree

**Chosen: A, Scrolls the diff to the group** (recommended). The diff stays whole, the tab only changes the list and scrolls to the group. Nothing disappears from view.

Why: Nothing disappears from the page; the tab changes the list and moves the diff to the group.

<details>
<summary>Not chosen (1)</summary>

- **B, The diff shows only that group.** A shorter page, but the files of other groups are hidden and easy to forget.

</details>

<a name="d7"></a>
### D7: What else does the Comments tab show, apart from LLM findings and my line and file comments?

Round 2 · from Q10 · topic: Comments

**Chosen: A, Comments on the whole review** (recommended). At the top of the list, the split proposal included. Everything that goes into the prompt is in one place.

Why: Everything that goes into the prompt is in one place; GitHub threads stay in the diff only.

<details>
<summary>Not chosen (1)</summary>

- **B, Existing GitHub threads.** PR review threads, read-only, with a link. It shows what others already wrote, but the list gets longer.

</details>

<a name="d8"></a>
### D8: Does an accepted LLM finding count as mine?

Round 2 · from Q4 · topic: What counts

**Chosen: A, Yes, as my comment** (recommended). After the accept it goes into the prompt like my comment, so the marker moves from the LLM to me.

Why: An accepted finding goes into the prompt as my comment, so it waits for me until the prompt is copied.

<details>
<summary>Not chosen (1)</summary>

- **B, No, it stays an LLM finding.** The LLM marker stays (muted, if Q2=A); my count shows only what I wrote myself.

</details>

<a name="d9"></a>
### D9: What about the files at the "Skip" level?

Round 2 · from Q5 · topic: Scope

**Chosen: A, A Skip file with a comment shows in the list** (recommended). Only files with an LLM finding or a comment of mine, with the marker. The rest of Skip stays collapsed.

Why: A finding in a collapsed file would otherwise be easy to miss.

<details>
<summary>Not chosen (1)</summary>

- **B, No change.** A finding in a Skip file is visible only in the diff.

</details>

<a name="d10"></a>
### D10: Where else are totals shown?

Round 2 · from Q6 · topic: Scope

**Chosen: A, The progress line at the top of the list** (recommended). For example `4 of 12 left · LLM: 3 waiting · You: 2`.

Why: One line of totals is enough; the headers and the Risk map stay as they are, to keep the amount of information low.

<details>
<summary>Not chosen (2)</summary>

- **B, Group and level headers.** For example `Read line by line (3) · LLM 2`, so a collapsed group also says it has findings.
- **C, Risk map.** The same markers next to the files in the Risk map table.

</details>

<a name="d11"></a>
### D11: Where is the state of the side panel kept?

After implementation · 2026-12-21

**Choice:** Only in the open page: the tab, the group, the Waiting / All filter and the closed folders. After a reload the panel opens on Files, the first group, Waiting and every folder open.

Why: No decision covered it; it is a view setting, not part of the review, so it stays out of the stored review state.

<a name="d12"></a>
### D12: What do the totals in the progress line count?

After implementation · 2026-12-21

**Choice:** `N of M left in <group>` counts the files of the open group; `LLM: N waiting` (findings without a decision) and `You: N` (comments not yet sent, on the whole review included) count the whole review. A part that is zero is left out; when every file is done the line starts with "Review finished".

Why: No decision covered it; with group tabs the file progress belongs to the open group, while comments on the whole review belong to no group, so the comment totals match the badge of the Comments tab.

<a name="d13"></a>
### D13: What does the Comments tab show by default and what does its badge count?

After implementation · 2026-12-21

**Choice:** The badge is the number of things that wait (LLM findings without a decision and my unsent comments); the tab opens on the Waiting filter. A row has a tag (`bug`, `risk`, `q`, `you`, or `split` for the split proposal), `L<line>` (with "(old)" on the old side, "file" for a file comment) and the text. A click opens the file and goes to the line; a comment on the old side or on the file goes to the file, one on the whole review to the Whole review section. Under All, a rejected finding and a sent comment are shown muted.

Why: No decision covered it; it follows the mockup, and line anchors exist only on the new side.

<a name="d14"></a>
### D14: What does a closed folder show, and what stays of the old list?

After implementation · 2026-12-21

**Choice:** A closed folder shows the clay icon when something waits inside it. The links to the sections (Intent, Risk map, Evidence, Design, Review record, Prompt) stay above and below the list in both tabs; the group headers are replaced by the tabs, whose labels are Production, Test and Other.

Why: No decision covered it; otherwise closing a folder would hide a waiting finding, and the section links are still the way to move through the page.
