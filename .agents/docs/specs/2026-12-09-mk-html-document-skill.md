---
created: 2026-12-09
updated: 2026-12-09
status: implemented
format: 2
---

# mk: a skill that writes an HTML document in the michalkowol/html style

A new skill in the `mk` plugin that turns content (a conversation, notes, a file) into one HTML file in the style of the references in the `michalkowol/html` repo.

## Context

The `michalkowol/html` repo holds single-file style references: a palette, typography and a few small primitives. They are references, not layout templates: the tokens and primitives are lifted, the page structure is built for the content. There is no skill that turns any content into an HTML document in this style without copying the CSS by hand.

## Facts

### The michalkowol/html repo

- Three files: `index-claude-style.html` (ivory, clay, olive, serif headings), `index-bear-style.html` (paper, Inter and JetBrains Mono, red and coral accents), `index-simple.html` (Bootstrap 4.1 from a CDN). Source: `README.md` in michalkowol/html
- README: "Lift the tokens and primitives into your own pages — don't copy the layout." The comment in the files: no required structure, compose the page for the content. Source: `README.md`, comment in `index-claude-style.html`
- Claude style: tokens `--ivory`, `--slate`, `--clay`, `--oat`, `--olive`, `--gray-150/300/500/700`, `--white`, stacks `--serif/--sans/--mono`; primitives `.eyebrow`, `blockquote`, `.code-block` (with `.kw .str .cm .fn`), `.pill`, `.tag`, `button.btn` (`.primary`, `.accent`), `input.field`, `table.spec`; a 760px column. Source: `index-claude-style.html`
- Bear style: body 14px/1.6, links `#de4c4f`, coral list bullets, `mark`, `u` as a red underline, `.hashtag`, `.code-inline`, `.code-multiline`, `.note-wrapper` 60em. Source: `index-bear-style.html`
- Claude style and Bear style have no external dependencies (system fonts or fonts by name); `index-simple.html` loads Bootstrap, jQuery and Popper from CDNs. Source: heads of the three files

### The ai-tools repo

- The `mk` plugin is at version 4.1.0, skills in `plugins/mk/skills/<name>/SKILL.md`, commands in `plugins/mk/commands/`. Source: `plugins/mk/.claude-plugin/plugin.json`, `ls plugins/mk`
- Every plugin change needs a `version` bump. Source: `README.md`
- The same Claude style palette is already in `.agents/docs/specs/assets/style.css` (html-spec) and in daily-workflow's `plan.css`. Source: token table in the html-spec skill, `plugins/daily-workflow/scripts/wl/assets/plan.css`
- The skills that generate pages (html-spec, morning, html-review) end the answer with an `open …` command in its own code block. Source: `skills/morning/SKILL.md`, the html-spec skill
- The repo is public: no real data in files. Source: `AGENTS.md`

## Out of scope

- Changes to the `michalkowol/html` repo.
- The html-spec components and workflow (questions, decisions, prompt).
- Export to PDF and publishing the document anywhere.

## Decision log

<a name="d1"></a>
### D1: What is the skill called?

Round 1 · from Q1 · topic: Skill

**Chosen: A, html-doc** (recommended). Short, says what it produces: `/mk:html-doc`.

Why: A short name that says what it produces.

<details>
<summary>Not chosen (2)</summary>

- **B, html-page.** Broader, also suggests interactive pages.
- **C, styled-html.** Stresses the style more than the document.

</details>

<a name="d2"></a>
### D2: Which styles from the repo does the skill support?

Round 1 · from Q2 · topic: Style

**Chosen: C, All three.** Also `index-simple.html` (Bootstrap from a CDN), which does not work without internet.

Why: The skill covers every style in the repo, including the Bootstrap one that needs internet.

<details>
<summary>Not chosen (2)</summary>

- **A, Claude style only** (recommended). One style (ivory, clay, olive, serif), the same as in html-spec and the daily-workflow pages. The simplest skill.
- **B, Claude and Bear, selectable.** A `bear` argument switches to the note style (Inter, red accent). Two sets of rules in the skill.

</details>

<a name="d3"></a>
### D3: Which style is the default?

Round 1 · from Q3 · topic: Style

**Chosen: A, Claude style** (recommended). Consistent with the other tools in the repo.

Why: Without a named style the document is in Claude style, consistent with the other tools in the repo.

<details>
<summary>Not chosen (1)</summary>

- **B, Bear style.** More note-like, lighter.

</details>

<a name="d4"></a>
### D4: Where does the skill get the style from?

Round 1 · from Q4 · topic: Style

**Chosen: A, A copy of the reference files in the skill** (recommended). The files from `michalkowol/html` sit in the skill directory. Works offline, the version is pinned; a change in the html repo needs a manual copy and a version bump.

Why: Works offline with a pinned version; a change in the html repo is a manual copy and a version bump.

<details>
<summary>Not chosen (2)</summary>

- **B, Fetched from GitHub on every use.** Always the current style, but needs the network and `gh`/`curl` on every call.
- **C, Tokens and rules written into SKILL.md.** No files, but the token table and the primitives duplicate the reference and drift easily.

</details>

<a name="d5"></a>
### D5: What does the output file look like?

Round 1 · from Q5 · topic: Document

**Chosen: A, One self-contained file, CSS in \<style>** (recommended). Opens anywhere (file://, email, attachment), no dependencies. The CSS repeats in every document.

Why: The file opens anywhere without other files next to it.

<details>
<summary>Not chosen (1)</summary>

- **B, HTML plus a shared style.css next to it.** Less repetition, but the file breaks without the CSS next to it.

</details>

<a name="d6"></a>
### D6: Where does the skill save the document when the user gives no path?

Round 1 · from Q6 · topic: Document

**Chosen: B, The current directory.** The document sits with the project, but is easy to commit.

Why: The document sits with the project it is made in; the risk of committing it is accepted.

<details>
<summary>Not chosen (2)</summary>

- **A, \~/.ai/docs/YYYY-MM-DD-slug.html** (recommended). Outside the repo, so nothing lands in a commit by accident (a repo may be public). One place for all documents.
- **C, Always ask.** Nothing lands in the wrong place, but one more question on every use.

</details>

<a name="d7"></a>
### D7: What is the document made from?

Round 1 · from Q7 · topic: Document

**Chosen: A, Any content** (recommended). The argument, pasted text, a file (md, txt) or the current conversation: a note, a summary, a report, an explanation. The skill picks the structure for the content.

Why: The skill picks the structure for the content: a note, a summary, a report, an explanation.

<details>
<summary>Not chosen (1)</summary>

- **B, File conversion only.** Markdown or text to HTML 1:1, without reworking the content.

</details>

<a name="d8"></a>
### D8: May the document contain JavaScript?

Round 1 · from Q8 · topic: Document

**Chosen: B, Yes, when the content needs it.** E.g. a copy button on code, tabs, collapsible sections. More code to look after.

> Note: Then use Alpine.js from a CDN.

Why: Interaction only where the content needs it, and always through Alpine.js from a CDN instead of custom JS.

<details>
<summary>Not chosen (1)</summary>

- **A, No, static HTML and CSS only** (recommended). Simple, safe to send, prints well.

</details>

<a name="d9"></a>
### D9: What language is the document in?

Round 1 · from Q9 · topic: Document

**Chosen: A, The language of the request or the content** (recommended). A Polish note gives a Polish document, an English one an English document.

Why: The document speaks the language the content was written in.

<details>
<summary>Not chosen (1)</summary>

- **B, Always English.** Consistent with the rest of the repo, but Polish notes have to be translated.

</details>

<a name="d10"></a>
### D10: What does the skill do after saving the file?

Round 1 · from Q10 · topic: Document

**Chosen: A, Prints the open command in a code block** (recommended). As html-spec and daily-workflow do: the session runs in a container, the user opens the file on the host.

Why: The session runs in a container and the file opens on the host, as in html-spec and daily-workflow.

<details>
<summary>Not chosen (1)</summary>

- **B, Tries to open the file itself.** Handy locally, does not work in a container.

</details>

<a name="d11"></a>
### D11: How does the user pick the style?

Round 2 · from Q11 · topic: Style

**Chosen: A, A word in the argument** (recommended). `/mk:html-doc bear …`, `/mk:html-doc simple …` or the name in a plain sentence ("in bear style"). Without one, Claude style ([D3](#d3)).

Why: The style is predictable: named by the user, otherwise Claude style.

<details>
<summary>Not chosen (1)</summary>

- **B, The skill picks the style for the content.** E.g. a note in Bear, a report in Claude. Less typing, but the result is harder to predict.

</details>

<a name="d12"></a>
### D12: Which Bootstrap does the simple style use?

Round 2 · from Q12 · topic: Style

**Chosen: B, Bootstrap 5 without jQuery.** The current version, fewer scripts, but differs from the reference.

Why: The current Bootstrap without jQuery and Popper as separate scripts; the copy of `index-simple.html` in the skill differs from the reference only in the Bootstrap tags ([D4](#d4)).

<details>
<summary>Not chosen (1)</summary>

- **A, The one from the reference, 4.1.0** (recommended). The document looks like the reference; the copy in the skill stays 1:1.

</details>

<a name="d13"></a>
### D13: How does the document load Alpine.js?

Round 2 · from Q13 · topic: Document

**Chosen: B, A pinned version with SRI.** An exact version and `integrity`: safe against a change on the CDN, but the version has to be bumped by hand.

Why: A CDN change cannot alter a document that was already written; the version is bumped by hand together with the skill.

<details>
<summary>Not chosen (1)</summary>

- **A, The official alpinejs@3.x.x snippet** (recommended). A `<script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js">` tag. Always the latest 3.x, nothing to maintain.

</details>

<a name="d14"></a>
### D14: What is the file called in the current directory, and what if it exists?

After implementation · 2026-12-09 · topic: Document

**Choice:** `<slug>.html`, with a short kebab-case English slug. If the file exists and was not written in this session, the skill asks before overwriting it.

Why: [D6](#d6) set the directory, not the name; asking keeps the skill from overwriting the user's own file.

<a name="d15"></a>
### D15: Which CDN and versions are pinned?

After implementation · 2026-12-09 · topic: Style

**Choice:** jsDelivr with SRI: Bootstrap 5.3.9 (`bootstrap.min.css` and `bootstrap.bundle.min.js`, which includes Popper) and Alpine.js 3.17.6. In `simple` the Bootstrap bundle is included only when a Bootstrap component needs it.

Why: The latest releases at implementation time, from one CDN; the hashes were computed from the served files and checked in a browser ([D12](#d12), [D13](#d13)).

<a name="d16"></a>
### D16: How are the reference copies stored and used?

After implementation · 2026-12-09 · topic: Style

**Choice:** `plugins/mk/skills/html-doc/references/claude-style.html`, `bear-style.html` and `simple-style.html`. The skill reads the chosen one, lifts the `:root` tokens and the rules of the primitives the document uses, and leaves out the palette swatches and demo sections. Text from files, pastes or tools is escaped and never copied as markup or scripts.

Why: The references are style guides, not templates (Facts); escaping keeps gathered content from injecting markup or scripts into the document.
