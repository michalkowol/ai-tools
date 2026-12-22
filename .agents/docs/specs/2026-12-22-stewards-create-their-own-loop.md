---
created: 2026-12-22
updated: 2026-12-22
status: implemented
format: 2
---

# pr-steward and dependency-steward create their own loop

Typing `/mk:pr-steward` or `/mk:dependency-steward` once is enough: the skill makes the first pass right away and sets up the repetition itself. `/loop 1h` is no longer needed.

## Context

Today one invocation of a steward is one pass, and the repetition has to be added by hand with `/loop 1h`. It is easy to forget, and then the steward runs only once. Goal: one command, the first pass immediately, the next ones every hour, never two loops of the same skill in a session.

This changes decision D12 of the spec [2026-12-21-workspace-stewards-and-review-queue](2026-12-21-workspace-stewards-and-review-queue.md) (loop from outside with `/loop`, the skill creates no cron jobs).

## Facts

### The skills today

- pr-steward makes one pass and creates no cron job. When `CronList` does not show its job, the report ends with the hint `/loop 1h /mk:pr-steward`. Source: `plugins/mk/skills/pr-steward/SKILL.md`, intro and step 11
- pr-steward accepts only the argument `manual`; any other one stops the skill. Source: same file, section Modes
- dependency-steward makes one pass and gives `/loop 1h` only in its description. It accepts only `force`, valid only without `/loop`. Source: `plugins/mk/skills/dependency-steward/SKILL.md`, description and step 1.1
- Outside the window Mon-Fri 9:00-17:00 dependency-steward does nothing, and it approves and merges only Mon-Thu 9:00-15:00, in the time zone of the session. Source: same file, step 1.2
- Both skills stop when the session runs inside a repo instead of a workspace directory. Source: both files, section Workspace, point 1
- The README describes running both stewards with `/loop 1h`. Source: `README.md:37`

### Earlier version

- The first pr-steward created a cron job itself, a separate one per PR. Before creating it, it checked `CronList`: the same mode kept the job, another mode replaced it. Source: [2026-12-08-pr-steward](2026-12-08-pr-steward.md), D4 and D28

### Cron in Claude Code

- A job lives only in the session that created it and is gone when the session is closed. Source: description of the `CronCreate` tool
- A job fires only while the session is idle. Source: description of the `CronCreate` tool
- `CronCreate` schedules the next time that matches the cron expression and runs nothing right away, so the first pass is made by the invocation of the skill itself. Source: description of the `CronCreate` tool
- A recurring job can fire up to 30 minutes later than the cron expression says. The results of `CronCreate` and `CronList` give the actual time. A minute other than 0 and 30 is advised. Source: description of the `CronCreate` tool
- A recurring job expires after 30 days. Source: description of the `CronCreate` tool

## Out of scope

- A loop that works after the session is closed (cloud tasks, system cron).
- Changes to what the stewards do with PRs during a pass, and to the work and merge windows.
- risk-review: it is still run on demand.

## Decision log

<a name="d1"></a>
### D1: When is the cron job created in the first run? The first pass starts right away in both variants; the question is only about the order.

Round 1 · from Q1 · topic: Loop

**Chosen: B, After the pass, together with the report.** The loop is created only after a successful pass. A first pass that breaks off leaves the session without a loop.

Why: The loop starts only once a pass has worked, and the report can say in one place what was done and when the next run is.

<details>
<summary>Not chosen (1)</summary>

- **A, Before the pass, after checking the argument and the directory** (recommended). The loop exists even when the first pass breaks off or waits for my answer. A wrong directory or argument creates no loop.

</details>

<a name="d2"></a>
### D2: How often does the loop run and can it be changed?

Round 1 · from Q2 · topic: Loop

**Chosen: A, Fixed 1h, no argument** (recommended). As today. Another interval is still possible with `/loop 2h /mk:pr-steward`: the skill sees the existing job and does not create a second one.

Why: One hour is the interval used today, and `/loop` covers the rare need for another one.

<details>
<summary>Not chosen (1)</summary>

- **B, 1h by default, interval in the argument.** For example `/mk:pr-steward 2h`. More convenient, but it adds parsing the argument and turning the interval into a cron expression.

</details>

<a name="d3"></a>
### D3: In which hours does the dependency-steward loop run? Outside the work window (Mon-Fri 9:00-17:00) the skill only prints that it did nothing.

Round 1 · from Q3 · topic: dependency-steward

**Chosen: A, Every hour, only in the work window** (recommended). A cron like `7 9-16 * * 1-5`. No empty runs at night and at weekends. The window is then written in two places of the skill: in the cron and in the condition.

Why: Runs outside the window do nothing and only cost tokens.

<details>
<summary>Not chosen (1)</summary>

- **B, Every hour, around the clock.** A simple cron, the same as in pr-steward. About 128 empty runs a week, each of them costs tokens.

</details>

<a name="d4"></a>
### D4: How to make one pass without a loop?

Round 1 · from Q4 · topic: Arguments

**Chosen: A, Argument once in both skills, force also without a loop** (recommended). `/mk:pr-steward once`, also `once manual`. `force` in dependency-steward stays one deliberate pass and neither creates a loop nor touches an existing one.

Why: A single pass stays possible in both skills now that the loop is the default.

<details>
<summary>Not chosen (1)</summary>

- **B, Only force, no once.** Fewer arguments. pr-steward always creates a loop, and a single pass requires removing it.

</details>

<a name="d5"></a>
### D5: How to stop the loop?

Round 1 · from Q5 · topic: Arguments

**Chosen: A, Argument stop** (recommended). `/mk:pr-steward stop` removes the job of this skill and ends without a pass. Closing the session also ends the loop.

Why: A loop the skill creates itself needs an equally simple way to end it.

<details>
<summary>Not chosen (1)</summary>

- **B, No argument.** I close the session or ask Claude to remove the job. The report gives the job ID.

</details>

<a name="d6"></a>
### D6: What does pr-steward do when a loop exists and I type it in another mode? For example a loop runs in auto mode and I type `/mk:pr-steward manual`.

Round 1 · from Q6 · topic: pr-steward

**Chosen: A, Replaces the loop with the new mode** (recommended). The old job is removed, the new one has `manual`. There is always one loop, in the mode typed last. The first version of the skill worked this way.

Why: One loop in the mode typed last; a one-off check in another mode is covered by `once` ([D4](#d4)).

<details>
<summary>Not chosen (1)</summary>

- **B, One pass in the new mode, the loop unchanged.** Good for a one-off check, but changing the mode of the loop requires stopping it first.

</details>

<a name="d7"></a>
### D7: What happens after 30 days, when the cron job expires? Claude Code then fires it one last time, with a note that it is the last run, and removes it.

Round 1 · from Q7 · topic: Loop

**Chosen: A, The skill renews the loop** (recommended). The last run creates a new job and says so in the report. The loop lives as long as the session.

Why: The stewards have no time limit of their own, so the expiry of the job must not end them silently.

<details>
<summary>Not chosen (1)</summary>

- **B, The loop ends.** The report says that it was the last pass and how to start again. A forgotten loop ends by itself.

</details>

<a name="d8"></a>
### D8: Does dependency-steward create the loop when it is started outside the work window?

After implementation · 2026-12-22 · topic: dependency-steward

**Choice:** Yes. It does nothing on the PRs, creates the job and says when the next run is. A pass that stops because of a wrong directory or missing GitHub access creates no job.

Why: No decision covered it; without the job the steward would have to be started again when the window opens.

<a name="d9"></a>
### D9: On which minute does the dependency-steward job run?

After implementation · 2026-12-22 · topic: dependency-steward

**Choice:** A minute from 1 to 29, hours 9-16, Mon-Fri.

Why: A job can fire up to 30 minutes late; with a later minute the last run of the day could fall after 17:00.

<a name="d10"></a>
### D10: What happens with `force` in a job created with `/loop`?

After implementation · 2026-12-22 · topic: Arguments

**Choice:** `force` is ignored and the run is treated as one without an argument; the skill recognises it by a job in `CronList` whose prompt has `force`.

Why: `force` was already ignored inside a loop, but the skill now needs a way to tell such a run from a `force` typed by hand while its own loop exists.

<a name="d11"></a>
### D11: Which schedule does a renewed job get?

After implementation · 2026-12-22 · topic: Loop

**Choice:** The cron expression of the old job when `CronList` still shows it, otherwise the default one of the skill.

Why: A loop created with another interval through `/loop` ([D2](#d2)) should keep it after the renewal.
