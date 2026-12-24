---
created: 2026-12-22
updated: 2026-12-22
status: implemented
format: 2
---

# Automatic updates of the ai-tools plugins

Plugins from the `michalkowol` marketplace should update themselves, without running `/plugin update` for each of them.

## Context

The starting point is a research note about plugin auto-update in Claude Code. It describes another, internal marketplace. This spec applies its conclusions to the public ai-tools repo and quotes no data from the note.

- Today every change means refreshing the marketplace and updating five plugins with separate commands.
- Claude Code has auto-update, but it is off by default for marketplaces like this one. The author cannot turn it on for the users.
- The change covers documentation and the rules for agents. The code of the plugins stays as it is.

## Facts

### Auto-update in Claude Code

- Auto-update is off by default for marketplaces that are not from Anthropic. It is turned on in `/plugin`, on the Marketplaces tab. Source: [docs: plugins/install](https://code.claude.com/docs/en/plugins/install)
- The `autoUpdate` field of an entry in `extraKnownMarketplaces` takes precedence over the other rules. Source: [docs: plugins/loading](https://code.claude.com/docs/en/plugins/loading)
- `marketplace.json` has no field that turns auto-update on. Source: [docs: plugins/host-marketplace](https://code.claude.com/docs/en/plugins/host-marketplace)
- After the first message in an interactive session Claude Code waits a random time of up to 10 minutes and then updates the plugins on disk. Source: docs: plugins/loading
- The new version works from the next start, or right away after `/reload-plugins`. Source: docs: plugins/install
- `version` in `plugin.json` decides whether there is an update. When neither the manifest nor the marketplace has a version, the version is the short commit hash. Source: docs: plugins/loading
- `DISABLE_UPDATES`, `DISABLE_AUTOUPDATER` and `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` turn plugin auto-update off, and `FORCE_AUTOUPDATE_PLUGINS=1` brings it back. Source: docs: plugins/loading
- Installing and updating from `/plugin` fails without an SSH key for GitHub, unless `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` is set. The documentation does not say whether this also applies to background updates. Source: docs: plugins/install, plugins/host-marketplace

### The ai-tools repo

- The README describes only the manual update: one refresh of the marketplace and five `/plugin update` commands. Source: `README.md`, Update
- All five plugins have the `version` field. Source: `plugins/*/.claude-plugin/plugin.json`
- In the last 40 commits that changed plugins, the version bump was missing once. Source: `git log -40 -- plugins`, 2026-12-22
- The repo is public, `main` has no protection and no rules, and there is no CI workflow of its own. Source: GitHub API, 2026-12-22
- The rule to bump the version is in the README, but not in `AGENTS.md`. Source: `README.md`, Update; `AGENTS.md`
- `/html-spec:init` copies the skill into the project, and running the init again brings in a new version. Source: `plugins/html-spec/skills/init/SKILL.md`

### The current environment

- The `michalkowol` marketplace is in `~/.claude/settings.json` without the `autoUpdate` field. Source: `~/.claude/settings.json`
- The managed settings of this environment hold only permissions. Source: `/etc/claude-code/managed-settings.json`
- Claude Code has version 2.1.355. None of the variables that turn auto-update off is set. Source: `claude --version`, `env`
- Git reads the repo without asking for a password, over SSH and over HTTPS. Source: `git ls-remote`, 2026-12-22

## Out of scope

- Marketplaces other than ai-tools.
- A rollout for an organisation: managed settings from claude.ai and synchronisation through claude.ai.
- The marketplace entry in `.claude/settings.json` of projects.
- Updating Claude Code itself.

## Decision log

<a name="d1"></a>
### D1: Where do we turn auto-update on for you?

Round 1 · from Q1 · topic: Enabling

**Chosen: C, I will switch it in /plugin myself.** The Marketplaces tab, once per machine. The implementation does not touch your settings.

Why: One switch per machine is enough, and the user's settings stay in the user's hands. The implementation changes only files in this repo.

<details>
<summary>Not chosen (2)</summary>

- **A, In ~/.claude/settings.json** (recommended). The entry is already there, one field is missing. The implementation adds it. Works in all projects, but only where you use this file.
- **B, In the managed settings from the michalkowol/ai repo.** Covers every environment that gets this file. It is a change in another repo, and the switch can no longer be changed in `/plugin`.

</details>

<a name="d2"></a>
### D2: What does the README say?

Round 1 · from Q2 · topic: Documentation

**Chosen: A, Auto-update as an installation step, the manual update in short** (recommended). The installation gets a step with the switch in `/plugin` and the same setting as a JSON entry, and a note for people without an SSH key. The Update section describes when a new version takes effect and keeps the manual commands for "I want it now".

Why: Auto-update is off by default and the author cannot turn it on for others, so the README is the only place where users learn about it.

<details>
<summary>Not chosen (2)</summary>

- **B, One sentence about the switch.** The rest of the README stays. Short, but does not explain why a new version appears only in the next session.
- **C, No change.** Auto-update works only for you, others do not know about it.

</details>

<a name="d3"></a>
### D3: How do we make sure the plugin version is bumped?

Round 1 · from Q3 · topic: Versions

**Chosen: A, A rule in AGENTS.md** (recommended). The agent reads it in every session, and agents make the changes here. No new tools. Nothing stops an omission, though.

Why: Without a new version auto-update does not see the change. The bump was missed once in 40 commits, so a rule is enough and a check would report only after the push.

<details>
<summary>Not chosen (2)</summary>

- **B, A rule and a check in GitHub Actions.** A red result when a plugin file changed without a new version. Changes go straight to `main`, so you find out after the push. The first workflow in this repo.
- **C, Remove version from plugin.json.** Every commit becomes a new version, there is nothing to watch. Readable numbers disappear, and auto-update also downloads changes made only in specs.

</details>

<a name="d4"></a>
### D4: Do we protect the main branch?

Round 1 · from Q4 · topic: Security

**Chosen: A, No, a push to main is a release** (recommended). The repo has one author and works this way today. The README says directly that auto-update downloads everything that lands on `main`.

Why: One author works directly on `main`. The plugins contain scripts and hooks, so the README tells users what they agree to when they turn auto-update on.

<details>
<summary>Not chosen (2)</summary>

- **B, Only block force push and deletion.** Work stays the same, and the history of `main` cannot be overwritten. A setting in GitHub, outside the files of the repo.
- **C, Changes only through a PR.** There is a moment for a review before the release. Every change, a spec too, then needs a branch and a PR.

</details>

<a name="d5"></a>
### D5: What about the copies of the html-spec skill in projects?

Round 1 · from Q5 · topic: Skill copies

**Chosen: A, A note in the README** (recommended). One sentence: after a new version of html-spec run `/html-spec:init` in the project. You change the copy deliberately and commit it.

Why: Auto-update refreshes the plugin, not the copies. A copy belongs to the project, so its update stays a deliberate, committed change.

<details>
<summary>Not chosen (2)</summary>

- **B, The skill reports an older copy itself.** The copy knows its version and says when the installed plugin is newer. Nothing to remember, but it is a new mechanism in the skill and in the init.
- **C, Nothing.** The current description of running the init again stays.

</details>

<a name="d6"></a>
### D6: Does the README keep the rule to bump the version?

After implementation · 2026-12-22

**Choice:** No, the rule is only in `AGENTS.md`. The README says that a plugin is updated only when its `version` has changed.

Why: The rule is for whoever changes the plugins, the README is for their users. One place for the rule cannot drift from another.
