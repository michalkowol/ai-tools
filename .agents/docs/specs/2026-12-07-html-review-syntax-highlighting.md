---
created: 2026-12-07
updated: 2026-12-07
status: implemented
format: 2
---

# html-review: syntax highlighting in the diff

The code in the html-review diff gets syntax colours (keywords, strings, comments, numbers) on top of the current colours of added and removed lines.

## Context

Today the html-review diff is coloured only by background: added and removed lines and the changed words within a line. The code itself is uniformly black, so it is hard to tell a comment, a string and code apart at a glance. The user wants the page coloured like in an editor.

In the spec [2026-12-04-html-code-review D7](2026-12-04-html-code-review.md#d7) syntax highlighting through highlight.js was rejected in favour of a simpler solution. This spec comes back to that question.

## Facts

- The diff colours are backgrounds only: `--add-bg`, `--del-bg`, `--add-word`, `--del-word`; the code text has the colour `--slate`. Source: `plugins/html-review/assets/review.css` lines 21-25, 131-141
- `codeCell` builds the cell from `cell.s` (the whole line) or from `cell.w` (segments `[text, changed]`), only through `textContent`. Syntax colours have to be laid over the changed-word segments. Source: `plugins/html-review/assets/review.js` lines 165-171
- The page builds the DOM only through `textContent`, so nothing from git, GitHub or the LLM is read as markup. Source: `plugins/html-review/assets/review.js` lines 5-7
- Python computes the word segments (`word_diff`, tokens `\w+|\s+|[^\w\s]`), and `render` copies `review.css` and `review.js` into the `assets/` of every review. Source: `plugins/html-review/scripts/html_review.py` lines 148-166, 474-476
- Earlier the colours were chosen without external libraries, working from `file://`; the highlight.js variant was estimated at about 100 KB of assets. Source: `.agents/docs/specs/2026-12-04-html-code-review.md` D7
- The highlight.js 11 "common" build includes, among others, Kotlin, Java, Python, JavaScript, TypeScript, Bash, JSON, YAML, XML, CSS, Markdown, SQL, Go, Rust and INI. Source: highlight.js, `SUPPORTED_LANGUAGES.md` and the common build
- Pygments is not installed in the environment. Source: `python3 -c 'import pygments'`: ModuleNotFoundError
- Every plugin change bumps the version in `plugin.json` (now 0.1.2). Source: `plugins/html-review/.claude-plugin/plugin.json`, `git log`

## Out of scope

- A dark theme for the page.
- Colouring code in notes, comments and in the "since you viewed" block.

## Decision log

<a name="d1"></a>
### D1: What should do the syntax highlighting?

Round 1 · from Q1 · topic: Engine

**Chosen: Other.**

> Note: highlight.js, but from a CDN

Why: highlight.js gives accurate colours for many languages, and loading it from a CDN adds no assets to the plugin or to every review. The page no longer has full colours offline; [D10](#d10) settles the behaviour without the CDN.

<details>
<summary>Not chosen (3)</summary>

- **A, A small own tokenizer in review.js** (recommended). About 150-250 lines: keywords, strings, comments, numbers, annotations, picked by file extension. No dependencies and no large assets; less accurate for exotic syntax.
- **B, A copy of highlight.js in assets.** Accurate colouring of dozens of languages. About 100-120 KB copied into every review, third-party code to update and a licence to include.
- **C, Pygments in html_review.py.** Colours computed in Python at `start` and saved in the JSON. Very accurate, but Pygments is not in the stdlib and is not installed; the plugin would get a dependency.

</details>

<a name="d2"></a>
### D2: Which languages to support from the start?

Round 1 · from Q2 · topic: Engine · outcome: dropped

Why: The question was about the own tokenizer, rejected in [D1](#d1). The highlight.js language set is chosen in [D7](#d7).

<details>
<summary>Options (7)</summary>

- **A, Kotlin, Java** (recommended).
- **B, Python** (recommended).
- **C, JavaScript, TypeScript** (recommended).
- **D, Shell, JSON, YAML, TOML** (recommended).
- **E, HTML, XML, CSS** (recommended).
- **F, Markdown.** Headings, code in backticks, links. Many .md files in the repo, but little to colour.
- **G, SQL, Go, Rust.**

</details>

<a name="d3"></a>
### D3: What about constructs spanning several lines (block comment, docstring, triple-quoted string)?

Round 1 · from Q3 · topic: Engine

**Chosen: Other.**

> Note: handled by highlight.js

Why: highlight.js tracks the state itself when it gets several lines at once. So each side of a hunk (the old lines, the new lines) is highlighted as one block and only then split into lines. A hunk starting in the middle of a comment may still be coloured wrongly.

<details>
<summary>Not chosen (2)</summary>

- **A, State carried between the lines of one side of a hunk** (recommended). A comment opened on one line colours the next lines of the same side (old, new). When a hunk starts in the middle of a comment, the colours are wrong until it ends.
- **B, Each line separately.** The simplest, but the middle of a block comment looks like code.

</details>

<a name="d4"></a>
### D4: Which syntax colours?

Round 1 · from Q4 · topic: Look

**Chosen: A, Muted, from the html-spec palette** (recommended). Dark shades of clay, olive, slate and grays; comments gray in italics. Fits the rest of the page and does not clash with the green and red line backgrounds.

Why: Recommended option accepted. The colours of the `hljs-*` classes live in `review.css`, with no CSS theme from the CDN.

<details>
<summary>Not chosen (1)</summary>

- **B, Classic, like GitHub light.** Familiar colours, but stronger and less consistent with the html-spec look.

</details>

<a name="d5"></a>
### D5: Can the syntax colours be turned off?

Round 1 · from Q5 · topic: Look

**Chosen: A, Always on** (recommended). Less code and one thing less in the header.

Why: Recommended option accepted.

<details>
<summary>Not chosen (1)</summary>

- **B, A switch in the header, remembered.** Like the side by side / unified switch, saved in localStorage.

</details>

<a name="d6"></a>
### D6: Where from and in which version to load highlight.js?

Round 2 · from Q6 · topic: Engine

**Chosen: A, jsDelivr, a pinned 11.x version with integrity (SRI)** (recommended). A script from a CDN has access to the whole page with the review data; the SRI hash blocks a tampered file. An update is a change of the number and the hash.

Why: Recommended option accepted: the SRI hash is the only guard against a changed file on the CDN, which would see all review data.

<details>
<summary>Not chosen (2)</summary>

- **B, cdnjs, a pinned version with integrity.** The same as A, a different provider.
- **C, The latest version, not pinned.** Always up to date, but no SRI and the risk that a new version changes the look or the API.

</details>

<a name="d7"></a>
### D7: Which language set?

Round 2 · from Q7 · topic: Engine

**Chosen: A, The "common" build** (recommended). One file, about 40 languages: Kotlin, Java, Python, JS/TS, Bash, JSON, YAML, XML/HTML, CSS, Markdown, SQL, Go, Rust, INI (also TOML).

> Note: Kotlin, TS, Java, Bash, XML and JSON are a must

Why: The common build contains all the required languages in one file. The extension map ([D8](#d8)) has to cover at least these six.

<details>
<summary>Not chosen (1)</summary>

- **B, Common plus languages loaded on demand.** E.g. Dockerfile, Groovy, HCL loaded when the diff has such a file. More code and more files from the CDN.

</details>

<a name="d8"></a>
### D8: How to pick the language of a file?

Round 2 · from Q8 · topic: Engine

**Chosen: A, By extension, unknown ones without colours** (recommended). A map of extensions and names (e.g. `.kt`, `.kts`, `Makefile`) to highlight.js languages. Predictable.

Why: Recommended option accepted.

<details>
<summary>Not chosen (1)</summary>

- **B, By extension, unknown ones by auto-detection.** More files with colours, but auto-detection on a short piece of a hunk often guesses wrong.

</details>

<a name="d9"></a>
### D9: How to put the highlight.js output into a page that today uses only `textContent`?

Round 2 · from Q9 · topic: Security · amended by [D14](#d14)

**Chosen: A, Parse into an inert template and copy only text and span.hljs-\*** (recommended). The "nothing from the data is markup" rule stays: any other element or attribute is skipped. The same step splits the text into the word segments.

Why: Recommended option accepted.

<details>
<summary>Not chosen (1)</summary>

- **B, innerHTML from the highlight.js output.** Less code; highlight.js escapes the text, but the page starts trusting a third-party library from a CDN with markup.

</details>

<a name="d10"></a>
### D10: What if the CDN is unavailable (offline, blocked)?

Round 2 · from Q10 · topic: Engine

**Chosen: B, The diff without syntax colours and a small notice in the header.** It is visible why the colours are missing, at the cost of one element in the header.

Why: The user prefers to see why the colours are missing over a silent fallback.

<details>
<summary>Not chosen (1)</summary>

- **A, The diff without syntax colours, no message** (recommended). The page works as today; the line and word background colours stay.

</details>

<a name="d11"></a>
### D11: Which exact highlight.js file and how is it loaded?

After implementation · 2026-12-07 · topic: Engine

**Choice:** 11.12.0, `https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.12.0/build/highlight.min.js` with a `sha384` integrity, `crossorigin="anonymous"` and `referrerpolicy="no-referrer"`, as a static `<script defer>` before `review.js`. The URL and the hash are `HLJS_URL` and `HLJS_SRI` in `html_review.py`.

Why: 11.12.0 is the newest 11.x on jsDelivr, and the cdn-release build is the "common" build. Two deferred scripts run in order, so `review.js` sees `window.hljs` without extra loading code; a CDN that is slow to answer delays the page until it fails.

<a name="d12"></a>
### D12: Which extensions map to which languages?

After implementation · 2026-12-07 · topic: Engine

**Choice:** `LANG_BY_EXT` in `review.js`: the six required languages (`.kt`/`.kts`, `.ts`/`.tsx`/`.mts`/`.cts`, `.java`, `.sh`/`.bash`/`.zsh`, `.xml`/`.html`/`.svg`/`.xsd`/`.plist`, `.json`/`.jsonc`) plus the other common-build languages; `.toml` and `.cfg` use `ini`, `Makefile` is matched by name. A language that `hljs.getLanguage` does not know gives no colours.

Why: No decision listed the extensions; the map covers the languages of the common build at no extra cost.

<a name="d13"></a>
### D13: What if the highlighted block does not split back into the original lines?

After implementation · 2026-12-07 · topic: Engine

**Choice:** A line whose highlighted text differs from the diff line, or a hunk side whose line count differs or where highlight.js throws, is shown without syntax colours; the word highlights stay.

Why: The diff text must never change because of the colouring.

<a name="d14"></a>
### D14: What happens to elements other than `span.hljs-*` in the parsed output?

After implementation · 2026-12-07 · topic: Security · amends [D9](#d9)

**Choice:** The element and its attributes are dropped, its text is kept. On a span only classes `hljs-*` and scope suffixes like `function_` are kept; a nested span takes its own class, otherwise the class of its parent.

Why: Dropping the text as well would remove code from the diff; keeping the text still turns nothing into markup.

<a name="d15"></a>
### D15: Where and how does the page say the colours are missing?

After implementation · 2026-12-07 · topic: Engine

**Choice:** In the header eyebrow, after the version: "no syntax colours: highlight.js did not load from the CDN", in clay.

Why: The eyebrow already holds the review status line, so the notice adds no new row.
