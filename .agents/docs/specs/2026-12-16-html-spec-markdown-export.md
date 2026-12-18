---
created: 2026-12-16
updated: 2026-12-16
status: implemented
format: 2
---

# html-spec: Markdown as the last step of a spec

A spec is created and goes through its question rounds in HTML. At finalization a Markdown file replaces it, which is easy to read in review and which GitHub renders. From then on the spec lives in Markdown.

## Context

A `/html-spec` spec is an HTML file with its own elements (`<spec-decision>`, `<spec-option>`). It is good to fill in in a browser, but bad to read in review: GitHub shows an HTML file as source and its change as a diff of markup. Which decision is active, which option was chosen and what was superseded is visible only after opening the page locally.

The user wants the last step of the work on a spec to be a Markdown file: it is easier to review and GitHub supports it well. After round 1 ([D1](#d1), [D2](#d2)) the Markdown is not a copy, it replaces the HTML: the HTML is a transient file, needed for the question rounds. The Markdown holds the whole content of the spec, is in English like a finalized spec, and sits in `.agents/docs/specs/` under the same name with the `.md` extension.

| Stage of the spec | Spec file |
|---|---|
| Draft, question rounds | HTML, in git, a `draft` row in `INDEX.md` |
| Finalization: `decided` | Markdown only, the HTML is removed |
| Implementation: `implemented`, decisions after implementation | Markdown only, changes are written into it |
| `/html-spec Update` | Markdown only, changes are written into it |

## Markdown pattern

A finalized and implemented spec looks like this, after the changes from [D14](#d14) and [D15](#d15). The front matter holds the creation date (`created`, the same as in the file name), the date of the last modification (`updated`), the status and the format number. The options that were not chosen are collapsed ([D5](#d5)). The `<a name>` anchor before a decision allows a short link to it (`#d4`); a superseded decision has its heading struck through. There is no change log ([D15](#d15)): changes after finalization are visible in the dated decisions.

```
---
created: 2026-11-18
updated: 2026-12-02
status: implemented
format: 2
---

# Cursor pagination for orders API

The orders endpoint moves from offset to cursor pagination.

## Context

Clients skip orders when new ones arrive between two page requests.

## Facts

### API

- The endpoint returns 50 orders per page. Source: `src/orders/api.ts:40-62`

## Out of scope

- Changes to the mobile client.

## Decision log

<a name="d1"></a>
### D1: Which pagination does the endpoint use?

Round 1 · from Q1 · topic: API

**Chosen: A, Cursor** (recommended). Stable when orders are inserted; clients keep one opaque token.

> Note: Both clients deploy on the same day.

Why: Skipped orders are the reported problem and only a cursor removes it.

<details>
<summary>Not chosen (2)</summary>

- **B, Offset with a snapshot time.** Keeps the page numbers, but needs a new index.
- **C, Keep offset.** No work; the problem stays.

</details>

<a name="d2"></a>
### ~~D2: Keep offset pagination as a fallback?~~

Round 1 · from Q2 · superseded by [D4](#d4)

**Chosen: A, Yes, behind a query parameter** (recommended). Safer rollout.

Why: One client could not deploy on the same day.

<details>
<summary>Not chosen (1)</summary>

- **B, No, remove it in the same change.** Less code, but no way back.

</details>

<a name="d3"></a>
### D3: Does the admin panel get the same change?

Round 1 · from Q3 · outcome: out-of-scope · ticket PROJ-1234

Why: Another team owns the panel.

<details>
<summary>Options (2)</summary>

- **A, Yes, in this change** (recommended). One release for both.
- **B, Later.** The panel keeps offset pagination for now.

</details>

<a name="d4"></a>
### D4: Keep offset pagination as a fallback?

After implementation · 2026-11-30

**Choice:** No, the fallback was removed.

Why: Both clients moved to the cursor before the release, so the fallback had no caller.

<a name="d5"></a>
### D5: What is the largest page size?

After implementation · 2026-12-02

**Choice:** 200; a larger value is cut to 200.

Why: No decision covered it and one client asked for 1000 orders in one request.
```

## Facts

### Plugin

- The `html-spec` plugin has version 1.1.1 and consists of text files only: the `init` skill, the templates of the `html-spec` and `html-spec-extract` skills, `template.html`, `style.css`, `global-components.js` and `MIGRATIONS.md`. It has no script and no tests. Source: `plugins/html-spec/`
- The init copies `templates/html-spec/` to `.claude/skills/html-spec/` of the project, so a file placed in this folder gets into the repo of every project. Source: `plugins/html-spec/skills/init/SKILL.md:19-20`
- The skill is not changed in the project: a change goes to the plugin and a re-run of the init brings it over. In this repo the copy in `.claude/skills/html-spec/` and the assets in `.agents/docs/specs/assets/` are in git and identical to the plugin. Source: `templates/html-spec/SKILL.md:29`, file comparison
- The spec format has number 1 and there are no migrations yet. The format is raised when a change in `style.css` or `global-components.js` requires existing specs to change. Source: `plugins/html-spec/skills/init/MIGRATIONS.md`
- The upgrade in the init reads all specs, shows the plan of changes and applies it after approval; it changes structure only. Source: `skills/init/SKILL.md:70-78`
- The init appends a note about specs to `AGENTS.md` / `CLAUDE.md`; its second paragraph repeats the rules for after the implementation. Source: `skills/init/SKILL.md:47-57`
- The other plugins of the repo have scripts in Python 3 (standard library); Node is used only to run the tests of the page logic. Source: `plugins/risk-review/scripts/`, `plugins/daily-workflow/scripts/`, `plugins/daily-workflow/tests/`

### The spec today

- Finalization translates the file to English, removes the questions, moves Prompt to the end and sets the status `decided`. Source: `templates/html-spec/SKILL.md:103-111`
- After the implementation the spec gets the status `implemented` and `after-implementation` decisions; `/html-spec Update` adds more. Decisions are never deleted. Source: `templates/html-spec/SKILL.md:113-144`
- The page draws decisions with a script: a mark at the chosen option, the alternatives greyed out, a superseded decision struck through, the pills "amended by" and "after implementation", and the outcome of a question without a decision. In the raw file these are attributes of the elements. Source: `plugins/html-spec/skills/init/assets/global-components.js:157-228`
- The page already turns decisions into text: `<spec-prompt>` builds the implementation prompt from the active decisions, notes, amendments and tickets. Source: `global-components.js:230-315`
- `INDEX.md` has the columns Date, Title, Status, File; File links to the HTML. Source: `templates/html-spec/SKILL.md:160-172`
- This repo has 41 specs: 40 have the status `implemented` and this spec is the 41st. Source: `.agents/docs/INDEX.md`
- The `html-spec-extract` skill reads every `.agents/docs/specs/*.html` and looks for markup repeated at least 3 times. Source: `templates/html-spec-extract/SKILL.md:12-13`
- In this repo `local-components.js` holds only the header comment and no spec uses a `local-…` element. Source: `.agents/docs/specs/assets/local-components.js`, search across the specs
- The implementation prompt on the page is the command "Implement the spec …", the list of active decisions, the "Not decided" block and the rules for after the implementation. Source: `global-components.js:288-300`
- The repo's `.gitignore` has no rule for specs; the HTML specs and drafts are in git today. Source: `.gitignore`
- The repo has no `.gitattributes` file. Source: repo root

### GitHub

- GitHub shows an `.html` file from a repo as source and its change in a PR as a text diff. It renders an `.md` file formatted and in a PR also has a rendered view of its change. Source: GitHub behaviour: the file view and the Files changed tab
- Markdown on GitHub renders a `<details>` block as collapsible. Source: GitHub Flavored Markdown
- GitHub shows the YAML front matter of a Markdown file as a table above the document. Source: GitHub behaviour: the Markdown file view
- In Markdown on GitHub a custom anchor `<a name="…"></a>` works and can be linked with `#…`. Source: GitHub docs: Basic writing and formatting syntax, Custom anchors
- The `linguist-generated` attribute in `.gitattributes` makes GitHub collapse the diff of a file in a PR by default. Source: GitHub docs: Customizing how changed files appear

## Out of scope

- The format of the HTML draft, the look of the page and the flow of the question rounds.
- Markdown for drafts.
- Turning Markdown back into HTML.
- Converting the existing specs of this repo to Markdown: a separate, manual PR after the new skill is rolled out (note at [D8](#d8)).
- HTML pages of other plugins (`risk-review`, `html-review`, `daily-workflow`).

## Decision log

<a name="d1"></a>
### D1: When is the Markdown created?

Round 1 · from Q1 · topic: When

**Chosen: A, At finalization and after every later change of the spec** (recommended). It is created when the spec gets the status `decided`, and is made again after the implementation (status `implemented`, decisions after implementation) and after every `/html-spec Update`. The Markdown always says the same as the HTML.

Why: The Markdown is created at finalization, so a PR with the plan alone already has it. Together with [D2](#d2) this means that from finalization on only the Markdown exists: the status `implemented`, the decisions after implementation and the changes from `/html-spec Update` are written straight into it, without making it again.

<details>
<summary>Not chosen (2)</summary>

- **B, Only after the implementation.** One Markdown at the very end, together with the status `implemented`, then refreshed on Update. A PR with the spec alone (before the implementation) has no Markdown.
- **C, Only at finalization.** The Markdown describes the plan. Decisions added after the implementation are only in the HTML, so over time the Markdown stops matching.

</details>

<a name="d2"></a>
### D2: What is the source once the Markdown exists?

Round 1 · from Q2 · topic: Source

**Chosen: B, The Markdown replaces the HTML.** The HTML is removed at the moment the Markdown is created (the moment from Q1), the spec lives on as Markdown, and decisions after implementation are added in the Markdown. One file, but there is no page any more: the implementation prompt has to be given in the session, and the decision marks (superseded, amended, after implementation) need a notation in Markdown.

Why: One file per spec and one source: what is visible in review is the spec. The note at [D8](#d8) says the same: the HTML is only a transient file. The accepted cost: after finalization there is no page, so the implementation prompt and the decision marks need a new form.

<details>
<summary>Not chosen (1)</summary>

- **A, The HTML stays the source, the Markdown is its copy for reading** (recommended). The agent changes only the HTML and makes the Markdown from it. The page with the implementation prompt keeps working. The repo has two files per spec.

</details>

<a name="d3"></a>
### D3: Who makes the Markdown?

Round 1 · from Q3 · topic: Generator

**Chosen: B, The agent writes the Markdown itself, following a pattern in the skill.** No dependencies. It costs tokens on every change, and the Markdown may differ from the HTML in details, so a review of the Markdown gives no certainty about the HTML.

Why: The plugin stays without a script and without dependencies in the project. After [D2](#d2) there is no second file the Markdown could drift from: the agent writes it once, at finalization, and then changes it directly.

<details>
<summary>Not chosen (2)</summary>

- **A, A script in the skill** (recommended). The converter sits in `.claude/skills/html-spec/` (the init copies it) and the agent runs it as the last step. The same HTML always gives the same Markdown, at no token cost. The project must have an environment in which the script runs.
- **C, A button on the page.** "Copy Markdown" next to the prompt; the page already reads the decisions to build the prompt. The file has to be saved by hand or pasted to the agent, so the step does not happen by itself.

</details>

<a name="d4"></a>
### D4: What is the script written in?

Round 1 · from Q4 · topic: Generator · outcome: dropped

Why: There is no script ([D3](#d3)), so there is no language to choose.

<details>
<summary>Options (2)</summary>

- **A, Python 3, standard library only** (recommended). Like the scripts of the other plugins of this repo. Python 3 is on most developer machines.
- **B, Node.js, no dependencies.** The same language as the page components. Node is not guaranteed in a project that is not in JavaScript.

</details>

<a name="d5"></a>
### D5: What does the Markdown contain?

Round 1 · from Q5 · topic: Content

**Chosen: A, Everything, the options not chosen collapsed** (recommended). A decision shows the question, the chosen option with its description, the note and the rationale. The options not chosen are below it in a collapsible block (`<details>`, GitHub renders it). Full content, and it reads short.

Why: The Markdown is the only file of the spec ([D2](#d2)), so the options not chosen have no other place. Collapsed, they do not make reading longer.

<details>
<summary>Not chosen (2)</summary>

- **B, Everything expanded.** All options as a plain list, the chosen one marked. The longest file, but it works in every Markdown reader.
- **C, Chosen options only.** Without the rejected alternatives. The shortest; what was considered stays only in the HTML.

</details>

<a name="d6"></a>
### D6: What does INDEX.md link to?

Round 1 · from Q6 · topic: Files

**Chosen: B, The Markdown only.** A shorter row. The HTML page has to be reached through the folder.

Why: A finalized spec has no HTML file ([D2](#d2)), so there is no second file to link to.

<details>
<summary>Not chosen (2)</summary>

- **A, Both files** (recommended). The File column leads to the Markdown (GitHub renders it), and next to it is a short `html` link to the page.
- **C, No change, the HTML.** The Markdown is found by its file name. The link from the index opened on GitHub still shows the HTML source.

</details>

<a name="d7"></a>
### D7: What about the HTML diff in a pull request when the Markdown is next to it?

Round 1 · from Q7 · topic: Review · outcome: dropped

Why: The HTML does not stay next to the Markdown ([D2](#d2)), so there is no HTML diff to collapse.

<details>
<summary>Options (2)</summary>

- **A, GitHub collapses the HTML diff** (recommended). The init adds a `linguist-generated` rule for the spec HTML files to `.gitattributes`. The reviewer sees the Markdown expanded in the PR, and the HTML is collapsed and can be expanded. It makes sense when a script makes the Markdown, because then both files say the same.
- **B, No change.** The PR shows both diffs, the reviewer skips the HTML.

</details>

<a name="d8"></a>
### D8: What about the existing specs?

Round 1 · from Q8 · topic: Existing specs

**Chosen: B, Only new and changed ones.** An old spec gets Markdown the next time it changes. The index is mixed for a long time.

> Note: plan\
> 1\) roll out the new html-spec\
> 2\) a manual PR that converts all HTML to md\
> 3\) from then on everything is in Markdown and the HTML is only a transient intermediate artifact

Why: The init converts nothing at upgrade. An old HTML spec moves to Markdown when it changes. According to the note, a separate, manual PR converts all existing specs of this repo after the new skill is rolled out; this conversion is not part of this implementation. The skill describes the conversion of an old spec, so that the manual PR and the changed specs give the same result.

<details>
<summary>Not chosen (2)</summary>

- **A, The init makes Markdown for all finalized ones** (recommended). At upgrade, after approval, as with a format migration. One big change (40 files in this repo), but the index and the folder are consistent.
- **C, On demand.** The command `/html-spec Markdown <file>`, or for all. Nothing happens by itself.

</details>

<a name="d9"></a>
### D9: How to keep the Markdown from drifting from the HTML?

Round 1 · from Q9 · topic: Consistency · outcome: dropped

Why: There is one file ([D2](#d2)), so there are no two versions to keep in sync.

<details>
<summary>Options (2)</summary>

- **A, A rule in the skill and a header in the file** (recommended). Every change of a finalized spec ends with making the Markdown again; the same rule goes into the note in AGENTS.md. The Markdown starts with a comment saying that it is generated from the HTML and is not edited by hand.
- **B, As A, plus a check mode.** The script has a mode that ends with an error when the Markdown differs from what the HTML gives. A project can hook it into CI or pre-commit. Only when a script makes the Markdown.

</details>

<a name="d10"></a>
### D10: Does the HTML draft go into git?

Round 2 · from Q10 · topic: Draft

**Chosen: B, Yes, until finalization.** As today: the draft is committed, and the `draft` row in `INDEX.md` links to the HTML. Finalization removes the HTML and adds the Markdown in one change. A draft can be pushed and finished elsewhere; an unfinished draft is visible in a PR as HTML.

Why: The draft stays in git as today, so it can be pushed and finished elsewhere, and `INDEX.md` shows it with the status `draft` and a link to the HTML. Finalization removes the HTML, adds the Markdown and switches the link in the index in one change. The init does not change `.gitignore`.

<details>
<summary>Not chosen (1)</summary>

- **A, No, git ignores it** (recommended). The init adds a rule for `.agents/docs/specs/*.html` to `.gitignore`. The draft exists only on the machine where the planning happens and never gets into a PR. The row in `INDEX.md` is created at finalization and links to the Markdown right away. A draft cannot be handed over through the repo. Old HTML specs that are already in git stay tracked.

</details>

<a name="d11"></a>
### D11: Where does the user get the implementation prompt once the page is gone?

Round 2 · from Q11 · topic: Prompt

**Chosen: A, A short prompt in the agent's answer** (recommended). At finalization the agent gives in the session: `Implement the spec <file>.md. Read the whole file first. Follow the decisions and respect Out of scope.` It does not repeat the decisions, because they are in the file. The rules for after the implementation (status, decisions after implementation) come from the note in `AGENTS.md` / `CLAUDE.md`, which already holds them.

Why: The decisions are in the file, which the implementer reads in full anyway, and the rules for after the implementation are already in the note in `AGENTS.md` / `CLAUDE.md`. The Markdown file gets no Prompt section.

<details>
<summary>Not chosen (2)</summary>

- **B, The full prompt in the agent's answer, as on the page today.** With the list of active decisions, the "Not decided" block and the rules for after the implementation. It also works in a session without the note in `AGENTS.md`. It is long and repeats the file.
- **C, The short prompt also in the Markdown file.** As A, and in addition the last section `Prompt` of the Markdown holds it in a code block (GitHub gives a copy button). The implementation can start later, without the planning session. The same lines are in every spec.

</details>

<a name="d12"></a>
### D12: Where does the Markdown keep the date and the status?

Round 2 · from Q12 · topic: Format · amended by [D14](#d14)

**Chosen: A, YAML front matter** (recommended). A block at the start of the file with `date`, `status` and the format number. GitHub shows it as a table above the document. One fixed place to read and change the status.

Why: One fixed place for the data of the spec, which GitHub shows as a table. [D14](#d14) changes the fields: instead of `date` there are the creation date and the date of the last modification.

<details>
<summary>Not chosen (1)</summary>

- **B, A line under the title.** Plain text, e.g. `Status: implemented · 2026-11-18`, and the format number in an HTML comment. It looks the same in every Markdown reader; there is no table on GitHub.

</details>

<a name="d13"></a>
### D13: What about the `html-spec-extract` skill and the local components?

Round 2 · from Q13 · topic: Cleanup

**Chosen: A, Remove both from the plugin** (recommended). The plugin stops installing `html-spec-extract` and `local-components.js`, and the draft template does not load local components. At upgrade the init asks whether to remove the installed skill and the file from the project. A project whose old specs use local components keeps the file until they are converted.

Why: After [D2](#d2) only drafts are in HTML and they live for a short time, so there is nothing to search for repetitions in. The init asks before it removes the installed skill and the components file from the project.

<details>
<summary>Not chosen (1)</summary>

- **B, Leave them as they are.** Both stay and work on the HTML that still exists: drafts and specs that are not converted. After all specs are converted the skill has nothing to scan.

</details>

<a name="d14"></a>
### D14: Does the Markdown pattern fit?

Round 2 · from Q14 · topic: Format · amended by [D15](#d15) · amends [D12](#d12)

**Chosen: B, To be changed.** Describe the changes in the note.

> Note: instead of plain date, the creation date\
> also add the date of the last modification\
> on a change (update) it is worth having a change log at the bottom, in points with dates \<- the change log collapsed

Why: The pattern stays with three changes from the note: the front matter has the creation date instead of `date`, the date of the last modification is added, and at the bottom of the file there is a collapsed change log of dated points, extended when the spec changes. The corrected pattern is in the "Markdown pattern" section.

<details>
<summary>Not chosen (1)</summary>

- **A, Yes, as in the pattern** (recommended). The pattern goes into the skill and the agent writes every spec by it.

</details>

<a name="d15"></a>
### D15: Does a spec in Markdown have a change log?

Round 3 · topic: Format · amends [D14](#d14)

**Chosen: A, No change log** (recommended). Changes after finalization are visible in the decisions with the "After implementation" date, in the marks of superseded decisions, in the `updated` field and in the git history.

> Note: ok - drop the change log after all

Why: The question was asked in the session, while discussing the cost of a change log. A finalized spec changes only by adding decisions, and each one has a date, so a change log would repeat the Decision log. From the note at [D14](#d14) the creation date and the date of the last modification stay.

<details>
<summary>Not chosen (1)</summary>

- **B, A change log at the bottom of the file.** A collapsed list of dated points, as in the note at D14. One place with a summary of the changes, but the agent has to add an entry on every change, and the same information is then in three places.

</details>

<a name="d16"></a>
### D16: Which changes get an entry in the change log?

Round 3 · from Q15 · topic: Format · outcome: dropped

Why: There is no change log ([D15](#d15)), so there are no entries to settle.

<details>
<summary>Options (2)</summary>

- **A, Every change of content after finalization** (recommended). The implementation (status `implemented`, decisions after implementation) and every `/html-spec Update` add one point with the date and what was added. A spec without changes after finalization has no change log. Converting an old spec from HTML does not change the content, so it gets no entry, and `updated` is then the latest date written in the spec.
- **B, Only /html-spec Update.** The implementation changes the status and `updated`, but gets no entry. What was added at the implementation is visible in the decisions marked "After implementation".

</details>

<a name="d17"></a>
### D17: Does the corrected pattern fit?

Round 3 · from Q16 · topic: Format

**Chosen: A, Yes, as in the pattern** (recommended). The pattern goes into the skill and the agent writes every spec by it.

Why: The pattern in the "Markdown pattern" section is accepted: front matter with `created`, `updated`, `status` and the format number, the options not chosen collapsed, an anchor before each decision and no change log.

<details>
<summary>Not chosen (1)</summary>

- **B, To be changed.** Describe the changes in the note.

</details>

<a name="d18"></a>
### D18: What format number does a Markdown spec get, and what does the init migrate?

After implementation · 2026-12-16

**Choice:** Format 2: the draft is HTML and the finalized spec is Markdown with `format: 2`, the number of `template.html` when the Markdown is written. Format 1 is a spec kept in HTML for its whole life. The migration 1 → 2 touches drafts only (the `<meta>` number and the line that loads `local-components.js`); a finalized HTML spec stays format 1 until the skill converts it.

Why: The accepted pattern ([D17](#d17)) has a `format` field, but no decision defines its values. Two numbers let the init tell an old HTML spec from a new one and keep [D8](#d8): the init converts nothing.

<a name="d19"></a>
### D19: What does the quick path (1-2 decisions, asked in the session) write?

After implementation · 2026-12-16

**Choice:** The Markdown spec straight away, without an HTML draft.

Why: No decision covered it. The quick path has no question round on a page, so a draft would be created only to be deleted in the same turn.

<a name="d20"></a>
### D20: How is an old HTML spec converted?

After implementation · 2026-12-16

**Choice:** By step 6 of the skill, "Old HTML specs". A finalized HTML spec is converted before it changes (at its implementation or at an update) and on request, with `/html-spec Convert <file>` or `/html-spec Convert all`. Content, language, decisions and status do not change. `updated` is today when the conversion is part of a change; otherwise it is the date of the latest decision added after the implementation, or `created`. Links to the converted file in `INDEX.md` and in other specs are switched to the `.md` file. Markup of project components becomes plain Markdown.

Why: [D8](#d8) says that a changed spec gets Markdown and that the skill describes the conversion, but names no command and no value for `updated`; the question about `updated` went away with [D16](#d16).

<a name="d21"></a>
### D21: What happens to the parts of the page that only finalized HTML specs use?

After implementation · 2026-12-16

**Choice:** They stay in `global-components.js`: the `decided` and `implemented` status, decisions added after the implementation and the implementation prompt. The implementation prompt of an old spec now tells the implementer to convert the spec to Markdown first and no longer spells out the HTML markup of a decision. The Finalize prompt of a draft says to write the Markdown and delete the draft.

Why: Old specs must keep rendering until they are converted ([D8](#d8)), and the prompts the page generates must match the new flow.

<a name="d22"></a>
### D22: What does an answer that points to a Markdown spec end with?

After implementation · 2026-12-16

**Choice:** The path of the file. The open command stays for drafts only.

Why: No decision covered it; a Markdown spec has no page to open.

<a name="d23"></a>
### D23: How does finalization guard against losing content when the draft is deleted?

After implementation · 2026-12-16

**Choice:** The skill requires a check of the Markdown against the draft before the draft is deleted: the title and the summary, every section, the number of decisions, and for every decision its question, options, note, rationale and marks. The same check runs at a conversion.

Why: The agent writes the Markdown by hand ([D3](#d3)) and the HTML is removed ([D2](#d2)), so a missed option would be lost without a trace.

<a name="d24"></a>
### D24: How are the marks written that the accepted pattern does not show?

After implementation · 2026-12-16

**Choice:** The meta line holds the parts that apply in a fixed order, joined with " · ": the round and the question, or "After implementation" with the date; then topic, outcome, `superseded by`, `amended by`, `amends` and the ticket (a key as text, a URL as a `[ticket](…)` link). Several chosen options are separate "Chosen" paragraphs. Other sections use GFM tables, fenced code blocks and Mermaid for diagrams.

Why: [D17](#d17) accepted the pattern, which shows no amended decision, no ticket with a URL and no question with several chosen options.

<a name="d25"></a>
### D25: When does the init remove `local-components.js`, and what happens to the line that loads it?

After implementation · 2026-12-16

**Choice:** The init asks, and removes the file when it defines no component or when no HTML spec uses its elements. A finalized HTML spec keeps its `<script>` line, because a missing script does not change the page; a draft loses the line in the migration to format 2. In this repo the installed `html-spec-extract` skill and the empty `local-components.js` were removed with the rollout.

Why: [D13](#d13) says that the init asks and that a project using local components keeps the file, but not what happens to the old specs that load it. They are converted in a separate PR, so changing one line in each of them now was not worth it.
