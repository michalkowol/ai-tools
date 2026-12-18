---
created: 2026-12-07
updated: 2026-12-07
status: implemented
format: 2
---

# html-review in the ai container

`/html-review:review` in the [michalkowol/ai](https://github.com/michalkowol/ai) container cannot create `~/.ai/reviews`, because `~/.ai` belongs to root. Reviews move to a `.html-review/` folder in the repo, so they are created in the container and opened on the host.

## Context

Claude Code runs in the [michalkowol/ai](https://github.com/michalkowol/ai) container and sees only `/workspace` and the folders the `ai` launcher mounts. `/html-review:review` stopped with `PermissionError: [Errno 13] Permission denied: '/home/ubuntu/.ai/reviews'`; the agent suggested `sudo chown`, which does not survive the next container start.

Changes to the launcher and the Dockerfile would be in the michalkowol/ai repo, not in ai-tools.

## Facts

- The launcher mounts only `$HOME/.ai/worklog` at `/home/ubuntu/.ai/worklog` and runs `mkdir -p` on the host first, because Docker creates a missing folder as root. Source: michalkowol/ai, `ai` lines 318-321, 339
- In the container `/home/ubuntu/.ai` is owned by `root:root` with `drwxr-xr-x`; `~/.ai/worklog` is a mount from the host. Source: `ls -ld ~/.ai`, `mount`
- The container starts with `--rm`, so everything outside the mounts is gone after exit. Source: michalkowol/ai, `ai` line 330
- The Dockerfile does not create `/home/ubuntu/.ai`; the user is `ubuntu` (uid 1000) with passwordless sudo. Source: michalkowol/ai, `Dockerfile` lines 6-11
- html-review keeps reviews in `HTML_REVIEW_HOME` or `~/.ai/reviews` and prints `open ~/…` with a path relative to home, so the same path works on the host only when the folder is mounted at the same place relative to home. Source: `plugins/html-review/scripts/html_review.py` lines 44-45, 489-494
- The repo (worktree) is mounted as `/workspace`, owned by `ubuntu:ubuntu`, so its files are visible on the host under the host's own path. Source: michalkowol/ai, `ai`: `-v "$WORKTREE_DIR:/workspace"`; `ls -la /`
- Local mode adds untracked files from `git ls-files --others --exclude-standard` to the diff. Source: `plugins/html-review/scripts/html_review.py` lines 250-252
- The same layout (a mount at `~/.ai/<x>`, `mkdir -p` on the host) was chosen for the worklog. Source: michalkowol/ai, `.agents/docs/specs/2026-11-22-worklog-mount-and-host-timezone.html`

## Out of scope

- Moving the worklog out of `~/.ai/worklog`.
- Moving old reviews from `~/.ai/reviews` into the repo.

## Decision log

<a name="d1"></a>
### D1: How to make `~/.ai/reviews` available in the container?

Round 1 · from Q1 · topic: ai launcher

**Chosen: Other.**

> Note: change html-review so it does this in a folder in the repo (e.g. html-review-pr-412)

Why: The repo is mounted as `/workspace`, so a review folder in the repo exists on the host without changes to the launcher or the image, and goes away only with the repo. The name, the place in the repo and keeping it out of git are settled in [D4](#d4), [D5](#d5) and [D11](#d11).

<details>
<summary>Not chosen (3)</summary>

- **A, A separate \~/.ai/reviews mount, like the worklog** (recommended). The launcher runs `mkdir -p "$HOME/.ai/reviews"` on the host and mounts it at `/home/ubuntu/.ai/reviews`. Reviews outlive the container, and the printed `open ~/.ai/reviews/…` works on the host. Every new `~/.ai/<x>` is another mount.
- **B, Mount the whole \~/.ai instead of only the worklog.** One mount instead of two; every future folder in `~/.ai` works right away. The container sees and can change everything the host keeps in `~/.ai`.
- **C, No launcher change.** Reviews stay in the container (with `--rm` they are gone after exit), and the page cannot be opened on the host.

</details>

<a name="d2"></a>
### ~~D2: Should the image create `/home/ubuntu/.ai` owned by ubuntu?~~

Round 1 · from Q2 · topic: ai image · outcome: deferred · superseded by [D8](#d8)

Why: "Other" was picked without a note, so it is not clear what to do. The question came back as Q8, with reviews already in the repo ([D1](#d1)).

<details>
<summary>Options (2)</summary>

- **A, Yes, RUN mkdir in the Dockerfile** (recommended). One line. Tools can create other folders in `~/.ai` (though only in the container), and mounts of subfolders keep working.
- **B, No.** The root-owned `~/.ai` stays; only what is mounted works.

</details>

<a name="d3"></a>
### ~~D3: What does `hr start` do when the review folder is not writable?~~

Round 1 · from Q3 · topic: html-review · outcome: deferred · superseded by [D9](#d9)

Why: "Other" was picked without a note, so it is not clear what to do. The question came back as Q9, with reviews already in the repo ([D1](#d1)).

<details>
<summary>Options (3)</summary>

- **A, A short error with the cause and a hint** (recommended). Instead of a traceback: the path, the owner and that `HTML_REVIEW_HOME` points elsewhere. The skill passes it to the user. Little code, nothing disappears silently.
- **B, Fall back to another folder.** E.g. `/workspace/.ai-reviews` or `~/.local/state/html-review`. The review starts, but lands in a place the user does not know, and in the container it may disappear or end up in the repo.
- **C, No change.** A `PermissionError` traceback; the agent explains it anyway.

</details>

<a name="d4"></a>
### D4: Where in the repo do reviews live?

Round 2 · from Q4 · topic: html-review

**Chosen: Other.**

> Note: I will mostly do this in a worktree, so it can simply be .html-review

Why: A review usually has its own worktree, so one `.html-review/` folder in the worktree root is enough, with no subfolder per PR or branch. [D10](#d10) settles what happens when a review of another PR or another mode starts in the same worktree.

<details>
<summary>Not chosen (3)</summary>

- **A, .html-review/pr-412/ and .html-review/branch-\<name>/** (recommended). One hidden folder for all reviews: does not clutter the repo root, easy to remove as a whole.
- **B, html-review-pr-412/ in the repo root.** As in the note to [D1](#d1): visible right away, but every review is a new folder in the root.
- **C, .ai/reviews/pr-412/.** The same layout as in home today, only in the repo.

</details>

<a name="d5"></a>
### D5: How to keep reviews out of git?

Round 2 · from Q5 · topic: html-review

**Chosen: A, A .gitignore with \* in the review folder** (recommended). The script writes it when it creates the folder; the folder ignores itself, `git status` is clean, the repo and `.git` are unchanged, works in every worktree.

Why: Recommended option accepted: the folder ignores itself, so it gets into neither the local-mode diff nor `git status`.

<details>
<summary>Not chosen (2)</summary>

- **B, An entry in .git/info/exclude.** Local to the clone, nothing in the tree; in a worktree it has to hit the shared `.git` folder.
- **C, The user adds it to the repo .gitignore.** No logic in the script, but a change in every repo and easy to forget.

</details>

<a name="d6"></a>
### ~~D6: What about `~/.ai/reviews`?~~

Round 2 · from Q6 · topic: html-review · outcome: deferred · superseded by [D11](#d11)

Why: "Other" was picked without a note, so it is not clear what to do. The question came back as Q11.

<details>
<summary>Options (2)</summary>

- **A, Always in the repo; HTML_REVIEW_HOME still overrides** (recommended). One behaviour everywhere (container and host). Old reviews in `~/.ai/reviews` stay, nobody moves them.
- **B, In the repo only when \~/.ai/reviews is not writable.** Nothing changes on the host, but two places to look for reviews.

</details>

<a name="d7"></a>
### D7: Which `open` command to print?

Round 2 · from Q7 · topic: html-review

**Chosen: A, A path relative to the repo root** (recommended). E.g. `open .html-review/pr-412/index.html`, as in html-spec; works in a terminal opened in the repo on the host.

Why: Recommended option accepted. With [D4](#d4) it is `open .html-review/index.html`.

<details>
<summary>Not chosen (1)</summary>

- **B, An absolute path.** Works only where the script ran.

</details>

<a name="d8"></a>
### D8: Q2 again: should the image create `/home/ubuntu/.ai` owned by ubuntu, now that html-review no longer uses `~/.ai`?

Round 2 · from Q8 · topic: ai image

**Chosen: A, No, not needed** (recommended). After [D1](#d1) nothing from ai-tools writes to `~/.ai` except the mounted worklog.

Why: Recommended option accepted: after [D1](#d1) html-review does not write to `~/.ai`, and the ai launcher and image stay unchanged.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, anyway.** For future tools; a change in the michalkowol/ai repo.

</details>

<a name="d9"></a>
### D9: Q3 again: what does `hr start` do when the review folder cannot be created?

Round 2 · from Q9 · topic: html-review

**Chosen: B, No change, traceback.** Rare with reviews in the repo; the agent explains the error anyway.

Why: With the folder in a repo the user owns, a permission error is rare, and the agent explains the traceback anyway.

<details>
<summary>Not chosen (1)</summary>

- **A, A short error with the cause** (recommended). The path and the reason instead of a traceback; the skill passes it to the user.

</details>

<a name="d10"></a>
### D10: What if `.html-review/` already holds a review of another PR or another mode?

Round 3 · from Q10 · topic: html-review

**Chosen: B, An error asking to remove .html-review.** Nothing disappears without asking, but every mode change is a manual step.

Why: The user prefers that nothing is deleted without asking; removing `.html-review` is the user's step.

<details>
<summary>Not chosen (2)</summary>

- **A, Replace: clear the folder and start from version 1** (recommended). One folder is always one current review. `hr start` says which review it replaced. Old diff versions are gone.
- **C, A subfolder only when the key differs.** E.g. `.html-review/pr-412/` next to the local review. Nothing is lost, but the subfolder layout comes back and the `open` command depends on the case.

</details>

<a name="d11"></a>
### D11: Q6 again: what about `~/.ai/reviews` and `HTML_REVIEW_HOME`?

Round 3 · from Q11 · topic: html-review

**Chosen: A, Always .html-review in the repo; HTML_REVIEW_HOME still overrides** (recommended). One behaviour in the container and on the host; the variable stays for tests and exceptions. Nobody touches old reviews in `~/.ai/reviews`.

Why: Recommended option accepted.

<details>
<summary>Not chosen (2)</summary>

- **B, Always .html-review in the repo; no HTML_REVIEW_HOME.** Fewer options; tests create reviews in their temporary repo.
- **C, .html-review only when \~/.ai/reviews is not writable.** Nothing changes on the host, but two places to look for reviews.

</details>

<a name="d12"></a>
### D12: Which layout does `HTML_REVIEW_HOME` use?

After implementation · 2026-12-07 · topic: html-review

**Choice:** The old one: `$HTML_REVIEW_HOME/<owner>/<repo>/pr-<n>` or `…/branch-<name>`, one folder per review. Without the variable the folder is `.html-review/` in the repo root (`git rev-parse --show-toplevel`), also when `start` runs in a subfolder.

Why: "Still overrides" in [D11](#d11) did not say how; keeping the layout leaves the tests and any existing use of the variable unchanged.

<a name="d13"></a>
### D13: When is the `.gitignore` written?

After implementation · 2026-12-07 · topic: html-review

**Choice:** On every `start` when it is missing, in every review folder (also under `HTML_REVIEW_HOME`); in local mode before the diff is taken.

Why: Local mode adds untracked files to the diff, so the folder must ignore itself before `git ls-files --others` runs; a deleted `.gitignore` comes back on the next start.

<a name="d14"></a>
### D14: What counts as "another review" for [D10](#d10), and what does the error say?

After implementation · 2026-12-07 · topic: html-review

**Choice:** A different review key: `html-review:<repo>#<n>` for a PR, `html-review:<repo>@<branch>` for local mode. The error names the review in the folder and the `rm -rf` command; the skill tells the agent to pass it on and not to remove the folder itself.

Why: The key already identifies a review (and its localStorage state); removing the folder stays the user's step, as [D10](#d10) wants.

<a name="d15"></a>
### D15: Which paths are relative to the repo root?

After implementation · 2026-12-07 · topic: html-review

**Choice:** Only the `open` command from `render`. When the page is not in a git repo (`HTML_REVIEW_HOME` outside it) it keeps the `~/…` path. `dir` from `start` and the `gh api … --input` command of `payload` stay absolute.

Why: Only `open` runs on the host; the other paths are used in the container, where absolute paths work from any folder.
