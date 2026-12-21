---
created: 2026-12-21
updated: 2026-12-21
status: implemented
format: 2
---

# risk-review: the risk of every fragment of the change in colours, and an AI comment behind (i)

Every fragment of the change in the diff gets a risk rating in five colours, from dark green to red, and next to the fragment an (i) opens the AI comment generated earlier: why this level and what to check.

## Mockup

The variants were compared in an interactive mockup with switches for the marker (A-D), the click on (i), the scale, the digit and low risk; it was a local file and is not kept. The first three markers:

```
A. Bar in the gutter          B. Coloured line numbers    C. Fragment header
(i)▌39    - val order = …     (i)[39]    - val order …    (5) critical  Ownership check after…
   ▌   39 + val order = …        [  39]  + val order …       ▌39    - val order = …
   ▌   40 + if (!user…           [  40]  + if (!user…        ▌   39 + val order = …
```

## Context

Today the page marks only the ranges that, according to the LLM, make a file "read" (a clay bar at the line numbers and a list under the file head). The rest of the change has no rating at all, so in a long file it is hard to know where to read carefully and where a glance is enough. I want a risk rating of every fragment of the change in colours, and an AI comment with the reason behind (i).

## Facts

### Today's `risky`

- The LLM gives a file `risky`: line ranges of the new side with a short text; these are the ranges that make the file `read`. Source: `plugins/risk-review/skills/review/SKILL.md:142`, `:152`
- The script keeps only ranges that touch the diff, and only on the new side. Source: `plugins/risk-review/scripts/risk_review.py:695-705`
- The page draws a range as a 3 px clay bar at the line number and a list "line N … text" under the file head. Source: `plugins/risk-review/assets/review.js:133-134`, `:521-523`; `review.css:250-251`

### Diff and levels

- The background of added lines is green (`#EAF3E1`), of deleted lines reddish (`#FBE9E3`); the line numbers have a stronger shade. Source: `review.css:21-24`, `:167-173`
- Notes can already stand under a line: LLM findings, my comments, GitHub threads. Source: `review.js:358`
- The LLM can only raise the level of a file (skim to read), never lower it; it never gives `skip`. Source: `SKILL.md:84-90`
- LLM findings (`findings`: bug, risk, q) need evidence, otherwise the script drops them. Source: `risk_review.py:671-691`

## Out of scope

- Changes to the LLM findings (`findings`) and to accepting them.
- Rating context lines and code outside the diff.

## Decision log

<a name="d1"></a>
### D1: How is the risk of a fragment marked in the diff?

Round 1 · from Q1 · topic: Look

**Chosen: B, Coloured line numbers.** The line number cells of the fragment in the colour of the risk. The strongest signal, but the added / deleted colour in the numbers is lost and five colours look busy.

Why: The strongest signal: the risk colour in the line number cells is visible at once, also in a long file; losing the added / deleted colour in the numbers is accepted, because it stays in the code.

<details>
<summary>Not chosen (3)</summary>

- **A, Bar in the gutter** (recommended). A 4 px bar on the left across the lines of the fragment, (i) in the gutter at the first line. The least noise, the diff colours stay; the bar is narrow, so yellow and green have to be looked for.
- **C, Fragment header.** A thin row above the fragment: colour, level in words, title and (i); the lines get a thin bar. The reason is visible at once, but the diff gets one row longer per fragment.
- **D, Rail on the right and a minimap.** A narrow rail on the right of the code, (i) in the gutter; in the file head a risk minimap of the whole file, a click scrolls to the fragment. A good overview of long files, the rail is far from the line numbers.

</details>

<a name="d2"></a>
### D2: What does a click on (i) do?

Round 1 · from Q2 · topic: Look

**Chosen: A, A popover at the fragment** (recommended). A floating card next to (i): level, why, what to check. The diff does not move; it closes with ✕ or a click on another (i).

Why: The comment opens next to the fragment and the diff does not move.

<details>
<summary>Not chosen (2)</summary>

- **B, A note under the fragment.** A row opens under the fragment, like the comments under a line. Several can be open at once, but the diff moves apart.
- **C, A side panel.** The comment in a panel next to the diff that stays while scrolling. The diff does not change, but the page loses width to the panel.

</details>

<a name="d3"></a>
### D3: How many risk levels?

Round 1 · from Q3 · topic: Look

**Chosen: A, Five** (recommended). Dark green, green, yellow, orange, red, as requested. More precise, but neighbouring colours are easy to confuse.

Why: Five levels, as requested: dark green, green, yellow, orange, red.

<details>
<summary>Not chosen (1)</summary>

- **B, Three.** Green, yellow, red. Easier to tell apart and to rate, less information.

</details>

<a name="d4"></a>
### D4: Is the level visible without telling colours apart?

Round 1 · from Q4 · topic: Look

**Chosen: B, No, only (i).** A grey (i), the level only in the colour of the bar. Looks calmer; the level in words is only in the comment.

Why: The marker stays calm; the colour of the line numbers carries the level, and the comment names it in words.

<details>
<summary>Not chosen (1)</summary>

- **A, Yes, a digit in the marker** (recommended). The marker is a circle in the risk colour with a digit 1-5 instead of a grey (i). Readable with colour blindness (red and green) and in print.

</details>

<a name="d5"></a>
### D5: Do low-risk fragments get a colour?

Round 1 · from Q5 · topic: Look

**Chosen: A, Yes, all five colours** (recommended). Every fragment has a colour, so it is visible that the AI rated it. More colour on the page.

Why: Every fragment has a colour, so it is visible that the AI rated it.

<details>
<summary>Not chosen (1)</summary>

- **B, Colour from yellow up.** Dark green and green without colour, only with (i). The eye goes straight to what matters; "rated as safe" looks the same as "not rated".

</details>

<a name="d6"></a>
### D6: What is a fragment?

Round 1 · from Q6 · topic: Rating

**Chosen: B, Ranges chosen by the LLM.** The LLM splits the change into fragments itself (line ranges, like `risky` today), the script checks that every changed line is in one. The fragments follow the meaning of the change, but ranges can be wrong and have to be fixed.

Why: The fragments should follow the meaning of the change; the script makes sure every changed line is in a fragment.

<details>
<summary>Not chosen (2)</summary>

- **A, A block of changes set by the script** (recommended). The script splits every hunk into blocks of consecutive changed lines (deleted and added together), the LLM rates each block by its id. Nothing stays unrated; two unrelated changes in one block get one rating.
- **C, Every line on its own.** A rating per changed line. The most precise, but a lot of work for the LLM, and a comment per line makes no sense.

</details>

<a name="d7"></a>
### D7: Which files get fragment ratings?

Round 1 · from Q7 · topic: Rating

**Chosen: A, Read and Skim** (recommended). Files to read and to skim. Skip holds mechanical changes found by the script; a rating would add nothing.

Why: Skip holds mechanical changes from the script; a rating would add nothing there.

<details>
<summary>Not chosen (2)</summary>

- **B, Only Read.** The least work for the LLM; Skim has no colours.
- **C, All of them, Skip included.** Full coverage, but Skip is collapsed and rated by rules only.

</details>

<a name="d8"></a>
### D8: What happens to today's `risky` ranges?

Round 1 · from Q8 · topic: Rating

**Chosen: A, Replace them with the fragment ratings** (recommended). Orange and red fragments are the former `risky`: the list under the file head is built from them, the LLM writes one field instead of two.

Why: One field instead of two: orange and red fragments take over the role of risky and of the list under the file head.

<details>
<summary>Not chosen (1)</summary>

- **B, Keep them alongside.** `risky` stays as it is (clay bar and list), the fragment ratings come on top. Two similar pieces of information on the page.

</details>

<a name="d9"></a>
### D9: Does a high fragment rating raise the level of the file?

Round 1 · from Q9 · topic: Rating

**Chosen: A, Yes, orange or red gives Read** (recommended). A Skim file with a fragment rated 4 or 5 goes to Read, following the rule that the LLM can only raise. The colours and the file level never contradict each other.

Why: The LLM can only raise the level, so the fragment colour and the file level never contradict each other.

<details>
<summary>Not chosen (1)</summary>

- **B, No, the colours only inform.** The file level stays from the rules and the file rating. A red fragment can end up in a file to skim.

</details>

<a name="d10"></a>
### D10: What is in the AI comment behind (i)?

Round 1 · from Q10 · topic: Comment

**Chosen: A, Level, why, what to check** (recommended). A title, one or two sentences on why this level, and an optional "Check" question. Short; the question guides the reading.

Why: Short, and the "Check" question guides the reading.

<details>
<summary>Not chosen (2)</summary>

- **B, Only why.** A title and one sentence. The shortest.
- **C, Why, what to check and tests.** Like A, plus the tests from Evidence that cover this fragment. The most information; the LLM has to match tests to lines.

</details>

<a name="d11"></a>
### D11: Is the fragment risk visible outside the diff?

Round 1 · from Q11 · topic: Scope

**Chosen: A, No, only in the diff** (recommended). The file list and the Risk map stay as they are; little information at once, as with the comment markers.

Why: Little information at once; the file list and the Risk map stay as they are.

<details>
<summary>Not chosen (2)</summary>

- **B, The highest colour next to the file in the tree.** A small dot in the colour of the highest fragment next to the file in the list. Shows where the red is, but it gets crowded next to the comment icon.
- **C, A minimap in the file head.** A risk bar of the whole file in the file head (as in variant D), also with another marker variant.

</details>

<a name="d12"></a>
### D12: How are deleted lines rated?

Round 2 · from Q12 · topic: Rating

**Chosen: A, A range with a side** (recommended). A range has a `side`: `new` (default) or `old`, like the LLM findings. The numbers of that side are coloured; a pure deletion gets a range on the old side.

Why: A pure deletion gets its own colour too, and the field works like the side of the LLM findings.

<details>
<summary>Not chosen (1)</summary>

- **B, A new-side range covers the neighbouring deleted lines.** Ranges on the new side only; deleted lines in the same block of changes get its colour. A pure deletion is attached to the nearest new-side line; a simpler field, less precise.

</details>

<a name="d13"></a>
### D13: What if a changed line is in no fragment?

Round 2 · from Q13 · topic: Rating

**Chosen: A, render reports it, the agent fills it in** (recommended). `rr render` lists the files with unrated lines (like `read_by_default`), the agent adds fragments and renders again. The page shows every change rated.

Why: The page shows every change rated; the agent fixes the gaps the same way it fixes files without a level.

<details>
<summary>Not chosen (1)</summary>

- **B, It stays without colour.** A line without a rating has plain numbers and no (i). Less work, but "not rated" looks like "no change of risk".

</details>

<a name="d14"></a>
### D14: What if the ranges of two fragments overlap?

Round 2 · from Q14 · topic: Rating

**Chosen: A, The higher level wins** (recommended). The line gets the colour of the higher fragment, and the (i) of both fragments stays at their first lines. Nothing is lost; the risk is never understated.

Why: Nothing is lost and the risk is never understated.

<details>
<summary>Not chosen (1)</summary>

- **B, The script rejects overlaps.** The second range is cut to the lines the first one does not hold. A simpler picture, but a comment can describe lines it no longer covers.

</details>

<a name="d15"></a>
### D15: What does the LLM write for a fragment?

After implementation · 2026-12-21

**Choice:** `fragments`: `[{line, end_line, side, level, title, why, check}]` in the file entry of the LLM file, `level` an integer from 1 to 5. A fragment with another level or without a line number is dropped, and so is one whose range touches no changed line of its side (`risky` was kept when it touched any line of the diff).

Why: No decision covered the format; it follows the fields of the findings (`line`, `end_line`, `side`) and the content of [D10](#d10).

<a name="d16"></a>
### D16: What happens to LLM files written with `risky`?

After implementation · 2026-12-21

**Choice:** Each `risky` range becomes a fragment of level 4 (high) on the new side with its text as the title, when the LLM file has no `fragments`.

Why: No decision covered it; the files of earlier versions are reused for unchanged files, and their risky parts stay marked.

<a name="d17"></a>
### D17: Where does (i) stand and how does the popover behave?

After implementation · 2026-12-21

**Choice:** (i) is inside the line number cell of the first line of the fragment that the diff shows, on the side of the fragment; the number column is 60 px instead of 52 px to make room. The popover closes with ✕, Escape, a click outside it, a second click on the same (i) or a resize of the window. A line selected for a comment and a line opened from a link keep the clay colour over the risk colour; the tooltip of a coloured number names the level.

Why: No decision covered it; the diff table keeps its columns, so the note rows and both views stay as they are.

<a name="d18"></a>
### D18: What reason does a file raised by a fragment show?

After implementation · 2026-12-21

**Choice:** "High risk: <title>." (or "Critical risk: …") of the highest fragment replaces the reason; the source is `llm-raised` with the rule that gave skim, or stays `llm` when the LLM gave skim itself.

Why: No decision covered it; the reason points to what made the file read, as the file head did with the risky list.

<a name="d19"></a>
### D19: What does the list under the file head show?

After implementation · 2026-12-21

**Choice:** The orange and red fragments, highest first, each with a chip in its risk colour that holds the range and links to the line, and its title. The popover labels are in English ("risk: critical", "Check"), like the rest of the page.

Why: No decision covered the look of the list that replaces the risky list ([D8](#d8)).

<a name="d20"></a>
### D20: Which files does `unrated` list?

After implementation · 2026-12-21

**Choice:** Every `read` and `skim` file with a changed line in no fragment, as `{path: ["new 12-14", "old 5"]}`, also a file the LLM did not rate (it is in `read_by_default` too).

Why: No decision covered the format; ranges per side tell the agent exactly which fragments are missing.
