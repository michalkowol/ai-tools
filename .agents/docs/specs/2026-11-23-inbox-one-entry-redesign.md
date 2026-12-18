---
created: 2026-11-23
updated: 2026-11-23
status: implemented
format: 2
---

# Inbox: one entry at a time, built from Web Components

A new Inbox processing page in `daily-workflow`: one entry at a time, the AI proposal accepted by default, an entry can be split into several cards, Gmail-like shortcuts. The page is built from custom elements in the style of the `html-spec` plugin.

## Context

The first version of the Inbox processing page ([previous spec](2026-11-22-inbox-capture-and-processing.md), D11, D18) is one long form with all cards at once. With 27 entries it is too slow. The user designed a prototype with the agent: one entry at a time, the AI proposal accepted by default, only what is wrong gets corrected, and an entry can become several cards. This spec brings the prototype into the plugin and settles how to build the page from Web Components so that a review of the page is about content, not formatting.

The behaviour, look, shortcuts, proposal rules and apply rules are already decided in the brief (`plan/PROMPT.md`, summarized in Facts). Implement them as written there, except where a decision below says otherwise.

## Facts

### Brief and prototype

- The brief decides: accept-by-default flow, a summary with the apply prompt at the end, and an entry stays in the Inbox only when all its cards are Keep. Source: `plan/PROMPT.md` §1
- An entry can hold several cards: the first updates the original page, the others are created; the AI proposes a split itself; `+ Add card`, `×`, tags `added by you` and `edited by you`. Source: `plan/PROMPT.md` §2-3
- Fields are pill dropdowns in the order status, type, estimate, priority, reminder, due; the set of fields depends on the status; the project is only a read-only pill, changed through the note. Source: `plan/PROMPT.md` §4
- One note for AI per entry, low-key; shortcuts `j/k ←/→ e # + n z ? Esc`, a toast with Undo, state in `localStorage`. Source: `plan/PROMPT.md` §5-6
- Claude style, English UI labels, a colour-only progress bar, animation only when the entry changes. Source: `plan/PROMPT.md` §7
- The proposal always has an action title (\~60 characters, PR reference in parentheses), the title language follows the entry (hand-added Polish entries stay Polish), and a split when the entry holds several independent actions. Source: `plan/PROMPT.md` §8, user memory
- Apply: one line per entry with at least one non-Keep card, `{"id","cards":[…],"note"}` for a split; when the title changes, append `Original title: …` to the body; existing body content always stays, only append. Source: `plan/PROMPT.md` §9, user memory
- The prototype: 3 hard-coded entries, one HTML file with inline CSS and JS, no Notion. Source: `plan/prototype-one-card.html`
- The prototype and the brief's examples contain real organisation, repo, people, ticket and project names. `plan/` is not in git. Source: `git status`, `plan/prototype-one-card.html`

### Plugin

- The current page: `scripts/wl/inbox.py` renders a form with all cards, CSS and JS as Python strings, and a card schema with one `proposal`. Source: `scripts/wl/inbox.py`
- A file in the old format with 27 entries exists. Source: `~/.ai/worklog/inbox/2026-11-22-1535.json`
- `~/.ai/worklog` is a volume with the same path on the host; the page is opened on the host with `open`. The plugin directory (`~/.claude/plugins/cache/…`) is not described as mounted. Source: `skills/worklog/SKILL.md`, README
- The container has `node` v26; the repo has no npm dependencies. Source: `node --version`
- An earlier decision for this plugin: examples in code, skills and tests are fictional and neutral. Source: `2026-11-22-daily-workflow-plugin-cleanup.md` D3

### html-spec

- The components are light DOM custom elements without Shadow DOM, styled by one `style.css`; spec content is declarative markup (`<spec-question>`, `<spec-option>`), state in `localStorage`. Source: `plugins/html-spec/skills/init/assets/global-components.js` header
- The assets live in the plugin and are copied next to the pages, which link them with relative paths and declare their format with `<meta name="html-spec">`; loaded with `<script defer>`, not as a module. Source: `plugins/html-spec/skills/init/SKILL.md`, `template.html`
- Chrome blocks ES modules from `file://` (CORS); a plain `<script defer src>` works. Source: browser behaviour

## Out of scope

- Capture: the sources and capture-time titles stay (`plan/PROMPT.md` §8).
- The briefing plan page (`plan.py`).
- Dark mode.
- Reading the old page JSON format ([D7](#d7)).

## Decision log

<a name="d1"></a>
### D1: In what form does the per-run HTML carry the content?

Round 1 · from Q1 · topic: Components

**Chosen: A, Declarative markup like html-spec** (recommended). E.g. `<inbox-entry entry-id age waiting><inbox-card outcome="next" estimate="1 x 🍅" …>Title</inbox-card></inbox-entry>`. Reviewing the per-run HTML means reading content; the renderer escapes every value with `html.escape`. The JSON file in `inbox/` stays the source of truth for apply.

Why: The same pattern as html-spec: the generated page reads as content. This replaces the brief's §10 point "page JSON in a `<script type="application/json">`"; the other §10 guarantees (escaping, http(s) links only, ordering in the renderer) stay.

<details>
<summary>Not chosen (2)</summary>

- **B, JSON in a script + empty tags.** As in the brief. One data path, but reviewing the per-run HTML means reviewing JSON, not the page.
- **C, Markup + the same JSON in a script.** The components read the markup, the JSON is only for the prompt. Two sources of the same content on the page.

</details>

<a name="d2"></a>
### D2: How does the page get its CSS and components?

Round 1 · from Q2 · topic: Components

**Chosen: A, Copy to inbox/assets/ on every render** (recommended). `render-inbox` overwrites `~/.ai/worklog/inbox/assets/inbox.css` and `inbox-components.js` with the plugin's version, and the page links them relatively (like `.agents/docs/specs/assets/`). The per-run HTML stays small; old pages also get the new components, so the page declares its format version in a `<meta>`.

Why: The only option that keeps the per-run HTML small and works from `file://` on the host.

<details>
<summary>Not chosen (2)</summary>

- **B, Inlined into every HTML.** A self-contained file frozen at its version, but large, and the review mixes formatting with content.
- **C, Link straight into the plugin directory.** No copying, but the plugin path exists only in the container; on the host the page does not load.

</details>

<a name="d3"></a>
### D3: Light DOM or Shadow DOM?

Round 1 · from Q3 · topic: Components

**Chosen: A, Light DOM + one inbox.css** (recommended). Like `html-spec`: the components render plain markup with classes, the whole look is in one CSS file, easy to review and to test in a browser.

Why: Consistent with html-spec, and one stylesheet keeps the look reviewable in one place.

<details>
<summary>Not chosen (1)</summary>

- **B, Shadow DOM, styles inside the components.** Full isolation ("own styles" in the brief), but the CSS is spread over JS classes and tokens have to be passed as custom properties.

</details>

<a name="d4"></a>
### D4: How to test the page logic?

Round 1 · from Q4 · topic: Tests

**Chosen: A, Pure logic in a separate file + node --test** (recommended). The apply line, fields per status, date options and the Keep rule in a file without DOM, exposed on `globalThis`. A `node --test` test loads it through `vm`; the Python unittest runs it and skips when `node` is missing. Plus renderer tests in Python.

Why: The apply line is the contract with the skill and must be tested; node is already in the container and needs no dependencies.

<details>
<summary>Not chosen (2)</summary>

- **B, Python only + manual browser test.** No new tool, but the apply-line format (generated in JS) has no automated test.
- **C, Playwright in the tests.** Tests real keys and DOM, but a heavy dependency the repo does not have.

</details>

<a name="d5"></a>
### D5: What does Keep on the first card of a split entry mean?

Round 1 · from Q5 · topic: Apply

**Chosen: A, The first card is always the original** (recommended). Card 1 = Keep: the original stays in the Inbox, the other cards are created as new. The apply line keeps the position (`{"outcome":"keep"}` in place 1).

Why: What the user sees as card 1 is what happens to the original page.

<details>
<summary>Not chosen (1)</summary>

- **B, The first non-Keep card takes over the original.** Like the prototype. A simpler line, but the original's title and status are changed by a card other than the one shown first.

</details>

<a name="d6"></a>
### D6: Agenda without a chosen person?

Round 1 · from Q6 · topic: Apply

**Chosen: A, Empty option “choose person”** (recommended). Without a choice the card is incomplete: the summary marks it, and apply skips that card and reports it.

Why: A silent default puts topics on the wrong person's card.

<details>
<summary>Not chosen (1)</summary>

- **B, First person in the list (like the prototype).** Always complete, but easy to add the topic to the wrong person.

</details>

<a name="d7"></a>
### D7: Does the renderer read the old JSON format (one `proposal`)?

Round 1 · from Q7 · topic: Compatibility

**Chosen: B, No, only the new schema.** Less code; the old file has to be generated again with `process`.

Why: Less code; the old file is regenerated with `process`.

<details>
<summary>Not chosen (1)</summary>

- **A, Yes, proposal = one card** (recommended). A few lines of code; the existing file with 27 entries in `~/.ai/worklog/inbox/` opens in the new view.

</details>

<a name="d8"></a>
### D8: What about the plan/ directory (brief and prototype)?

Round 1 · from Q8 · topic: Privacy

**Chosen: A, Do not commit, delete after implementation** (recommended). The spec describes the behaviour without private data; examples in `processing.md` and the tests are fictional (Alice, `org/shop#412`, `PROJ-1234`).

Why: The repo is public, and the brief's examples (§8, §5) name real people, repos, tickets and a project.

<details>
<summary>Not chosen (2)</summary>

- **B, Commit an anonymized prototype.** The prototype stays as a reference in the repo, but it has to be cleaned and maintained next to the real page.
- **C, Keep it locally, add to .gitignore.** Nothing is lost, but an ignored directory for private files in a public repo.

</details>

<a name="d9"></a>
### D9: Where do the style tokens (colours, fonts) come from?

Round 1 · from Q9 · topic: Components

**Chosen: A, Own copy in inbox.css** (recommended). The same values as in `html-spec`, copied. The plan page (`plan.py`) stays unchanged.

Why: Keeps the change inside the inbox page.

<details>
<summary>Not chosen (1)</summary>

- **B, A shared token file for the plan and the inbox.** One source of colours in the plugin, but it needs a rework of the plan page, which is not part of this change.

</details>
