---
created: 2026-12-04
updated: 2026-12-04
status: implemented
format: 2
---

# anki-add-words: write never changes existing cards

`write` stops repositioning new cards, because the repositioning shifts every other new card in the collection.

## Context

Adding one word (2 cards) with `write` changed about 17,000 existing cards: only their `due` and `mod`, but every sync then uploads thousands of cards. The skill is meant to add notes and leave the rest of the collection alone.

## Facts

- `write` calls `col.sched.reposition_new_cards(card_ids=new_cards, starting_from=0, step_size=1, randomize=False, shift_existing=True)` after adding the notes. Source: `plugins/mk/skills/anki-add-words/scripts/anki_add.py`, `cmd_write`
- `shift_existing=True` adds the number of moved cards to `due` of every other new card in the collection, which also sets their `mod`. Source: the user's check: 1 word, about 17,000 cards changed
- SKILL.md step 5 says `write` "moves the new cards to the front of the new card queue (EN → PL, then PL → EN for each word)". The Rules say "Never change existing notes or existing note types", not cards. Source: `plugins/mk/skills/anki-add-words/SKILL.md`
- mk is at version 3.2.1, pushed. Source: `plugins/mk/.claude-plugin/plugin.json`; `git status`

## Out of scope

- Undoing the shift of `due` on cards already changed by earlier runs.
- The settings, the note type and the audio sources.

## Decision log

<a name="d1"></a>
### D1: Where do the new cards go in the new card queue?

Round 1 · from Q1 · topic: Position

**Chosen: A, Anki's default position** (recommended). Remove the `reposition_new_cards` call. New cards keep the position Anki gives them when they are added (the end of the new card queue). No existing card changes.

Why: The skill must not change existing cards; a sync then uploads only the new notes. The new words wait at the end of the new card queue.

<details>
<summary>Not chosen (2)</summary>

- **B, Front, without shifting.** Keep the call with `shift_existing=False`. The new cards get positions 0, 1, … and share them with existing cards; nothing else changes, but the order among cards with the same position is up to Anki.
- **C, Front, shifting the rest.** As today. The new cards come first, but every other new card in the collection changes.

</details>

<a name="d2"></a>
### D2: What about the EN → PL, then PL → EN order per word?

Round 1 · from Q2 · topic: Position

**Chosen: A, Keep it if Anki's default does not** (recommended). When Anki's default does not already show EN → PL before PL → EN for each word, set the order on the new cards only.

Why: The order per word stays as the skill promised, without touching other cards.

<details>
<summary>Not chosen (1)</summary>

- **B, Leave it to Anki.** No handling of the order at all.

</details>

<a name="d3"></a>
### D3: What does SKILL.md say?

Round 1 · from Q3 · topic: Docs

**Chosen: A, Step 5 and Rules** (recommended). Step 5 no longer says the new cards move to the front of the new card queue. The Rules say existing cards are never changed, including their position.

Why: The docs describe what `write` does now and make the rule explicit.

<a name="d4"></a>
### D4: How is the mk version bumped (3.2.1 today)?

Round 1 · from Q4 · topic: Version

**Chosen: A, 3.2.2** (recommended). Patch: a fix.

Why: It is a fix of unwanted changes to the collection.

<details>
<summary>Not chosen (1)</summary>

- **B, 3.3.0.** Minor: the position of new cards changes.

</details>

<a name="d5"></a>
### D5: How is the fix checked?

Round 1 · from Q5 · topic: Verify

**Chosen: A, Compare a copy before and after** (recommended). Copy a collection, run `write` with one note and compare every card: only the new cards differ.

Why: It shows directly that no existing card changes.
