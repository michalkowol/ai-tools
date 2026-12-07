# html-review

Code review on an HTML page, styled like html-spec and using almost the whole screen width.

```
/plugin install html-review@michalkowol
/html-review:review            # the open PR of the current branch, else the local changes of the branch
/html-review:review 412        # a PR by number or URL
```

The page shows the diff side by side (or unified), coloured by line and by the changed words, with syntax colours from highlight.js (loaded from jsDelivr, pinned with SRI; without it the header says the colours are missing) and a file list at the side. The LLM writes a short summary of the change and of each file and findings at their lines (bug, risk, nit, question) in the language of your request. In PR mode the existing review threads are shown read-only at their lines.

On the page:

- click a line number to comment on it, shift-click for a range; "Comment on file" and "Comment on the whole review" for the rest;
- accept, edit or reject each LLM finding: only accepted ones go into the prompt;
- mark a file Viewed; when its diff changes in a later version of the review, Viewed goes away and the page shows what changed since you viewed it;
- "Copy prompt" at the bottom copies the comments as a prompt and marks them sent; paste it into the session.

In PR mode the prompt turns the comments into a pending GitHub review in English, short and without AI slop; you run the `gh api` command and publish the review in GitHub. In local mode the agent makes the changes and regenerates the page.

The page lives in `.html-review/` in the repo root with every version of the diff, so it works in a container that only mounts the repo; `open .html-review/index.html` opens it from the repo on the host. The folder holds a `.gitignore` with `*`, so git ignores it. One review per repo or worktree: when the folder holds a review of another PR or branch, `start` stops and asks you to remove it, so review other PRs in their own worktree. With `HTML_REVIEW_HOME` set, reviews go to `$HTML_REVIEW_HOME/<owner>/<repo>/pr-<n>/` or `…/branch-<name>/`, one folder per review. The browser state (comments, Viewed, the view) is in localStorage under one key per review.

Requires `git`, and `gh` signed in for PR mode. Tests: `python3 -m unittest discover -s plugins/html-review/tests`.
