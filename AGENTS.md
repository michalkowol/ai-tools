## No real data in the repo (most important rule)

This repo is public. Never write real data from the user's work into any file here: specs, docs, examples, tests, fixtures, code comments, commit messages or PR descriptions. Real data means names of people, companies, organisations, repos, tickets (Jira keys), PR or issue numbers, Slack channels, card titles, messages, dates and times of real events, hostnames, file contents from the Worklog, Notion, Slack, Gmail, Calendar, Jira or GitHub, and screenshots of them. When a spec needs an example, make one up with neutral placeholders (`org/shop#412`, `alice`, `PROJ-1234`, "Feature X") and describe the case instead of quoting it. Check every file you change for such data before you finish.

## Specs

Plans and design decisions are kept as HTML specs in `.agents/docs/specs/`, listed in `.agents/docs/INDEX.md`. Before working on a feature, check the index for a related spec and follow its decisions. Create new specs with `/html-spec`, extract repeated markup with `/html-spec-extract`.

After implementing a spec, set its status to `implemented` in the file and in the index. For every deviation from a decision and every choice you had to make that no decision covers, add a decision marked `after-implementation="YYYY-MM-DD"` to its Decision log and list these decisions in your answer. After that, when a change in the session no longer matches the spec, do not edit the spec until asked (`/html-spec Update <file>`): end your answer with one sentence saying the spec needs an update.
