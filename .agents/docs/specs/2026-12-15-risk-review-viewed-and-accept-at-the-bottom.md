---
created: 2026-12-15
updated: 2026-12-15
status: implemented
format: 2
---

# risk-review: "Viewed" and the level acceptance at the bottom, where the reading ends

On the `/risk-review:review` page the "Viewed" checkbox is at the top of a file and the "Accept N files as skimmed" button is at the top of a level. A file is read from top to bottom, so after reading one has to go back. The spec sets where these controls are and what the page does after a click at the bottom.

## Context

A "Read line by line" file is done when "Viewed" is checked. The "Skim" and "Skip" levels are accepted with one click. Both controls are at the top: "Viewed" in the file head, the acceptance button in the level head. Reading goes from top to bottom, so at the end of a file or a level one has to scroll back to click. With 17 "Skim" files that is more than ten screens.

The rules of the spec [2026-12-10-risk-based-code-review.md](2026-12-10-risk-based-code-review.md) stay: "Viewed" only for "Read" files, bulk acceptance for "Skim" and "Skip" ([D13](2026-12-10-risk-based-code-review.md#d13)). What changes is the place of the controls and what the page does after a click.

## Facts

### Where the controls are

- "Viewed" is only in the head of a "Read" file. A "Skim" or "Skip" file has the "accepted" mark there once its level is accepted. Source: `plugins/risk-review/assets/review.js:473-481`
- The button "Accept N files as skimmed" (Skim) and "Accept N files on evidence" (Skip) is only in the level head. After the acceptance the head has "accepted" and "Undo". The "Read" level shows "N of M viewed" there. Source: `review.js:514-534`
- A level section is the head, one line of hint and the files; nothing follows the last file. Source: `review.js:555-561`
- The file head has `position: sticky; top: 0`, but the file box has `overflow: hidden`, so the head sticks to the box and not to the window. Source: `plugins/risk-review/assets/review.css:115-116`
- The html-review page has "Viewed" in the file head and the same two CSS rules. Source: `plugins/html-review/assets/review.js:367`, `plugins/html-review/assets/review.css:115-116`

### What happens after a click

- Checking "Viewed" renders the file again as collapsed: only the head is visible. The rest of the page stays. Source: `review.js:455-456, 476-479, 878-887`, `review.css:119`
- Accepting a level renders the whole page again, collapses every file of the level and restores the previous scroll position in pixels. Source: `review.js:529-531, 897-902`

### Measurements

A local test review, a 1500 × 900 px window, Chromium: 2 "Read" files of 121 changed lines each, 3 "Skim" files of 82 lines each. The page is not in the repo.

- A "Read" file is 2418 px high, a "Skim" file 1668 px, the "Skim" level 5104 px, the whole page 11692 px. Source: measured in the browser
- 800 px into a file its head is 799 px above the window: in practice it does not stick. Source: measured in the browser
- With the end of the "Skim" level in the window, the acceptance button is 4501 px above the window. Source: measured in the browser
- "Viewed" clicked while the end of the file is in the window: the file collapses and the next file stays at the same place in the window. The browser does that (scroll anchoring); the page corrects nothing. Source: measured in the browser, `review.js:878-887`
- The "Skim" level accepted while its end is in the window: the page shrinks from 11692 to 4395 px and the window keeps the old position of 8037 px, cut to the end of the page. The end of the level moves in the window from 600 to 263 px. Source: measured in the browser

### The rest

- `render` copies `review.css` and `review.js` into the review folder on every run, so a new `render` fixes an existing page. Source: `plugins/risk-review/scripts/risk_review.py:45, 847-849`
- `review.js` has no tests; the tests of the plugin check the Python script. Source: `plugins/risk-review/tests/test_risk_review.py`
- The README says when a level is done ("each file is marked Viewed", "one click accepts the level"), not where the controls are. Source: `plugins/risk-review/README.md:31-33`
- Plugin version: 0.2.0, not released yet. Source: `plugins/risk-review/.claude-plugin/plugin.json`

## Out of scope

- html-review: its "Viewed" and its file head stay unchanged ([D6](#d6)).
- The rules of being done: "Viewed" only for "Read", bulk acceptance for "Skim" and "Skip".
- "Viewed" or an acceptance for a single "Skim" or "Skip" file.
- Keyboard shortcuts and a jump to the next file.
- The side list, the Review record and the Prompt section.

## Decision log

<a name="d1"></a>
### D1: Where is the "Viewed" checkbox of a file?

Round 1 · from Q1 · topic: Viewed

**Chosen: A, At the bottom of the file and in the head** (recommended). Below the diff there is a bar with "Viewed". The head keeps it, so a collapsed file can be unchecked without expanding it.

Why: The checkbox is where the reading ends, and a collapsed file can still be unchecked from its head.

<details>
<summary>Not chosen (1)</summary>

- **B, Only at the bottom of the file.** The head shows only the "viewed" mark. To undo it, the file has to be expanded and scrolled to its end.

</details>

<a name="d2"></a>
### D2: The file head was meant to stick to the top of the window, but it does not. Fix it?

Round 1 · from Q2 · topic: Viewed

**Chosen: A, Yes, the head sticks to the top of the window** (recommended). The path, "Comment on file" and "Viewed" are visible through the whole file. It takes one line at the top of the window.

Why: The CSS sets `position: sticky`, but `overflow: hidden` on the file box stops it. With the fix the file name and "Viewed" are on screen through the whole file.

<details>
<summary>Not chosen (1)</summary>

- **B, No, the head scrolls with the page.** It stays as today and the dead rule leaves the CSS. "Viewed" is at hand only at the bottom.

</details>

<a name="d3"></a>
### D3: Where is the "Accept N files as skimmed" button?

Round 1 · from Q3 · topic: Levels

**Chosen: A, At the bottom of the level and in the level head** (recommended). Below the last file there is the same button, and after the acceptance "accepted" and "Undo". The upper one stays for an acceptance without scrolling.

Why: The button is where the skimming ends, and the level can still be accepted from its head.

<details>
<summary>Not chosen (1)</summary>

- **B, Only at the bottom of the level.** The level head shows only the state. To accept, one has to reach the end of the level.

</details>

<a name="d4"></a>
### D4: Does the Skip level ("Accept N files on evidence") get the same?

Round 1 · from Q4 · topic: Levels

**Chosen: A, Yes, like Skim** (recommended). One rule for both levels. With the groups collapsed the two buttons are close to each other.

Why: One rule for both levels; when the groups are expanded, the bottom button saves the way back as in Skim.

<details>
<summary>Not chosen (1)</summary>

- **B, No, Skip keeps the button at the top.** These files are not read to the end, so the bottom gives nothing. The two levels then work differently.

</details>

<a name="d5"></a>
### D5: After a click at the bottom the file or the level collapses. What does the page do?

Round 1 · from Q5 · topic: Scroll

**Chosen: A, It collapses, and what is below the click stays in place** (recommended). The next file or the next section is where it was, and the reading goes on downwards. It works the same in every browser.

Why: "Viewed" collapses the file and the acceptance collapses every file of the level, so several thousand pixels of the page disappear above the click. The page keeps the content below the click in place itself and does not rely on the scroll anchoring of the browser.

<details>
<summary>Not chosen (2)</summary>

- **B, It collapses and scrolls to the head.** The window jumps to the head of the collapsed file or level. It shows what was marked, but the place has to be found again.
- **C, It does not collapse after a click at the bottom.** Only the mark changes, the files stay open. The page stays long, and a click at the top and at the bottom work differently.

</details>

<a name="d6"></a>
### D6: html-review has the same "Viewed" in the file head and the same head that does not stick. Change it there too?

Round 1 · from Q6 · topic: Scope

**Chosen: A, No, risk-review only** (recommended). html-review stays unchanged and goes to Out of scope.

Why: The remark comes from work with risk-review. html-review keeps its page.

<details>
<summary>Not chosen (1)</summary>

- **B, Yes, "Viewed" and the head in html-review too.** Both pages work the same way. A second plugin, a larger change.

</details>

<a name="d7"></a>
### D7: What stays in place after a click at the top: "Viewed" in the file head, or the button in the level head?

After implementation · 2026-12-15 · topic: Scroll

**Choice:** The head that was clicked. After "Viewed" in a head that sticks to the top of the window, deep in a file, the collapsed head stays at the top of the window and the next file follows it. The same holds for unchecking and for "Undo", at the top and at the bottom: the page scrolls so that the clicked head, or what follows the file or the level, does not move.

Why: [D5](#d5) covers a click at the bottom. With the head fixed by [D2](#d2) a click at the top can also happen far into a file, and without a correction the window would end up far below the collapsed file.

<a name="d8"></a>
### D8: What does the bottom of a level show?

After implementation · 2026-12-15 · topic: Levels

**Choice:** A line below the last file with "End of Skim (N)" or "End of Skip (N)" and the control of the level head: the acceptance button, or "accepted" and "Undo". The "Read" level has no such line, because it has no bulk acceptance. The bar with "Viewed" below the diff exists only in "Read" files.

Why: [D3](#d3) and [D4](#d4) name the button; the label says which level ends there when its head is many screens above.
