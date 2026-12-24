# Claude Code marketplace

Personal slash commands, skills and hooks for Claude Code, packaged as a plugin marketplace. The content comes from [michalkowol/ai](https://github.com/michalkowol/ai) (`common/commands`, `common/skills`, `config/claude/managed-settings.json`).

## Installation

```bash
/plugin marketplace add michalkowol/ai-tools   # or a local path to this checkout
/plugin install mk@michalkowol
/plugin install html-spec@michalkowol       # specs, see below
/plugin install daily-workflow@michalkowol   # optional, see plugins/daily-workflow/README.md
/plugin install html-review@michalkowol      # optional, see plugins/html-review/README.md
/plugin install risk-review@michalkowol      # optional, see plugins/risk-review/README.md
```

Restart Claude Code (or run `/reload-plugins`) afterwards.

Then turn on auto-update, which is off by default for this marketplace: run `/plugin`, open the Marketplaces tab, select `michalkowol` and enable auto-update. The same setting in `~/.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "michalkowol": {
      "source": { "source": "github", "repo": "michalkowol/ai-tools" },
      "autoUpdate": true
    }
  }
}
```

Every push to `main` is a release: auto-update downloads whatever lands there, including scripts and hooks, without asking.

Without an SSH key for GitHub, set the environment variable `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1`, otherwise installing and updating from `/plugin` fails.

## Update

With auto-update on, Claude Code updates the plugins in the background, up to 10 minutes after the first message of an interactive session. The new version works from the next start, or right away after `/reload-plugins`. A plugin is updated only when its `version` has changed.

To update now, or without auto-update:

```bash
/plugin marketplace update michalkowol
/plugin update mk@michalkowol
/plugin update html-spec@michalkowol
/plugin update daily-workflow@michalkowol
/plugin update html-review@michalkowol
/plugin update risk-review@michalkowol
```

Restart Claude Code (or run `/reload-plugins`) afterwards.

Neither way updates the copies of the `html-spec` skill in projects: after a new version of `html-spec`, run `/html-spec:init` in the project again and commit the result.

## Plugin `mk`

Plugin commands are namespaced, e.g. `/mk:commit`.

`/mk:pr-steward` (all your open PRs except drafts) and `/mk:dependency-steward` (the dependency-update PRs of bots that wait for your review, in repos where you can merge) run from a workspace directory of their own, each in its own session. Each makes a pass right away and then repeats it every hour with a cron job it creates itself (`/mk:dependency-steward` only Mon-Fri 9:00-17:00); the loop lives as long as the session. `once` makes a single pass, `stop` ends the loop. They clone the repos they need into `<root>/<repo>/main` and keep a worktree per PR in `<root>/<repo>/<n>-<slug>`.

## Plugin `html-spec`

`/html-spec:init` sets up a project for planning in specs. It copies the `html-spec` skill into the project's `.claude/skills/`, so every engineer can use it without this plugin, and creates `.agents/docs/specs/` with `.agents/docs/INDEX.md`.

A spec starts as an HTML draft: the user answers the questions in the browser and pastes a generated prompt back into the session. When no questions are left, the draft is finalized: it stays an HTML page with the status decided and the implementation prompt. At the implementation the spec is converted into a Markdown file that replaces it, so the spec is easy to review and GitHub renders it. The Markdown holds the context, the facts and every decision, with the options that were not chosen collapsed.

The init also copies `style.css` and `global-components.js` of the draft page to `.agents/docs/specs/assets/`, so drafts open from the repo without a server or internet access. Re-running the init upgrades the skill and the assets and migrates existing specs to the current spec format (see `plugins/html-spec/skills/init/MIGRATIONS.md`). Specs implemented in HTML by an earlier version stay as they are; each becomes Markdown when it next changes, or on request with `/html-spec Convert <file>` or `/html-spec Convert all`.

A spec follows the code after the implementation too. The implementer adds its own choices to the Decision log as decisions marked "After implementation", and `/html-spec Update <file>` records what changed later in the session, so the active decisions keep describing the code.

## Plugin `daily-workflow`

Work Logger hooks that record work from parallel Claude Code sessions into a local Worklog (`~/.ai/worklog`), plus `/daily-workflow:morning` (the Inbox, the 3-day plan and the day plan in order, with the knowledge base extended in the background; each also runs alone as `/daily-workflow:inbox`, `/daily-workflow:plan-3-days`, `/daily-workflow:plan-day` and `/daily-workflow:knowledge`) and `/daily-workflow:worklog`. Setup and usage: [plugins/daily-workflow/README.md](plugins/daily-workflow/README.md).

## Plugin `html-review`

`/html-review:review` renders a code review page for a pull request or for the local changes of a branch: a side-by-side diff, LLM findings, your comments and Viewed marks, with a prompt back to the session. Usage: [plugins/html-review/README.md](plugins/html-review/README.md).

## Plugin `risk-review`

`/risk-review:review` renders a code review page that sorts a change by risk instead of asking you to read every line: the intent of the change and whether the diff does it, three levels per file (read line by line, skim, skip), the evidence from CI and tests, a design description with diagrams and check questions, confirmed findings only and a record of what you read. It runs from a workspace directory: it clones the repos, keeps a worktree per PR waiting for your review and reviews each of them; it is separate from `html-review`. Usage and the rules file: [plugins/risk-review/README.md](plugins/risk-review/README.md).

## License

MIT
