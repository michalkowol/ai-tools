# risk-review

Code review by risk on an HTML page. Most code is written by agents now, so there is more of it than anyone reads line by line. This page does not ask you to: it says what the change is meant to do, which files need every line read and why, and what evidence stands behind the rest.

```
/plugin install risk-review@michalkowol
/risk-review:review            # the open PR of the current branch, else the local changes of the branch
/risk-review:review 412        # a PR by number or URL
```

It is separate from `html-review`: its own folder, page and state. Use one or the other for a change.

## The page

From the top:

- **Intent:** what the change is meant to do, whether the diff does it, what goes beyond it and what is missing. Sources: the PR title, description and linked issues, the ticket (when the session has a ticket tool), a spec in the repo, and in local mode your request in the session. A source that could not be read is listed as not read.
- **Risk map:** every file with its level and the reason.
- **Evidence:** the CI checks of the PR, the changed behaviours with the tests that check them and the files they are in, behaviour changes without a test, and weak tests (tautological, or checking the implementation). A test links to its line in the diff, a file to its diff. The agent runs nothing.
- **Design:** how the change works, and 2 or 3 questions with hidden answers to check your own understanding. They block nothing.
- **The diff, in three levels:** side by side or unified, coloured by line and by changed words, with syntax colours from highlight.js (loaded from jsDelivr, pinned with SRI).
- **Review record:** what you read line by line, what you skimmed, what you accepted on evidence. It stays on the page and in the prompt; nothing of it goes to the PR.
- **Prompt:** your comments and the accepted findings, to paste back into the session.

On the page you comment on a line (click a line number, shift-click for a range), on a file or on the whole review, and accept, edit or reject each finding. In PR mode the prompt turns the comments into a pending GitHub review in English; you run the `gh api` command and publish the review in GitHub. In local mode the agent makes the changes and regenerates the page.

## Levels

| Level | What you do | Done when |
|---|---|---|
| Read line by line | read every line; the risky parts are marked | each file is marked Viewed |
| Skim | glance through | one click accepts the level |
| Skip | nothing; mechanical changes, collapsed with their reason | one click accepts the level |

Who decides:

1. Path rules: `.agents/review-rules.toml` in the repo, then the built-in rules. The first rule that matches counts. A rule that says "read" always holds.
2. Mechanical detection gives "skip": a rename with no content change, a whitespace-only change, lockfiles, generated paths, and a generated-file marker (`@generated`, `DO NOT EDIT` …) on an unchanged line in the first 5 lines of the file.
3. The LLM rates the files no rule rated, from the content of the change. It can raise a level, never lower one, and never gives "skip". A file nobody rated is "read".

Text in the PR cannot lower a level, and a marker the change adds itself does not count.

Findings: only `bug` and `risk` that the agent checked a second time in the code and wrote evidence for, and real questions. Nits are off.

Above 400 changed lines in "Read line by line" the page warns and proposes a split, which you can add as a comment on the whole review.

## Rules file

Optional, one file in the repo: `.agents/review-rules.toml`. It is read from the base branch (in local mode from the merge-base), so a change cannot bring its own rules. A change to the file itself is "read".

```toml
split_above = 400   # changed lines in "read" before the page proposes a split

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
- A rule that is not valid is left out and the page shows the error.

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

The page lives in `.risk-review/` in the repo root with every version of the diff, so it works in a container that only mounts the repo; `open .risk-review/index.html` opens it from the repo on the host. The folder holds a `.gitignore` with `*`, so git ignores it. One review per repo or worktree: when the folder holds a review of another PR or branch, `start` stops and asks you to remove it, so review other PRs in their own worktree. With `RISK_REVIEW_HOME` set, reviews go to `$RISK_REVIEW_HOME/<owner>/<repo>/pr-<n>/` or `…/branch-<name>/`, one folder per review. The browser state (comments, Viewed, accepted levels, the view) is in localStorage under one key per review.

Requires `git`, Python 3.11 or newer, and `gh` signed in for PR mode. Tests: `python3 -m unittest discover -s plugins/risk-review/tests`.
