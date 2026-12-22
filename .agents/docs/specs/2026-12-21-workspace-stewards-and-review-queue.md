---
created: 2026-12-21
updated: 2026-12-22
status: implemented
format: 2
---

# dependency-steward in mk and three skills that work on a workspace: pr-steward, dependency-steward, risk-review

dependency-steward moves from the team marketplace into mk. pr-steward, dependency-steward and risk-review work only on a workspace with several repos, each in its own directory: one pr-steward session in a loop, one dependency-steward session in a loop and one risk-review session on demand. A PR worktree is named `<number>-<slug>`, for example `312-add-filters`.

## Context

I work on 2-3 repos at a time. Each of the three skills works in one repo today: pr-steward looks after one PR in the session's checkout, dependency-steward handles the bot PRs in the repo of the current checkout, risk-review reviews one PR in one worktree. For reviewing many PRs I have a separate workspace instruction file (the layout `<root>/<repo>/main` and a worktree per PR, cleanup, skipping bots). It works well, but it hardcodes repo and org names.

Goal: three sessions independent of any repo. One pr-steward session in a loop, one dependency-steward session in a loop, one risk-review session run on demand. dependency-steward comes into this marketplace like risk-review did. A PR worktree is named with the number and a short slug of the title, for example `312-add-filters`, instead of the number alone.

## Facts

### dependency-steward

- A reference copy of the team marketplace sits untracked in a directory in the repo root and goes away after this change. Source: `git status`
- There, dependency-steward is a template that the team plugin's init skill copies into a repo (into the repo's `.claude/skills/`), run as `/dependency-steward` with `/loop 1h`, argument `[force]`. Source: team plugin, `skills/init/assets/skills/dependency-steward/SKILL.md`
- It works on the repo of the current checkout: `gh repo view`, and `origin` must be that repo. Source: same file, start block
- Work window Mon-Fri 9-17, merge window Mon-Thu 9-15, in the session's time zone; `force` lifts the windows for one run. Source: same file, step 1.2
- It approves and squash-merges a bot PR once 7 criteria hold (checks, Copilot, threads, a version-only diff, local build, release notes). Source: same file, step 5
- It makes fixes in a temporary worktree `$TMPDIR/dependency-steward/<clone checksum>/pr-<n>`, detached, removed after the fix. Source: same file, step 4.3
- The bots table holds a self-hosted Renovate login with the org name; this repo needs a generic pattern (for example `renovate[bot]` and `renovate-*[bot]`). Source: same file, section Bots; `AGENTS.md`
- It reads commands and rules from `AGENTS.md`/`CLAUDE.md` and the standards linked from `.agents/docs/INDEX.md` on the default branch. Source: same file, step 1.4

### pr-steward

- A skill in mk (`/mk:pr-steward`, mk 5.0.0), argument `[PR number] [manual]`. Source: `plugins/mk/skills/pr-steward/SKILL.md`, `plugins/mk/.claude-plugin/plugin.json`
- One PR per invocation, in the session's checkout; a PR number of another branch stops the skill. It creates no worktree. Source: same file, step 0.3
- It creates a cron job per PR itself (`CronCreate`, hourly) and stops after a merge, a close or 7 days. State in `$(git rev-parse --git-dir)/pr-steward/<n>.json`. Source: same file, step 1
- This spec changes decisions D3 (scope), D4 (loop), D8 and D24 (checkout) of [2026-12-08-pr-steward.md](2026-12-08-pr-steward.md). Source: `.agents/docs/specs/2026-12-08-pr-steward.md`

### risk-review

- A separate plugin `risk-review` 0.3.2, skill `review`, argument `[PR number or URL | apply <folder>]`. Source: `plugins/risk-review/.claude-plugin/plugin.json`, `plugins/risk-review/skills/review/SKILL.md`
- One review per repo or worktree in `.risk-review/`; a review of another PR in the same folder stops `rr start`. With `RISK_REVIEW_HOME` the folders are `$RISK_REVIEW_HOME/<owner>/<repo>/pr-<n>/`. Source: `plugins/risk-review/scripts/risk_review.py:64-79`, `:631-654`
- The skill checks findings in the code, so it needs a checkout at the PR head, not only `gh pr diff`. Source: `plugins/risk-review/skills/review/SKILL.md`, section Review
- The user's workspace description: `<root>/<repo>/main` plus a worktree `<root>/<repo>/<n>` on branch `pr-<n>`; the list from `gh search prs --review-requested=@me --state=open`; fetch with the helper passed as `-c credential.helper=…`, without changing the global git config; cleanup after a merge or close, or after my review once the PR left the list, clean worktrees only; bot PRs are skipped and mentioned together; I do the approve and every other write to GitHub. Source: user's message in the session

### Repo

- The marketplace has 5 plugins: mk, html-spec, daily-workflow, html-review, risk-review; every plugin change needs a `version` bump. Source: `.claude-plugin/marketplace.json`, `README.md`
- The repo is public: no repo or org names, no bot logins with an org name and no PR numbers in files. Source: `AGENTS.md`

## Out of scope

- Removing dependency-steward from the team marketplace and from the repos the init copied it into (other repos).
- Removing the untracked reference copy of the team marketplace from this repo (the user does it after the implementation).
- Changes to dependency-steward's merge criteria, time windows and comment handling beyond what the workspace mode and removing the team's data need.
- html-review and its worktrees.

## Decision log

<a name="d1"></a>
### D1: Where does dependency-steward go?

Round 1 · from Q1 · topic: Plugin

**Chosen: C, Into mk next to pr-steward.** No new plugin: `/mk:dependency-steward`. mk grows by a skill that is a team skill, not a personal one.

Why: mk is installed everywhere I work, so the second steward goes next to pr-steward without a new plugin. The commands are `/mk:pr-steward` and `/mk:dependency-steward`; the `/stewards:…` names in later options are the A names.

<details>
<summary>Not chosen (2)</summary>

- **A, New stewards plugin with both stewards** (recommended). A `stewards` plugin with the skills `dependencies` (from the team marketplace) and `pr` (moved from mk): `/stewards:dependencies`, `/stewards:pr`. One workspace description in one plugin. mk loses a skill, so a major bump of mk.
- **B, Separate dependency-steward plugin.** pr-steward stays in mk. The workspace description is in two plugins (the stewards) plus risk-review.

</details>

<a name="d2"></a>
### D2: What about the `/mk:pr-steward` command after the move?

Round 1 · from Q2 · topic: Plugin · outcome: dropped

Why: The question applied only to Q1=A, and [D1](#d1) chose C, so pr-steward stays in mk.

<details>
<summary>Options (2)</summary>

- **A, Remove it at once** (recommended). Cron jobs live only in the session, so nothing lasting breaks. After the update the new command has to be typed.
- **B, Keep a redirect skill.** `/mk:pr-steward` says to use `/stewards:pr`. To be removed later.

</details>

<a name="d3"></a>
### D3: How does a skill know which repos it works on?

Round 1 · from Q3 · topic: Workspace

**Chosen: C, List from GitHub, missing repos cloned.** Repos from the results of `gh search prs`. Nothing to clone by hand, but the skill clones repos nobody asked for.

Why: Repos come from a GitHub search, so a new repo needs no manual clone. It conflicted with the answer to Q7 for risk-review; [D15](#d15) settles it.

<details>
<summary>Not chosen (2)</summary>

- **A, Session directory is the root, a repo is every <repo>/main** (recommended). No config file. A new repo = `git clone … <root>/<repo>/main`. owner/repo from `origin`, so repos from different orgs work.
- **B, Config file with the root and a repo list.** For example `~/.config/ai-tools/workspace.toml`. An explicit list and per-repo options, but one more file to maintain.

</details>

<a name="d4"></a>
### D4: Does the single-repo mode stay?

Round 1 · from Q4 · topic: Workspace

**Chosen: B, Workspace mode only.** One path to maintain. A single repo needs the workspace layout.

Why: One path to maintain: every skill runs from a workspace root.

<details>
<summary>Not chosen (1)</summary>

- **A, Yes, the mode follows from the session directory** (recommended). A session in a repo checkout works as today (one repo, one PR). A session in the workspace root (a directory without git, with `<repo>/main`) works on every repo.

</details>

<a name="d5"></a>
### D5: How is the slug in the worktree name `<n>-<slug>` made?

Round 1 · from Q5 · topic: Worktree

**Chosen: A, The LLM shortens the title to 1-6 words** (recommended). Kebab-case, ASCII, lowercase, no ticket key and no words like "feat", "chore". The worktree is found by the branch `pr-<n>` in `git worktree list`, not by its name. For example `312-add-filters`.

Why: A short, readable name; finding it by the `pr-<n>` branch still works after the title changes.

<details>
<summary>Not chosen (2)</summary>

- **B, Mechanically: the first 6 words of the title.** Repeatable, no LLM. Long titles give worse names, for example `312-add-the-new-filters-to`.
- **C, Like A, with the ticket key.** For example `312-proj-1234-add-filters`. Easier to find the ticket, a longer name.

</details>

<a name="d6"></a>
### D6: Where does the "PR review workspace" description go?

Round 1 · from Q6 · topic: Risk review

**Chosen: Other.**

> Note: Change risk-review completely into a workspace one.

Why: `/risk-review:review` itself becomes a workspace skill, with no separate queue skill. Local mode and the PR argument are settled in [D18](#d18) and [D19](#d19).

<details>
<summary>Not chosen (3)</summary>

- **A, New skill /risk-review:queue** (recommended). The generalized description as a skill in the risk-review plugin: the list of PRs waiting for my review, worktree cleanup, new worktrees, `/risk-review:review` in each, a refresh after new commits, `open` commands. No repo or org names.
- **B, A queue argument in /risk-review:review.** One skill. The review SKILL.md grows by a completely different flow.
- **C, It stays a workspace instruction file.** The plugin is unchanged, the README only gets a template file to copy. Every workspace keeps its own copy.

</details>

<a name="d7"></a>
### ~~D7: What about a PR to review in a repo that is not in the workspace?~~

Round 1 · from Q7 · topic: Risk review · superseded by [D15](#d15)

**Chosen: A, Listed as skipped, with a clone command** (recommended). For example `git clone https://github.com/org/shop <root>/shop/main`. The clone decision stays with me.

Why: The clone decision stays with me. It conflicted with [D3](#d3) (missing repos cloned); [D15](#d15) settles it.

<details>
<summary>Not chosen (2)</summary>

- **B, The skill clones it itself.** Fewer steps. Cloning a large repo takes time and space without asking.
- **C, Skip it silently.** The simplest, but the PR may go unnoticed.

</details>

<a name="d8"></a>
### D8: Does the queue review every new PR in one run?

Round 1 · from Q8 · topic: Risk review

**Chosen: A, Yes, all of them one by one** (recommended). As in the current description. Several large PRs make a long run.

Why: As in the current workspace description.

<details>
<summary>Not chosen (1)</summary>

- **B, A list, then a choice.** The skill shows the list (with sizes) and asks with AskUserQuestion which ones to review now. Worktrees and cleanup happen for all of them anyway.

</details>

<a name="d9"></a>
### D9: Which PRs does pr-steward look after in workspace mode?

Round 1 · from Q9 · topic: pr-steward · amended by [D25](#d25)

**Chosen: A, All my open PRs except drafts** (recommended). Author = me, repos of the workspace. A draft is not ready to be looked after. A PR comes under care when it leaves draft.

Why: A draft is not ready to be looked after; it enters the loop when it leaves draft.

<details>
<summary>Not chosen (2)</summary>

- **B, All my open PRs, drafts included.** A draft's branch is kept up to date and green too. More questions about PRs I am still working on.
- **C, Only the ones added by hand.** `/stewards:pr <repo>#<n>` adds a PR to the list. Full control, I have to remember to add it.

</details>

<a name="d10"></a>
### D10: Where does pr-steward change code in workspace mode?

Round 1 · from Q10 · topic: pr-steward

**Chosen: A, In the worktree with the PR branch, otherwise it creates <n>-<slug>** (recommended). It looks for a worktree with the PR branch in `git worktree list`. None: it creates `<root>/<repo>/<n>-<slug>` on the PR branch. A dirty worktree: no code changes, as today. My worktree stays up to date, but a rebase may come between my commits.

Why: It uses an existing worktree of the PR branch; with a separate workspace per skill (note in [D14](#d14)) that is usually a worktree the steward created.

<details>
<summary>Not chosen (1)</summary>

- **B, Always a temporary worktree, like dependency-steward.** Detached in `$TMPDIR`, removed after the push. Never touches my worktree, but after a rebase my local branch diverges and has to be reset.

</details>

<a name="d11"></a>
### D11: Does pr-steward remove the worktrees it created?

Round 1 · from Q11 · topic: pr-steward

**Chosen: A, Yes, after the PR is merged or closed, when clean** (recommended). It removes the worktree and the branch from the `main` checkout. A worktree with uncommitted changes stays and the steward asks. It does not touch worktrees I created.

Why: The steward cleans up after itself: clean worktrees only, and only its own.

<details>
<summary>Not chosen (1)</summary>

- **B, No, I clean up myself.** The steward only lists them in the report.

</details>

<a name="d12"></a>
### ~~D12: How does the pr-steward loop work in workspace mode?~~

Round 1 · from Q12 · topic: pr-steward · superseded by [D26](#d26)

**Chosen: A, /loop 1h from outside, no 7-day limit** (recommended). I start `/loop 1h /stewards:pr` myself, like dependency-steward. The skill creates no cron jobs. A PR is looked after as long as it is open.

Why: The same model as dependency-steward: one loop for every PR, no cron job per PR.

<details>
<summary>Not chosen (2)</summary>

- **B, The skill creates one cron job for the workspace.** `/stewards:pr` is enough. A 7-day limit for the whole cron job.
- **C, /loop as in A, 7-day limit per PR.** After 7 days a PR is skipped until I resume it. A forgotten PR does not hang in the loop forever.

</details>

<a name="d13"></a>
### D13: In which repos does dependency-steward work in workspace mode?

Round 1 · from Q13 · topic: dependency-steward

**Chosen: A, Every workspace repo where I can merge** (recommended). Repos with `viewerPermission` of at least WRITE. A repo without merge rights is skipped and listed in the report.

Why: The steward approves and merges, so it acts only where I can merge; the other repos are in the report.

<details>
<summary>Not chosen (2)</summary>

- **B, A repo list in the argument.** For example `/loop 1h /stewards:dependencies shop billing`. Explicit, but the list lives only in the loop command.
- **C, Every workspace repo.** The simplest. Merges in a repo I have access to only by chance.

</details>

<a name="d14"></a>
### D14: Where does dependency-steward make fixes in workspace mode?

Round 1 · from Q14 · topic: dependency-steward

**Chosen: B, A worktree in the workspace.** In `<root>/<repo>/<n>-<slug>`, removed after the fix. It is visible in the workspace while the work goes on, but mixes with the review worktrees.

> Note: For information: dependency-steward, risk-review and pr-steward will have completely separate directories (copies).

Why: Every skill has its own workspace directory with its own clones, so a fix worktree does not mix with review worktrees.

<details>
<summary>Not chosen (1)</summary>

- **A, A temporary worktree as today** (recommended). `$TMPDIR/dependency-steward/<clone>/pr-<n>` from the `<repo>/main` checkout, removed after the fix. The workspace stays clean.

</details>

<a name="d15"></a>
### D15: Does a skill clone missing repos itself?

Round 2 · from Q15 · topic: Workspace

**Chosen: B, All three clone themselves.** [D7](#d7) no longer holds. The least manual work.

Why: Every skill clones a missing repo into `<root>/<repo>/main` itself, so a new repo needs no manual step, also in risk-review.

<details>
<summary>Not chosen (2)</summary>

- **A, The stewards clone, risk-review only lists** (recommended). The steward loops run without me, so they clone themselves. In risk-review I work on demand and decide about the clone.
- **C, None clones, all of them list.** D3 applies to the repo list only, not to cloning. Workspace repos = only the ones I cloned.

</details>

<a name="d16"></a>
### D16: Where is the workspace root of each skill?

Round 2 · from Q16 · topic: Workspace

**Chosen: A, The directory the session starts in** (recommended). The skill works in `<cwd>/<repo>/main` and `<cwd>/<repo>/<n>-<slug>`. Wherever I start the session, that is the workspace. The skill refuses to start inside a git checkout.

Why: Each skill gets its own directory ([D14](#d14)) simply by starting its session there; no path is hardcoded.

<details>
<summary>Not chosen (1)</summary>

- **B, A fixed path per skill.** For example `~/workspaces/pr-steward`, `~/workspaces/dependency-steward`, `~/workspaces/risk-review`. Works from any directory, but the path is hardcoded.

</details>

<a name="d17"></a>
### D17: How does dependency-steward find repos on GitHub?

Round 2 · from Q17 · topic: dependency-steward · amended by [D25](#d25)

**Chosen: Other.**

> Note: https://github.com/pulls/reviews: find the PRs from Renovate and/or Dependabot and/or Snyk etc. there.

Why: The PRs come from the list of PRs where my review is requested (`gh search prs --review-requested=@me --state=open`), filtered to dependency-update bots (Renovate, Dependabot, Snyk and others). Their repos are the workspace repos; [D13](#d13) still limits them to repos where I can merge. These are the PRs risk-review skips.

<details>
<summary>Not chosen (3)</summary>

- **A, Repos I was active in during the last 30 days** (recommended). `gh search prs --involves=@me --updated=>=<date>` gives the repo list, and it looks for bot PRs in them. The list follows what I work on.
- **B, Org from the argument.** For example `/loop 1h /mk:dependency-steward org`; every repo of the org with bot PRs where I can merge. That may be many repos.
- **C, Every org I belong to.** No argument. The widest, with a risk of merges in repos I do not think about.

</details>

<a name="d18"></a>
### D18: What about the risk-review local mode (changes of my branch without a PR)?

Round 2 · from Q18 · topic: Risk review

**Chosen: A, Remove it** (recommended). risk-review is for PRs to review only. Less code in the script and SKILL.md.

Why: risk-review is for PRs to review only, so the local mode and its code go away.

<details>
<summary>Not chosen (1)</summary>

- **B, It stays, as an argument with a worktree path.** For example `/risk-review:review shop/312-add-filters` reviews the local changes of that branch.

</details>

<a name="d19"></a>
### D19: Does `/risk-review:review` take one PR as an argument?

Round 2 · from Q19 · topic: Risk review

**Chosen: A, Yes, a URL or owner/repo#n** (recommended). No argument: the whole queue. With an argument: only that PR (worktree, review), also when I am not among the reviewers.

Why: A single PR, also one where I am not a reviewer, can be reviewed without running the whole queue.

<details>
<summary>Not chosen (1)</summary>

- **B, No, always the whole queue.** One path. A PR outside the list needs me added as a reviewer.

</details>

<a name="d20"></a>
### D20: Which arguments stay in pr-steward?

Round 2 · from Q20 · topic: pr-steward · amended by [D27](#d27)

**Chosen: A, Only manual** (recommended). `manual` applies to the whole run. The PR number goes away: [D9](#d9) sets the scope.

Why: The loop covers every PR of mine ([D9](#d9)), so only the mode is left as an argument.

<details>
<summary>Not chosen (1)</summary>

- **B, manual and an optional PR.** Like A, plus `owner/repo#n` for one run on one PR, for example outside the loop.

</details>

<a name="d21"></a>
### D21: Where does pr-steward keep its state, and how does it know which worktrees it created?

After implementation · 2026-12-21

**Choice:** One state file per PR in the git dir of the repo's clone, `<root>/<repo>/main/.git/pr-steward/<n>.json` (the git common dir, shared by its worktrees). Its `worktree` field holds the path of a worktree the steward created; only that worktree is removed after a merge or close. The `started` and `mode` fields are gone: there is no 7-day limit ([D12](#d12)) and the mode is an argument of each run ([D20](#d20)).

Why: No decision covered it; the clone's git dir is outside every working tree and survives the removal of a PR worktree, and [D11](#d11) needs to tell the steward's worktrees from mine.

<a name="d22"></a>
### D22: What if `<root>/<repo>/main` already holds a clone of a repo with the same name from another owner?

After implementation · 2026-12-21

**Choice:** The directory is named after the repo only, as in the user's layout. When `<root>/<repo>/main` exists with an `origin` of another owner, the skill does not touch it and skips the PR (or, in dependency-steward, the repo) with the reason in the report.

Why: No decision covered a name clash; skipping keeps the layout from the user's description and never overwrites a clone.

<a name="d23"></a>
### D23: How does risk-review bring a PR worktree to a new head?

After implementation · 2026-12-21

**Choice:** When the PR head differs from the worktree's `HEAD` and the worktree is clean, the skill fetches `pull/<n>/head` and runs `git reset --hard FETCH_HEAD`, then reviews again. A dirty worktree is not moved; the answer says so. A page with the same head and an LLM file is not reviewed again.

Why: No decision covered it; the review worktree holds no work of mine (`.risk-review/` ignores itself), and a reset also follows a force push, where a fast-forward would fail.

<a name="d24"></a>
### D24: Does `RISK_REVIEW_HOME` stay, and what does `rr start` take?

After implementation · 2026-12-21

**Choice:** `rr start` needs a PR (number or URL); without one it fails. `RISK_REVIEW_HOME` stays and keeps one folder per PR, `$RISK_REVIEW_HOME/<owner>/<repo>/pr-<n>/`; the `branch-<name>` folders are gone with the local mode ([D18](#d18)). The page shows only the pull request mode.

Why: No decision covered the script interface; the variable costs a few lines and does not depend on the local mode.

<a name="d25"></a>
### D25: What about PRs in archived repos?

After implementation · 2026-12-22 · amends [D9](#d9), [D17](#d17)

**Choice:** They are left out: pr-steward, dependency-steward and risk-review search with `--archived=false`.

Why: A PR in an archived repo can no longer change, and https://github.com/pulls/reviews hides it, so the risk-review queue now matches that page.

<a name="d26"></a>
### D26: How do the steward loops work in workspace mode?

After implementation · 2026-12-22

**Choice:** Each steward makes a pass right away and then creates one hourly cron job for the whole workspace itself, dependency-steward only in its work window. `/loop 1h` is not needed. There is still no 7-day limit. The details are in [2026-12-22-stewards-create-their-own-loop](2026-12-22-stewards-create-their-own-loop.md).

Why: Starting the loop by hand was easy to forget, and then the steward ran only once.

<a name="d27"></a>
### D27: Which arguments do the stewards take now that they create the loop?

After implementation · 2026-12-22 · amends [D20](#d20)

**Choice:** pr-steward takes `manual`, `once` (also `once manual`) and `stop`; dependency-steward takes `once`, `force` and `stop`. `once` makes a single pass without a loop, `stop` ends the loop.

Why: With the loop as the default ([D26](#d26)) a single pass and the end of the loop need their own arguments; see D4 and D5 of [2026-12-22-stewards-create-their-own-loop](2026-12-22-stewards-create-their-own-loop.md).
