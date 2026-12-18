---
created: 2026-11-22
updated: 2026-11-22
status: implemented
format: 2
---

# Publishing the daily-workflow plugin in the public marketplace

Where the `daily-workflow` plugin lives, how to remove private and company data from it before the first commit to the public repo, and how to simplify its documentation.

## Context

The `daily-workflow` plugin (Work Logger and Daily Briefing) started as a private tool and was moved into the marketplace next to `mk`. The marketplace repo is public, and the plugin's config, skills and tests hold data from a private Notion workspace, the company name, a Jira project key and names of colleagues. The files are staged but not committed yet, so they can be cleaned without rewriting history.

## Facts

### Repo and plugin

- The marketplace repo is public. Source: `gh repo view --json visibility`
- The plugin lives in `plugins/daily-workflow` and is a separate marketplace entry. Source: `.claude-plugin/marketplace.json`
- The plugin has no commit yet, its files are only staged. Source: `git status`, `git log -- plugins/daily-workflow`
- Hooks run on SessionStart, Stop, PreCompact, SessionEnd and PostToolUse for Bash and MCP, and start `claude -p` with Haiku every 15 minutes of work. Source: `hooks/hooks.json`, `scripts/wl/collector.py`
- This session already removed dead code (the fallback TOML parser, unused CLI options), references to decisions in a spec outside this repo and outdated instructions (the launcher patch). Tests pass. Source: session 2026-11-22

### Private and company data

- `config.example.toml` holds the database URL and 6 view or data source IDs of a private Notion workspace, the company Jira URL, the project key and example channel names. Source: `config.example.toml` sections `[notion]`, `[worklog]`, `[slack]`
- The local `~/.ai/worklog/config.toml` already exists with the real Notion IDs, so the example is only needed on first install. Source: `~/.ai/worklog/config.toml`
- Colleagues' names appear in examples in `plan-schema.md`, `gtd-rules.md` and the tests. Source: `skills/briefing/references/*.md`, `tests/test_worklog.py`
- Names of recurring cards from the private Notion, in Polish, appear in `gtd-rules.md` and `plan-schema.md`. Source: `gtd-rules.md` section Workday plan
- The Jira project key is hardcoded in the briefing rules, `sources.md`, the example in the summarizer prompt, the worklog skill, the README and the tests. The code reads keys only from `[worklog].jira_project_keys`. Source: `skills/briefing/SKILL.md`, `sources.md`, `scripts/wl/summarizer.py`, `scripts/wl/core.py`
- `[notion].jira_base_url` is read only by the skills, the code does not use it. Source: `grep jira_base_url scripts`

## Out of scope

- The GTD model in Notion (statuses, priorities, estimates): it describes a way of working and holds no data.
- Author and email in `plugin.json`: the same as in `mk` and already public.
- Changes to the behaviour of the Work Logger and the briefing.

## Decision log

<a name="d1"></a>
### D1: Should daily-workflow stay a separate plugin or move into mk?

Round 1 · from Q1 · topic: Plugin

**Chosen: A, Separate plugin** (recommended). The hooks run on every response and start paid Haiku calls, so they are installed on purpose and can be disabled without touching mk. Own version.

Why: Hooks with side effects and token cost should be opt-in and independently disabled; mk stays a set of stateless skills and commands.

<details>
<summary>Not chosen (1)</summary>

- **B, Part of mk.** One install and one version, but the hooks and the Worklog directory show up wherever mk is installed, also outside the container.

</details>

<a name="d2"></a>
### D2: What goes into config.example.toml instead of the real values?

Round 1 · from Q2 · topic: Private data

**Chosen: A, Fictional values in the right format** (recommended). E.g. `view://00000000-…`, `https://example.atlassian.net`, `["PROJ"]`. The format is visible and nothing is revealed.

Why: The real values already live in the local `~/.ai/worklog/config.toml`; the example only has to show the format.

<details>
<summary>Not chosen (2)</summary>

- **B, Empty values with a comment.** Safest, but the format has to be guessed.
- **C, Keep the real ones.** Works right away, but publishes the Notion IDs and the company name.

</details>

<a name="d3"></a>
### D3: How to anonymize the examples in the skills, the tests and the summarizer prompt?

Round 1 · from Q3 · topic: Private data

**Chosen: A, Everything to neutral fictional values** (recommended). Names like Alice/Bob, the key `PROJ-1234`, card names in English, no company name. The examples still make sense.

Why: A public repo should not name colleagues, the company or the project, and fictional examples teach the model the same thing.

<details>
<summary>Not chosen (2)</summary>

- **B, Only company and project.** Names stay, since without surnames they do not identify people.
- **C, Keep.** No change.

</details>

<a name="d4"></a>
### D4: What about rules that assume a specific Jira project?

Round 1 · from Q4 · topic: Private data

**Chosen: A, Generic, project from the config** (recommended). The skill says "a ticket from `[worklog].jira_project_keys`" and takes the Jira URL from `[notion].jira_base_url`. Works for any project.

Why: The code already reads project keys from the config, so the skills follow the same source instead of a hardcoded name.

<details>
<summary>Not chosen (1)</summary>

- **B, Only rename it.** Fewest changes, but the rule still describes one specific project.

</details>

<a name="d5"></a>
### D5: Remove the duplication between briefing/SKILL.md and references/?

Round 1 · from Q5 · topic: Documentation

**Chosen: A, Details only in references** (recommended). SKILL.md lists the steps and points to the file. One place to change.

Why: One source per rule avoids the two copies drifting apart; SKILL.md already tells the model to read the references first.

<details>
<summary>Not chosen (1)</summary>

- **B, Keep.** The model has the rules at hand even if it does not open the reference file, but they drift apart easily.

</details>
