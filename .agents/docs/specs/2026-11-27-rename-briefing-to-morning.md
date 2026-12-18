---
created: 2026-11-27
updated: 2026-11-27
status: implemented
format: 2
---

# Rename briefing to morning

The `/daily-workflow:briefing` skill in the daily-workflow plugin is renamed to `morning`.

## Context

The user wants to rename the `briefing` skill in the daily-workflow plugin to `morning`.

## Facts

- Skill: `plugins/daily-workflow/skills/briefing/` with `SKILL.md` (`name: briefing`, modes: none, `update`, `home`, `done <file>`) and `references/` (`sources.md`, `gtd-rules.md`, `plan-schema.md`). Source: `skills/briefing/SKILL.md`
- Inbox refers to `../briefing/references/gtd-rules.md`. Source: `skills/inbox/SKILL.md`:17
- The "Copy done" prompt on the plan page: `/daily-workflow:briefing done <file>`; tests check this text. Source: `scripts/wl/assets/plan.js`:32, `tests/plan_logic.test.js`, `tests/test_worklog.py`
- "briefing" appears 40 times in the plugin and twice outside it (`.claude-plugin/marketplace.json`, the root `README.md`). In the plugin: the skill's own `SKILL.md` (9), `gtd-rules.md` (2) and `sources.md` (2); `README.md` (9); `config.example.toml` (2); `plugin.json` (description and keyword); `scripts/worklog.py` (the module docstring twice and two argparse `help` texts); docstrings in `views.py` (2), `github.py` and `collector.py`; the `{mode} briefing` eyebrow in `plan.py` ("work briefing", "home briefing"); `plan.js` and its two tests; `skills/inbox/SKILL.md` and `skills/inbox/references/processing.md`. Source: `grep -rnio briefing`, 2026-11-27
- 17 of these are the common noun in prose, e.g. "Views used by the briefing", "the briefing plans the day", "pull request data for the briefing", "briefing plans". Source: `README.md`:20, 65, 87; `config.example.toml`:24; `worklog.py`:8, 9, 288, 300; `views.py`:42, 96; `github.py`:1; `collector.py`:185; `processing.md`:91; `gtd-rules.md`:41, 68; `sources.md`:5, 35
- "morning" already names the default mode and the stage before the daily: the plan JSON has `"stage": "morning"` (next to `post-daily`); `SKILL.md` has the "morning, work" mode, the "Morning (no argument)" section and "the morning flow"; "the morning plan" means the plan from before the daily; the `plugin.json` description reads "Daily Briefing (morning plan, post-daily update and home mode …)". Source: `skills/briefing/references/plan-schema.md`:15, 63, 79; `skills/briefing/SKILL.md`:22, 23, 29, 57; `plugin.json`:4
- `render-plan` re-renders every `plans/*.json` and copies `plan.js`, which builds the prompt, so old pages get the new prompt. Source: `scripts/wl/plan.py` `render_file`
- No plan page with a "Copy done" prompt exists yet on the user's machine: `~/.ai/worklog/plans/` has no `assets/` folder and its pages do not load `plan.js` (the prompt exists since plugin 0.3.4). Source: `ls ~/.ai/worklog/plans/`, 2026-11-27; commit `bcc8229`
- The environment has an `anthropic-skills:morning` skill ("morning brief"); its description says it runs when the user invokes `/morning` by name. Source: skill list in the session
- The user's local `~/.ai/worklog/config.toml` carries the same two comments as `config.example.toml` (lines 1 and 24); it is outside the repo. Source: `grep -ni briefing ~/.ai/worklog/config.toml`

## Out of scope

- Existing specs in `.agents/docs/specs/` and their titles in `INDEX.md` stay unchanged (history).
- Data paths (`~/.ai/worklog/plans/`) and plan JSON fields, including `stage`.
- Changes to the skill's behaviour beyond the name.

## Decision log

<a name="d1"></a>
### D1: How far does the rename go?

Round 1 · from Q1 · topic: Scope

**Chosen: A, Everywhere** (recommended). Folder and skill name (`skills/morning/`, `/daily-workflow:morning`), the "Copy done" prompt (`/daily-workflow:morning done …`), the name in the README, plugin and marketplace descriptions ("Morning" instead of "Daily Briefing"), the plan page text ("work briefing" → "work plan"), docstrings and comments. One name everywhere.

Why: Recommended option accepted: one name everywhere in the plugin, the marketplace and the root README.

<details>
<summary>Not chosen (1)</summary>

- **B, Only the command and the prompt.** Folder, skill name and the "Copy done" prompt. Descriptions and texts keep "Daily Briefing". A smaller change, but two names for the same thing.

</details>

<a name="d2"></a>
### D2: What about the `update`, `home` and `done` modes?

Round 1 · from Q2 · topic: Modes

**Chosen: A, They stay under morning** (recommended). `/daily-workflow:morning update`, `… home`, `… done <file>`. One skill, the same rules and sources.

Why: Recommended option accepted, although "morning update" runs after the daily and "morning home" may sound odd: the modes stay as they are, only the skill name changes. The wording is settled in [D5](#d5).

<details>
<summary>Not chosen (1)</summary>

- **B, home as a separate skill.** A new `/daily-workflow:home` for the home plan, `update` and `done` stay under morning. Clearer names, but two skills share the plan rules.

</details>

<a name="d3"></a>
### D3: Should the old `briefing` command keep working?

Round 1 · from Q3 · topic: Compatibility

**Chosen: A, No, no alias** (recommended). A personal plugin, one user. An old prompt copied before the change can be fixed by hand.

Why: Recommended option accepted: no alias; plan pages get the new prompt on the next render anyway.

<details>
<summary>Not chosen (1)</summary>

- **B, An alias for a few versions.** A small `briefing` skill that only forwards to `morning` (with the same arguments). Nothing breaks, but code stays to remove later.

</details>

<a name="d4"></a>
### D4: What about the collision with the existing "morning" skill?

Round 1 · from Q4 · topic: Name

**Chosen: A, Name morning, always with the prefix** (recommended). The skill is named `morning`, called as `/daily-workflow:morning`; the skill description has no generic phrases like "morning brief", but "day plan", "plan dnia", Deep Work. Matches the request, the collision only with a bare `/morning`.

Why: Recommended option accepted: the name `morning`, documented with the `daily-workflow:` prefix, and a description that does not compete with `anthropic-skills:morning`.

<details>
<summary>Not chosen (1)</summary>

- **B, Another name, e.g. morning-plan.** No collision, but not the name you asked for.

</details>

<a name="d5"></a>
### D5: How to tell the skill name "Morning" from the "morning" stage in the texts, and what replaces the noun "the briefing"?

Round 2 · from Q5 · topic: Wording

**Chosen: A, Proper name Morning, noun the day plan, stage morning in lowercase** (recommended). The skill is the proper name "Morning"; the noun "the briefing" becomes "the day plan"; the stage keeps the lowercase `morning`.

Why: Proposed after a review of the finalized spec and accepted. It refines [D1](#d1): where "briefing" names the skill, the text says "Morning"; where it means what the skill produces, it says "the day plan". Lowercase "morning" keeps its one meaning, the stage before the daily (`stage: "morning"`, "the morning plan"). Where both would stand next to each other (the "Morning (no argument)" section, the `plugin.json` description), the stage wording is rephrased.
