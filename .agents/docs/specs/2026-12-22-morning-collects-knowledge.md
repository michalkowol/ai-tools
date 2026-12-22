---
created: 2026-12-22
updated: 2026-12-22
status: implemented
format: 2
---

# daily-workflow: Morning also collects knowledge

Collecting knowledge from Slack Saved and the followed channels, today started by hand with `/daily-workflow:inbox knowledge`, becomes a regular part of `/daily-workflow:morning`.

## Context

Morning is the one command for the start of the day, but the knowledge base grows only when someone remembers a separate command. Collecting should happen by itself, on every `/daily-workflow:morning`.

- The order Inbox, 3-day plan, day plan and the two stops for pasting a prompt stay.
- A failure while collecting knowledge does not stop the other steps. Morning says what failed, and the next run reads the same range again.
- Along the way we fix the descriptions that still say the knowledge comes from to-dos.
- The new version of the plugin is 0.17.0, because behaviour is added and the plugin is before 1.0.

## Facts

### Morning

- Morning runs three skills one after another and has no logic of its own besides the order. It always runs all the steps, also when one of them already ran today. Source: `plugins/daily-workflow/skills/morning/SKILL.md`
- The turn ends at the Inbox page and at the board. The next step starts after the prompt of the page is pasted, in the same session. Source: `skills/morning/SKILL.md`, How it runs
- A failed source does not stop the chain. Source: `skills/morning/SKILL.md`, Rules
- The spec that introduced Morning left the knowledge base out of scope. Source: `2026-12-14-morning-runs-inbox-3-day-plan-and-day-plan.md`, Out of scope

### Collecting knowledge

- The mode `knowledge [days]` reads the whole Saved list and the followed channels, and writes only local md files. It changes nothing in Slack or Notion. Source: `skills/inbox/SKILL.md`, Knowledge
- The user's approval is needed in two places: the list of files on the first run and every new file later. Source: `skills/inbox/SKILL.md`, Knowledge, step 5
- A channel has its own window since the last complete read. Saved has no window, because Slack filters by the date of the message, not of the save. Source: `skills/inbox/references/knowledge.md`, Sources
- A full read of Saved is a few dozen calls per run. Source: `2026-12-03-inbox-slack-todos-saved-split.md`, D8
- The state of the base holds the sources already stored and the windows of the channels. It has no date of a Saved read. Source: `skills/inbox/references/knowledge.md`; `scripts/wl/knowledge.py`, `record`
- An entry that was not added is not in the state of the base, so Saved finds it again. An entry from a channel comes back only when the window of that channel is not moved. Source: `scripts/wl/knowledge.py`, `add` and `record`

### Where it meets the Inbox

- The Inbox creates no card for a to-do that the base holds as knowledge, and shows the files of the base as the choice for the Reference outcome. Source: `skills/inbox/SKILL.md`, Capture 4 and Process 2
- The prompt from the Inbox page can also append an entry to the base. The write is under a file lock, so it can run in parallel with collecting in the background. Source: `skills/inbox/references/processing.md`; `scripts/wl/knowledge.py`, `file_lock("knowledge")`
- Saved stays out of the Inbox on purpose: the Inbox is tasks, Saved is material. Source: `2026-12-03-inbox-slack-todos-saved-split.md`

### Documentation

- The command table in the README and the comment in the example config say the knowledge comes from to-dos, although since version 0.8.0 it comes from Saved. Source: `plugins/daily-workflow/README.md:55`; `config.example.toml:60`
- Earlier renames of commands in the plugin left no aliases and no migration, because one person uses it. Source: `2026-12-14-morning-runs-inbox-3-day-plan-and-day-plan.md`, Context
- The plugin is at version 0.16.1. Source: `plugins/daily-workflow/.claude-plugin/plugin.json`

## Out of scope

- New sources of knowledge besides Saved and the followed channels.
- Inbox cards from messages in Saved.
- The format of the entries and files of the base.
- Running Morning on a schedule.

## Decision log

<a name="d1"></a>
### D1: When does Morning collect knowledge?

Round 1 · from Q1 · topic: Order

**Chosen: A, In the background, from the start of Morning** (recommended). A separate agent starts together with the Inbox and works while you fill in the pages. It does not make you wait longer for any step. The result appears in the first answer after it finishes.

Why: Recommended option accepted: a separate agent starts together with the Inbox, and the result appears in the first answer after it finishes. The order of the three steps and the two stops stay.

<details>
<summary>Not chosen (2)</summary>

- **B, At the end, after the day plan.** A fourth step in the same session. The simplest, but when you stop the chain earlier, no knowledge is collected that day.
- **C, At the start, before the Inbox.** The Inbox already sees the new entries and files of the base. But you wait for the Inbox page longer, by the whole time of collecting.

</details>

<a name="d2"></a>
### D2: How much of the Saved list does Morning read every day?

Round 1 · from Q2 · topic: Scope

**Chosen: A, The last 30 days every day, everything once a week** (recommended). An ordinary morning is cheap. An old message saved yesterday reaches the base after a week at the latest. The state of the base gets the date of the last full read.

Why: Recommended option accepted: an ordinary morning reads the last 30 days of Saved, and once a week the whole list. The state of the base gets the date of the last full read.

<details>
<summary>Not chosen (2)</summary>

- **B, The whole list every day.** The same as the manual command today. Nothing waits and the script needs no change, but every morning costs the most tokens.
- **C, Only the last 30 days.** The cheapest. Older messages saved later are found only by the command run by hand.

</details>

<a name="d3"></a>
### D3: What happens when an entry fits none of the existing files?

Round 1 · from Q3 · topic: Approval

**Chosen: B, The new file is created without asking.** No questions, the answer only names the new files. Over time there may be many small files to merge by hand.

Why: Morning should work without additional questions. The new file is created right away and the answer names it. The rule "one file per distinct subject, no catch-all file" stays.

<details>
<summary>Not chosen (2)</summary>

- **A, The entry waits, the question comes at the end of Morning** (recommended). Entries that fit are stored right away. You see the proposals of new files once, under the day plan. Without an answer nothing is lost: the next run finds these entries again and proposes them once more.
- **C, A question at the nearest stop.** A question next to the Inbox page or the board. Faster, but it mixes with the prompt you paste there.

</details>

<a name="d4"></a>
### D4: What does Morning do when there is no knowledge base yet?

Round 1 · from Q4 · topic: Approval

**Chosen: A, Skips the knowledge and gives the command** (recommended). One line: build the base once with `/daily-workflow:inbox knowledge`. The big, one-time review does not enter the morning.

Why: Recommended option accepted: the one-time review of everything does not enter the morning. Morning gives the command that builds the base; after [D6](#d6) it is `/daily-workflow:knowledge`.

<details>
<summary>Not chosen (1)</summary>

- **B, Builds the base as part of Morning.** Nothing has to be run separately, but the first morning is long and ends with a list of files to approve.

</details>

<a name="d5"></a>
### D5: What does Morning show about the collected knowledge?

Round 1 · from Q5 · topic: Result

**Chosen: A, Briefly, with a list of new requests** (recommended). One line with the number of entries per file, the new requests with links, the sources that failed and the `open` command. When there is nothing new: one sentence.

Why: Recommended option accepted: one line with the number of entries per file and the new files, the new requests with links, the failed sources and the `open` command. When there is nothing new: one sentence.

<details>
<summary>Not chosen (2)</summary>

- **B, Only the numbers.** One line: how many entries, how many requests, what failed. You read the requests in the file.
- **C, The full list of entries.** The title of every new entry with a link. Everything is visible, but the morning answer gets long.

</details>

<a name="d6"></a>
### D6: What happens to the separate command for collecting knowledge?

Round 1 · from Q6 · topic: Command

**Chosen: B, A separate skill /daily-workflow:knowledge.** Every part of Morning then has its own skill, and the Inbox handles only the Inbox. More changes: a new skill, moving the rules and the references.

Why: Every part of Morning has its own skill, and the Inbox handles only the Inbox. The rules from `knowledge.md` move to the new skill, and the Reference outcome of the Inbox refers to them there.

<details>
<summary>Not chosen (2)</summary>

- **A, /daily-workflow:inbox knowledge stays** (recommended). No change: the first build of the base, a full read on demand and a retry after a failure. Morning uses the same rules.
- **C, It goes away, only Morning stays.** One way. But the base cannot be built or extended without the whole morning.

</details>

<a name="d7"></a>
### D7: Does /daily-workflow:knowledge run by hand also create new files without asking?

Round 2 · from Q7 · topic: Approval

**Chosen: A, Yes, the same as in Morning** (recommended). One rule in both places. The answer names the new files.

Why: Recommended option accepted: one rule from [D3](#d3) in both places. It applies to later runs; when the base is built for the first time, the list of files still waits for the user's approval.

<details>
<summary>Not chosen (1)</summary>

- **B, No, by hand it asks.** When you run it by hand you are there anyway, so you control the files. The skill then has two variants of the same rule.

</details>

<a name="d8"></a>
### D8: How much of Saved does /daily-workflow:knowledge run by hand read?

Round 2 · from Q8 · topic: Scope

**Chosen: A, Always the whole list** (recommended). As today. A manual run is the way to get a full read right away, and it counts as the weekly full read.

Why: Recommended option accepted: a manual run always reads the whole list and moves the date of the last full read from [D2](#d2).

<details>
<summary>Not chosen (1)</summary>

- **B, The same as Morning.** The last 30 days, and everything when a week has passed. Cheaper, but an old message saved today cannot be added right away.

</details>

<a name="d9"></a>
### D9: What does the old command /daily-workflow:inbox knowledge do?

Round 2 · from Q9 · topic: Command

**Chosen: A, It goes away** (recommended). No alias, as in the earlier renames in this plugin. One command stays.

Why: Recommended option accepted: the Inbox loses the `knowledge` mode without an alias, and `/daily-workflow:knowledge` is the only command.

<details>
<summary>Not chosen (1)</summary>

- **B, It leads to the new skill.** The old habit keeps working, but the Inbox still has a mode that does not belong to it.

</details>

<a name="d10"></a>
### D10: How does Morning start the knowledge run?

After implementation · 2026-12-22 · topic: Order

**Choice:** Morning checks with `worklog knowledge start` that the base exists, then starts one `general-purpose` agent that follows the skill `knowledge` with a new argument, `daily`. The argument selects the short read of Saved and forbids questions. While an agent of this session still runs, no second one is started.

Why: [D1](#d1) and [D6](#d6) say where the work happens, not how the background run differs from a manual one. The check costs one local command and saves an agent when there is no base.

<a name="d11"></a>
### D11: When is the weekly full read of Saved due?

After implementation · 2026-12-22 · topic: Scope

**Choice:** When the last full read is 7 or more calendar days old, or there was none, so the first Morning after the update reads the whole list. The date is `saved_full` in `.state.json`, set by `worklog knowledge record --saved-full`, only when the list was read to its end. `worklog knowledge start` returns `saved.full_due` and the 30-day window.

Why: [D2](#d2) gives the rhythm. A full read that was cut short must not count, or old messages would wait another week.

<a name="d12"></a>
### D12: What counts as "no knowledge base yet"?

After implementation · 2026-12-22 · topic: Approval

**Choice:** No files, or no recorded run (no channel window and no full read of Saved).

Why: The Reference outcome of the Inbox can create a file before the base is built. With files alone as the test, [D4](#d4) would not hold: Morning would then build the whole base and its files without asking.

<a name="d13"></a>
### D13: What happens when the background run ends while a page waits for the user?

After implementation · 2026-12-22 · topic: Result

**Choice:** Morning answers right away with the short report and one line saying which prompt is still awaited. This does not start the next step. A run that is still going after the day plan is reported when it finishes, and a failed one gets one line with the reason.

Why: The end of a background agent starts a turn of its own, and [D1](#d1) and [D5](#d5) do not say what that turn does to the chain.

<a name="d14"></a>
### D14: Does the daily result mention Slack Connect?

After implementation · 2026-12-22 · topic: Result

**Choice:** No. Only a manual run says that saved messages from Slack Connect channels are not visible.

Why: It is a constant limit, not news, and [D5](#d5) asks for one sentence when nothing is new.
