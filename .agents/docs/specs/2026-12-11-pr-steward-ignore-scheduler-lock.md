---
created: 2026-12-11
updated: 2026-12-11
status: implemented
format: 2
---

# pr-steward: the scheduler lock file is not an uncommitted change

`/mk:pr-steward` ignores `.claude/scheduled_tasks.lock`, the file Claude Code writes for the steward's own cron job, so the file no longer stops the steward's code changes.

## Context

pr-steward changes code (rebase, fix, version bump, pull) only in a clean checkout: decision [D25](2026-12-08-pr-steward.md#d25) of the pr-steward spec. The steward also schedules itself with a cron job, and Claude Code then writes `.claude/scheduled_tasks.lock` into the project folder. In a repo that does not ignore `.claude/`, this file makes the checkout look dirty. From the second run on, or from the first when the session already has another cron job, the steward skips every code change and reports `code changes skipped: uncommitted changes`. The steward blocks itself.

Ignoring the file means two things: it does not count as an uncommitted change, and it never gets into a commit made by the steward. My own work in progress is protected as before.

## Facts

### pr-steward

- Step 0.5 "Dirty checkout": when `git status --porcelain` is not empty, the run makes no code changes (no rebase, no fix, no version bump, no local test run, no pull) and the session line says `code changes skipped: uncommitted changes`. Source: `plugins/mk/skills/pr-steward/SKILL.md:43`
- The rule comes from D25 of the pr-steward spec: with uncommitted changes the steward skips code changes in that run, so my work in progress is never touched. Source: `.agents/docs/specs/2026-12-08-pr-steward.md`, D25
- The first invocation creates an hourly cron job with `CronCreate`. The dirty check of step 0.5 runs before it. Source: `plugins/mk/skills/pr-steward/SKILL.md:43` and `:54`
- The skill does not say how the steward stages files for its own commits (fix, version bump). Source: `plugins/mk/skills/pr-steward/SKILL.md`, steps 4.3 and 5.2
- The steward's state file is in the git dir, never in the working tree. Source: `plugins/mk/skills/pr-steward/SKILL.md:47`

### Claude Code

- Claude Code writes `.claude/scheduled_tasks.lock` into the project folder as soon as the session has a cron job, also for a session-only job. The file stays after the job is deleted with `CronDelete`. Source: checked in a Claude Code 2.1.340 session: `CronCreate`, `ls .claude/`, `CronDelete`, `ls .claude/`
- The file is the scheduler lock of the session: one line of JSON with the session id, the process id and the time the lock was taken. Source: content of the file; log texts "scheduler lock held by session" and "released scheduler lock" in Claude Code 2.1.340
- Session-only jobs are not written to `.claude/scheduled_tasks.json`, so the steward's job adds no other file. Source: `CronCreate` tool description

### git

- `git status --porcelain` reports the lock as `?? .claude/scheduled_tasks.lock` when `.claude/` has tracked files, and as `?? .claude/` when the whole folder is untracked and holds nothing else. Source: checked with git 2.43.0 in a test repo
- `git status --porcelain -- . ':(exclude).claude/scheduled_tasks.lock'` prints nothing in both cases when the lock is the only change, and still lists every other changed or untracked file. From a subfolder the same works with `':(top)' ':(top,exclude).claude/scheduled_tasks.lock'`. Source: checked with git 2.43.0 in a test repo
- The untracked lock does not block `git rebase` or `git reset --hard HEAD~1`, and both leave the file in place. Source: checked with git 2.43.0 in a test repo

### This repo

- This repo ignores `/.claude/`, so the problem does not show here. It shows in repos that commit `.claude/` (skills, settings). Source: `.gitignore:8`
- Every plugin change needs a `version` bump in `.claude-plugin/plugin.json`. mk is at 4.2.0. Source: `README.md:31`, `plugins/mk/.claude-plugin/plugin.json`

## Out of scope

- Any other changed or untracked file, also `.claude/scheduled_tasks.json` and other files Claude Code writes under `.claude/`: they still count as uncommitted changes.
- Deleting, moving or editing the lock file: it belongs to Claude Code's scheduler.
- Changes to `.gitignore` or `.git/info/exclude` of the repo the steward works in.
- The team's dependency-steward and Claude Code's built-in `/steward`.

## Decision log

<a name="d1"></a>
### D1: How does pr-steward ignore `.claude/scheduled_tasks.lock`?

Round 1 · from Q1

**Chosen: A, Filter in the steward, no change to the repo or git setup** (recommended). The steward leaves this one file out of its `git status --porcelain` check and never adds it to a commit (it stages its own files by path). Nothing changes in the repo or in the git setup. The file still shows in my own `git status`.

Why: The steward's own cron job must not stop its code changes, and the fix stays inside the steward: the repo, the PR and my git setup are left as they are.

<details>
<summary>Not chosen (2)</summary>

- **B, Line in .git/info/exclude.** The steward adds the path once to the local exclude file (never committed, shared by all worktrees of the repo). Git hides the file everywhere, also from my `git add -A`. The steward changes my local git setup.
- **C, Line in .gitignore in the PR.** The steward adds the path to `.gitignore` on the PR branch. Fixes it for everyone on the project, but adds a change to the PR that is not about its subject.

</details>
