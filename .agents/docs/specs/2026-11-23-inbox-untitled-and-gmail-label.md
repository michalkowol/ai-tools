---
created: 2026-11-23
updated: 2026-11-23
status: implemented
format: 2
---

# Inbox: no untitled cards, read Gmail and the notion label

Two fixes to `/daily-workflow:inbox`: the page no longer shows `(untitled)`, and the Gmail capture also takes read mail from the inbox and marks it with the `notion` label.

## Context

The first real processing run (35 entries) showed two problems. A card with a Trash proposal showed `(untitled)` as its main title, which looks like a bug and does not say what will be deleted. The Gmail capture skips mail the user has read but not archived, although it still waits for action in the inbox. The user also wants to see in Gmail which mail already has a task in Notion: the `notion` label, without changing any other property of the mail (read/unread, archive, star and other labels stay).

## Facts

### Page

- An empty card title renders as `c.title || '(untitled)'`. Source: `plugins/daily-workflow/scripts/wl/assets/inbox-components.js:323`
- The apply line carries no title for Trash (`if (c.outcome !== 'trash') out.title = c.title`), and the rule says "plus title, except for Trash and Keep", so the AI leaves the title out of a Trash proposal. Source: `scripts/wl/assets/inbox-logic.js:107`, `skills/inbox/references/processing.md:77`
- A card added with `+` and left with an empty title is removed when leaving the entry. Source: `inbox-components.js`, spec 2026-11-23-inbox-one-entry-redesign

### Gmail

- Capture query: `in:inbox category:primary is:unread after:<since day>`, then only messages newer than `since`. The key is the thread URL `#all/<thread id>`. Source: `skills/inbox/references/capture.md:32-37`
- Duplicates: a 30-day URL registry plus an SQL query on `userDefined:URL` in Notion. Source: `capture.md`, section Duplicates
- In this session the Gmail connector is not signed in (only `authenticate` is available), so it could not be checked whether it has an operation that adds a label. Source: session tool list

## Out of scope

- Changing other properties of the mail: read/unread, archiving, star, other labels.
- Slack and GitHub capture.
- Gmail categories other than Primary.

## Decision log

<a name="d1"></a>
### D1: What to show instead of `(untitled)`?

Round 1 · from Q1 · topic: Page

**Chosen: A, There is always a title** (recommended). The AI proposes an action title for Trash and Keep too. If card 1 still has an empty title, the renderer puts in the original title. A card added by hand without a title shows a grayed placeholder "Click to add a title". After switching Trash to Next the title is ready at once.

Why: Recommended option accepted. The title on screen always says what the card is about, and switching the status needs no retyping.

<details>
<summary>Not chosen (2)</summary>

- **B, Trash and Keep without a title.** Trash and Keep have no title line, only "Original" and the fields. After a status change the title is taken from the original. Less text on screen, but the title appears and disappears.
- **C, Renderer rejects an empty title.** A card without a title is a `render-inbox` error (exit 1), the AI must fix the JSON. A clean page, but one mistake blocks the whole page.

</details>

<a name="d2"></a>
### D2: What does the title of a Trash card look like?

Round 1 · from Q2 · topic: Page

**Chosen: A, Struck through and grayed** (recommended). It is obvious at once that the card will disappear. It can still be edited by clicking.

Why: Recommended option accepted. The look shows the effect of Trash without reading the chip.

<details>
<summary>Not chosen (1)</summary>

- **B, Normal.** Like every other card, the status is only visible in the chip.

</details>

<a name="d3"></a>
### D3: Which mail does the capture take?

Round 1 · from Q3 · topic: Gmail

**Chosen: A, The whole inbox without the notion label** (recommended). `in:inbox category:primary -label:notion`, no time window. Read but unarchived mail from a week ago also comes in. The `notion` label replaces the cursor for Gmail, so a mail does not come back twice.

Why: Recommended option accepted. Everything still in the inbox is a candidate, and the label is the dedup key.

<details>
<summary>Not chosen (1)</summary>

- **B, Window from the cursor, without is:unread.** `in:inbox category:primary after:<since day>`. Read mail too, but only from the window since the last capture; old mail in the inbox is skipped.

</details>

<a name="d4"></a>
### D4: When is the `notion` label added?

Round 1 · from Q4 · topic: Gmail

**Chosen: A, At capture** (recommended). Right after the card is created in Notion. The mail drops out of later captures at once. The label means "is in Notion", even if the card later goes to Trash.

Why: Recommended option accepted. It works together with [D3](#d3): the query skips labelled mail.

<details>
<summary>Not chosen (1)</summary>

- **B, At apply.** Only when the card from the mail gets a status other than Trash and Keep. The label means "there is a task", but until apply the mail can come back in capture (only the URL registry protects it).

</details>

<a name="d5"></a>
### D5: What if the `notion` label does not exist or the connector cannot add it?

Round 1 · from Q5 · topic: Gmail

**Chosen: A, Create the label, only report an error** (recommended). A missing label is created. If the Gmail connector has no label operations, the cards are still created, and the answer and the page say the label was not added (duplicates are caught by the URL registry and the URL query in Notion).

Why: Recommended option accepted. A missing label must not block the capture; the other dedup layers still work.

<details>
<summary>Not chosen (1)</summary>

- **B, Skip Gmail.** Without the label the Gmail capture does not run and goes to "Missing sources".

</details>
