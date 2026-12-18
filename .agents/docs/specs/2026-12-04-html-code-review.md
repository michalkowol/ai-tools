---
created: 2026-12-04
updated: 2026-12-04
status: implemented
format: 2
---

# Code review on an HTML page

A command generates an HTML page with a side-by-side diff, LLM comments, the user's own comments and a Viewed mark. The comments go back to the session as a prompt: in PR mode they reach the pull request, in local mode they are changes to make.

## Context

The user wants an HTML page to help with code review: a side-by-side diff, nicely coloured, with LLM comments in the language of the prompt, using almost the whole screen width and in the html-spec style. On the page the user adds their own comments, which are collected at the bottom into a prompt to copy.

Two modes, detected automatically: review of an open PR (comments go to the PR, always in English, without slop and short, in the caveman style) and local review, in which the comments are changes to make. Files can be marked Viewed: without changes they need no second look, and a change removes Viewed and shows what changed. The state is in localStorage, and several reviews work at the same time.

## Facts

- daily-workflow renders the plan page with a Python script from JSON and copies `plan.css` and `plan.js` next to the page; the browser state (ticks, notes, order) is in localStorage until the prompt is pasted. Source: `plugins/daily-workflow/scripts/wl/plan.py` `ASSETS`, `copy_assets`; `assets/plan.js`
- The html-spec style is `style.css` with tokens (ivory, slate, clay, olive) and a 760 px `main` column; the components are light DOM custom elements with answers in localStorage. Source: `plugins/html-spec/skills/init/assets/style.css`, `global-components.js`
- `pr-review-comments` (mk) creates a PENDING review with line comments and no general comment; it checks that each line is inside a diff hunk. The mk hook blocks writes through `gh api`, so the user runs the command. Source: `plugins/mk/skills/pr-review-comments/SKILL.md`; `plugins/mk/hooks/guard.sh`
- `ai-slop-remove` (mk) rewrites text without the usual LLM tells and keeps the language of the input. Source: `plugins/mk/skills/ai-slop-remove/SKILL.md`
- caveman is an external plugin (Apache 2.0) installed for the user, not part of this repo. `caveman-review`: one line per finding, location, problem, fix, an optional bug / risk / nit / q prefix, no preambles and no hedging. Source: `~/.claude/plugins/cache/caveman/caveman/5.1.0/skills/caveman-review/SKILL.md`; `LICENSING.md`
- Claude Code has a built-in `/code-review` skill. Source: the session's skill list
- In GitHub a file's "Viewed" mark goes away when the file changes after it was marked. Source: GitHub, Files changed
- The marketplace has three plugins: mk, html-spec, daily-workflow. Other tools of the repo keep data in `~/.ai/`. Source: `.claude-plugin/marketplace.json`; `plugins/daily-workflow/README.md`

## Out of scope

- Publishing the review, approve and request changes in GitHub: the user does that.
- Platforms other than GitHub (GitLab, Bitbucket).
- Changes to the caveman plugin.

## Decision log

<a name="d1"></a>
### D1: Where does the tool live?

Round 1 · from Q1 · topic: Plugin

**Chosen: A, A new html-review plugin** (recommended). A separate plugin in this marketplace, with its own skill, script and assets, modelled on html-spec. It installs separately, but the style has to be copied from html-spec.

Why: Recommended option accepted: a separate html-review plugin with its own skill, script and assets, styled like html-spec.

<details>
<summary>Not chosen (2)</summary>

- **B, A skill in mk.** Next to `pr-review-comments` and `ai-slop-remove`, which it uses. No new plugin, but mk grows by a script and assets.
- **C, A skill in html-spec.** Shared style and components from one place. html-spec stops being only about specs, and its assets land in every project through the init.

</details>

<a name="d2"></a>
### D2: What is the command called?

Round 1 · from Q2 · topic: Plugin · amended by [D18](#d18)

**Chosen: A, /html-review** (recommended). Matches `/html-spec` and is not confused with the built-in `/code-review`.

Why: Recommended option accepted: `/html-review`.

<details>
<summary>Not chosen (1)</summary>

- **B, /review-page.** Says what is produced, but does not connect to html-spec.

</details>

<a name="d3"></a>
### D3: Who builds the page?

Round 1 · from Q3 · topic: Page

**Chosen: A, A script from JSON** (recommended). A script (Python, like the plan in daily-workflow) computes the diff from git and renders the page; the LLM writes only a JSON with comments on lines. The diff is always exact, and the page looks the same every time.

Why: Recommended option accepted: the script renders the page and the diff from git, the LLM supplies only the comments as JSON.

<details>
<summary>Not chosen (1)</summary>

- **B, The LLM writes HTML.** The LLM generates the whole page every time. Less code, but a large diff costs many tokens and may differ from git.

</details>

<a name="d4"></a>
### D4: Where are the generated pages?

Round 1 · from Q4 · topic: Page

**Chosen: A, \~/.ai/reviews/** (recommended). One folder per review, e.g. `~/.ai/reviews/<repo>/pr-412/` or `…/branch-<name>/`, with the assets next to it. The repo stays clean, reviews do not overwrite each other.

Why: Recommended option accepted: one folder per review under `~/.ai/reviews/`.

<details>
<summary>Not chosen (1)</summary>

- **B, In the repo, ignored.** E.g. `.agents/reviews/` in `.gitignore`. Close to the code, but every repo needs a `.gitignore` entry.

</details>

<a name="d5"></a>
### D5: How does the command detect the mode?

Round 1 · from Q5 · topic: Mode

**Chosen: A, Argument or an open PR** (recommended). PR mode when the argument is a PR number or URL, or when the current branch has an open PR (`gh pr view`). Otherwise local mode. No questions, and the argument always wins.

Why: Recommended option accepted: the argument, else an open PR of the current branch, else local mode.

<details>
<summary>Not chosen (1)</summary>

- **B, Argument only.** PR mode only with a number or URL; without an argument always local. Predictable, but on a branch with a PR the number has to be given.

</details>

<a name="d6"></a>
### D6: What does local mode show?

Round 1 · from Q6 · topic: Mode

**Chosen: A, The branch and uncommitted changes** (recommended). The changes since the merge-base with the default branch plus uncommitted ones, i.e. everything that will go into the PR. The full picture before opening it.

Why: Recommended option accepted: everything since the merge-base with the default branch, committed or not.

<details>
<summary>Not chosen (1)</summary>

- **B, Only uncommitted.** Only `git diff HEAD`. Short, but without the earlier commits of the branch.

</details>

<a name="d7"></a>
### D7: How is the diff coloured?

Round 1 · from Q7 · topic: Diff

**Chosen: A, Lines and changes within a line** (recommended). Added and removed lines in colours plus highlighted changed fragments within a line. No external libraries, works from `file://`.

Why: Recommended option accepted: line colours and word-level changes within a line, without external libraries.

<details>
<summary>Not chosen (2)</summary>

- **B, As A plus syntax.** Also syntax highlighting through a copy of highlight.js in the assets. Nicer, but about 100 KB of assets and more code.
- **C, Lines only.** Only the colours of added and removed lines. The simplest, but a small change in a long line is hard to see.

</details>

<a name="d8"></a>
### D8: Page layout

Round 1 · from Q8 · topic: Diff

**Chosen: A, A file list at the side** (recommended). A narrow column with the file list (Viewed state, number of comments), next to it the side-by-side diff on the rest of the width. A switch to the unified view for a narrow window.

Why: Recommended option accepted: a file list at the side, the side-by-side diff on almost the whole width, a unified switch for narrow windows.

<details>
<summary>Not chosen (1)</summary>

- **B, No column.** Files one under another on the full width, a list at the top. More room for code, but harder to jump between files.

</details>

<a name="d9"></a>
### D9: What do the LLM comments say?

Round 1 · from Q9 · topic: LLM

**Chosen: A, Findings and a short summary** (recommended). A summary of the PR and of each file in 1-2 sentences plus findings on lines (bug, risk, nit, question). Little text, all of it actionable.

Why: Recommended option accepted: short summaries of the PR and each file, and findings on lines.

<details>
<summary>Not chosen (2)</summary>

- **B, A walkthrough of the changes.** An explanation of every change in order, also the ones without problems. Easier to understand someone else's PR, but a lot of reading.
- **C, Both, walkthrough collapsed.** Findings visible, explanations collapsed behind a button. The fullest, but the slowest to generate.

</details>

<a name="d10"></a>
### D10: Where can the user add their own comment?

Round 1 · from Q10 · topic: Comments

**Chosen: A, Line, range, file, whole review** (recommended). Click a line number (shift-click for a range), a button on the file and one field for the whole review. As in GitHub.

Why: Recommended option accepted: comments on a line, a range, a file and the whole review.

<details>
<summary>Not chosen (1)</summary>

- **B, Line only.** A comment always on one line. The simplest, but a remark about a whole file has to hang on some line.

</details>

<a name="d11"></a>
### D11: What happens to an LLM comment on the page?

Round 1 · from Q11 · topic: Comments

**Chosen: A, Accept, edit, reject** (recommended). Every LLM finding has "Accept" (it goes into the prompt like the user's comment), "Edit", or nothing. Only accepted findings and the user's comments go into the prompt.

Why: Recommended option accepted: an LLM finding goes into the prompt only when accepted, as is or edited.

<details>
<summary>Not chosen (1)</summary>

- **B, Read only.** LLM findings are information; only the user's comments go into the prompt, which can be rewritten by hand.

</details>

<a name="d12"></a>
### D12: How do the comments reach the PR?

Round 1 · from Q12 · topic: PR mode

**Chosen: A, Pending review, as pr-review-comments** (recommended). The agent translates to English, removes slop, shortens in the caveman style, shows the final texts and prepares the payload; the user runs `gh api` and publishes the review in GitHub. Nothing goes out without the user's click.

Why: Recommended option accepted: English, without slop, caveman-short comments in a PENDING review the user creates with `gh api` and publishes in GitHub.

<details>
<summary>Not chosen (1)</summary>

- **B, A list to approve first.** As A, but the agent waits for the user's "ok" after showing the texts, before preparing the payload. Safer, one more round.

</details>

<a name="d13"></a>
### D13: Should the existing PR comments be shown?

Round 1 · from Q13 · topic: PR mode

**Chosen: A, Yes, read only** (recommended). The PR threads stand at their lines, greyed out; the user does not write the same thing twice. Replies to them are out of scope.

Why: Recommended option accepted: existing PR threads at their lines, read only.

<details>
<summary>Not chosen (2)</summary>

- **B, Yes, with replies.** As A, plus a reply to a thread goes into the prompt and to the PR as a reply.
- **C, No.** The page shows only the diff and the new comments.

</details>

<a name="d14"></a>
### D14: What does the agent do with the prompt in local mode?

Round 1 · from Q14 · topic: Local mode

**Chosen: A, Makes the changes and refreshes the page** (recommended). The agent changes the code according to the comments, then generates a new version of the page; changed files lose Viewed. A review → changes → review loop.

Why: Recommended option accepted: the agent makes the changes and generates a new version of the page.

<details>
<summary>Not chosen (1)</summary>

- **B, Only proposes.** The agent describes the changes and waits for approval before editing.

</details>

<a name="d15"></a>
### D15: How does the page know what changed since Viewed?

Round 1 · from Q15 · topic: Viewed

**Chosen: A, Versions saved by the script** (recommended). Every generation is a new version in the review folder; the page knows the earlier versions of the diff. localStorage keeps which version of a file was marked Viewed. When the file's diff changed, Viewed goes away and the page shows the difference between the viewed version and the current one. No localStorage size limit.

Why: Recommended option accepted: the script keeps every version of the diff, localStorage keeps only which version was viewed, and the page shows the difference.

<details>
<summary>Not chosen (2)</summary>

- **B, Everything in localStorage.** On Viewed the page saves the file's diff in localStorage and compares on the next open. No history on disk, but large PRs may exceed the roughly 5 MB of localStorage.
- **C, Only a hash.** localStorage keeps a hash of the diff; a change removes Viewed with a "changed since viewed" note, without showing what exactly.

</details>

<a name="d16"></a>
### D16: How is the state of several reviews kept apart in localStorage?

Round 1 · from Q16 · topic: Storage

**Chosen: A, A review key** (recommended). A key from the repo and the PR (`html-review:org/shop#412`) or the repo and the branch (`html-review:org/shop@feature-x`). The same page opened again has the same state, different reviews do not mix.

Why: Recommended option accepted: one localStorage key per review, from the repo and the PR or the branch.

<details>
<summary>Not chosen (1)</summary>

- **B, The page file path.** A key from the HTML path, as in html-spec. Simple, but moving the folder loses the state.

</details>

<a name="d17"></a>
### D17: What happens to the comments after the prompt is copied?

Round 1 · from Q17 · topic: Storage

**Chosen: A, They stay as sent** (recommended). Comments get a "sent" mark and leave the next prompts; a "Clear sent" button removes them. Nothing is lost by an accidental copy.

Why: Recommended option accepted: copied comments are marked sent and kept until "Clear sent".

<details>
<summary>Not chosen (1)</summary>

- **B, They go away on copy.** The prompt takes the comments; the page is empty for the next round. Simpler, but copying without pasting loses the comments.

</details>

<a name="d18"></a>
### D18: What is the command called inside the plugin?

After implementation · 2026-12-04 · topic: Plugin · amends [D2](#d2)

**Choice:** `/html-review:review`: the plugin `html-review` with the skill `review`. The prompt from the page starts with `/html-review:review apply <folder>`.

Why: Plugin skills are always namespaced (`/mk:commit`), so a bare `/html-review` is not possible from a plugin; the namespace keeps the html-review name.

<a name="d19"></a>
### D19: What is in a review folder, and when is a new version made?

After implementation · 2026-12-04 · topic: Page

**Choice:** `review.json` (mode, repo, PR or branch, key, versions), `v<N>.json` (files, hunks, side-by-side rows with the changed words, a hash per file), `v<N>.patch` (the raw diff for the LLM), `llm-v<N>.json` (written by the agent), `payload-v<N>.json`, `index.html` and `assets/`. `start` makes a new version only when the head commit or the file list with their hashes changed; the hash covers the hunk lines without line numbers, so lines that only moved keep Viewed. The folder is `~/.ai/reviews/<owner>/<repo>/pr-<n>` or `…/branch-<name>` (`local/<folder>` for a repo without a remote); `HTML_REVIEW_HOME` overrides the root for tests.

Why: [D3](#d3), [D4](#d4) and [D15](#d15) set the script, the place and the versions, not the files or when a version counts as new.

<a name="d20"></a>
### D20: Which LLM comments does a new version show?

After implementation · 2026-12-04 · topic: LLM

**Choice:** For each file, the comments from the newest `llm-v<N>.json` written for a version in which the file had the same content. `start` lists the files without such comments in `needs_llm`, and the agent writes comments for those files only. The summary of the whole change is the newest one written. Findings without a line, or on a line outside the diff, show under the file; an unknown `kind` becomes `note`.

Why: After changes in local mode ([D14](#d14)) only the changed files need a new look; findings on a file whose diff changed may point at lines that no longer exist.

<a name="d21"></a>
### D21: How is "what changed since Viewed" shown?

After implementation · 2026-12-04 · topic: Viewed

**Choice:** localStorage keeps the file's content hash at the time it was marked Viewed. `render` embeds, for every earlier content of the file, a diff between that version's patch and the current one; the page shows it open above the file with a "changed since viewed" tag, and the file list marks such files. Marking Viewed again stores the current hash and collapses the file.

Why: [D15](#d15) chose versions on disk and the viewed version in localStorage, not the form of the difference.

<a name="d22"></a>
### D22: How do file and whole-review comments reach the PR, and who checks the lines?

After implementation · 2026-12-04 · topic: PR mode

**Choice:** `html_review.py payload <folder>` takes the rewritten comments, checks every line (and range) against the hunks of the current version, lists rejected ones with the reason and writes a payload with only `commit_id` and line comments. A file comment is attached to the first changed line of the file. A whole-review comment is not posted: the agent gives its English text for the user to add when finishing the review in GitHub.

Why: [D12](#d12) follows `pr-review-comments`, which never posts a general comment (it cannot be deleted later), and GitHub rejects line comments outside the diff.

<a name="d23"></a>
### D23: Where do the rules for the English PR comments come from?

After implementation · 2026-12-04 · topic: PR mode

**Choice:** From the skill itself: English, one point per comment, the problem, the why when not obvious and the fix or a question, no greeting, praise, hedging or "I noticed", names in backticks, no em or en dashes, no Oxford comma, no emojis. The skill does not call `mk:ai-slop-remove` or caveman.

Why: The plugin installs separately ([D1](#d1)) and cannot assume mk or the external caveman plugin; the rules sum up what [D12](#d12) asks of both.

<a name="d24"></a>
### D24: What does local mode do with untracked files?

After implementation · 2026-12-04 · topic: Mode

**Choice:** They are added as new files. A file over 200 KB or with a NUL byte in its first 8 KB shows as binary.

Why: [D6](#d6) asks for everything that will go into the PR; untracked files are not in `git diff`.

<a name="d25"></a>
### D25: How does the page hold its data, and what else does it offer?

After implementation · 2026-12-04 · topic: Page

**Choice:** The data is JSON in `<script type="application/json">` with `<`, `>` and `&` escaped; `review.js` builds the page with `textContent` only and links only http(s) URLs. No libraries, so it opens from `file://`. Besides the decided parts: a switch between side by side and unified (remembered), "Expand all", "Go to prompt", Ctrl/Cmd+Enter to save a comment and Esc to cancel, and a quote of up to three commented lines in the prompt.

Why: Diff text, PR threads and LLM text are untrusted data; no decision covered the page internals.
