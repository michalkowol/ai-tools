## No real data in the repo (most important rule)

This repo is public. Never write real data from the user's work into any file here: specs, docs, examples, tests, fixtures, code comments, commit messages or PR descriptions. Real data means names of people, companies, organisations, repos, tickets (Jira keys), PR or issue numbers, Slack channels, card titles, messages, dates and times of real events, hostnames, file contents from the Worklog, Notion, Slack, Gmail, Calendar, Jira or GitHub, and screenshots of them. When a spec needs an example, make one up with neutral placeholders (`org/shop#412`, `alice`, `PROJ-1234`, "Feature X") and describe the case instead of quoting it. Check every file you change for such data before you finish.

## Plugin versions

Every change to a file in `plugins/<name>/` bumps `version` in `plugins/<name>/.claude-plugin/plugin.json`, in the same commit. Without a new version auto-update does not see the change and no user gets it. A push to `main` is a release.

## Specs

Plans and design decisions are kept as specs in `.agents/docs/specs/`, listed in `.agents/docs/INDEX.md`: an HTML file while the spec is planned and decided, a Markdown file once it is implemented. Before working on a feature, check the index for a related spec and follow its decisions. Create new specs with `/html-spec`.

After implementing a spec, convert it to Markdown as the `/html-spec` skill describes and set its status to `implemented` in the file and in the index. For every deviation from a decision and every choice you had to make that no decision covers, add a decision marked `After implementation · YYYY-MM-DD` to its Decision log, in the form the `/html-spec` skill describes, and list these decisions in your answer. After that, when a change in the session no longer matches the spec, do not edit the spec until asked (`/html-spec Update <file>`): end your answer with one sentence saying the spec needs an update.
