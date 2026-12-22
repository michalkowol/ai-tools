---
created: 2026-12-22
updated: 2026-12-22
status: implemented
format: 2
---

# risk-review: diagrams in Design, no Risk map, the AI comment on hover, Viewed for every file

Five changes to the review page: the Risk map goes away, text in `` `backticks` `` looks like code, Design gets Mermaid diagrams, the AI comment shows when the pointer is on (i), and single Skim and Skip files can be marked Viewed.

## Context

The Risk map repeats what the file heads and the side panel show, so it is not needed. AI texts often hold names in backticks, and the page shows them literally. Design is text only, from which the data flow and the dependencies are hard to read. The AI comment at (i) needs a click. A Skim or Skip file cannot be marked on its own, only the whole level at once.

Settled in the request: the Risk map is removed; hovering (i) opens the popover and a click still works; (i) is not highlighted on hover. The browser tooltip of (i) goes away too, so that there are not two bubbles.

The spec changes earlier decisions:

- D13 in [2026-12-10-risk-based-code-review](2026-12-10-risk-based-code-review.md#d13): Viewed only for Read files.
- D2 and D17 in [2026-12-21-risk-review-line-risk-heat](2026-12-21-risk-review-line-risk-heat.md#d2): the popover after a click on (i).
- The decisions about the look of the Risk map and about the split proposal in the specs of 2026-12-10, 2026-12-11 and 2026-12-15.

## Facts

### Risk map

- The box holds a line about the rules, an error of the rules file, the warning with the split proposal and a table of files with group, level and reason. Source: `plugins/risk-review/assets/review.js`, `riskBox`, `splitBox`
- The head of every file in the diff already has the level, the reason and its source. Source: `review.js`, `fileSection`
- A link in the side panel and "Edit the note" at the comment with the split proposal lead to the Risk map. Source: `review.js`, `sideList`, `myNote`
- The name "risk map" is also in the descriptions of the plugin, the skill and the marketplace and in both READMEs. Source: `plugin.json`, `SKILL.md`, `marketplace.json`, `README.md`

### Text and Design

- The page puts in every text through `textContent`, so backticks show literally. A style for `code` already exists. Source: `review.js`, `el`; `review.css:46`
- Design is a `text` field and up to 3 check questions. The script lets only these fields through. Source: `plugins/risk-review/scripts/risk_review.py`, `clean_overview`
- highlight.js is loaded from jsDelivr, pinned with SRI, and its output reaches the page only as text and classes. Source: `risk_review.py:50-52`; `review.js`, `syntaxPieces`

### Mermaid

- The newest version is 13.0.0 of 2026-12-16, the previous stable one is 12.4.1 of 2026-12-01. Source: npm registry
- `mermaid.min.js` of 13.0.0 is 2.7 MB (0.9 MB after gzip), of 12.4.1 5.8 MB (1.7 MB after gzip). Source: files from jsDelivr, measured
- In both versions the default `securityLevel` is `strict`. Source: the same files

### Popover and Viewed

- A click on (i) opens the popover. ✕, Escape, a click outside, a resize of the window or a second click closes it. Source: `review.js`, `openPopover`
- On hover (i) gets a grey ring and the browser shows its `title`. Source: `review.css:260`; `review.js`, `numCell`
- Only Read files have Viewed. Skim and Skip files have a separate acceptance mark, set for the whole level of a group. Source: `review.js`, `markOf`, `viewedBox`, `levelActions`
- Both marks remember the hash of the file and stop being valid when its diff changes. Source: `review.js`, `isChanged`, `isDone`

## Out of scope

- The html-review plugin.
- The rules for levels and groups, and the risk colours of the fragments.
- Diagrams in the comments sent to the PR.

## Decision log

<a name="d1"></a>
### D1: Where does the warning about a too large change with the split proposal go? Today it is inside the Risk map: it shows when the "Read line by line" part is over the limit, with a checkbox and a field for a note.

Round 1 · from Q1 · topic: Risk map

**Chosen: C, Remove it together with the Risk map.** The simplest, but the split proposal and its comment to the PR go away.

Why: The simplest option: the split proposal goes away as a whole, from the warning on the page to the comment for the PR.

<details>
<summary>Not chosen (2)</summary>

- **A, Its own box in place of the Risk map, only when the limit is exceeded** (recommended). Visible before the diff is read. For an ordinary change nothing is there.
- **B, Inside Intent.** One box less, but Intent mixes the goal of the change with its size.

</details>

<a name="d2"></a>
### D2: What about the information on the rules at the top of the Risk map? It is a line that says where the rules come from, and a warning about an error in `.agents/review-rules.toml`. The level and the reason of every file are already in its head, so they stay.

Round 1 · from Q2 · topic: Risk map

**Chosen: A, Only the error, in the page header** (recommended). The line about the rules goes away. The error stays, because it changes the levels of files.

Why: An error in the rules file changes the levels, so it must be seen; the line about the rules is not needed to review.

<details>
<summary>Not chosen (1)</summary>

- **B, The line and the error in the page header.** It is always visible which rules applied. A bit more text at the top.

</details>

<a name="d3"></a>
### D3: Which formatting does the page understand?

Round 1 · from Q3 · topic: Formatting

**Chosen: A, Inline code and code blocks** (recommended). `` `something` `` and a block between triple backticks. A small piece of own code; the page still builds everything from text.

Why: Code is what the texts use, and the page keeps building everything from text.

<details>
<summary>Not chosen (2)</summary>

- **B, Like A, plus bold and lists.** Longer descriptions in Design are easier to read. More own parsing and edge cases, for example `**` in code.
- **C, Full Markdown from a library.** Headings, tables, links. One more library from a CDN and foreign HTML on the page.

</details>

<a name="d4"></a>
### D4: In which texts?

Round 1 · from Q4 · topic: Formatting

**Chosen: A, Everywhere there is plain text** (recommended). AI texts (Intent, Evidence, Design, file summaries, findings, popovers), my comments and the PR threads. The edit field and the prompt stay raw.

Why: The same text looks the same everywhere; what is edited or copied keeps its backticks.

<details>
<summary>Not chosen (1)</summary>

- **B, Only AI texts.** My comments and the PR threads show backticks as today.

</details>

<a name="d5"></a>
### D5: Which diagrams does the AI draw?

Round 1 · from Q5 · topic: Diagrams

**Chosen: Other.**

> Note: 0-3 diagrams that fit the change

Why: The AI picks from the kinds listed in A: data flow, dependencies between parts, call sequence, states, data model. No diagram is a normal result when none helps to understand the change.

<details>
<summary>Not chosen (3)</summary>

- **A, 1-3 diagrams that fit the change** (recommended). The AI picks from: data flow, dependencies between parts, call sequence, states, data model. A small change may have none.
- **B, Always two: data flow and dependencies.** Every review looks the same. For small changes a diagram adds nothing and costs time and tokens.
- **C, Always one: data flow.** The least to read, but the dependencies have to be read from the text.

</details>

<a name="d6"></a>
### D6: Does a diagram show what the PR changes?

Round 1 · from Q6 · topic: Diagrams

**Chosen: A, Yes, with colour: new, changed, removed** (recommended). Against the existing system it is visible at once what is added. A legend is under the diagram. The colours work in flowcharts and state diagrams; in a sequence the text describes the change.

Why: The diagram serves the review, so it has to show the change and not only the system.

<details>
<summary>Not chosen (2)</summary>

- **B, No, only the state after the change.** A simpler diagram and fewer syntax errors. The difference has to be found in the diff.
- **C, Two diagrams: before and after.** The most exact comparison, but twice as much to look at.

</details>

<a name="d7"></a>
### D7: Where does the page get Mermaid from?

Round 1 · from Q7 · topic: Diagrams

**Chosen: A, jsDelivr, pinned 13.0.0 with SRI, only when there are diagrams** (recommended). Like highlight.js. About 0.9 MB compressed. A review without diagrams downloads nothing.

Why: The same way as highlight.js: nothing added to the plugin, and the SRI hash blocks a changed file.

<details>
<summary>Not chosen (2)</summary>

- **B, jsDelivr, pinned 12.4.1 with SRI, only when there are diagrams.** Version 13.0.0 is only a few days old. 12.4.1 is two weeks older, but is about 1.7 MB compressed.
- **C, A copy in the plugin's assets.** Works without internet. About 2.7 MB in the repo and in the folder of every review.

</details>

<a name="d8"></a>
### D8: How is the finished diagram put on the page? The page inserts no foreign HTML today. The AI writes the labels of a diagram from the content of the PR, so they are not trusted.

Round 1 · from Q8 · topic: Diagrams

**Chosen: A, SVG on the page, Mermaid in strict mode** (recommended). Mermaid cleans the labels itself and turns clicks off. Size and style fit the page. We trust the pinned library.

Why: The diagram behaves like a part of the page; the accepted cost is trust in the pinned library and its strict mode.

<details>
<summary>Not chosen (2)</summary>

- **B, SVG as an image.** The browser runs no scripts from an image, so the isolation is full. Text in the diagram cannot be selected or searched.
- **C, An iframe with sandbox.** Full isolation of the diagram. Height and enlarging are harder to fit.

</details>

<a name="d9"></a>
### D9: What when a diagram cannot be drawn? The reasons: no internet or a syntax error by the AI. The `render` script does not check the syntax, because Mermaid runs in the browser.

Round 1 · from Q9 · topic: Diagrams

**Chosen: A, The code of the diagram and a short note why** (recommended). The content is not lost, and Mermaid code can be read. The rest of the page works as usual.

Why: The content is not lost and one bad diagram does not break the page.

<details>
<summary>Not chosen (1)</summary>

- **B, Only the note.** Cleaner, but the content of the diagram is lost.

</details>

<a name="d10"></a>
### D10: How is a large diagram viewed?

Round 1 · from Q10 · topic: Diagrams

**Chosen: A, Fitted to the width, a click enlarges it to the whole window** (recommended). The page shows the whole, a click the details. Escape, ✕ or a click outside closes it.

Why: Both the whole and the details are one click apart.

<details>
<summary>Not chosen (2)</summary>

- **B, Natural size with scrolling in a frame.** The text is always readable, but the whole is not visible at once.
- **C, Only fitted to the width.** The simplest. A large diagram has unreadable labels.

</details>

<a name="d11"></a>
### D11: When does a popover opened by hovering close?

Round 1 · from Q11 · topic: Popover (i)

**Chosen: A, After leaving (i) and the popover; a click pins it** (recommended). The pointer can move onto the popover and select text. A pinned one stays until ✕, Escape, a click outside or a second click on (i).

Why: Hovering is for a quick look, a click for keeping the comment open.

<details>
<summary>Not chosen (1)</summary>

- **B, It stays until I close it or hover another (i).** Nothing closes by itself, but an accidental hover covers the code.

</details>

<a name="d12"></a>
### D12: How does Viewed in Skim and Skip combine with accepting the whole level? Viewed stands where it does in Read files: in the file head and below the diff.

Round 1 · from Q12 · topic: Viewed

**Chosen: A, Viewed settles the file, the button accepts the rest** (recommended). With 3 of 10 files marked, the button says "Accept 7 files". When I mark all of them, the level is done without a click on the button.

Why: A file I looked at is done; the bulk acceptance is for what is left.

<details>
<summary>Not chosen (1)</summary>

- **B, Viewed is only for me, the level still has to be accepted.** The rules of being done stay as they are, but a viewed file still counts as not done.

</details>

<a name="d13"></a>
### D13: What does Undo of a level take back when some of its files are Viewed?

Round 1 · from Q13 · topic: Viewed

**Chosen: B, Everything in the level.** One click clears the whole level, also what I looked at.

Why: One click brings the level back to the start, with no leftovers to unmark by hand.

<details>
<summary>Not chosen (1)</summary>

- **A, Only the bulk acceptance** (recommended). Files marked one by one stay Viewed. Those are unmarked at the file.

</details>

<a name="d14"></a>
### D14: Where in the Review record does a Skim or Skip file with Viewed go? The rows today: Read line by line, Skimmed, Accepted on evidence, Not reviewed yet. The same ones go to the prompt.

Round 1 · from Q14 · topic: Viewed

**Chosen: A, To Skimmed** (recommended). A Skip file I viewed is no longer "Accepted on evidence", because I looked into it. The first row still means only reading line by line.

Why: The record stays true: looked at, but not read line by line.

<details>
<summary>Not chosen (2)</summary>

- **B, By level, as today.** No change in the record, but a viewed Skip file looks accepted without a look.
- **C, To the first row, renamed Viewed.** One list of everything I marked. It does not show what was read line by line.

</details>

<a name="d15"></a>
### D15: How is Viewed of a Skim or Skip file stored, and what does it do in an accepted file?

After implementation · 2026-12-22 · topic: Viewed

**Choice:** Apart from the Viewed of Read files and from the acceptance. A file raised to Read later is not done and has to be read. In an accepted file Viewed is unchecked; checking it replaces the acceptance. The level head shows "N of M viewed" while only some files are marked, and "viewed" instead of "accepted" when all are.

Why: No decision covered it; a glance at a Skim file must not count as reading it line by line.

<a name="d16"></a>
### D16: What happens with `split_above` in a rules file and with split proposals added on an older page?

After implementation · 2026-12-22 · topic: Risk map

**Choice:** `split_above` is ignored without an error. A split proposal in the browser state is dropped when the page opens.

Why: Existing rules files keep working, and the page can no longer show or edit such a comment.

<a name="d17"></a>
### D17: How does a code block look where a text has one line?

After implementation · 2026-12-22 · topic: Formatting

**Choice:** In the side panel, the page title, the note of a source, a diagram title, a check question and the reason of a Skip set it is shown as inline code. The language after the opening backticks is not shown.

Why: A block would break these places apart.

<a name="d18"></a>
### D18: How fast does the popover react, and what does hovering another (i) do while one is pinned?

After implementation · 2026-12-22 · topic: Popover (i)

**Choice:** It opens after 120 ms on (i) and closes 250 ms after the pointer leaves (i) and the popover. A pinned popover stays; another (i) replaces it only with a click.

Why: The delays keep it closed when the pointer only passes over (i) and leave time to move onto the popover.

<a name="d19"></a>
### D19: How does the AI mark what is new, changed or removed?

After implementation · 2026-12-22 · topic: Diagrams

**Choice:** It puts `:::added`, `:::changed` or `:::removed` on a node. The page adds the colours to flowcharts and state diagrams and lists in the legend only the marks that are used.

Why: The colours are the same in every review and the AI writes less Mermaid code, so fewer syntax errors.

<a name="d20"></a>
### D20: What does the page take out of a diagram besides the strict mode?

After implementation · 2026-12-22 · topic: Diagrams

**Choice:** The script removes front matter and `%%{init}%%` directives from the code, labels are drawn as plain text and links are taken out of the SVG.

Why: The theme and the security level belong to the page, and strict mode alone does not promise a diagram without links.

<a name="d21"></a>
### D21: When is Mermaid loaded and drawn?

After implementation · 2026-12-22 · topic: Diagrams

**Choice:** The page adds the script itself after it is shown, and draws every diagram once. Until then the place says "Drawing the diagram…".

Why: A script of 2.7 MB in the page head would hold back the whole page, and every click that redraws the page would draw the diagrams again.

<a name="d22"></a>
### D22: How large is an enlarged diagram?

After implementation · 2026-12-22 · topic: Diagrams

**Choice:** As large as the window allows, but never below its natural size; a very large one scrolls.

Why: Fitted to the window, the labels of a very large diagram would still be unreadable.
