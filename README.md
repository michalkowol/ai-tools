# Claude Code marketplace

Personal slash commands, skills and hooks for Claude Code, packaged as a plugin marketplace. The content comes from [michalkowol/ai](https://github.com/michalkowol/ai) (`common/commands`, `common/skills`, `config/claude/managed-settings.json`).

## Installation

```bash
/plugin marketplace add michalkowol/ai-tools   # or a local path to this checkout
/plugin install mk@michalkowol
/plugin install html-spec@michalkowol       # HTML specs, see below
/plugin install daily-workflow@michalkowol   # optional, see plugins/daily-workflow/README.md
/plugin install html-review@michalkowol      # optional, see plugins/html-review/README.md
/plugin install risk-review@michalkowol      # optional, see plugins/risk-review/README.md
```

Restart Claude Code (or run `/reload-plugins`) afterwards.

## Update

Push the changes first, the marketplace is fetched from GitHub (not needed when it was added from a local path). Then run:

```bash
/plugin marketplace update michalkowol
/plugin update mk@michalkowol
/plugin update html-spec@michalkowol
/plugin update daily-workflow@michalkowol
/plugin update html-review@michalkowol
/plugin update risk-review@michalkowol
```

Restart Claude Code (or run `/reload-plugins`) afterwards. Bump `version` in the changed plugin's `.claude-plugin/plugin.json` with every change, otherwise `update` may not see it.

## Plugin `mk`

Plugin commands are namespaced, e.g. `/mk:commit`.

## Plugin `html-spec`

`/html-spec:init` sets up a project for planning in HTML files. It copies the `html-spec` and `html-spec-extract` skills into the project's `.claude/skills/`, so every engineer can use them without this plugin, and creates `.agents/docs/specs/` with `.agents/docs/INDEX.md`.

The init also copies the global `style.css` and `global-components.js` to `.agents/docs/specs/assets/`, so specs open from the repo without a server or internet access. Re-running the init upgrades the skills and the assets and migrates existing specs to the current spec format (see `plugins/html-spec/skills/init/MIGRATIONS.md`).

A spec follows the code after the implementation too. The implementer adds its own choices to the Decision log as decisions marked "after implementation", and `/html-spec Update <file>` records what changed later in the session, so the active decisions keep describing the code.

## Plugin `daily-workflow`

Work Logger hooks that record work from parallel Claude Code sessions into a local Worklog (`~/.ai/worklog`), plus `/daily-workflow:morning` (the Inbox, the 3-day plan and the day plan in order; each also runs alone as `/daily-workflow:inbox`, `/daily-workflow:plan-3-days` and `/daily-workflow:plan-day`) and `/daily-workflow:worklog`. Setup and usage: [plugins/daily-workflow/README.md](plugins/daily-workflow/README.md).

## Plugin `html-review`

`/html-review:review` renders a code review page for a pull request or for the local changes of a branch: a side-by-side diff, LLM findings, your comments and Viewed marks, with a prompt back to the session. Usage: [plugins/html-review/README.md](plugins/html-review/README.md).

## Plugin `risk-review`

`/risk-review:review` renders a code review page that sorts a change by risk instead of asking you to read every line: the intent of the change and whether the diff does it, a risk map with three levels per file (read line by line, skim, skip), the evidence from CI and tests, a design description with check questions, confirmed findings only and a record of what you read. It works for a pull request and for the local changes of a branch, and is separate from `html-review`. Usage and the rules file: [plugins/risk-review/README.md](plugins/risk-review/README.md).

## License

MIT
