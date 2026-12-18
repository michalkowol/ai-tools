---
created: 2026-12-11
updated: 2026-12-14
status: implemented
format: 2
---

# risk-review: a readable Evidence section and long paths on the page

On the `/risk-review:review` page the list "Changed behaviour and the tests that check it" falls apart when test paths are long: the sentence takes the whole width and the tests are broken every few characters in a 70 px column. The spec sets a new layout for this list and the way long paths are shown on the whole page.

## Context

The review page of `/risk-review:review` has an Evidence section with a list of the changed behaviours and the tests that check them. For a Java pull request, with long package paths and long test names, the list cannot be read: the sentence stands on one line across the whole width, the tests sit in a narrow column with a few characters per line, the page scrolls sideways, and the `no test` marks fall out of view.

The cause is one CSS rule shared by three tables. The same page also showed that long paths look bad in the Risk map, the Review record and "Tests in this change", although nothing falls apart there.

The layout of the page was set by the spec [2026-12-10-risk-based-code-review.md](2026-12-10-risk-based-code-review.md) ([D9](2026-12-10-risk-based-code-review.md#d9): what Evidence shows). This spec does not change what the section shows, only how.

## Facts

### Cause

- The rule `.box table.map td:first-child { white-space: nowrap; }` covers three tables: the Risk map (the first cell is the level mark), the Review record (a label) and Evidence (the whole sentence about a behaviour). Source: `plugins/risk-review/assets/review.css:237`, `review.js:525-551, 553-577, 600-608`
- In Evidence a row is two cells: the sentence and the list of tests, each test as a `div.mono`. The `.mono` class has `overflow-wrap: anywhere`, so in a narrow column the text breaks at any point. Source: `review.js:565-566`, `review.css:202`
- A test reference is `path::name`; the skill tells the agent to write it that way. Source: `plugins/risk-review/skills/review/SKILL.md:75, 88`

### Measurements

The review page of one Java pull request, a 1700 px window, the assets from this repo. The page is not in the repo.

- 15 behaviours, sentences of 84-229 characters. 18 test references of 152-212 characters (path 101-122, test name 39-88), from 3 files. 4 behaviours without a test, one with 6 tests. Source: page data
- The sentence column is 1395 px wide, the test column 70 px. The table is 1465 px in a 1342 px box, so the page scrolls sideways (1823 px in a 1700 px window) and the `no test` marks lie beyond the right edge of the box. Source: measured in the browser
- The row with 6 tests is 2332 px high, the whole table 7220 px, the Evidence section 7850 px. Source: measured in the browser
- With `nowrap` switched off for this table: columns of 698 and 610 px, a table of 1244 px, no sideways scrolling. Every reference takes 3 lines and breaks inside words, and the references in one cell have no gap between them. Source: tried in the browser
- Risk map: 16 files, paths of up to 122 characters (median 104). The path column is 441 px; 14 paths wrap to 3 lines, inside names. Source: measured in the browser
- Review record: "Not reviewed yet" is 16 full paths separated by commas in one cell, 14 lines. Source: `review.js:607`, measured in the browser
- 15 of the 16 files have a unique name; one name occurs in two folders. Source: page data

### What exists already

- The file list at the side shows the end of the path on one line, with an ellipsis at the start and the full path in `title`. Source: `review.css:101`, `review.js:627`
- A file section has an `id` from `fileId(path)`; the diff rows have no anchors. The page data holds the text of every diff line on both sides. Source: `review.js:44, 296-345, 375`
- `behaviours[].files` is in the JSON example of the skill and passes through the script into the page data; `evidenceBox` does not read it. Source: `SKILL.md:75`, `scripts/risk_review.py:762`, `review.js:553-577`
- "Tests in this change" links the path to the file section when the file is in the review. Source: `review.js:569-574`
- `render` copies `review.css` and `review.js` into the review folder on every run, so a new `render` fixes an existing page. The page format is 1. Source: `scripts/risk_review.py:47, 847-849`
- Below 1100 px the page has one column (the side list above the content). Source: `review.css:189-192`
- The tests of the plugin are Python tests of the script; no test checks the page layout or `review.js`. Source: `plugins/risk-review/tests/test_risk_review.py`
- Plugin version: 0.1.0. Source: `plugins/risk-review/.claude-plugin/plugin.json`

## Out of scope

- What the agent writes into Evidence (which behaviours, which tests, the verdict on the tests) and the `path::name` format in the skill.
- The shape of the page data and the page format number.
- The Intent and Design sections, the side list, the file header above the diff, and the diff tables apart from what a link to a test line needs ([D3](#d3)).
- The `/html-review:review` page (a separate plugin and a separate page).
- Automated browser tests of the page layout; the layout is checked by hand on made-up data with long paths.

## Decision log

<a name="d1"></a>
### D1: What layout does the list "Changed behaviour and the tests that check it" have?

Round 1 · from Q1 · topic: Evidence

**Chosen: A, A list: mark, sentence, tests under it** (recommended). Like Sources, Checklist and CI on the same page: a mark at the start of the row (`no test` in red, or the number of tests), then the sentence, and the tests under it. The sentence and the tests get the whole width, and a missing test is visible at once, without looking for it in the right column.

Why: A list gives the sentence and the tests the whole width and puts a missing test at the start of the row, in the pattern the page already uses. Switching off `nowrap` alone leaves every reference on 3 lines.

<details>
<summary>Not chosen (2)</summary>

- **B, A table with fixed column shares.** The sentence wraps in the left column (about 55%), the tests in the right one. The "left-right" layout stays, but the tests get about 600 px and long names still take several lines.
- **C, Only switch off nowrap for this table.** The smallest change, one CSS rule. Measured: columns of 698 and 610 px, no sideways scrolling, but every reference takes 3 lines and breaks inside words.

</details>

<a name="d2"></a>
### D2: How is a test reference (`path::name`) shown?

Round 1 · from Q2 · topic: Evidence

**Chosen: A, File name and test name** (recommended). `RefundServiceIntTest.java › refundsAnOrderOnlyOnce`, one reference per line, the full path in a tooltip on hover. The folder of a test is rarely needed to judge whether a behaviour is checked.

Why: On the measured page 18 references come from 3 files, so the same path of over 100 characters repeats many times. The file name and the test name fit on one line, and the full path stays in the tooltip.

<details>
<summary>Not chosen (2)</summary>

- **B, Tests grouped by file.** The file name once, the test names under it. The fewest repeats when a behaviour has several tests from one file, but one more level of structure.
- **C, The full path::name, broken only after / and before ::.** Nothing is hidden and names do not break in the middle, but a reference takes 2-3 lines.

</details>

<a name="d3"></a>
### D3: Does a test reference lead to the diff?

Round 1 · from Q3 · topic: Evidence · amended by [D7](#d7)

**Chosen: A, To the line of the test, and to the file when there is none** (recommended). When the test name is in the changed lines of the file, the link scrolls to that line. Otherwise to the file section. A test from a file outside the review stays plain text. One click from a behaviour to its assertion; the page looks for the name in the diff, the data does not change.

Why: The reviewer checks a behaviour by reading its test, so the reference should take them there in one click. The page data already holds the text of every diff line, so the script and the data stay as they are.

<details>
<summary>Not chosen (2)</summary>

- **B, Only to the file.** A link to the file section in the diff. Simpler, but in a large test file the test has to be found by hand.
- **C, No links.** As today.

</details>

<a name="d4"></a>
### D4: Are the files in which a behaviour is changed shown?

Round 1 · from Q4 · topic: Evidence

**Chosen: A, Yes, with every behaviour** (recommended). Links to the files in the diff, next to the tests. With `no test` it is clear at once which code has to be read instead of a test.

Why: The agent already writes the files of every behaviour and the script keeps them; the page only has to show them. They connect a behaviour to its code, and for a behaviour without a test they are the only thing to read.

<details>
<summary>Not chosen (2)</summary>

- **B, Only with behaviours without a test.** Less text on the page; the files show where they are the only trace.
- **C, No.** As today. The field stays in the data unused.

</details>

<a name="d5"></a>
### D5: What happens to long paths in the other places of the page?

Round 1 · from Q5 · topic: Paths

**Chosen: A, One line with the end of the path, like the side list** (recommended). The path on one line, cut at the start with an ellipsis (`…/shop/orders/RefundService.java`), the full path in a tooltip. The file list at the side already works this way. In the Review record one path per line.

Why: The Risk map, the Review record and "Tests in this change" get the pattern the side list already has, so a path looks the same everywhere and a row is one line instead of three. The full path stays in the tooltip and in the file header above the diff.

<details>
<summary>Not chosen (3)</summary>

- **B, File name, folder in grey.** The file name as the main text, the folder next to it in a smaller grey font. The name is always whole, but a row is sometimes two lines. In the Review record one path per line.
- **C, Full paths, broken only after /.** Nothing is hidden, the rows stay high (2-3 lines). In the Review record one path per line.
- **D, Out of scope.** This spec fixes only the list in Evidence.

</details>

<a name="d6"></a>
### D6: In what form are the files of a behaviour shown?

After implementation · 2026-12-14 · topic: Evidence

**Choice:** One line under the tests, labelled "Code:", with every file as its file name, the full path in the tooltip and a link to its section in the diff. A file that is not in the review is plain text.

Why: [D4](#d4) says links next to the tests. The file name matches the form of the test references ([D2](#d2)), and a file outside the diff has nothing to link to.

<a name="d7"></a>
### D7: How is the line of a test found, and what does the link do?

After implementation · 2026-12-14 · topic: Evidence · amends [D3](#d3)

**Choice:** The page searches the new side of the file's diff for the last part of the name (after `::`, `#` or `.`, without a parameter suffix such as `[…]`) as a whole word: the first added line, else the first context line. The link target is the line number of that line, which is marked in the accent colour. A collapsed file or a closed "Skip" group opens before the page scrolls.

Why: [D3](#d3) names the changed lines only. A test whose body changed has its name on a context line of the diff, and the link should still land on the test. Without opening the file, a link to a file already marked Viewed or accepted would lead nowhere.

<a name="d8"></a>
### D8: What happens to a test reference that is not `path::name`?

After implementation · 2026-12-14 · topic: Evidence

**Choice:** The path is the text before the first `::`, the name is everything after it. A reference without `::` is shown as the file name with a link when it is the path of a file in the review; otherwise it is shown as written.

Why: The agent writes the references, so some are a bare test file or a note such as a manual check. Cutting such a text down to its last path segment would lose its meaning.

<a name="d9"></a>
### D9: What is shown when two files have the same name?

After implementation · 2026-12-14 · topic: Evidence

**Choice:** The file name with as many parent folders as it takes to tell it apart from every other file named on the page (`README.md` and `orders/README.md`).

Why: On the measured page one file name occurs in two folders; the name alone ([D2](#d2), [D6](#d6)) would not say which one is meant.

<a name="d10"></a>
### D10: How much room does a path get?

After implementation · 2026-12-14 · topic: Paths

**Choice:** In the Risk map the columns are fixed: 150 px for the level, 34% for the path, the rest for the reason. In the Review record and in "Tests in this change" a path has the whole row and is cut only in a narrow window.

Why: The reason is the text to read, the path only names the file. With 34% no reason on the measured page takes more than 2 lines; with 40% some took 3.

<a name="d11"></a>
### D11: Where does the note of a test file go in "Tests in this change"?

After implementation · 2026-12-14 · topic: Paths

**Choice:** Under the path: the verdict mark, the path on its own line, the note below it.

Why: A path that is cut at its start to fit one line ([D5](#d5)) cannot share that line with running text.
