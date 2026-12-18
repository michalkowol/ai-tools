---
created: 2026-12-18
updated: 2026-12-18
status: implemented
format: 2
---

# html-spec: always an HTML draft, Markdown only at implementation

The skill always starts with an HTML draft, even for one question. The spec stays in HTML through the status `decided` and becomes Markdown only when it moves to `implemented`.

## Context

Two changes requested by the user:

1. Even with one question the skill uses the HTML draft (no quick path in the session).
2. The conversion to Markdown happens when the spec moves from `decided` to `implemented`, not at finalization.

This changes decisions D1, D2, D11 and D19 of the spec [2026-12-16-html-spec-markdown-export.md](2026-12-16-html-spec-markdown-export.md).

## Facts

### Skill

- The html-spec plugin has version 2.0.0. Source: `plugins/html-spec/.claude-plugin/plugin.json`
- Quick path: 1-2 decisions without dependent branches are asked in the session and the spec is written as Markdown straight away. Source: `templates/html-spec/SKILL.md:62-77`
- Finalization writes the Markdown in English with the status `decided`, deletes the draft and gives a one-line implementation prompt. Source: `templates/html-spec/SKILL.md`, step 3
- Step 6 describes the conversion of an old HTML spec (decided or implemented) to Markdown at its implementation or update, and on request. Source: `templates/html-spec/SKILL.md`, step 6
- The copy of the skill in `.claude/skills/html-spec/` is identical to the template in the plugin. Source: file comparison

### Page

- For the status `decided` / `implemented` the page generates the full implementation prompt: the active decisions, "Not decided" and the instruction to convert the spec to Markdown first, then set `implemented`. Source: `global-components.js:288-302`
- The Finalize prompt of a draft says: write the Markdown in English with the status decided, delete the draft, update INDEX.md. Source: `global-components.js:278-283`
- The `<spec-decision>` component still renders decisions added after the implementation (`after-implementation`). Source: `global-components.js:172`

### Format and repo

- Format 2: the draft is HTML, the spec is Markdown with `format: 2`; a spec finalized in HTML stays format 1 until it is converted. Source: `skills/init/MIGRATIONS.md`
- In this repo all 41 Markdown specs have the status `implemented`; there are no `decided` specs. Source: `.agents/docs/INDEX.md`
- risk-review assumes a spec is Markdown and an HTML file is a draft or an old spec. Source: `plugins/risk-review/skills/review/SKILL.md:77`, `plugins/risk-review/scripts/risk_review.py:316`
- The init note in AGENTS.md / CLAUDE.md repeats the rules for after the implementation and must match step 4 of the skill. Source: `skills/init/SKILL.md:40-45`

## Out of scope

- The look of the page and the flow of the question rounds.
- The Markdown pattern (front matter, decisions).
- Converting the existing specs of this repo (all are already Markdown).

## Decision log

<a name="d1"></a>
### D1: What happens when no question is left after gathering the facts?

Round 1 · from Q1 · topic: Quick path

**Chosen: A, An HTML draft without questions** (recommended). A page with the facts and the Finalize prompt. One flow always; the user sees the spec before finalization.

Why: Change 1 removes the quick path; a fully specified request still goes through the draft, so there is one flow and the user confirms the facts on the page.

<details>
<summary>Not chosen (2)</summary>

- **B, HTML with the status decided straight away.** No round on a page; the agent gives the path and the implementation prompt. Faster, but the user does not confirm the facts.
- **C, No spec.** No decisions, so nothing to record. The change leaves no trace in INDEX.md.

</details>

<a name="d2"></a>
### D2: When is the spec translated to English?

Round 1 · from Q2 · topic: Finalization

**Chosen: A, At finalization, in the HTML** (recommended). The decided spec is in English, so a PR with the plan alone and the implementer read English. The conversion to Markdown does not change the content.

Why: The decided HTML is what reviewers and the implementer read, and the conversion stays a structural step like step 6.

<details>
<summary>Not chosen (1)</summary>

- **B, At the conversion to Markdown.** The decided spec stays in the language of the session. One rewrite of the content less, but the PR with the plan and the implementation prompt are in the language of the session.

</details>

<a name="d3"></a>
### D3: Where does the user get the implementation prompt?

Round 1 · from Q3 · topic: Prompt · amended by [D9](#d9)

**Chosen: A, From the page, the full prompt** (recommended). Works without changes to global-components.js. At finalization the agent gives the open command. The prompt is long and repeats the file.

Why: The page already builds the full prompt for a decided HTML spec, including the instruction to convert to Markdown, so the existing code serves the new flow.

<details>
<summary>Not chosen (1)</summary>

- **B, A short prompt, on the page and in the answer.** "Implement the spec &lt;file&gt;.html. Read the whole file first…", as today for Markdown. A change in global-components.js.

</details>

<a name="d4"></a>
### D4: At which point of the implementation is the spec converted to Markdown?

Round 1 · from Q4 · topic: Conversion

**Chosen: A, At the end, together with the status implemented** (recommended). The implementer reads the HTML, implements, then converts and adds the decisions after implementation straight into the Markdown, in the same turn.

Why: The conversion and the status change are one step, so a failed implementation leaves the spec as a decided HTML page with its prompt.

<details>
<summary>Not chosen (1)</summary>

- **B, At the start, before the code.** Convert first, then implement against the Markdown. When the implementation fails, the spec is already Markdown with the status decided.

</details>

<a name="d5"></a>
### D5: Does this change also fix the other places that say "a spec is Markdown, HTML is a draft"?

Round 1 · from Q5 · topic: Scope

**Chosen: A, Yes, all of them** (recommended). One description across the repo; risk-review also reads the decisions from a decided HTML spec.

Why: risk-review (SKILL.md and the comment in risk_review.py), the init note in AGENTS.md / CLAUDE.md, MIGRATIONS.md and the comment in global-components.js would otherwise describe the old flow.

<details>
<summary>Not chosen (1)</summary>

- **B, html-spec only.** risk-review stays as it is; another change fixes it.

</details>

<a name="d6"></a>
### D6: What happens to a Markdown spec with the status decided, written by html-spec 2.0?

After implementation · 2026-12-18

**Choice:** It is not converted: at its implementation only `status` and `updated` change, as before.

Why: No decision covered it; such specs exist in projects that used version 2.0 and are already Markdown.

<a name="d7"></a>
### D7: What does `/html-spec Convert all` convert?

After implementation · 2026-12-18

**Choice:** Every implemented HTML spec. A decided HTML spec is converted on request only when the user names it; otherwise it stays HTML until its implementation.

Why: No decision covered it; converting decided specs in bulk would undo the rule that a spec becomes Markdown at its implementation.

<a name="d8"></a>
### D8: Do the plugin version and the spec format change?

After implementation · 2026-12-18

**Choice:** html-spec goes to 2.1.0 and risk-review to 0.3.2. The format stays 2: a decided HTML spec keeps `<meta name="html-spec" content="2">`, and the 1 → 2 migration in `MIGRATIONS.md` now covers decided specs of format 2 like drafts.

Why: No decision covered it. The markup of the page does not change, so existing specs need no migration.

<a name="d9"></a>
### D9: Do the prompts on the page change?

After implementation · 2026-12-18 · amends [D3](#d3)

**Choice:** Only their wording in `global-components.js`: the Finalize prompt says to translate the draft, set the status decided and keep it as HTML; the implementation prompt says to convert the spec to Markdown with the status implemented, delete the HTML and update `INDEX.md`. At finalization the Prompt section stays right after the header.

Why: The old texts described finalization into Markdown, which no longer matches [D4](#d4).

