---
created: 2026-11-30
updated: 2026-11-30
status: implemented
format: 2
---

# Plan page: a separate link for every PR in a group

A plan item that names several PRs (e.g. a group of Renovate PRs in Code review) gets a separate link to each of them instead of one link to the first.

## Context

Morning collects bot PRs (e.g. Renovate) into one item in the Code review section. Such an item names several PRs in its title, but on the plan page it is one link to the first of them, so the others have to be reached by hand.

Every PR named in an item is to be a separate link.

## Facts

- Morning groups bot PRs: "Bot PRs (`author_is_bot`, e.g. Renovate) block no person: group them in one line unless they are security fixes". Source: `plugins/daily-workflow/skills/morning/references/sources.md`, GitHub
- An item in `code_review` has the fields `title`, `repo`, `number`, `url`, `author`, `waiting` and `reason`. The page makes one link from it: the text `repo#number title`, the address `url`. Source: `skills/morning/references/plan-schema.md`; `scripts/wl/plan.py` `render` → `review`
- All plan text is escaped. Only the fields that hold an address (`url`, `source.url`, `event_url`) become links, and only `http(s)`. "#409" in a title or in `reason` stays plain text. Source: `plan.py` `e`, `safe_url`, `link`; the file header: "data, never markup"
- `worklog github` returns `repo`, `number`, `title`, `url`, `author_is_bot` and `ci` for every PR, so Morning knows the address and the CI state of every PR in a group. Source: `scripts/wl/github.py` `slim`
- In 4 of the 5 stored plans Code review holds an item that names 2-4 bot PRs in its title. The link leads to the first PR (3 times) or to the PR list of the repo (once). One group names a PR from a second repo. Source: the user's plans in `~/.ai/worklog/plans`, counts only
- In 4 of the 5 plans PR numbers also appear as plain text in other fields: `reason` in Code review, the title in Outside the limit, the text in Resolved and Needs attention, the card name in Notion changes. Source: the user's plans, counts only
- The key of an item is the section and the address, or the label when there is no address. The tick and the note for AI hang on the key, so a group has one checkbox and one note for all its PRs. Source: `plan.py` `item_key`, `item_label`
- The page already knows sub-items: the agenda points under a meeting are separate `<plan-item>` elements in `.sub`, each with its own checkbox and note. Source: `plan.py` `render` → `meeting`, `bullets`; `all_items`
- The agenda points under a meeting and the lists in For the daily and After the daily are plain strings in the JSON, not objects, so they have no place for a list of links. A ticked one is stored by its key in `done_items`. Source: `plan-schema.md`; `plan.py` `bullets`, `mark_done`
- Code review is a list that can be reordered by drag and drop. Resolved and Notion changes are plain bulleted lists without checkboxes. Source: `plan.py` `SORTABLE`, `info`
- Inbox does not group: every bot PR is a separate card. Source: `skills/inbox/references/capture.md`, GitHub

## Out of scope

- The Inbox page.
- Rewriting the JSON files of plans stored before the change.
- Links to Jira tickets and Slack threads named in the text of an item.

## Decision log

<a name="d1"></a>
### D1: How does the page know which PRs to link?

Round 1 · from Q1 · topic: Data

**Chosen: A, A list of links in the item** (recommended). The item gets a list of links: a label, an address and an optional remark (e.g. "CI failing"). The page makes a separate link from each. Morning stores full addresses, so it also works for a PR from another repo, and the renderer still guesses nothing.

Why: Recommended option accepted: the item holds a list of links with full addresses, so the renderer guesses nothing and a PR from another repo works too.

<details>
<summary>Not chosen (3)</summary>

- **B, Automatic linking of #N.** The renderer turns every "#N" in the text of an item that has the repo field into a link to the PR in that repo. No change to the JSON, it also works in old plans and in the reason field, but it cannot handle a PR from another repo or items without repo.
- **C, No grouping.** Every bot PR is a separate item in Code review, with its own link, checkbox and note. The fewest code changes, but the list grows by 2-4 rows.
- **D, Links in the text.** The plan text may hold links written as \[label\](https://…), which the renderer turns into links in any field, also in the middle of a sentence. The plan text then stops being plain text, and it also comes from emails and Slack.

</details>

<a name="d2"></a>
### D2: Which items can have the list of links?

Round 1 · from Q2 · topic: Data

**Chosen: A, Every plan item** (recommended). The list works in every section, and Morning fills it wherever an item names more than one PR. One rule for the whole plan, but more links on the page.

Why: Recommended option accepted: the list works in every section, and Morning fills it where an item names more than one PR.

<details>
<summary>Not chosen (2)</summary>

- **B, Code review and My pull requests.** Links only where the item is about PRs. Mentions in the other sections stay plain text.
- **C, Only bot groups in Code review.** The smallest change, exactly the case from the example.

</details>

<a name="d3"></a>
### D3: A group of PRs: one checkbox or a separate one for every PR?

Round 1 · from Q3 · topic: Page

**Chosen: A, One for the group** (recommended). The group stays one row with links: "org/shop Renovate: #412 marked · #409 TypeScript v7 · #405 recharts v3 (CI failing) · #399 eslint v10". A single PR cannot be ticked off.

Why: Recommended option accepted: the group stays one row with one checkbox and one note, and the PRs are links in that row.

<details>
<summary>Not chosen (1)</summary>

- **B, A separate one for every PR.** The PRs stand under the group heading as sub-items with their own checkbox and note, like the agenda points under a meeting. The group takes as many rows as it has PRs.

</details>

<a name="d4"></a>
### D4: Where does the group heading lead (the repo and the name, e.g. "org/shop Renovate")?

Round 1 · from Q4 · topic: Page

**Chosen: A, Nowhere, plain text** (recommended). Only the PRs are links, so a click on the row does not open an arbitrary PR.

Why: Recommended option accepted: only the PRs are links, the group heading is plain text.

<details>
<summary>Not chosen (1)</summary>

- **B, To the list of open PRs.** The heading opens the list of the bot's PRs in the repo, and the links next to it lead to the single PRs. Morning stores the address of the list.

</details>

<a name="d5"></a>
### D5: Should the items that are plain strings today get the list of links too?

Round 2 · from Q5 · topic: Data

**Chosen: B, Yes, an item can be an object.** An item is a string or an object with the text and the list of links. Links are then everywhere, but these lists get a second item format that Morning and the saving of ticks have to handle.

Why: Links are to work in every section ([D2](#d2)), so an agenda point and an item of For the daily or After the daily can be an object with the text and the list of links. A plain string stays valid.

<details>
<summary>Not chosen (1)</summary>

- **A, No, they stay plain text** (recommended). The format of these lists does not change. "Yesterday: review #412 and #415" in For the daily stays without links.

</details>

<a name="d6"></a>
### D6: Where do the links stand in an item that also has text?

Round 2 · from Q6 · topic: Page

**Chosen: A, Right after the title** (recommended). "Title: #412 · #415 · #418", then the text and the source. The links are in the same place in every item, as in a group.

Why: Recommended option accepted: the links follow the title in every item, as in a group.

<details>
<summary>Not chosen (1)</summary>

- **B, At the end of the item.** First the title, the text and the source, and the links on a separate line under them. The sentence reads without a break, but the links are further from the title.

</details>

<a name="d7"></a>
### D7: What is the list called and what does one link hold?

After implementation · 2026-11-30 · topic: Data

**Choice:** `links` on any object item. Every entry has `label`, `url` and an optional `note`. Only an `http(s)` address becomes a link, an entry with any other address shows its label as plain text. The item's own `url` still makes its title a link.

Why: [D1](#d1) named the parts of a link but not the field. The address rule is the one every other link on the page follows, and an item such as the recurring code review card keeps its link to the review list next to the links to the PRs.

<a name="d8"></a>
### D8: How is a group of bot PRs stored in Code review?

After implementation · 2026-11-30 · topic: Data

**Choice:** As one item with `repo`, a short `title` that stays the same all day (e.g. "Renovate") and the PRs in `links`, without `number` and `url`. Its key and label are the repo and the title: `org/shop Renovate`.

Why: Without an address of its own the heading is plain text ([D4](#d4)). A key that holds no PR numbers keeps the tick and the note of the group ([D3](#d3)) when a PR joins or leaves it during the day.

<a name="d9"></a>
### D9: What does a point that is an object look like, and how is its tick stored?

After implementation · 2026-11-30 · topic: Data

**Choice:** `{"text": "…", "links": […]}`, with the links after the text. Its key is the list and the text, the same as for the string form. A tick on it is stored as `done: true` on the object, and a tick stored earlier in `done_items` still counts.

Why: [D5](#d5) allowed the object but did not say how ticks follow it. With the same key a point stays ticked when Morning rewrites a string as an object with links.
