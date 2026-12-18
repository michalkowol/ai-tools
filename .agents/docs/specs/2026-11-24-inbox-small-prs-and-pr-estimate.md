---
created: 2026-11-24
updated: 2026-11-24
status: implemented
format: 2
---

# Inbox: skip small PRs and estimate PRs by changed files

Capture creates no separate cards for small PRs waiting for review, because the recurring "code review" card in Notion covers them. The estimate (🍅) of a PR follows from the number of changed files.

## Context

The user has a recurring code review card in Notion whose body links to `https://github.com/pulls/reviews`. It already covers all small PRs, so separate Inbox cards for them are noise. Large PRs still need their own card to plan time for them, and the estimate should follow from the PR size instead of guessing.

## Facts

### Recurring card

- A card in GTD: Category Work, Estimate 2 x 🍅, tag ♻️ Recurring, an embedded link to `github.com/pulls/reviews` in the body, the URL field empty. Source: Notion fetch of the card, 2026-11-24
- The skill has no reference to this card today and no config key for it. Source: `skills/inbox/`, `scripts/wl/core.py`

### GitHub

- `worklog github` returns `size: {additions, deletions, files}` for every PR (from `changedFiles`). Source: `scripts/wl/github.py:73`
- Capture: every `review_requested` PR is a card (drafts only on a direct request, bots too); `my_prs` on CHANGES_REQUESTED, failing CI or waiting more than a day. Source: `skills/inbox/references/capture.md`, section GitHub

### Estimate

- Capture sets no Estimate; processing: "light ≤ 1 x 🍅, heavy ≥ 2 x 🍅 … Reviews are usually light". Source: `capture.md` section Card, `processing.md` Proposal rules
- Estimate values: 0.25, 0.5, 1, 2, 3, 4, 5, 6, 10 x 🍅, None. Source: GTD data source schema; `skills/briefing/references/gtd-rules.md:17`

## Out of scope

- Changes to the recurring code review card (Status, Reminder, body).
- The review order in the briefing.
- Slack and Gmail capture.

## Decision log

<a name="d1"></a>
### D1: How does the number of changed files translate into tomatoes?

Round 1 · from Q1 · topic: Estimate

**Chosen: A, 5 thresholds** (recommended). 1–3 files: 0.25 · 4–9: 0.5 · 10–19: 1 · 20–39: 2 · 40+: 3 x 🍅. Fine steps at the bottom, where most PRs are.

Why: Recommended option accepted. Most PRs are small, so the lower thresholds are denser.

<details>
<summary>Not chosen (2)</summary>

- **B, 3 thresholds.** 1–9 files: 0.5 · 10–29: 1 · 30+: 2 x 🍅. Simpler, but does not tell a one-liner from a medium PR.
- **C, Files + lines.** Thresholds as in A, one step up for many lines (e.g. > 500 changes); lockfiles and generated files do not count. More precise, but more rules to maintain.

</details>

<a name="d2"></a>
### D2: Which PR is "small" and gets no separate card?

Round 1 · from Q2 · topic: Small PRs

**Chosen: A, Estimate ≤ 0.5 x 🍅** (recommended). By the thresholds from Q1 (in A: fewer than 10 files). Separate cards only for reviews that need planned time.

Why: Recommended option accepted. A separate card only for reviews that need planned time (10+ files per [D1](#d1)).

<details>
<summary>Not chosen (2)</summary>

- **B, Estimate 0.25 x 🍅.** Only the smallest (in A: 1–3 files). More cards in the Inbox.
- **C, Estimate ≤ 1 x 🍅.** Separate cards only for large PRs (in A: 20+ files). Few cards, but an hour-long review disappears into the recurring card.

</details>

<a name="d3"></a>
### D3: Which PRs does skipping cover?

Round 1 · from Q3 · topic: Small PRs · outcome: dropped

**Chosen: Other.**

> Note: I don't understand this question

Why: The question was unclear; asked again more simply as Q8 ([D8](#d8)).

<details>
<summary>Not chosen (2)</summary>

- **A, Only review_requested** (recommended). PRs waiting for my review (direct and through a team), from bots too. My PRs (`my_prs`: changes to make, failing CI) always get a card, because the recurring card does not cover them.
- **B, All PRs.** Small `my_prs` too. Fewer cards, but e.g. failing CI on my PR can be missed.

</details>

<a name="d4"></a>
### D4: Does a small PR waiting for review still get a card in some situation?

Round 1 · from Q4 · topic: Small PRs

**Chosen: A, Never** (recommended). All small ones go to the recurring card, which leads to `github.com/pulls/reviews`, where they are all visible. The simplest rule.

Why: Recommended option accepted. The recurring card leads to `pulls/reviews`, where all small PRs are visible.

<details>
<summary>Not chosen (2)</summary>

- **B, When the author waits long.** E.g. waits > 2 workdays. A guard against a forgotten PR, but a rule with a number.
- **C, When asked directly.** A direct request (not through a team) always gives a card. Some small PRs come back to the Inbox anyway.

</details>

<a name="d5"></a>
### D5: What does capture do with a skipped small PR?

Round 1 · from Q5 · topic: Small PRs

**Chosen: A, Only counts, does not record** (recommended). The answer says "N small PRs left for the code review card". The URL does not go into the registry, so when the PR grows above the threshold, the next capture creates a card for it. The skill does not change the recurring card.

Why: Recommended option accepted. A PR that grows above the threshold gets a card in a later capture; the skill does not change the recurring card.

<details>
<summary>Not chosen (2)</summary>

- **B, Records in the registry.** The URL goes into the registry as for a card, so the PR does not come back for 30 days, even if it grows.
- **C, Appends to the recurring card.** Adds a bullet with a link to the PR in the code review card body. A list in Notion, but the card grows and duplicates `pulls/reviews`.

</details>

<a name="d6"></a>
### D6: Where does processing get the number of files for the estimate?

Round 1 · from Q6 · topic: Estimate

**Chosen: A, From the card's source line** (recommended). Capture appends the size: `PR org/shop#412 by alice, waiting 26 h, 7 files (+120/−30)`. Processing computes the estimate from this line, without running `gh` again.

Why: Recommended option accepted. The size is already in the capture data, processing does not need to ask GitHub a second time.

<details>
<summary>Not chosen (2)</summary>

- **B, Capture sets Estimate.** The card has Estimate from the thresholds at once. One source of truth in Notion, but breaks the rule "capture sets only Status, Category, URL".
- **C, Processing asks GitHub.** Processing calls `worklog github` again. Always the current size, but slower and duplicate queries.

</details>

<a name="d7"></a>
### D7: What about cards for small PRs that are already in the Inbox?

Round 1 · from Q7 · topic: Small PRs

**Chosen: A, Propose Trash** (recommended). Processing proposes Trash with the reason "small PR, covered by the code review card". The user can change it on the page.

Why: Recommended option accepted. Old small-PR cards go away by the same rule, and the user can change the proposal on the page.

<details>
<summary>Not chosen (1)</summary>

- **B, Leave them.** The rule applies only to new captures; old cards are processed normally.

</details>

<a name="d8"></a>
### D8: Skip small PRs that you authored too?

Round 2 · from Q8 · topic: Small PRs

**Chosen: A, No, my PRs always get a card** (recommended). Only small PRs by others waiting for review are skipped. Your action on your own PR (fixes, CI) is not code review, so it does not get lost in the recurring card.

Why: Recommended option accepted. The recurring card covers only reviews of other people's PRs.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, always skip small ones.** Fewer cards, but e.g. failing CI or a change request on a small own PR does not reach the Inbox.

</details>
