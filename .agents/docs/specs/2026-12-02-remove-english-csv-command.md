---
created: 2026-12-02
updated: 2026-12-02
status: implemented
format: 2
---

# Remove the english-csv command from mk

Drop `/mk:english-csv` (the Anki CSV builder) from the mk plugin.

## Context

The user no longer wants the `/mk:english-csv` command in the mk plugin.

## Facts

- The command is one file and nothing else in the repo names it: no README, skill or other command. Source: `plugins/mk/commands/english-csv.md`; `grep -rn english-csv`
- mk is at version 2.0.0. Removing the html-spec-init skill from mk bumped it from 1.6.8 to 2.0.0. Source: `plugins/mk/.claude-plugin/plugin.json`; commit 73b719d
- The other English commands (`english-braindump`, `english-check-command`) stay. Source: `plugins/mk/commands/`

## Out of scope

- The other English commands.
- Older specs that name the command.

## Decision log

<a name="d1"></a>
### D1: How is the mk version bumped (2.0.0 today)?

Round 1 · from Q1 · topic: Version

**Chosen: A, 3.0.0** (recommended). Major, as when html-spec-init was removed (1.6.8 → 2.0.0): whoever loses the command sees it in the number.

Why: Recommended option accepted: removing a command is a breaking change, and the repo already used a major bump for the same kind of change.

<details>
<summary>Not chosen (2)</summary>

- **B, 2.1.0.** Minor: a smaller step, but removing a command breaks compatibility for its users.
- **C, 2.0.1.** Patch: the smallest step, but it suggests a fix, not a removed feature.

</details>
