---
name: html-spec
description: Use when planning a change before implementation, or when the user asks for a plan, spec, design decisions or a "grill" - run the planning phase inside an HTML draft, .agents/docs/specs/YYYY-MM-DD-short-name.html, where the user answers questions in the browser and pastes a generated prompt back into the session, then finalize it into a Markdown spec that replaces the draft. Also use when the user asks to update a spec after its implementation (/html-spec Update, "update the spec") - record what changed in the session as new decisions - or to convert an old HTML spec to Markdown (/html-spec Convert)
---

# HTML Spec

The planning phase happens in an HTML file instead of in the chat. The draft holds the context, the facts, the open questions, the decision log and a prompt the user copies back into the session. When no questions are left, the draft is finalized into a Markdown file that replaces it: Markdown is easy to review and GitHub renders it. The Markdown stays in the repo as a history of the decisions.

The result is a spec (what and why), not a step-by-step plan. It holds no tasks, steps or progress. Work tracked outside the implementation is referenced with a ticket on a decision.

This skill only plans. It never implements in the same turn. The implementation starts when the user pastes the implementation prompt. After the implementation the skill updates the spec when the user asks (step 5).

## Files

- Draft: `.agents/docs/specs/YYYY-MM-DD-short-name.html`. It exists from the first round until the spec is finalized and is committed like any other file.
- Spec: `.agents/docs/specs/YYYY-MM-DD-short-name.md`, the same name as the draft. From finalization on it is the only file of the spec.
- The date is the creation date and never changes. `short-name` is a kebab-case English slug, even when the session is in another language.
- Index: `.agents/docs/INDEX.md`.
- Style and components of the draft page: `.agents/docs/specs/assets/style.css` and `.agents/docs/specs/assets/global-components.js`.
- Template: `template.html` in this skill directory. Start every draft from it.

This skill was installed into the project by `/html-spec:init` from [michalkowol/ai-tools](https://github.com/michalkowol/ai-tools). The project structure (`.agents/docs/specs/`, `.agents/docs/specs/assets/` with `style.css` and `global-components.js`, `.agents/docs/INDEX.md`) is created by the init. If any of it is missing, stop and ask the user to run `/html-spec:init` instead of creating it here. The plugin is public:

```
/plugin marketplace add michalkowol/ai-tools
/plugin install html-spec@michalkowol
```

Do not edit this skill in the project, change it in ai-tools and re-run the init.

## Open command

Every answer that points the user to a draft (a new draft, the next round) ends with the command that opens it, in its own code block, with the path relative to the repo root:

```
open .agents/docs/specs/YYYY-MM-DD-short-name.html
```

An answer that points to a Markdown spec gives its path. There is no page to open.

## Workflow

What the user sends decides where to start:

| The user sends | Start at |
|----------------|----------|
| A request to plan something: `/html-spec <request>`, "make a spec", "grill me" | Step 0 |
| `/html-spec Round N answers for <file>` | Step 2 |
| `/html-spec Finalize <file>` | Step 3 |
| `/html-spec Update <file>`, "update the spec" | Step 5 |
| `/html-spec Convert <file>`, `/html-spec Convert all` | Step 6 |

Steps 0 and 1 are for a new spec only.

### 0. Gather facts and pick the path

Gather facts yourself before asking anything: read the code, configs, docs, run read-only commands, use a sub-agent for wide searches. Never ask the user for something you can look up.

Then build the decision tree and count the decisions:

- **1-2 decisions, no dependent branches:** a draft round trip is not worth it. Use the quick path below.
- **More than 2 decisions, or decisions that open further questions:** use the draft workflow (steps 1-3).

### Quick path

1. Ask the questions in the session (with the question tool if available): options, a recommended option first, the trade-off in one sentence.
2. Write the spec straight away as Markdown, without a draft, following the Markdown pattern below: `status: decided`, in English, with Context, Facts and Out of scope filled in.
3. Record every answer as a decision in the Markdown form: all options, with the picked ones in the "Chosen" lines and the rest in the collapsed block, the user's note translated to English, the rationale. The meta line is `Round 1`.
4. Add the row to `.agents/docs/INDEX.md` with status `decided` and a link to the `.md` file.
5. Give the user the path of the spec and the implementation prompt (step 3, point 7).

If an answer opens new questions and the total goes above 2, switch to the draft workflow: create the HTML draft, record the decisions made so far as `<spec-decision>` elements and put the new questions into Open questions.

### 1. Create the draft

1. Facts are gathered in step 0.
2. Copy `template.html` to `.agents/docs/specs/YYYY-MM-DD-short-name.html` and replace the example content. Keep the `<link>` and `<script>` tags unchanged.
3. Fill in `<spec-header status="draft">`, Context, Facts (each with its source) and Out of scope.
4. Write round 1 into Open questions (rules below).
5. Add a row to `.agents/docs/INDEX.md` with status `draft` and a link to the `.html` file.
6. Tell the user the file path and ask them to open it, answer, and paste the prompt from the Prompt section under the questions. End with the open command.

### 2. Process a round

The user pastes a prompt that starts with `/html-spec Round N answers for <file>`.

1. For every answered question add a `<spec-decision>` to the Decision log with round and `from="Qn"`. Number decisions `D1, D2, ...` continuously across rounds. The decision is the history, so keep everything the user saw and wrote:
   - the question as `<p class="q">`;
   - **all** `<spec-option>` elements of the question, unchanged (value, label, description, `recommended`), with `chosen` added to the picked ones. Add the `other` option only if it was picked;
   - the user's note as `<p class="note">`, word for word, in the language it was written in until the spec is finalized;
   - the rationale as `<p class="why">`, based on the option description and the note.

   A note never replaces the chosen option, it refines it: `A` with a note means "A, adjusted by the note". Apply both. If the note contradicts the chosen option or leaves it ambiguous, do not guess, ask a follow-up question in the next round.

   ```html
   <spec-decision did="D2" round="2" from="Q2">
     <p class="q">Keep offset pagination as a fallback?</p>
     <spec-option value="A" label="Yes, behind a query parameter" recommended>Safer rollout.</spec-option>
     <spec-option value="B" label="No, remove it in the same change" chosen>Less code, but no way back.</spec-option>
     <p class="note">Both clients deploy on the same day.</p>
     <p class="why">A fallback only adds code to delete later.</p>
   </spec-decision>
   ```
2. Remove the answered `<spec-question>` elements. Open questions only hold the current round, the history lives in the Decision log.
3. If an answer changes an earlier decision, add a new decision and link them. Never delete decisions.
   - The whole decision changes: set `superseded-by="Dn"` on the old one.
   - Only a part changes (e.g. one detail of a note): set `amended-by="Dn"` on the old one and `amends="Dm"` on the new one. The old decision stays active.
4. A question that ends without a decision still becomes a `<spec-decision>` with the next `Dn` number, its options without `chosen`, and `outcome`:
   - `deferred`: we come back to it later;
   - `dropped`: the question no longer makes sense;
   - `out-of-scope`: not part of this spec (also add it to Out of scope).

   Every `Qn` leaves a trace in the Decision log, nothing disappears.
5. Move new facts to Facts. Move things the user excluded to Out of scope.
6. If the answers open new questions, write the next round and end the answer with the open command. Otherwise finalize.

### 3. Finalize

When no open questions are left (the last round opened none, or the user pastes `/html-spec Finalize <file>`), the draft becomes the Markdown spec:

1. Find the decisions whose work happens outside this implementation (another team, a separate task, something that takes long) and that have no ticket yet. Ask the user for a ticket key or a link for each of them; when there is no such decision, do not ask. If the user asks, create the tickets (e.g. through Jira MCP). The spec is not a task tracker: it holds no tasks, owners or progress, only the reference to where the work is tracked. Out of scope items that are not decisions get no ticket.
2. Write `.agents/docs/specs/YYYY-MM-DD-short-name.md`, the same name as the draft, following the Markdown pattern below, with `status: decided`, `updated` set to today and the tickets from point 1 in the meta lines of their decisions. It holds everything the draft holds except Open questions and Prompt: the title and the summary, Context, Facts with their sources, Out of scope, every other section of the draft, and every decision with all its options, its note and its rationale.
3. The Markdown is in English. If the session was in another language, translate everything while writing: the title, the summary, the topics, the users' notes and the options that were not chosen. Keep the meaning, do not add sentences. The audience is engineers and agents.
4. Check the Markdown against the draft before removing anything: the title and the summary; every section and what it holds (every fact with its source, every Out of scope item, tables, code); the same number of decisions; and for every decision its question, all its options with their `recommended` marks, its note, its rationale and its marks (round, question, topic, outcome, ticket, links to other decisions).
5. Delete the draft HTML. The Markdown is now the spec.
6. In `INDEX.md` set the status to `decided`, keep the title in sync with the `#` heading and change the link, its text and its target, to the `.md` file.
7. Tell the user the path of the spec, in the language of the session, and give the implementation prompt in its own code block, to copy into a new session or this one:

   ```
   Implement the spec .agents/docs/specs/YYYY-MM-DD-short-name.md. Read the whole file first. Follow the decisions and respect Out of scope.
   ```

   The prompt does not repeat the decisions or the rules for after the implementation: the decisions are in the file, and the rules are in the note the init adds to `AGENTS.md` / `CLAUDE.md` and in step 4.

### 4. After implementation

Whoever implements the spec sets `status: implemented` and `updated` (today) in the front matter and the status in `INDEX.md` and, in the same turn, adds a decision for:

- every deviation from a decision: the new decision supersedes or amends the old one;
- every choice the implementation had to make that no decision covers (e.g. where a state file lives).

Bug fixes and refactorings get no decision. The implementer lists the added decisions in the answer.

A decision added after the implementation gets the next `Dn` number, has `After implementation · YYYY-MM-DD` (the day it was added) in its meta line and a `**Choice:**` line instead of options, because the user was not asked. It is written in the language of the spec:

```markdown
<a name="d3"></a>
### D3: What is the default page size?

After implementation · 2026-11-30

**Choice:** 50, the same as the offset endpoint used.

Why: No decision covered it; clients that send no size keep getting the same number of orders.
```

Link a new decision to the one it changes:

- The whole decision changes: strike the heading of the old one through (`### ~~D2: …~~`) and add `superseded by [D3](#d3)` to its meta line.
- Only a part changes: add `amended by [D3](#d3)` to the meta line of the old one and `amends [D2](#d2)` to the meta line of the new one. The old decision stays active.

Apart from these marks existing decisions are never edited or deleted.

After that the spec is left alone while the work goes on in the session: do not update it after every change. When a later change no longer matches the spec (it contradicts an active decision, or adds behaviour or a choice that no decision covers), end the answer with one sentence saying the spec needs an update. Change the spec only when the user asks (step 5).

### 5. Update after implementation

The user asks with `/html-spec Update <file>` or in their own words (e.g. "update the spec"). Without a file it is the spec implemented in this session.

The code as it is now is the reference: the spec is brought in line with it, never the other way round. Go through what changed in the session since the implementation:

1. Add a decision, in the form from step 4 with today's date, for every change that contradicts an active decision (link them as in step 4) and for every new behaviour or choice that no decision covers. Bug fixes and refactorings get no decision.
2. Decisions are never deleted, so a repeated update only adds new ones. A decision added after the implementation that no longer holds is superseded like any other.
3. If an Out of scope item was done after all, remove it from Out of scope and say in the new decision that it was out of scope at planning.
4. Set `updated` in the front matter to today. Leave the rest as it is: Context, Facts and the status, which stays `implemented`. Do not add sections, and do not record limits, things that were not checked or lessons for the future. There is no change log: the dated decisions are the history.
5. Write the changes to the file right away, without asking first. Then list in the answer what was added and give the path of the spec; the user sends corrections as a normal message. When nothing needs a decision, say so and leave the file unchanged.

### 6. Old HTML specs

A project may still hold finalized specs in HTML: `<spec-header>` has `status="decided"` or `status="implemented"`. They were written before specs moved to Markdown. Such a spec becomes Markdown:

- when it is about to change: at its implementation (step 4) or at an update (step 5). Convert it first, then make the change in the Markdown;
- when the user asks, for one spec or for all of them: `/html-spec Convert <file>`, `/html-spec Convert all`, or in their own words.

The init never converts them. To convert a spec:

1. Write the `.md` file with the same name, following the Markdown pattern below. `created` is the `date` of `<spec-header>`, `status` stays as it is and `format` is the current one. `updated` is today when the conversion is part of a change to the spec (step 4 or 5). When the spec is only converted, `updated` is the date of its latest decision added after the implementation, or `created` when it has none.
2. Turn every `<spec-decision>` into the Markdown form: `round` and `from`, or `after-implementation`, go to the meta line together with `topic`, `outcome`, `ticket`, `superseded-by`, `amended-by` and `amends`; the options with `chosen` become "Chosen" lines and the other options the collapsed block; `<p class="choice">` becomes the `**Choice:**` line, `<p class="note">` the note and `<p class="why">` the rationale.
3. Turn other markup into its Markdown form: tables, lists, code blocks, inline code, `<cite>` into `Source: …`, links to decisions (`<a href="#D4">`) into `[D4](#d4)`. Markup of project components (elements whose name does not start with `spec-`; older projects defined them in `assets/local-components.js`) becomes plain Markdown with the same content. Leave out the Prompt section and an empty Open questions section.
4. Change nothing else: not the content, the language, the decisions or the status.
5. Check the Markdown against the HTML as in Finalize (point 4), then delete the HTML.
6. Change the links to the old `.html` file, their text and their target, to the `.md` file: in `INDEX.md` and in the other specs that link to it. A link from this spec to another spec points to the file that spec has now.
7. Tell the user which specs were converted and give their paths.

## Markdown pattern

A finalized spec is one Markdown file. Example of a spec that was implemented and updated later:

````markdown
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
````

Front matter:

| Field | Value |
|-------|-------|
| `created` | The creation date, the same as in the file name. Never changes. |
| `updated` | The date of the last change of the spec. At finalization it is the day of the finalization. |
| `status` | `decided`, then `implemented`. A spec with open questions is a draft and has no Markdown. |
| `format` | The current spec format: the number in `<meta name="html-spec">` of `template.html` when the Markdown is written. The init uses it to migrate specs. Do not change it by hand. |

Document:

- `#` is the title, followed by the summary paragraph.
- The sections come in this order: Context, Facts, Out of scope, Decision log. Add other sections (diagrams, tables, code samples) where the content needs them, in plain Markdown: GFM tables, fenced code blocks, Mermaid for diagrams.
- Every fact ends with its source: `Source: …`. Facts may be grouped with `###`.
- A reference to a decision is a link: `[D4](#d4)`.
- No Prompt section and no change log.

Decision:

- An anchor line `<a name="dN"></a>` comes right before the heading, so `#dN` links to the decision.
- The heading is `### DN: <question>`. A superseded decision has the whole heading struck through: `### ~~D2: …~~`.
- The meta line is the first line under the heading: the parts that apply, in the order of this table, joined with ` · `:

  | Part | When |
  |------|------|
  | `Round N` and `from Qn` | A decision from a question round. `from Qn` only when it came from a question of a draft. |
  | `After implementation · YYYY-MM-DD` | Instead of the round, for a decision added after the implementation. |
  | `topic: <topic>` | The question had a topic. |
  | `outcome: deferred`, `dropped` or `out-of-scope` | The question ended without a decision. Such a decision is not active. |
  | `superseded by [Dn](#dn)` | A newer decision replaces this one. It is not active. |
  | `amended by [Dn](#dn)` | A newer decision changes a part of this one; several are separated with commas. It stays active. |
  | `amends [Dm](#dm)` | This decision changes a part of an older one. |
  | `ticket PROJ-1234` or `[ticket](https://…)` | The work is tracked outside this implementation. |

- Every chosen option is its own paragraph: `**Chosen: A, Label** (recommended). Description.` A chosen option that was not recommended is `**Chosen: B, Label.** Description.` Several chosen options are separated with an empty line.
- The user's note is a quote: `> Note: …`.
- The rationale is a paragraph that starts with `Why:`.
- The options that were not chosen are a collapsed list under the rationale, with the count in the summary. Keep the empty lines inside `<details>`, GitHub needs them to render the list. An item is `- **B, Label.** Description.`, or `- **A, Label** (recommended). Description.` when the option was recommended. Leave the block out when every option was chosen. The "Other" option is listed only when it was picked.
- A question without a decision has no "Chosen" line and all its options in a block with the summary `Options (N)`.
- A decision added after the implementation has a `**Choice:**` line instead of options.

## Questions

Follow the grilling method:

- Put as many questions as possible into one round: every question whose prerequisites are settled.
- If you can predict a branch, add the dependent question now with `show-if="Qn=B"` (or `Qn=B|C`). It appears only when that answer is picked. Only unpredictable follow-ups go to the next round.
- Every question has a recommended option, marked `recommended`, which is preselected. Put it first.
- 2-4 options per question. The label is short, the description gives the trade-off in one or two sentences.
- An "Other" option and a note field are added automatically. Use `no-other` only when other answers make no sense.
- Use `multiple` for non-exclusive choices.
- Ask about decisions only. Facts go to the Facts section with a source.
- When a spec covers several areas, give questions a `topic` (short label, e.g. `topic="Monorepo"`). The decision keeps the question's topic. It is shown as a pill.
- Number questions `Q1, Q2, ...` continuously across rounds, never reuse a number.

## INDEX.md

```markdown
# Docs index

## Specs

| Date | Title | Status | File |
|------|-------|--------|------|
| 2026-11-20 | Export orders to CSV | draft | [2026-11-20-orders-csv-export.html](specs/2026-11-20-orders-csv-export.html) |
| 2026-11-18 | Cursor pagination for orders API | decided | [2026-11-18-orders-cursor-pagination.md](specs/2026-11-18-orders-cursor-pagination.md) |
```

Newest first. Keep the title in sync with the title of the spec (`<h1>` of a draft, `#` of the Markdown) and the status in sync with the spec (`<spec-header>` of a draft, `status` in the front matter). A draft links to its `.html` file, a finalized spec to its `.md` file.

## The draft page: structure, not styling

A draft contains structure and content only. No `<style>` blocks, no `style=""` attributes, no inline scripts. Look and behaviour come from `assets/style.css` and `assets/global-components.js`, installed by the init.

The `assets/` folder sits next to the specs, so `.agents/docs/specs/` holds only specs. Both files are linked with relative paths, so a draft opens straight from the repo (`file://`) without a server or internet access. Never edit them in the project: they are owned by the plugin and replaced when the init is re-run.

Every draft declares the spec format it was written for with `<meta name="html-spec" content="N">` (already in `template.html`). Keep the number from the template, do not change it by hand. A Markdown spec declares the format in its front matter.

### Page skeleton

Open questions and Prompt come right after `<spec-header>`, so the user answers and copies the prompt without scrolling, and reads the rest only when needed.

Conventions inside the sections:

- Every fact ends with its source in `<cite>`: `<li>12 switches in 7 files. <cite>lines 6-34</cite></li>`. The style adds the "Source:" prefix, do not write it. Facts may be grouped with `<h3>`.
- References to decisions are explicit links: `<a href="#D6">D6</a>`. Decisions get their `id` automatically. Plain "D6" in text is not linked. Questions have no `id`, refer to them as plain text.

```html
<main>
  <spec-header date="YYYY-MM-DD" status="draft"> <h1>…</h1> <p>…</p> </spec-header>
  <section id="questions"> <h2>Open questions</h2> <spec-question>… </section>
  <section id="prompt"> <h2>Prompt</h2> <spec-prompt file="…"></spec-prompt> </section>
  <section id="context"> <h2>Context</h2> … </section>
  <section id="facts"> <h2>Facts</h2> <ul><li>… <cite>source</cite></li></ul> </section>
  <section id="out-of-scope"> <h2>Out of scope</h2> <ul>…</ul> </section>
  <section id="decisions"> <h2>Decision log</h2> <spec-decision>… </section>
</main>
```

Add other sections (diagrams, tables, code samples) when the content needs them, using plain HTML and the classes below.

### style.css

Tokens (CSS variables):

| Token | Value | Use |
|-------|-------|-----|
| `--ivory` | `#FAF9F5` | page background |
| `--white` | `#FFFFFF` | surfaces, inputs |
| `--gray-150` | `#F0EEE6` | subtle fill, inline code |
| `--gray-300` | `#D1CFC5` | borders |
| `--gray-500` | `#87867F` | muted text |
| `--gray-700` | `#3D3D3A` | body text |
| `--slate` | `#141413` | headings, code background, primary button |
| `--clay` | `#D97757` | accent: links, recommended, decided |
| `--oat` | `#E3DACC` | soft tags |
| `--olive` | `#788C5D` | positive: active decisions, implemented |
| `--serif` / `--sans` / `--mono` | system stacks | headings and quotes / body / code and labels |

Styled elements: `h1`-`h3` (serif), `p`, `ul`, `ol`, `code`, `pre` (dark code block), `blockquote` (clay rule), `table` / `th` / `td`, `hr`, `a`, `cite` (muted, "Source:" prefix), and `main` (760px column) with `main > section` spacing.

Classes:

| Class | Element | Use |
|-------|---------|-----|
| `.eyebrow` | any | small uppercase muted label |
| `.muted` | any | muted text |
| `.pill` | `span` | neutral rounded mono label |
| `.tag` | `span` | soft oat tag; `.tag.accent` clay, `.tag.positive` olive |
| `.btn` | `button` | secondary button; `.btn.primary` slate, `.btn.accent` clay |
| `.field` | `input`, `textarea` | form field |

### global-components.js

Light DOM custom elements, so `style.css` styles them directly. Answers are saved in `localStorage` under `html-spec:<path>`, so a page reload keeps them.

`<spec-header date="YYYY-MM-DD" status="draft">`
: Children: `<h1>` title and an optional `<p>` summary. Renders the date and a status tag. A draft always has `status="draft"`; `decided` and `implemented` appear only in old HTML specs (step 6).

`<spec-question qid="Q1" round="1" [multiple] [show-if="Q1=A|B"] [no-other] [topic="…"]>`
: Children: `<h3>` question, optional `<p>` context, then `<spec-option>` elements. Renders radios (checkboxes with `multiple`), an "Other" option and a note field. With `show-if` it is hidden until the referenced question has one of the listed values. Hidden questions are left out of the prompt.

`<spec-option value="A" label="Short label" [recommended]>Description</spec-option>`
: One option. `recommended` is preselected and tagged.

`<spec-decision did="D1" round="1" [from="Q1"] [topic="…"] [ticket="DARCH-123|https://…"] [superseded-by="D3"] [amended-by="D4"] [amends="D2"] [outcome="deferred|dropped|out-of-scope"]>`
: Children: `<p class="q">` question, every `<spec-option>` of the question with `chosen` on the picked ones, optional `<p class="note">` user's note, `<p class="why">` rationale. Renders the chosen options with a check mark and the alternatives muted below them. Gets `id="D1"` for links. With `superseded-by` it is struck through and links to the newer decision. `amended-by` / `amends` show linked pills and keep the decision active. With `outcome` it shows the outcome pill and is not an active decision. `ticket` holds one Jira key (shown as a tag) or one URL, e.g. another team's ticket or a Slack thread (shown as a link); set it only for decisions whose work is tracked outside this implementation. Old HTML specs also hold decisions with `after-implementation="YYYY-MM-DD"` instead of `round` and `from`, and `<p class="choice">` instead of options.

`<spec-prompt file=".agents/docs/specs/….html">`
: Textarea with Copy and Reset answers buttons. The text is generated from the page:
  - open questions present: `/html-spec Round N answers for <file>` and one `Qn: A — Label` line per visible question (several picks joined with `; `, "Other" as plain `other`), with notes;
  - no questions, status `draft`: `/html-spec Finalize <file>`;
  - status `decided` or `implemented` (old HTML specs only): implementation prompt with the active decisions and a "Not decided" block, which sends the implementer to step 4.
