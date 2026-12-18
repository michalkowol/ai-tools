---
name: init
description: Use when setting up a project for HTML specs, or when the user asks to install, update or upgrade the html-spec skill in a repo - installs the html-spec skill into .claude/skills/ so every engineer on the project can use it, copies style.css and global-components.js for the spec page, creates .agents/docs/specs, .agents/docs/specs/assets, .agents/docs/INDEX.md and a note in CLAUDE.md / AGENTS.md, and on re-run upgrades them, migrates existing specs to the current format and removes what the plugin no longer installs
---

# HTML Spec Init

Prepares a project for planning in specs: an HTML page for the question rounds and the decided spec, a Markdown file once the spec is implemented. The project skill is copied into the repo and committed with it, so every engineer gets it without installing this plugin.

Source files, relative to this skill directory:

- `templates/html-spec/` - planning skill (`SKILL.md`, `template.html`)
- `assets/style.css`, `assets/global-components.js` - style and components of the spec page. The header of both holds the current spec format (`html-spec format N`).
- `MIGRATIONS.md` - how to migrate specs from an older format.

## What it creates in the project

1. `.claude/skills/html-spec/` - copy of `templates/html-spec/` (invoked as `/html-spec`).
2. `.agents/docs/specs/`
3. `.agents/docs/INDEX.md`:

   ```markdown
   # Docs index

   ## Specs

   | Date | Title | Status | File |
   |------|-------|--------|------|
   ```

4. `.agents/docs/specs/assets/` with `style.css` and `global-components.js` - copies of `assets/`. HTML specs link them with relative paths (`assets/style.css`). The folder keeps the specs folder for specs only.
5. A note in the agent instructions file:

   ```markdown
   ## Specs

   Plans and design decisions are kept as specs in `.agents/docs/specs/`, listed in `.agents/docs/INDEX.md`: an HTML file while the spec is planned and decided, a Markdown file once it is implemented. Before working on a feature, check the index for a related spec and follow its decisions. Create new specs with `/html-spec`.

   After implementing a spec, convert it to Markdown as the `/html-spec` skill describes and set its status to `implemented` in the file and in the index. For every deviation from a decision and every choice you had to make that no decision covers, add a decision marked `After implementation · YYYY-MM-DD` to its Decision log, in the form the `/html-spec` skill describes, and list these decisions in your answer. After that, when a change in the session no longer matches the spec, do not edit the spec until asked (`/html-spec Update <file>`): end your answer with one sentence saying the spec needs an update.
   ```

   The implementation prompt of a spec is one line and holds no rules, so a session that implements a spec takes them from the second paragraph. Keep it in sync with step 4 of the `html-spec` skill.

   - If `CLAUDE.md` and/or `AGENTS.md` exist, append the note to each of them.
   - If `CLAUDE.md` only contains `@AGENTS.md`, append the note to `AGENTS.md` only.
   - If neither exists, create only `AGENTS.md` with the note. Claude Code reads `AGENTS.md` when there is no `CLAUDE.md`.
   - If a file already holds the note from an earlier version (a `## Specs` section), do not append a second one. Treat it as an existing file (below): show the difference and, when merging, replace the sentences that changed, add the missing ones and keep what the project added to the section.

## Existing files

Never overwrite silently. For every file that already exists, show what is there (for the skill, a diff against the template) and ask the user whether to keep it, merge, or overwrite it. Ask about each file separately. A file that already matches needs no question, just report it.

Exception: `style.css` and `global-components.js` in `.agents/docs/specs/assets/` are owned by the plugin. Replace them with the current version without asking about each file, and report the format change (e.g. "format 1 → 2"). If a copy differs from `assets/` in a way that looks like a local edit (not just an older version), show the diff and ask before replacing; suggest moving the edit to the plugin.

## Upgrade

Re-running the init is how a project picks up a newer version. Besides updating the skill, the assets and the note in the agent instructions file:

1. Find the format the project had before the upgrade: the `html-spec format N` header in `.agents/docs/specs/assets/global-components.js`, read before the assets are replaced.
2. Read every spec in `.agents/docs/specs/` and its format: `format` in the front matter of a `.md` file, `<meta name="html-spec" content="N">` in an `.html` file. A file without it was not created by the skill: show it to the user instead of migrating it.
3. For every spec below the current format, plan the steps from `MIGRATIONS.md`, in order. Show the user the list of specs with their format and what would change (one before / after example per kind of change).
4. Wait for approval, then apply. Change structure only, never content, language, decisions or status.
5. Never turn a finalized HTML spec into Markdown here. Report how many the project has and that each one becomes Markdown at its implementation (decided) or when it next changes (implemented), or when the user asks the skill (`/html-spec Convert <file>` or `/html-spec Convert all`).
6. Remove what the plugin no longer installs (below).
7. Open one draft in a browser if there is one, or at least check that every `.html` spec links `assets/style.css` and `assets/global-components.js` and that the files exist.

## Removed parts

Earlier versions installed a second skill, `html-spec-extract`, and a file for project components, `local-components.js`. An implemented spec is Markdown now and an HTML spec lives only until its implementation, so there is no markup left to extract and both are gone from the plugin. When the project still has them, ask before removing each:

- `.claude/skills/html-spec-extract/` - remove the folder.
- `.agents/docs/specs/assets/local-components.js` - remove it when it defines no component (only the header comment) or when no HTML spec uses its elements. If HTML specs still use its components, keep it until they are converted to Markdown, and say so.

The sentence about `/html-spec-extract` leaves the note in the agent instructions file with the update of the note.

A finalized HTML spec keeps its `<script defer src="assets/local-components.js">` line: a missing script does not change the page, and the line goes away with the file when the spec is converted. Drafts lose the line in the migration to format 2.

## Report

At the end list what was created, updated, merged, removed and left unchanged, the format change, the migrated specs and the number of finalized HTML specs that wait for their conversion, and remind the user to commit `.claude/skills/` and `.agents/docs/`.
