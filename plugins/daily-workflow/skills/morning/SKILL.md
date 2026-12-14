---
name: morning
description: Morning - the one command for the start of the day in daily-workflow. It runs three skills one after another - the Inbox (capture and processing), the 3-day plan and the day plan - and goes on to the next one after each pasted apply prompt. Use only when the user types /daily-workflow:morning. For one step alone use /daily-workflow:inbox, /daily-workflow:plan-3-days or /daily-workflow:plan-day.
---

# Morning

One command that runs the three morning steps in a fixed order. Each step reads from Notion what the step before
it set, so the order never changes:

| Step | Skill | Ends with |
|---|---|---|
| 1. Inbox | `daily-workflow:inbox` (no argument: capture, then processing) | the Inbox page; the user pastes `/daily-workflow:inbox apply …` |
| 2. 3-day plan | `daily-workflow:plan-3-days` | the board; the user pastes `/daily-workflow:plan-3-days apply …` |
| 3. Day plan | `daily-workflow:plan-day` (no argument) | the day plan page |

This skill adds only the order. It has no modes and changes nothing itself: every step is the skill named above,
loaded with the Skill tool and followed completely, with its own rules, consents and answer.

## How it runs

1. Say in one line what will happen: three steps, and two stops where a page waits for the user (the Inbox page
   and the board).
2. Start step 1. A step that ends with a page ends the turn, as that skill says. Add one line to its answer: the
   next step starts by itself after the prompt of the page is pasted here; in another session, or after this one
   was compacted, it is run by hand with its own command (name it).
3. When the user pastes the `apply` prompt of step 1 or 2: carry it out as that skill says, give its summary, and
   then start the next step in the same turn, without asking.
4. Step 3 is the last one. The `apply` prompt of the day plan page belongs to the day, not to this chain.

## Rules

- Always all three steps, in this order. Do not ask which ones to run and do not skip a step because it ran earlier
  today.
- A step with nothing to show is skipped without a page, and the chain goes on in the same turn: an Inbox that is
  empty after capture (say how many cards capture created and that the Inbox is empty), or no card for the board.
- A failed source is handled as the step says (`missing_sources`) and does not stop the chain. When a step cannot
  run at all (e.g. Notion is not connected), say why and stop: the other steps are run by hand.
- The chain lives only in this session. Nothing about it is stored in the pages or on disk. An `apply` prompt
  pasted where this skill was not run is carried out alone, and nothing follows it.
- The user can stop the chain at any point by saying so; the steps done so far stay as they are.
