---
created: 2026-12-04
updated: 2026-12-04
status: implemented
format: 2
---

# Move the anki-add-words skill into mk

Move the `anki-add-words` skill from the Anki2 folder's `.claude/skills/` into the mk plugin as `/mk:anki-add-words`.

## Context

`anki-add-words` adds English words to the Anki "English" deck as two-way `michalkowol` notes with pronunciation (Cambridge US, diki US, diki UK, US TTS). It was built as a project skill inside the Anki2 folder. The user wants it in this repo with the other personal skills. It replaces the removed `/mk:english-csv` ([2026-12-02-remove-english-csv-command](2026-12-02-remove-english-csv-command.md)).

## Facts

- The skill is `SKILL.md` and `scripts/anki_add.py` (subcommands `dupes`, `prepare`, `write`). Its design is in the spec `2026-12-02-anki-add-words-skill.html` in the Anki2 folder. Source: Anki2 folder, `.claude/skills/anki-add-words/`
- The script found the Anki2 folder four levels above its own file (`.claude/skills/anki-add-words/scripts/`). From the plugin cache that path is wrong. Source: `scripts/anki_add.py`, `ANKI2`
- Plugin skills reach their own files through `${CLAUDE_SKILL_DIR}`. Source: `plugins/daily-workflow/skills/worklog/SKILL.md`
- mk is at version 3.0.0. Source: `plugins/mk/.claude-plugin/plugin.json`

## Out of scope

- Changes to what the skill does (content rules, audio order, backups).
- Pushing the commit: the user pushes it.

## Decision log

<a name="d1"></a>
### D1: Which plugin holds the skill?

Round 1 · from Q1 · topic: Plugin

**Chosen: B, In plugin mk.** plugins/mk/skills/anki-add-words, called as /mk:anki-add-words. No new plugin, but every mk install gets an Anki skill.

Why: The user keeps personal skills in mk; one plugin less to install and update.

<details>
<summary>Not chosen (1)</summary>

- **A, New plugin anki** (recommended). plugins/anki/skills/add-words, called as /anki:add-words. It installs separately, so work machines without Anki don't get it.

</details>

<a name="d2"></a>
### D2: What happens to the copy in the Anki2 folder after the move?

Round 1 · from Q2 · topic: Plugin

**Chosen: A, Delete it** (recommended). One source only. The skill works once the plugin is installed.

Why: Two copies would drift; the plugin is the only source from now on.

<details>
<summary>Not chosen (1)</summary>

- **B, Keep it.** Both versions exist, and they will drift apart over time.

</details>

<a name="d3"></a>
### D3: Commit and push?

Round 1 · from Q3 · topic: Release

**Chosen: B, Commit only, no push.** The user reviews it first and pushes it.

Why: The user reviews the commit before it reaches the marketplace.

<details>
<summary>Not chosen (2)</summary>

- **A, Commit and push to main** (recommended). The marketplace is fetched from GitHub, so a push is needed before /plugin install.
- **C, Branch and PR.** Open a pull request instead of pushing to main.

</details>

<a name="d4"></a>
### D4: How does the script find the Anki2 folder?

After implementation · 2026-12-04 · topic: Plugin

**Choice:** `ANKI2_DIR` when set, else the working directory when it holds `prefs21.db`, else the OS default (`~/Library/Application Support/Anki2` on macOS, `~/.local/share/Anki2` on Linux, `%APPDATA%\Anki2` on Windows). Otherwise it stops with "Anki2 folder not found". `SKILL.md` calls the script through `${CLAUDE_SKILL_DIR}`.

Why: No decision covered it; the path relative to the script no longer points at Anki2 from the plugin cache. Sessions opened in the Anki2 folder keep working without settings.

<a name="d5"></a>
### D5: How is the mk version bumped (3.0.0 today)?

After implementation · 2026-12-04 · topic: Release

**Choice:** 3.1.0.

Why: No decision covered it; a new skill is a feature that breaks nothing.
