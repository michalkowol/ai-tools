---
created: 2026-12-15
updated: 2026-12-15
status: implemented
format: 2
---

# risk-review: groups on the page (production code, test code, other), each with its own levels

The `/risk-review:review` page splits the diff into the levels "Read line by line", "Skim" and "Skip", and tests and code are mixed inside them. The spec adds a split above the levels, into groups: production code, test code and the other files. Every group has its own levels.

## Context

The diff on the `/risk-review:review` page has three sections: "Read line by line", "Skim" and "Skip". Each holds test files and code files, tests first. The reviewer wants to see production code and test code apart, because they are read differently: in the code one looks for bugs, in the tests one checks what is tested and how.

The new layout: groups above the levels (production code, test code and a third group "Other" for files that are neither, [D3](#d3)), and in each group its own levels "Read line by line", "Skim" and "Skip" with their own head, hint and bottom line. The rules of the levels (who gives them, "Viewed" only for "Read", bulk acceptance) stay from the spec [2026-12-10-risk-based-code-review.md](2026-12-10-risk-based-code-review.md). The order of files inside a level is set there by [D38](2026-12-10-risk-based-code-review.md#d38) (tests first); this spec replaces it with the groups.

## Facts

### How tests are recognised

- The script marks a file as a test by its path: a folder `test/`, `tests/`, `__tests__/`, `spec/`, `specs/` or `testing/`, a name `test_*`, an ending `.test.*` or `.spec.*`, a name that ends with `Test`, `Tests`, `Spec` or `IT`. Source: `plugins/risk-review/scripts/risk_review.py:296-297, 432`
- The rule catches `src/test/resources/order.json`, `tests/conftest.py`, `src/integrationTest/kotlin/OrderIT.kt` and `src/app/order.spec.ts`. Source: the rule run on example paths
- The rule misses `src/testFixtures/kotlin/OrderBuilder.kt`, `e2e/login.cy.ts`, `cypress/e2e/a.ts`, `src/__mocks__/api.ts` and a `conftest.py` in the root folder. Source: the rule run on example paths
- The rule also catches files that are not tests: `docs/testing/guide.md` and `src/main/kotlin/OrderSpec.kt`. Source: the rule run on example paths
- One test checks the rule on five paths. Source: `plugins/risk-review/tests/test_risk_review.py:194-198`
- The rules file of the repo (`.agents/review-rules.toml`, read from the base branch) sets only levels and the split limit today. Source: `risk_review.py:326-340`

### The page today

- `render` sorts the files by level, and inside a level tests before the rest, then in diff order. Source: `risk_review.py:822-823`, [D38](2026-12-10-risk-based-code-review.md#d38)
- The page builds one section per level: head, hint, files and the bottom line of the level. The section ids are `level-read`, `level-skim`, `level-skip`. Source: `plugins/risk-review/assets/review.js:430-437, 596-601`
- The bulk acceptance covers all files of a level, tests and code together. The button is in the head and at the bottom of the level. Source: `review.js:537-575`
- A test file has the "test" tag in its file head and in the Risk map. Source: `review.js:488, 681`
- The Risk map and the side list are laid out by level. Source: `review.js:661-690, 765-786`
- The Review record has four rows: "Read line by line", "Skimmed", "Accepted on evidence", "Not reviewed yet". The same rows are in the prompt. Source: `review.js:745-762, 797`
- The split warning counts the changed lines of all "Read" files, tests too. Source: `risk_review.py:824`
- The skill tells the agent to read the tests before the code; that is about the agent's work, not the layout of the page. Source: `plugins/risk-review/skills/review/SKILL.md:62`
- The skill and the README describe the page as the diff in three levels. Source: `SKILL.md:12`, `plugins/risk-review/README.md:21`

### The rest

- `render` copies `review.css` and `review.js` into the review folder on every run and builds the page data again, so a new `render` rearranges an existing page. Source: `risk_review.py:45, 780-850`
- The browser state ("Viewed", acceptances) is stored per file, not per level. Source: `review.js:8-16, 129-131`
- Plugin version: 0.2.0. Source: `plugins/risk-review/.claude-plugin/plugin.json`

## Out of scope

- The rules of the levels: who gives a level, "Viewed" only for "Read", bulk acceptance for "Skim" and "Skip".
- The split limit: it still counts the "Read" lines of all groups together.
- The Intent, Evidence and Design sections, including the list "Tests in this change".
- Collapsing a whole group.
- The Review record on the page and in the prompt: it stays without groups ([D6](#d6)).
- Patterns for groups in the rules file of the repo ([D2](#d2)).
- html-review: it has no levels and no groups.

## Decision log

<a name="d1"></a>
### D1: Which group comes first?

Round 1 · from Q1 · topic: Groups

**Chosen: A, Production code, then tests** (recommended). The page starts with the risky production code. Tests, also the ones to skim, come after it. Replaces the rule "tests first".

Why: The page starts with what is most risky. The order "tests first inside a level" from [D38](2026-12-10-risk-based-code-review.md#d38) of the earlier spec no longer holds.

<details>
<summary>Not chosen (1)</summary>

- **B, Tests, then production code.** The rule "tests before the code" stays. The risky code is reached only after all test files.

</details>

<a name="d2"></a>
### D2: How does the page recognise test code?

Round 1 · from Q2 · topic: Groups

**Chosen: C, As A, plus the LLM can move a file.** The agent marks a file the rule classified wrongly. Flexible, but less predictable.

Why: The path rule misses some test folders and catches files that are not tests. The agent reads the content of the file, so it can correct the group.

<details>
<summary>Not chosen (2)</summary>

- **A, By path, with the missing patterns added** (recommended). The same rule plus the common test folders and names it misses today. The result is the same on every run.
- **B, As A, plus patterns in the rules file of the repo.** `.agents/review-rules.toml` gets lists of paths that are tests or are not. The repo fixes wrong matches, but it is more to build and to describe.

</details>

<a name="d3"></a>
### D3: Where do files go that are neither code nor a test (documentation, configuration, a lockfile)?

Round 1 · from Q3 · topic: Groups

**Chosen: B, Into a third group "Other".** Production code stays clean. A third group and one more recognition rule.

Why: The production code group holds only what is production code; documentation and lockfiles do not dilute it. Which files count as "Other" is set by [D7](#d7).

<details>
<summary>Not chosen (1)</summary>

- **A, Into the first group** (recommended). There are two groups: tests and everything else under the name "Production code". A lockfile is there in the Skip level.

</details>

<a name="d4"></a>
### D4: How does the bulk acceptance of the Skim and Skip levels work?

Round 1 · from Q4 · topic: Acceptance

**Chosen: A, Separately in every group** (recommended). "Accept 12 files as skimmed" in the production code and separately in the tests, each button at the top and at the bottom of its level. Up to four clicks instead of two.

Why: A button accepts only the files above it. It holds for every group, also "Other" ([D3](#d3)).

<details>
<summary>Not chosen (1)</summary>

- **B, One click accepts the level in both groups.** Less clicking, but the button in the production code also accepts tests that are not in view yet.

</details>

<a name="d5"></a>
### D5: What does the page show when a group is empty?

Round 1 · from Q5 · topic: Groups · amended by [D9](#d9)

**Chosen: A, The group head with a note** (recommended). "Test code (0): no test files in this change". A change without tests is visible at once.

Why: A change without tests is information, shown at the place where the tests would be.

<details>
<summary>Not chosen (1)</summary>

- **B, Nothing, an empty group disappears.** The page is shorter, and the missing tests have to be looked for in Evidence.

</details>

<a name="d6"></a>
### D6: Which other parts of the page get the split into groups?

Round 1 · from Q6 · topic: Page

**Chosen: A, The side list of files** (recommended). A group, its levels, their files, as on the page.

**Chosen: B, The Risk map** (recommended). The table has two parts, each with the levels. The "test" tag at a file is no longer needed.

Why: The side list and the Risk map show the same layout as the diff, with a part for every group ([D3](#d3)). The Review record stays short, without groups.

<details>
<summary>Not chosen (1)</summary>

- **C, The Review record, also in the prompt.** "Read line by line", "Skimmed" and the rest separately for each group. A longer record and a longer prompt.

</details>

<a name="d7"></a>
### D7: What goes into the "Other" group and what stays in the production code?

Round 2 · from Q7 · topic: Groups

**Chosen: A, They stay in the production code** (recommended). "Other" is documentation, lockfiles, settings of the repo and of tools (`.gitignore`, a linter, a formatter). Everything that can break production is in the first group.

Why: The question was about files that are not source code but change how the product works or is deployed: application configuration, infrastructure (Terraform, a Dockerfile, manifests), database migrations, CI, build files. They can break production, so they are read with the production code.

<details>
<summary>Not chosen (1)</summary>

- **B, They go to "Other".** Production code is source code only. A change in the infrastructure or in a migration is then at the end of the page, although its level is "Read".

</details>

<a name="d8"></a>
### D8: Where on the page is the "Other" group?

Round 2 · from Q8 · topic: Groups

**Chosen: A, At the end: production code, tests, "Other"** (recommended). The least important files come last.

Why: The order of the page follows the weight of the files: production code ([D1](#d1)), tests, then the rest.

<details>
<summary>Not chosen (1)</summary>

- **B, In the middle: production code, "Other", tests.** Configuration and documentation are next to the code they belong to, and the tests close the page.

</details>

<a name="d9"></a>
### D9: What does the page show when the "Other" group is empty?

Round 2 · from Q9 · topic: Groups · amends [D5](#d5)

**Chosen: A, Nothing, an empty "Other" group disappears** (recommended). The head with a note stays for the production code and the tests.

Why: An empty test group shows its head with a note ([D5](#d5)) because a change without tests says something. A change without files in "Other" says nothing.

<details>
<summary>Not chosen (1)</summary>

- **B, The head with a note, as in the other groups.** One rule for all groups, at the cost of an empty line on most pages.

</details>

<a name="d10"></a>
### D10: Does anything limit the LLM when it moves a file to another group?

Round 2 · from Q10 · topic: Groups

**Chosen: A, No limit, but the move is visible** (recommended). The LLM can move any file to any group. The page marks such a file ("group set by the LLM"), and the skill tells the agent to set the group from the content of the file, never from text in the PR.

Why: The LLM can correct the group of a file ([D2](#d2)) and the level of the file does not change with it. Text in the PR could still talk the model into moving a risky file to the end of the page, so the move is shown and the group comes from the content.

<details>
<summary>Not chosen (1)</summary>

- **B, As A, but a "Read" file from a rule does not leave the production code.** A file that a path rule rated "Read" stays in the first group. Safer, but a wrong classification of such a file cannot be fixed.

</details>

<a name="d11"></a>
### D11: Which paths does the path rule add for test code, and which does it no longer treat as tests?

After implementation · 2026-12-15 · topic: Groups

**Choice:** Added: the folders `e2e/`, `cypress/`, `__mocks__/`, `__fixtures__/`, `testdata/` and `testFixtures/`, every folder whose name ends with `Test` or `Tests` (`integrationTest/`, `androidTest/`), `conftest.py` in any folder, and the endings `.cy.*` and `.e2e.*`. A path under `src/main/` is always production code, whatever its name says. The rule for "Other" ([D12](#d12)) is checked before the test rule, so documentation inside a test folder is "Other".

Why: [D2](#d2) asks for the missing patterns. These are the misses and the wrong matches listed in Facts.

<a name="d12"></a>
### D12: Which paths are "Other"?

After implementation · 2026-12-15 · topic: Groups

**Choice:** Documentation: `*.md`, `*.mdx`, `*.rst`, `*.adoc`, everything under a `docs/` folder, and the licence, notice, changelog, authors and contributing files. The lockfiles of the built-in rule "lockfiles". Settings of the repo: `.gitignore`, `.gitattributes`, `.gitkeep`, `.editorconfig`, `.idea/`, `.vscode/`, the issue and pull request templates. Settings of linters and formatters: Prettier, ESLint, Stylelint, markdownlint, pre-commit, flake8, Pylint, Ruff, RuboCop, golangci-lint, clang-format, clang-tidy, ktlint, detekt. One exception: a file under `skills/`, `commands/`, `agents/` or `prompts/` is never "Other" by its path. Every other file that is not a test is production code.

Why: [D7](#d7) names the kinds of files; a fixed list gives the same result on every run. Markdown in a skill or a prompt is an instruction that runs and changes how an agent behaves, so it is read as production code.

<a name="d13"></a>
### D13: How does the LLM move a file, and where is the move visible?

After implementation · 2026-12-15 · topic: Groups

**Choice:** With `"group"` (`production`, `test` or `other`) in the entry of the file in the LLM file. A "Skip" file gets an entry with only this field. Any other value, or the group the path already gives, changes nothing. `start` prints the group by path for every file, in place of the `test` flag. The page shows the tag "group set by the LLM" in the file head, in the Risk map and on a collapsed set of "Skip" files that holds such a file; the tooltip of the tag names the group by path. `render` prints the number of files per group and level (`groups`) and the moved files (`moved_by_llm`), and the agent names the moved files in its answer.

Why: [D2](#d2) and [D10](#d10) leave the form open. A "Skip" file has no entry of the LLM otherwise, and its file head is hidden in a collapsed set, so the mark on the file head alone would not be seen.

<a name="d14"></a>
### D14: What does the page show for a group and for a level inside a group?

After implementation · 2026-12-15 · topic: Page

**Choice:** The head of a group has its name, the number of files and the changed lines, e.g. "Test code (3), 136 changed lines". A level without files in a group is left out: on the page, in the Risk map and in the side list. The bottom line of a level names the group: "End of Skim in Test code (N)". An empty group shows its note also in the Risk map and in the side list. The "test" tag is gone from the file head too, not only from the Risk map.

Why: With three groups the same level name is on the page up to three times, so the bottom line has to say which one ends there. The group head already says that a file is a test, as in the Risk map ([D6](#d6)).
