---
created: 2026-12-28
updated: 2026-12-28
status: implemented
format: 2
---

# risk-review: self-review before the push, without the html-review plugin

The `html-review` plugin goes away. `/risk-review:review` also handles your own changes before they reach GitHub: the same page, and the comments come back to the session as fixes to make.

## Context

The marketplace has two plugins for a review on an HTML page. `html-review` shows the whole diff with equal weight for every file, for a PR or for the local branch. `risk-review` sorts a change by risk, but since 2026-12-21 it takes only PRs.

After this change one plugin is left: other people's PRs from the workspace directory and your own changes before the push. It brings back the local mode removed by decision D18 of the spec [2026-12-21-workspace-stewards-and-review-queue.md](2026-12-21-workspace-stewards-and-review-queue.md), adapted to the current page.

## Facts

### risk-review today

- The skill stops when it runs inside a git checkout. “There is no review of local changes.” Source: `plugins/risk-review/skills/review/SKILL.md`, Modes and Workspace 1
- `rr start` needs a PR: it takes the diff from `gh pr diff` and the rules file from the base branch through the GitHub API. Source: `plugins/risk-review/scripts/risk_review.py`, `cmd_start`, `repo_rules_text`
- Local mode existed until the version of 2026-12-21: the merge-base with the default branch, uncommitted changes, new files, the rules from the merge-base and a “Local mode” section in Apply. The code is in the git history. Source: commit `42339a0`
- The page has the PR mode hard-coded in three places: the head of the prompt, the description of the “Copy prompt” button and the page header. Source: `plugins/risk-review/assets/review.js`, `promptText`, `promptBox`, `header`
- `rr payload` already refuses when the review is not in `pr` mode. Source: `plugins/risk-review/scripts/risk_review.py`, `cmd_payload`
- When `.risk-review/` holds another review, `start` ends with an error and asks to remove the folder. Source: `plugins/risk-review/scripts/risk_review.py`, `prepare_folder`
- The table of next steps reads the queue from GitHub and the pages from the worktrees in the workspace directory. Source: `plugins/risk-review/scripts/risk_review.py`, `cmd_next`, `local_reviews`
- One pass by the session agent was chosen on purpose: “in local mode the author judges itself”. Source: `.agents/docs/specs/2026-12-10-risk-based-code-review.md:293-295`

### html-review

- The plugin is 7 files in `plugins/html-review/`, version 0.3.0. risk-review does not use its code. Source: `git ls-files plugins/html-review`; `plugins/risk-review/skills/review/SKILL.md`
- Outside its own directory and the specs the name appears in `README.md`, `.claude-plugin/marketplace.json` and in the README and SKILL.md of the risk-review plugin. Source: `grep -rl html-review`
- With html-review the `nit` findings and the review of a PR by its number alone from a repo go away. risk-review leaves nits out on purpose. Source: `plugins/html-review/skills/review/SKILL.md`; `plugins/risk-review/skills/review/SKILL.md`

### Removing a plugin from a marketplace

- A `renames` map with the value `null` says that the plugin was removed and clears it from `enabledPlugins`. Without it the user sees “Plugin … not found in marketplace”. Source: [Claude Code documentation](https://code.claude.com/docs/en/plugins/host-marketplace.md), “Rename or remove a plugin”
- `"forceRemoveDeletedPlugins": true` uninstalls from the users' machines the plugins that are no longer in the marketplace. Source: [Claude Code documentation](https://code.claude.com/docs/en/plugins/host-marketplace.md), “Uninstall removed plugins from users' machines”

## Out of scope

- Older specs that describe html-review: they stay as history.
- `.html-review/` folders left in users' repos.
- The PR queue, the worktrees and the pending review: they work as before.

## Decision log

<a name="d1"></a>
### D1: How is a self-review started?

Round 1 · from Q1 · topic: Self-review

**Chosen: A, No argument, in a repo** (recommended). The place decides: in a repo `/risk-review:review` does a self-review, in the workspace directory the PR queue. Nothing to remember, and the error message goes away.

Why: One command for both; the directory already tells the two uses apart.

<details>
<summary>Not chosen (2)</summary>

- **B, A separate argument: /risk-review:review self.** It is explicit what runs. Without an argument in a repo there is still an error, with a hint about `self`.
- **C, A separate skill: /risk-review:self.** Shorter instructions in each skill, but the description of the levels, the groups and the page has to be shared or duplicated.

</details>

<a name="d2"></a>
### D2: Which changes does a self-review show?

Round 1 · from Q2 · topic: Self-review

**Chosen: A, The whole branch since the merge-base, with uncommitted changes** (recommended). Commits, uncommitted changes and new files, so what the reviewer of the PR will see. On `main` these are the unpushed commits and the local changes. Works the same when the branch already has an open PR.

Why: The self-review shows the same change the reviewer of the PR will see, also before it is committed.

<details>
<summary>Not chosen (2)</summary>

- **B, Only what is not on GitHub yet.** The difference from the pushed version of the branch. Shorter for later pushes, but the whole future PR is not visible.
- **C, Only commits since the merge-base.** Exactly what the push sends. Uncommitted changes have to be committed first.

</details>

<a name="d3"></a>
### D3: What does the agent do after the prompt from the page is pasted?

Round 1 · from Q3 · topic: Self-review

**Chosen: A, Fixes the code and refreshes the page** (recommended). Changed files lose Viewed, so you read only the fixes. You commit and push separately.

Why: The fixes are read before they are committed; the commit and the push stay with the user.

<details>
<summary>Not chosen (2)</summary>

- **B, Fixes, refreshes and commits.** The fixes are in the history right away, but every round leaves a commit before you look at it.
- **C, Fixes and refreshes, and on my request commits, pushes and opens a PR.** One skill leads to the PR. Duplicates `/mk:commit` and the skills that create PRs.

</details>

<a name="d4"></a>
### D4: Who looks for bugs in a self-review?

Round 1 · from Q4 · topic: Self-review

**Chosen: A, The session agent, one pass** (recommended). As chosen before and as for PRs. Cheap, and the agent knows your request. Running it in a new session gives a fresh look.

Why: The same way of working as for PRs; the known trade-off that the author may judge itself is accepted.

<details>
<summary>Not chosen (1)</summary>

- **B, One sub-agent without the session context.** Gets the diff and the intent, without the history of the conversation, so it does not defend its own code. Costs more tokens and time, and needs an exception to the “no sub-agents” rule.

</details>

<a name="d5"></a>
### D5: What happens when the same checkout holds a review of another branch?

Round 1 · from Q5 · topic: Self-review

**Chosen: A, A separate subfolder per branch** (recommended). `.risk-review/branch-<name>/`. Going back to a branch keeps its versions and Viewed. You remove old subfolders by hand.

Why: Branches change in an ordinary checkout, so a review of one must not block or erase the review of another.

<details>
<summary>Not chosen (2)</summary>

- **B, The new review replaces the old one.** Always one folder and a short path. After going back to the previous branch its versions and AI descriptions are created again.
- **C, An error, and the folder is removed by hand.** As for PRs. The least code, but it gets in the way at every change of branch.

</details>

<a name="d6"></a>
### D6: What does the answer end with in a self-review?

Round 1 · from Q6 · topic: Self-review

**Chosen: A, One next step for this change** (recommended). For example “open the page” with the `open` command, and after the fixes “look at the changed files, then commit and push”. No requests to GitHub.

Why: The queue belongs to the workspace directory; in a repo only this change matters.

<details>
<summary>Not chosen (1)</summary>

- **B, The same queue table.** Shows other people's PRs too, but a repo has no worktrees, so the table does not know the pages or their state.

</details>

<a name="d7"></a>
### D7: What does `/risk-review:review <PR>` do when it runs in a repo?

Round 1 · from Q7 · topic: PR from a repo

**Chosen: A, Still an error: run it from the workspace** (recommended). PRs have one place and one layout of worktrees. In a repo there is only the self-review.

Why: PRs keep one place, where the code around the diff always belongs to the PR.

<details>
<summary>Not chosen (1)</summary>

- **B, A review of the PR in the current checkout.** Replaces html-review completely. The code around the diff can be from another branch than the PR, so the agent has to check that before it rates.

</details>

<a name="d8"></a>
### D8: What about people who have `html-review` installed?

Round 1 · from Q8 · topic: Removing html-review

**Chosen: C, Only remove the entry.** The smallest change. Users get an error and uninstall the plugin themselves.

Why: The smallest change is enough; the accepted cost is that users see the error and uninstall the plugin themselves.

<details>
<summary>Not chosen (2)</summary>

- **A, A renames: null entry in marketplace.json** (recommended). Claude Code shows that the plugin was removed and clears it from `enabledPlugins`, instead of reporting a “not found” error.
- **B, renames: null and forceRemoveDeletedPlugins.** Also uninstalls the copy from the disk. The setting covers the whole marketplace, so it also acts on every future removal of a plugin.

</details>

<a name="d9"></a>
### D9: Does a self-review fetch the default branch first?

After implementation · 2026-12-28

**Choice:** No. The merge-base comes from `origin/HEAD` as last fetched (then `origin/main`, `origin/master`, `main`, `master`).

Why: A self-review reads nothing from GitHub, so it also works offline and in a repo without a GitHub remote.

<a name="d10"></a>
### D10: When does a self-review get a new version?

After implementation · 2026-12-28

**Choice:** Only when the diff changes. Committing the changes already shown keeps the version.

Why: A commit changes nothing that has to be read again. A PR review still gets a new version for a new head, because the pending review names the commit.

<a name="d11"></a>
### D11: What happens when the branch has no changes?

After implementation · 2026-12-28

**Choice:** `rr start` stops with “no changes on `<branch>` since `<base>`” and no page is made.

Why: An empty page has nothing to review.

<a name="d12"></a>
### D12: Where do the rules and the intent come from in a self-review?

After implementation · 2026-12-28

**Choice:** The rules file comes from the merge-base. The intent is the user's request in the session and its spec, then the commit subjects, the ticket keys and the spec paths found by the script.

Why: The same as in the earlier local mode; the change under review still cannot bring its own rules.

<a name="d13"></a>
### D13: How are new files shown that are links or very large?

After implementation · 2026-12-28

**Choice:** A link shows only its target path. A file over 200 KB is shown as binary, without its content.

Why: The file behind a link is not part of the change and may be private; a large file would swamp the page.

<a name="d14"></a>
### D14: What does the agent do with a comment that is a question?

After implementation · 2026-12-28

**Choice:** It answers the question and does not change the code. An unclear or contradictory comment is skipped and named in the answer.

Why: [D3](#d3) covers only comments that ask for a change.

<a name="d15"></a>
### D15: May the agent run tests in a self-review?

After implementation · 2026-12-28

**Choice:** Not during the review. After it makes the fixes it may run the tests of the repo.

Why: The ban protects from running code of other people's PRs; fixes to the user's own code should be checked.

<a name="d16"></a>
### D16: Where does a self-review go when `RISK_REVIEW_HOME` is set?

After implementation · 2026-12-28

**Choice:** To `$RISK_REVIEW_HOME/<owner>/<repo>/branch-<name>/`.

Why: The same layout as for PRs, one folder per branch as in [D5](#d5).
