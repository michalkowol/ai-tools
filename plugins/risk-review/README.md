# risk-review

Code review by risk on an HTML page. Most code is written by agents now, so there is more of it than anyone reads line by line. This page does not ask you to: it says how the change works, which files need every line read and why, and what is wrong with it.

```
/plugin install risk-review@michalkowol
/risk-review:review                    # in a workspace directory: every PR waiting for your review
/risk-review:review org/shop#412       # in a workspace directory: one PR, by owner/repo#n or URL
/risk-review:review                    # in a repo: a self-review of your branch before the push
```

## Self-review

Run it in a repo, without an argument. The page shows everything your branch changes since the merge-base with the default branch: commits, uncommitted changes and new files that are not ignored, so what the reviewer of the PR will see. On `main` these are the unpushed commits and the local changes. It reads nothing from GitHub and does not fetch.

Paste the prompt from the page back into the session: the agent makes the changes your comments ask for and refreshes the page. Changed files lose Viewed, so you read only the fixes. You commit and push yourself.

The agent of the session does the review, also when it wrote the code. For a fresh look start it in a new session. A PR as an argument does not work in a repo: use the workspace directory.

## Workspace

For PRs start the session in an empty directory of its own, not in a repo. The skill keeps one clone and one worktree per PR there:

```
<root>/<repo>/main          clone of the repo on its default branch
<root>/<repo>/<n>-<slug>    worktree of PR <n> on branch pr-<n>, e.g. 412-add-filters
```

Without an argument it reads the PRs waiting for your review (https://github.com/pulls/reviews), clones a repo it does not have yet, removes the worktrees of PRs that are merged or closed or that you reviewed and left the list (clean worktrees only), creates a worktree for every new PR, reviews every new PR and every PR with new commits, and ends with the next steps. PRs opened by bots (Renovate, Dependabot, Snyk …) get no review: `/mk:dependency-steward` handles them. Git talks to GitHub through `gh auth git-credential`, passed with `-c`, so the global git config stays as it is. The skill never writes to GitHub: you publish the pending review.

## Next steps

A self-review ends with one next step for your change. For PRs every answer of the skill (after the queue, after one PR, after `apply`, after the comments are posted) ends with a table of the PRs that wait for your move, each with one next step, and under it the commands in the same order, each in its own block:

| # | PR | Title | Next step |
|---|---|---|---|
| 1 | org/shop#398 | Refund twice | Publish the pending review in GitHub |
| 2 | org/shop#412 | Add filters | Review: 120 lines to read, 2 AI findings. CI red: build |

Started reviews come first (a pending review to publish, comments to post), then the pages to read, from the fewest lines. CI is mentioned only when it is red. The list comes from `risk_review.py next <root>`, which only reads: the queue, your reviews and the CI state from GitHub, and the pages in the workspace. What you marked on a page stays in the browser, so the table does not know how far you got.

## The page

From the top:

- **Design:** a short paragraph when the diff does not do what the PR, the ticket or the spec asks for, or does more (nothing when they match); then how the change works, up to 3 Mermaid diagrams when they help (data flow, dependencies, calls, states, data model) with new, changed and removed parts in colour, and 2 or 3 questions with hidden answers to check your own understanding. They block nothing. A click enlarges a diagram. Mermaid is loaded from jsDelivr, pinned with SRI, only when there is a diagram; one that cannot be drawn shows its code.
- **The diff, in groups and levels:** production code, then test code, then other files, each group in three levels; side by side or unified, coloured by line and by changed words, with syntax colours from highlight.js (loaded from jsDelivr, pinned with SRI). In "read" and "skim" files every fragment of the change has a risk from the LLM: its line numbers are dark green (very low), green, yellow, orange or red (critical), and hovering the (i) at its first line shows the AI comment: why this level and what to check. A click on (i) keeps it open. An orange or red fragment makes a "skim" file "read".
- **Prompt:** a "Copy prompt" button: your comments and the accepted findings, to paste back into the session. Copying marks them sent; with no new comments the button copies the last prompt again.

Names in backticks and code blocks are shown as code in every text on the page.

The side panel has two tabs. **Files** shows one group at a time (tabs Production / Test / Other, a clay dot when something waits in the group; a click also scrolls the diff to the group), each level as a directory tree, and a comment icon next to a file: clay while an LLM finding waits for your decision or a comment of yours is not yet copied into a prompt, grey when everything there is handled. "Skip" files are listed only when they have a finding or a comment. **Comments** lists the comments on the whole review, then the findings and your comments by file, with a Waiting / All filter; a click goes to the line.

On the page you comment on a line (click a line number, shift-click for a range), on a file or on the whole review, and accept, edit or reject each finding. The prompt turns the comments into a pending GitHub review in English; you run the `gh api` command and publish the review in GitHub. In a self-review the comments are changes for the agent to make. A finding of the LLM that you accepted ends with the line `🤖 _Generated by AI. Approved by Human._`; your own comments do not.

## Groups

The diff and the file list are split into groups, and every group has its own levels:

| Group | What is in it |
|---|---|
| Production code | everything that can break production: source code, application configuration, infrastructure, migrations, CI, build files, and instructions that run (skills, commands, agents) |
| Test code | tests, fixtures, mocks and test data |
| Other | documentation, lockfiles, settings of the repo and of tools |

The script sets the group from the path. The LLM can move a file that the path got wrong, from the content of the file; the page marks it "group set by the LLM". The group never changes the level. A change without test files shows "Test code (0)" with a note; an empty "Other" group is not shown.

## Levels

| Level | What you do | Done when |
|---|---|---|
| Read line by line | read every line; the orange and red fragments are listed under the file head | each file is marked Viewed |
| Skim | glance through | each file is marked Viewed, or one click accepts the rest of the level in a group |
| Skip | nothing; mechanical changes, collapsed with their reason | the same as Skim |

"Viewed" is in the file head, which stays at the top of the window while you read the file, and below the diff. The button that accepts a level takes the files not marked yet; it is in the level head and below its last file. Its Undo clears the whole level, Viewed included. After a click at the bottom the file or the level collapses and what follows it stays in place.

Who decides:

1. Path rules: `.agents/review-rules.toml` in the repo, then the built-in rules. The first rule that matches counts. A rule that says "read" always holds.
2. Mechanical detection gives "skip": a rename with no content change, a whitespace-only change, lockfiles, generated paths, and a generated-file marker (`@generated`, `DO NOT EDIT` …) on an unchanged line in the first 5 lines of the file.
3. The LLM rates the files no rule rated, from the content of the change. It can raise a level, never lower one, and never gives "skip". A file nobody rated is "read".

Text in the PR cannot lower a level, and a marker the change adds itself does not count.

Findings: only `bug` and `risk` that the agent checked a second time in the code and wrote evidence for, and real questions. A missing or weak test is a `risk` only when a mistake there would really hurt. Nits are off.

## Rules file

Optional, one file in the repo: `.agents/review-rules.toml`. It is read from the base branch (in a self-review from the merge-base), so a change cannot bring its own rules. A change to the file itself is "read".

```toml
[[rule]]
name   = "auth"
level  = "read"
paths  = ["**/auth/**", "**/security/**"]
reason = "A mistake here lets the wrong user in."

[[rule]]
name   = "docs"
level  = "skim"
paths  = ["docs/**", "*.md"]
reason = "Text, no behaviour."

[[rule]]
name   = "generated"
level  = "skip"
paths  = ["**/generated/**", "*.lock"]
reason = "Generated, not written by hand."
```

- `level`: `read`, `skim` or `skip`. `paths`: globs like in `.gitignore`: `**` crosses folders, `*` stays in one, a pattern without `/` matches the name in any folder; case does not matter. `name` and `reason` are shown on the page.
- Rules are checked top to bottom, before the built-in ones. A rule matches the new or the old path of a renamed file.
- A rule that is not valid is left out and the page shows the error in its header.

Built-in rules, used when no rule of the repo matches:

| Rule | Level | Paths (examples) |
|---|---|---|
| lockfiles | skip | `package-lock.json`, `yarn.lock`, `poetry.lock`, `go.sum`, `*.lock` |
| generated | skip | `**/generated/**`, `*.min.js`, `*.pb.go`, `*_pb2.py`, `*.generated.*` |
| security | read | `**/auth/**`, `**/security/**`, `*permission*`, `*secret*`, `*jwt*`, `CODEOWNERS` |
| data-and-money | read | `**/migrations/**`, `*.sql`, `schema.*`, `**/billing/**`, `*payment*` |
| infrastructure | read | `.github/workflows/**`, `Dockerfile*`, `*.tf`, `**/deploy/**`, `.env*`, `package.json`, `pyproject.toml`, `build.gradle*` |
| contracts | read | `*openapi*`, `*.proto`, `*.graphql`, `*.avsc`, `**/contracts/**` |

The full lists are in `BUILTIN_RULES` in `scripts/risk_review.py`.

## Folder

The page lives in `.risk-review/` in the root of the PR's worktree with every version of the diff, so it works in a container that only mounts the workspace. The folder holds a `.gitignore` with `*`, so git ignores it. A self-review lives in `.risk-review/branch-<name>/` in the root of the repo, one folder per branch, so going back to a branch keeps its versions; remove old folders by hand. One PR review per worktree: when the folder holds a review of another PR, `start` stops and asks you to remove it. With `RISK_REVIEW_HOME` set, reviews go to `$RISK_REVIEW_HOME/<owner>/<repo>/pr-<n>/` or `…/branch-<name>/`, one folder per review. The browser state (comments, Viewed, accepted levels, the view) is in localStorage under one key per review.

Requires `git`, Python 3.11 or newer, and `gh` signed in for PRs. Tests: `python3 -m unittest discover -s plugins/risk-review/tests`.
