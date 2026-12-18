---
created: 2026-12-10
updated: 2026-12-10
status: implemented
format: 2
---

# Code review by risk, intent and evidence instead of reading every line

A new plugin, `risk-review`, with a review page on which a person reads line by line only what is risky and judges the rest by intent, evidence and the findings of the AI review.

## Context

The current `html-review` assumes that a person reads the whole diff: all files are equal and progress is Viewed per file. Most code is written by agents today, so there are more changes than anyone can read line by line. The user thinks code review should no longer mean checking every line.

Evidence was gathered before the decisions: articles from the last 3 months, material from Anthropic, OpenAI and Google, and the discussions on Hacker News. The spec settles what review consists of instead, and how the tools in this repo change.

## What the research says

- **Agreement:** the bottleneck is review, not writing. A person reading every line does not keep up with agents and is often already a formality: an approval with no comment, on an older commit.
- **The dominant answer:** review by risk. A person reads line by line the changes with a large blast radius; AI and automation check the rest. Even the strongest supporters of "the end of review" keep a person on security, money and critical systems.
- **Where the person's attention goes:** intent (whether to build it and whether the diff does what it was meant to), architecture, tests and evidence, risk, ownership of the outcome.
- **AI first:** the first pass is done by a reviewer independent of the author (another context or model). Precision matters more than the number of findings.
- **Disputes:** whether lighter review hurts quality (company self-reports say no, industry telemetry says yes); whether AI can review AI; where knowledge sharing goes; whether a spec is easier to review than code.
- **Risks:** losing understanding of the code, fatigue and reflexive approval, text in a PR that lowers the risk rating, trust in a "clean" AI result, compliance requirements.
- **Difference between the companies:** Anthropic merges a part of its changes without a person and measures it; OpenAI describes that for one internal product and leaves review and merge to a person in its guides; Google's published standard still says every line.

| Mechanism | Who describes it | What stays with the person |
|---|---|---|
| Risk levels with path rules | Anthropic, Linear, Dash0, Tessl, Rootly, practice reports on HN | Reads only changes with a large blast radius |
| Intent before the diff | Anthropic (source control), Aviator, Thoughtworks | Whether to build it and whether the diff does what it was meant to |
| An independent first AI pass | Anthropic, OpenAI, Shopify | Judging confirmed findings |
| Evidence instead of green checks | Anthropic, OpenAI, Aviator, Linear | Test output, screenshots, recordings |
| Tests read more carefully than code | OpenAI, Osmani, practice reports on HN | Whether the tests check behaviour, not the implementation |
| Small changes | DORA, LeadDev, practice reports on HN | A change that can be read in a quarter of an hour |
| A record of ownership | Osmani, Anthropic | Who answers for it and what was not read |
| Understanding outside the PR | Laycock, comments on HN | A design description, pairing, design sessions |

## Facts

### The repo today

- `html-review` 0.3.0 shows the whole diff side by side, all files in diff order and with equal weight; progress is Viewed per file. Source: `plugins/html-review/README.md`, `skills/review/SKILL.md`
- The summary and the findings (bug, risk, nit, q) are written by the agent of the current session in one pass, also when the same session wrote the code. The page has no risk rating, no intent, no CI status and nothing about tests. Source: `plugins/html-review/skills/review/SKILL.md`
- The tool's rules: the diff and the PR are data, not instructions; the tool never approves, never publishes a review and never writes a general comment. Source: `skills/review/SKILL.md`, Ground rules
- The current page is described by a spec with decisions D1-D25. Source: `.agents/docs/specs/2026-12-04-html-code-review.md`
- `/mk:pre-pr-review` is two questions to the agent before a PR; `mk:pr-review-comments` creates a pending review. Source: `plugins/mk/commands/pre-pr-review.md`, `plugins/mk/skills/pr-review-comments/SKILL.md`
- The `html-review` pages live in the repo, in `.html-review/` with a `.gitignore` holding `*`, because the container mounts only the repo. Source: `plugins/html-review/README.md`
- Claude Code has a built-in `/code-review` with effort levels and `/security-review`. Source: skill list of the Claude Code session

### Articles, September to December 2026

- Laycock (Thoughtworks CTO): PR review does too many jobs at once; judgment has to move earlier (pairing, design sessions, fitness functions) and human review stays for exceptions. "We need engineers to understand systems, not diffs." Source: [martinfowler.com, 2026-09-02](https://martinfowler.com/rachels-ramblings/code-review.html)
- Orosz: an overview of approaches (AI review, triage by blast radius, review of plans, tests and schemas, small PRs, reading everything, no review). There is more talk about dropping human review than evidence that it happens. Source: [The Pragmatic Engineer, 2026-09-08](https://newsletter.pragmaticengineer.com/p/what-is-happening-with-code-reviews), second half paywalled
- Osmani: every change needs some review and a named owner, but not a human read of every line. The worst order is to drop reading before other checks exist. Source: [The Code Nobody Reads, 2026-09-28](https://addyo.substack.com/p/the-code-nobody-reads)
- Companies with risk rules: Linear (an agent reviews every PR, the author may self-approve; author-only merges 1-4% → 53%), Dash0 (46% of merges approved automatically, a score, a dry run, protected paths), Tessl (about 75% of PRs without a person, six change types always with a person), Shopify (four gates, two isolated reviewer agents, then an engineer). Source: [Linear](https://linear.app/data/code-review), [Dash0, 2026-11-17](https://dash0.com/blog/moving-fast-with-ai-without-losing-control), [Tessl, 2026-10-16](https://tessl.io/blog/75-of-tessls-prs-now-merge-without-human-review), [Shopify, 2026-09-21](https://shopify.engineering/helix); self-reports
- Paths that always get a person in these policies: auth and permissions, billing, migrations and non-additive schema changes, CI, deploy and infra configuration, dependencies, public API. Source: [Rootly, 2026-11-17](https://rootly.com/blog/when-should-ai-be-allowed-to-approve-a-pull-request), [Linear](https://linear.app/data/code-review), The Pragmatic Engineer
- Rootly on 3,661 PRs: 90.5% of approvals had no human comment, 1.1% got a change request, 43.3% of the last approvals were on an older commit. In a back-test the AI reviewer missed three substantive problems that people had raised. Source: [Rootly, 2026-11-17](https://rootly.com/blog/when-should-ai-be-allowed-to-approve-a-pull-request)
- LeadDev survey (n=377): 82% manually review most AI code, 26% fully understand the AI code they review, 45% name review as the biggest bottleneck, 14% have consistent review standards. Source: [LeadDev AI Code Review Report 2026](https://leaddev.com/wp-content/uploads/2026/11/FINALL-AI-Code-Review-Report-2026.pdf), sponsored by CodeRabbit
- Faros telemetry (22,000 developers): merges without review +76.3%, PR size +71.8%, monthly incidents +125.4%, incidents per PR +14.5%. Source: [Faros, 2026-09-18](https://www.faros.ai/blog/ai-speed-trap-takeaways), summary of the report
- incident.io: the share of PRs with no human reviewer 12% → 43%, incidents per 1,000 PRs -60%, the total number of incidents rose. Source: [The Pragmatic Engineer, 2026-11-12](https://newsletter.pragmaticengineer.com/p/the-pulse-details-of-incidentios), company self-report
- Jain (Aviator) at QCon SF: six layers instead of line reading, 11,000 review comments turned into 64 invariants with owners. He admitted that his earlier essay on reviewing intent ignored human judgment. Mugrage: a spec is often harder to review than code. Source: [InfoQ, 2026-11-26](https://infoq.com/news/2026/11/qcon-sf-26-kill-code-review), [Thoughtworks, 2026-02-20](https://www.thoughtworks.com/insights/blog/agile-engineering-practices/where-does-the-rigor-go)
- Voices for reading: review transfers knowledge and ownership of the code, not only catches defects; approving unread code destroys both. Cognitive debt grows unnoticed behind working code and green tests. Source: [DX, 2026-08-05](https://getdx.com/blog/what-are-code-reviews-even-for/), [Niemier, 2026-06-04](https://hauleth.dev/post/review-requires-reading/), [arXiv 2610.37888](https://arxiv.org/abs/2610.37888) (abstract)

### Anthropic

- The Claude Code team: seven layers, human approval by risk (0, 1 or 2 people). "We didn't remove review. But we did move most of the reading to machines". Sensitive paths and CI files always get a person; an agent's approval never counts as a person's. Source: [How the Claude Code team does code review, 2026-10-15](https://claude.dev/blog/solving-code-review-at-anthropic/)
- What stays with the person: whether to build it at all, risky code (billing, auto-updater, CI), architecture that sets a pattern, reading the evidence (test output, screenshots, reviewer findings) and ownership of the outcome. Source: [ibid.](https://claude.dev/blog/solving-code-review-at-anthropic/)
- In early November 96% of changes landed with one person or none, about a third with no human review; reverts per 1,000 changes 4.9 → 1.6 with seven times as many changes. Source: [Our PRs doubled every 45 days, 2026-12-08](https://claude.dev/blog/our-prs-doubled-every-45-days/), self-report
- Verification by running the change; checks cannot be modified by the change they judge. `REVIEW.md` is read from the base branch, never from the PR. Source: [verification, 2026-11-16](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/), [Code Review docs](https://code.claude.com/docs/en/code-review)
- The source control team still reviews every change, but examines its intent instead of reading every line. Source: [Redesigning source control, 2026-10-13](https://www.anthropic.com/engineering/redesigning-source-control)
- Cautions: there are no circuit breakers yet that tighten approval when reverts rise; a review with no findings does not mean the code is correct; text in a PR can sway the review and lower what the PR needs; an author agent and a reviewer agent can loop (one PR went through over 50 rounds, hence a cap of three). Source: [code review](https://claude.dev/blog/solving-code-review-at-anthropic/), [shipping guide, 2026-11-24](https://claude.dev/blog/the-work-after-you-open-a-pr/)
- The product is more careful than the internal practice: Code Review "won't approve PRs", and automatic approvals (beta) are recommended to start in observe mode. Source: [Bringing Code Review to Claude Code](https://claude.com/resources/articles/code-review), [Introducing Claude Ship, 2026-11-23](https://claude.com/resources/articles/introducing-claude-ship)

### OpenAI

- The guide: an engineer delegates the first review to an agent but owns the final review and the merge; that means "reading and understanding the implications of the change". Tests written by the model have to be reviewed thoroughly. Source: [Building an AI-Native Engineering Team](https://learn.chatgpt.com/guides/build-ai-native-engineering-team), undated
- One internal product with no hand-written code: "Humans may review pull requests, but aren’t required to." The authors state that the approach should not be assumed to generalize without similar investment. Source: [Harness engineering, 2026-02-11](https://openai.com/index/harness-engineering/)
- Codex reviews 100% of PRs at OpenAI and reports only P0 and P1 (precision over the number of findings). "Over reliance is a serious risk"; the reviewer and the generator are the same model. Source: [best practices](https://learn.chatgpt.com/guides/best-practices), [A Practical Approach to Verifying Code at Scale, 2025-12-01](https://openai.com/safety-alignment/scaling-code-verification/)
- In production teams a separate Codex session tries to disprove a diagnosis or a fix, the person gets a packet with evidence (also video), and an engineer reviews and merges. Source: [Performance Factory, 2026-11-19](https://openai.com/index/how-openai-performance-factory-keeps-chatgpt-fast/), [Symphony, 2026-04-27](https://openai.com/index/open-source-codex-orchestration-symphony/)

### Google

- The published standard, from before agents: "In the general case, look at every line of code that you have been assigned to review." Source: [eng-practices](https://google.github.io/eng-practices/review/reviewer/looking-for.html), last commit 2024-09-19
- 75% of new code at Google is generated by AI and "approved by engineers". No first-party description of how that review works across the company was found. Source: [Pichai, Cloud Next, 2026-04-22](https://blog.google/innovation-and-ai/infrastructure-and-cloud/google-cloud/cloud-next-2026-sundar-pichai/)
- One Google Cloud team: the bottleneck moved to review; they stopped nitpicking style in disposable agent-written code and focused on architecture; a conditional LGTM that depends on tests; a warning against clicking Approve reflexively. Source: [When AI writes the code, who reviews it?, 2026-04-29](https://cloud.google.com/transform/when-ai-writes-the-code-who-reviews-it-cto-google-cloud)
- DORA: a "verification tax"; one approval process for all changes is inefficient; more AI adoption came with faster review (+3.1%) and lower delivery stability (-7.2%). Source: [Balancing AI tensions, 2026-03-10](https://dora.dev/insights/balancing-ai-tensions/), [Streamlining change approval](https://dora.dev/capabilities/streamlining-change-approval/), [2024 DORA report](https://cloud.google.com/blog/products/devops-sre/announcing-the-2024-dora-report)
- Security fixes: an agent writes the patch and checks it in a sandbox, people review and merge. Source: [How Google Does It, 2026-10-27](https://cloud.google.com/transform/how-google-does-it-using-agents-help-find-track-and-fix-vulnerabilities)

### Hacker News, September to December 2026

- 31 threads were read. The largest: an Ask HN about shipping AI code one does not understand (630 points, 767 comments), review in the Claude Code team (488/481), "if you stop writing code, you also get worse at reviewing it" (408/187), the Harvard study (334/471). Source: [50151036](https://news.ycombinator.com/item?id=50151036), [50122951](https://news.ycombinator.com/item?id=50122951), [50573886](https://news.ycombinator.com/item?id=50573886), [50538303](https://news.ycombinator.com/item?id=50538303)
- The split is not binary. The largest group is in the middle: read less, but by risk, and move human judgment to design and tests. Vendor posts draw the most opposition: in the thread about Anthropic about 24 of the 28 top-ranked comments were critical. Source: analysis of threads [50151036](https://news.ycombinator.com/item?id=50151036), [50122951](https://news.ycombinator.com/item?id=50122951), [50538303](https://news.ycombinator.com/item?id=50538303)
- Arguments for moving away from every line: reading does not scale with what agents produce; people were never good at catching bugs line by line and models do it better; the measure is conformance to the specification. Source: [50538303](https://news.ycombinator.com/item?id=50538303), [49857281](https://news.ycombinator.com/item?id=49857281)
- Arguments against: tests do not catch unintended behaviour an agent added, and an agent's tests are often tautological; review keeps a shared understanding of the code and accountability; a SOC 2 auditor required review by a person; some people went back to manual review. Source: [50059523](https://news.ycombinator.com/item?id=50059523), [50122951](https://news.ycombinator.com/item?id=50122951), [50151036](https://news.ycombinator.com/item?id=50151036)
- Practices reported from work: a "needs a person" tag by path (about half of the PRs), review only of breaking changes, migrations and billing, small changes ("a diff that cannot be read in 10 minutes goes back"), cross-review by two models, writing critical areas by hand, review of a working demo instead of the code. Source: [50151036](https://news.ycombinator.com/item?id=50151036), [50780860](https://news.ycombinator.com/item?id=50780860), [50538303](https://news.ycombinator.com/item?id=50538303); unverified self-reports
- Open source: bans on AI contributions (QGIS, Pop!\_OS, MicroZig, a directory of 30 projects) justified by reviewer capacity. In Torvalds's first LLM-assisted patch series the human review found a race condition. Source: [50054751](https://news.ycombinator.com/item?id=50054751), [50451102](https://news.ycombinator.com/item?id=50451102), [50090842](https://news.ycombinator.com/item?id=50090842)
- The Harvard and Jellyfish study (718 firms, a working paper): lines of code +30%, PRs +23%, review takes 49% longer, no measurable rise in closed tasks. Source: the article from thread [50538303](https://news.ycombinator.com/item?id=50538303); the paper itself was not read

### Limits of the evidence

- No controlled study was found that compares defects in agent-written code with and without a human reading the lines. Company data are "before and after" self-reports with no control, overlapping with model upgrades; some come from vendors describing their own product. Source: three research reports, session of 2026-12-10
- Three sub-agents collected and read the sources. 14 key quotes were checked a second time in the fetched copies of the pages and all matched; the rest were not re-checked. Source: session of 2026-12-10

## Rules file

The example the user saw when choosing the format ([D28](#d28)): `.agents/review-rules.toml`. Levels: `read` ("Read line by line"), `skim` ("Skim"), `skip` ("Skip"). Only `paths` and `level` decide the level ([D4](#d4)).

```
split_above = 400   # changed lines in "read" before the page proposes a split

[[rule]]
name   = "auth"
level  = "read"
paths  = ["**/auth/**", "**/security/**"]
reason = "A mistake here lets the wrong user in."

[[rule]]
name   = "generated"
level  = "skip"
paths  = ["**/generated/**", "*.lock"]
reason = "Generated, not written by hand."
```

## Out of scope

- Automatic approval and merging of PRs: the tool still approves nothing.
- Organisation policy: branch protection, required approvals, rules for the whole team in GitHub.
- Review skills from other repos and plugins.
- Changes to the current `review` skill and its page ([D1](#d1)).
- Running the tests or the code of the change by the agent ([D9](#d9)).
- Sub-agents as reviewers ([D10](#d10)).
- A user-level rules file ([D28](#d28)).

## Decision log

<a name="d1"></a>
### D1: What do we change?

Round 1 · from Q1 · topic: Scope

**Chosen: B, A new separate skill, html-review unchanged.** E.g. a triage page before the actual review. Less risk for the current page, but two tools for one activity.

Why: The current page and the `review` skill stay untouched; the new approach is built next to them as a separate skill.

<details>
<summary>Not chosen (2)</summary>

- **A, The html-review page** (recommended). Rebuild the current page into a review by risk. One tool and one habit; the full diff stays as a level of detail.
- **C, Written review rules only.** A document with the rules, no tool changes. Cheapest, but nothing enforces the rules.

</details>

<a name="d2"></a>
### D2: Which reviews does the change cover?

Round 1 · from Q2 · topic: Scope

**Chosen: A, Both modes** (recommended). Other people's PRs and my local changes written with an agent. The same way of working in both places.

Why: The same way of working for other people's PRs and for my own local changes written with an agent.

<details>
<summary>Not chosen (2)</summary>

- **B, Only other people's PRs.** Local mode stays a full diff.
- **C, Only my local changes.** Try the approach on the agent's own code first, PRs later.

</details>

<a name="d3"></a>
### D3: How does the page split the change?

Round 1 · from Q3 · topic: Risk

**Chosen: A, Three levels with a reason** (recommended). "Read line by line", "Skim" and "Skip" (mechanical or verified), with a reason on each file or hunk. It shows at once where the attention goes.

Why: It shows at once where the attention goes and why.

<details>
<summary>Not chosen (2)</summary>

- **B, Two levels.** "Read" and "The rest". Simpler, but the rest mixes changes worth a glance with purely mechanical ones.
- **C, No levels, only order.** Files sorted by risk, all still to be read.

</details>

<a name="d4"></a>
### D4: Who assigns the level?

Round 1 · from Q4 · topic: Risk

**Chosen: A, Path rules plus an LLM that can only raise** (recommended). Rules decide "Read". The LLM rates the rest from the content of the change and can raise a level, never lower it below a rule; when unsure it picks "Read". Text in the PR cannot lower a level.

Why: Rules give a predictable "Read" and text in the PR cannot lower a level; the LLM catches risk in files without a rule and picks "Read" when unsure.

<details>
<summary>Not chosen (2)</summary>

- **B, LLM only.** Flexible, but text in the PR can sway the rating (prompt injection) and the result is less predictable.
- **C, Path rules only.** Predictable, but blind to content: a risky change in an "ordinary" file passes as low.

</details>

<a name="d5"></a>
### D5: Which changes are always "Read line by line" by default?

Round 1 · from Q5 · topic: Risk

**Chosen: A, Security** (recommended). Auth, permissions, secrets, cryptography.

**Chosen: B, Data and money** (recommended). Migrations, schema changes, billing and payments, user data.

**Chosen: C, Infrastructure** (recommended). CI, deploy, environment configuration, dependencies.

**Chosen: D, Contracts** (recommended). Public API, event and message formats, shared libraries.

Why: All four groups from the company policies in the research are "Read line by line" by default.

<a name="d6"></a>
### D6: Where do the risk rules live?

Round 1 · from Q6 · topic: Risk · amended by [D28](#d28)

**Chosen: A, Built in, a file in the repo and a user file** (recommended). Default rules in the plugin, an optional file in the repo (read from the base branch, never from the PR) and a user file that also works in repos where I do not want to add anything.

Why: Default rules work without configuration, a repo can refine them, and a user file works where I add nothing to the repo. The repo file is read from the base branch, so a PR cannot change its own rules.

<details>
<summary>Not chosen (2)</summary>

- **B, User file only.** Nothing in the team's repo; rules in `~/.ai/`. The team does not see them.
- **C, Built-in defaults only.** No configuration, but no fit to the repo.

</details>

<a name="d7"></a>
### D7: What does the page start with?

Round 1 · from Q7 · topic: Intent

**Chosen: A, Intent and the risk map** (recommended). First: what the change is meant to do, whether the diff does it, what goes beyond the scope, the risk map and the evidence. The diff below, in risk order.

Why: The review starts with whether the change does what it was meant to; the diff is below, in risk order.

<details>
<summary>Not chosen (1)</summary>

- **B, The diff, as today.** Intent and risk in a side panel. A smaller change, but the habit of reading everything stays.

</details>

<a name="d8"></a>
### D8: Where does the page take the intent of the change from?

Round 1 · from Q8 · topic: Intent

**Chosen: A, PR title and description, linked issues** (recommended). Always available through `gh`.

**Chosen: B, The ticket from the PR description or the branch name** (recommended). Through MCP when available; without it the page says it did not read the ticket.

**Chosen: C, A spec in the repo** (recommended). A spec from `.agents/docs/specs/` named in the PR or matching the change: its decisions become a checklist.

**Chosen: D, In local mode: the request from the session** (recommended). What I asked the agent for in this session, and the spec it implemented.

Why: Intent from every available source; when one cannot be read, the page says so.

<a name="d9"></a>
### D9: What evidence does the page show?

Round 1 · from Q9 · topic: Evidence · amended by [D43](#d43)

**Chosen: A, CI status** (recommended). Check results from GitHub (`gh pr checks`); locally: none until something was run.

**Chosen: B, Map: changed behaviour → test** (recommended). Which tests check which changes, and a list of behaviour changes without a test.

**Chosen: C, Test assessment** (recommended). Tautological tests, or tests that check the implementation instead of the behaviour, are marked; tests are read before the code.

Why: Evidence without running code: CI status, test coverage of the changes and an assessment of the tests. Running the tests by the agent was not chosen.

<details>
<summary>Not chosen (1)</summary>

- **D, The agent runs the tests.** The strongest evidence, but slow, and in PR mode it runs someone else's code.

</details>

<a name="d10"></a>
### D10: Who does the first AI pass?

Round 1 · from Q10 · topic: AI review

**Chosen: B, The session agent in one pass, as today.** Cheap, but in local mode the author judges itself.

Why: One pass by the session agent, as today; the accepted trade-off: in local mode the author judges itself.

<details>
<summary>Not chosen (2)</summary>

- **A, Sub-agents with a fresh context** (recommended). Separate finders and a verifier; only confirmed findings reach the page. Independent of the author and less noise, but more tokens.
- **C, The built-in /code-review as the engine.** Less code of our own, but a dependency on someone else's format and levels.

</details>

<a name="d11"></a>
### D11: Which AI findings reach the page?

Round 1 · from Q11 · topic: AI review · amended by [D22](#d22)

**Chosen: A, Only confirmed bug and risk, questions when real** (recommended). Nits off by default. Precision matters more than the number of findings.

Why: Precision matters more than the number of findings; nits are off by default.

<details>
<summary>Not chosen (1)</summary>

- **B, As today: bug, risk, nit, q.** More findings, more to reject.

</details>

<a name="d12"></a>
### D12: What about mechanical changes?

Round 1 · from Q12 · topic: Page

**Chosen: A, Collapsed with a label and a reason** (recommended). E.g. "rename in 14 files". Expanded with one click.

Why: Mechanical changes do not flood the page, and one click shows them.

<details>
<summary>Not chosen (1)</summary>

- **B, Shown like the rest.** Nothing disappears from view, but it floods the page.

</details>

<a name="d13"></a>
### D13: What does "review finished" mean?

Round 1 · from Q13 · topic: Page

**Chosen: A, Viewed only for "Read"** (recommended). "Read" files need Viewed. "Skim" and "Skip" are accepted in bulk, with one click per level.

Why: Progress counts where the person really reads; the rest is accepted in bulk.

<details>
<summary>Not chosen (1)</summary>

- **B, Viewed for every file, as today.** Levels only order the files.

</details>

<a name="d14"></a>
### D14: What about a change that is too large?

Round 1 · from Q14 · topic: Page

**Chosen: A, A warning and a proposed split** (recommended). Above a threshold for the "Read" part the page proposes a split before the review: in a PR as a comment to the author, locally as a split plan.

Why: A "Read" part that is too large is a signal to split the change before the review.

<details>
<summary>Not chosen (2)</summary>

- **B, A warning only.** Information, no proposal.
- **C, No limit.** Every size treated the same.

</details>

<a name="d15"></a>
### D15: How does the page help to understand the change?

Round 1 · from Q15 · topic: Understanding

**Chosen: B, The description plus check questions.** Also 2-3 questions before the review ends. Stronger against losing understanding, but slower.

Why: The design description and the check questions are there to protect against losing understanding of the code.

<details>
<summary>Not chosen (2)</summary>

- **A, A description of the design of the change** (recommended). Briefly: how it works, which decisions were made and what one has to know to maintain it.
- **C, Only a summary, as today.** No change.

</details>

<a name="d16"></a>
### D16: Does the review record what the person read?

Round 1 · from Q16 · topic: Record

**Chosen: A, Yes, on the page and in the prompt** (recommended). "Line by line: …, skimmed: …, accepted on evidence: …". Nothing goes to the PR.

Why: The record of what was read stays with the reviewer; nothing goes to the PR.

<details>
<summary>Not chosen (2)</summary>

- **B, As A, plus a text to paste into the PR.** A ready sentence for the author at "Finish your review". Open to the team, but unusual.
- **C, No.** No record.

</details>

<a name="d17"></a>
### D17: Where does the new skill live?

Round 2 · from Q17 · topic: Skill

**Chosen: C, A new plugin.** Full independence, but a third plugin and a copy of the code.

Why: Full independence from `html-review`; the accepted cost: a third plugin and a copy of the diff, comment and payload code.

<details>
<summary>Not chosen (2)</summary>

- **A, In the html-review plugin, as a second skill** (recommended). Shares the diff, comment and PR payload code. The `review` skill and its page stay unchanged ([D1](#d1)).
- **B, In the mk plugin.** Next to the other personal skills; the diff code has to be copied or called from another plugin.

</details>

<a name="d18"></a>
### D18: What is the new skill called?

Round 2 · from Q18 · topic: Skill · amended by [D27](#d27)

**Chosen: A, risk-review** (recommended). Says how it differs from `review`: review by risk.

Why: The name says how the new skill differs from `review`.

<details>
<summary>Not chosen (2)</summary>

- **B, triage.** Short, but suggests only the split, without reading and comments.
- **C, guided-review.** Stresses guiding through the change.

</details>

<a name="d19"></a>
### D19: How does the new page relate to the review page?

Round 2 · from Q19 · topic: Page

**Chosen: C, One new page with everything, its own folder and state.** Nothing in common with `review`; comments are written in one place or the other.

Why: The new page has its own folder and state and shares nothing with `review`; comments on one change are written on one of the pages.

<details>
<summary>Not chosen (2)</summary>

- **A, One new page with everything, shared folder and state** (recommended). Intent, risk map, evidence, the diff by level, comments and the prompt. Shares the review folder with the `review` skill, so comments and Viewed are shared and one can switch to the full diff.
- **B, An overview with links only.** Intent, map and evidence on the new page; the diff and comments stay on the `review` page.

</details>

<a name="d20"></a>
### D20: Does a level apply to a file or to a hunk?

Round 2 · from Q20 · topic: Risk

**Chosen: A, A file, with the risky parts marked** (recommended). A file with one risky part is "Read" as a whole, and the reason points to that part. A simple page and a simple Viewed.

Why: A simple page and a simple Viewed; the reason on the file points to the risky part. Refines [D3](#d3).

<details>
<summary>Not chosen (1)</summary>

- **B, A hunk.** More precise: in one file a part is "Read" and a part "Skip". Viewed and the page layout get complicated.

</details>

<a name="d21"></a>
### D21: Who can assign "Skip"?

Round 2 · from Q21 · topic: Risk

**Chosen: A, Deterministic detection only** (recommended). A rename with no content change, a whitespace-only change, lockfiles, generated files by markers and rules. The LLM gives "Skim" at the lowest. Text in the PR cannot hide a change.

Why: Text in the PR cannot hide a change: only deterministic detection gives "Skip", and the LLM gives "Skim" at the lowest. Refines [D4](#d4) and [D12](#d12).

<details>
<summary>Not chosen (1)</summary>

- **B, The LLM too, with a reason.** Catches more mechanical changes, e.g. the same rename in many files, but can be wrong or give in to the PR text.

</details>

<a name="d22"></a>
### D22: What does a "confirmed finding" mean with one agent pass?

Round 2 · from Q22 · topic: AI review · amended by [D41](#d41) · amends [D11](#d11)

**Chosen: A, A second check in the code, with evidence** (recommended). After collecting the findings the agent checks each one again in the code around the change and writes down the evidence: a scenario in which it breaks, or the lines. Findings without evidence are dropped.

Why: Without a separate verifier ([D10](#d10)) a finding is confirmed when the agent checked it a second time in the code and wrote down the evidence; the rest is dropped.

<details>
<summary>Not chosen (1)</summary>

- **B, No separate step.** Limiting to bug and risk is enough.

</details>

<a name="d23"></a>
### D23: How do the check questions work?

Round 2 · from Q23 · topic: Understanding

**Chosen: A, Self-check** (recommended). 2-3 questions with the answer hidden until revealed. They do not block the end of the review.

Why: The questions are for checking one's own understanding and do not block the review. Refines [D15](#d15).

<details>
<summary>Not chosen (2)</summary>

- **B, Answers go into the prompt.** I type the answers, and after the prompt is pasted the agent says what does not match.
- **C, They block the end of the review.** Without answers the review is not finished.

</details>

<a name="d24"></a>
### D24: From how many changed lines in "Read" does the page propose a split?

Round 2 · from Q24 · topic: Page

**Chosen: A, 400** (recommended). The middle value.

Why: A split is proposed from 400 changed lines in "Read"; the threshold can be changed in the rules. Refines [D14](#d14).

<details>
<summary>Not chosen (2)</summary>

- **B, 200.** Stricter, more frequent split proposals.
- **C, 800.** Only really large changes.

</details>

<a name="d25"></a>
### D25: Where are the rule files?

Round 2 · from Q25 · topic: Risk · outcome: deferred

> Note: And why not .agents/\<something>/review-rule-1.md?

Why: The note asks about another layout: a folder in `.agents/` with one rule per Markdown file. The question came back in the next round ([D26](#d26)).

<details>
<summary>Options (2)</summary>

- **A, .agents/review-rules.toml and \~/.ai/html-review/rules.toml** (recommended). In line with the `.agents/` convention in the repo and `~/.ai/` for user files.
- **B, .github/review-rules.toml and \~/.ai/html-review/rules.toml.** Next to CODEOWNERS, more visible to the team.

</details>

<a name="d26"></a>
### D26: How are the risk rules written?

Round 3 · from Q26 · topic: Risk · outcome: deferred

> Note: What would such a TOML look like?

Why: The note asks what the TOML file would look like. The question came back in the next round with an example of both formats ([D28](#d28)).

<details>
<summary>Options (3)</summary>

- **A, A folder of Markdown rules with front matter** (recommended). `.agents/review-rules/<name>.md` in the repo and `~/.ai/risk-review/rules/<name>.md` for the user. Front matter: `paths` (globs) and `level`. Body: why and what to check; the page shows it as the reason and the LLM gets it as guidance. The size threshold in a separate settings file in that folder.
- **B, One TOML file.** `.agents/review-rules.toml` and `~/.ai/risk-review/rules.toml`. Everything in one place, but no description of what to check.
- **C, One Markdown file with a table of rules.** `.agents/review-rules.md`: a table of globs and levels, the description below. One file to read, but parsing a table is fragile.

</details>

<a name="d27"></a>
### D27: What are the plugin and the command called?

Round 3 · from Q27 · topic: Skill · amends [D18](#d18)

**Chosen: A, Plugin risk-review, command /risk-review:review** (recommended). The plugin carries the name, the skill inside is called `review`, as in `html-review`. The prompt from the page starts with `/risk-review:review apply`.

Why: The plugin carries the name `risk-review`; the skill inside is called `review`, as in `html-review`.

<details>
<summary>Not chosen (1)</summary>

- **B, Plugin risk-review, command /risk-review:risk-review.** The skill literally as in [D18](#d18), but the name repeats in the command.

</details>

<a name="d28"></a>
### D28: How are the risk rules written?

Round 4 · from Q28 · topic: Risk · amends [D6](#d6)

**Chosen: B, One TOML file.** `.agents/review-rules.toml` and `~/.ai/risk-review/rules.toml`. All rules and the threshold visible at once; the reason is one sentence, with no checklist.

> Note: `.agents/review-rules.toml` is enough, `~/.agents/review-rules.toml` is not needed.

Why: All rules and the threshold in one file in the repo, in the form shown in [Rules file](#rules-file). There is no user-level file: the rules are the built-in defaults plus `.agents/review-rules.toml`, which changes [D6](#d6) in that part.

<details>
<summary>Not chosen (2)</summary>

- **A, A folder of Markdown rules with front matter** (recommended). `.agents/review-rules/<name>.md` in the repo and `~/.ai/risk-review/rules/<name>.md` for the user. Room for the reason and a checklist; more small files. The size threshold in a separate settings file in that folder.
- **C, TOML with the rules, descriptions in Markdown next to it.** Levels and globs in `.agents/review-rules.toml`; a rule can point to an `.md` file with a checklist. One place for the rules and full descriptions, but two formats.

</details>

<a name="d29"></a>
### D29: Where do the review folder and the browser state live?

After implementation · 2026-12-10 · topic: Page

**Choice:** `.risk-review/` in the repo root, one review per repo or worktree, with a `.gitignore` holding `*`. With `RISK_REVIEW_HOME` set: `$RISK_REVIEW_HOME/<owner>/<repo>/pr-<n>/` or `…/branch-<name>/`. The browser state is in localStorage under `risk-review:<review>`.

Why: [D19](#d19) asks for an own folder and state but names neither. The layout is the one html-review uses, so the page also works in a container that mounts only the repo.

<a name="d30"></a>
### D30: In what order do the rules apply, and how are paths matched?

After implementation · 2026-12-10 · topic: Risk

**Choice:** The rules of `.agents/review-rules.toml` top to bottom, then the built-in rules; the first rule that matches counts. A rule matches the new or the old path of a file. Globs work like in `.gitignore` (`**` crosses folders, `*` stays in one, a pattern without `/` matches the name in any folder) and ignore case.

Why: [D6](#d6) says the repo refines the defaults, so its rules come first and can also lower a built-in level. First match is the easiest order to predict from the file.

<a name="d31"></a>
### D31: What when a "read" rule and a mechanical change meet?

After implementation · 2026-12-10 · topic: Risk

**Choice:** The "read" rule holds: a pure rename or a whitespace-only change in such a path is "Read line by line". In every other case the mechanical detection gives "Skip", also when a rule says "Skim".

Why: [D4](#d4) (rules decide "Read") and [D21](#d21) (mechanical changes are "Skip") meet here and neither settles it. Renaming a migration or a CI workflow changes behaviour without changing content, so the cautious level wins.

<a name="d32"></a>
### D32: What are the built-in rules?

After implementation · 2026-12-10 · topic: Risk

**Choice:** Two "skip" rules, checked first: lockfiles (`package-lock.json`, `yarn.lock`, `poetry.lock`, `go.sum`, `*.lock` …) and generated paths (`**/generated/**`, `*.min.js`, `*.pb.go`, `*_pb2.py` …). Then four "read" rules, one per group of [D5](#d5): security, data and money, infrastructure, contracts, each a list of common folder and file names. The lists are `BUILTIN_RULES` in `plugins/risk-review/scripts/risk_review.py`.

Why: [D5](#d5) names the groups and [D21](#d21) names lockfiles and generated files; the globs had to be chosen. A repo that needs other paths adds them in its rules file.

<a name="d33"></a>
### D33: What level does a change to the rules file itself get?

After implementation · 2026-12-10 · topic: Risk

**Choice:** Always "Read line by line". No rule of the repo lowers it.

Why: The file decides how every later review is sorted, so a change to it is read.

<a name="d34"></a>
### D34: What counts as a whitespace-only change?

After implementation · 2026-12-10 · topic: Risk

**Choice:** Every hunk has the same words in the same order on both sides, so only the amount of whitespace and the line breaks differ. Whitespace that appears or disappears between two characters is a change. In files where indentation carries meaning (Python, YAML, Makefile and similar) only trailing whitespace and blank lines may differ.

Why: [D21](#d21) names the case, not the test. Words glued together or split apart, and indentation in such files, can change what the code does.

<a name="d35"></a>
### D35: Which generated-file marker counts?

After implementation · 2026-12-10 · topic: Risk

**Choice:** `@generated`, `DO NOT EDIT`, `Code generated by` or `auto-generated` on an unchanged line among the first 5 lines of the file. A marker the change adds does not count.

Why: [D21](#d21): text in the change cannot hide a change, so the marker has to be there before the change.

<a name="d36"></a>
### D36: Where is the rules file read from in each mode, and what about a broken file?

After implementation · 2026-12-10 · topic: Risk

**Choice:** PR mode: from the base branch, through the GitHub API. Local mode: from the merge-base with the default branch. A rule that is not valid is left out and the page shows the error; a file that is not valid TOML leaves only the built-in rules.

Why: [D6](#d6) says "from the base branch, never from the PR"; local mode needed the same guarantee. A broken file should neither stop the review nor lower a level without notice.

<a name="d37"></a>
### D37: What level does a file get that nobody rated?

After implementation · 2026-12-10 · topic: Risk

**Choice:** "Read line by line". A "skip" from the LLM counts as no level. `render` lists such files so the agent can rate them. Files the script rated "Skip" need no LLM entry; the agent writes one only to raise the level.

Why: [D4](#d4): when unsure, "Read". Reading lockfiles and generated files costs tokens and [D21](#d21) keeps the LLM away from "Skip" anyway.

<a name="d38"></a>
### D38: In what order are files shown inside a level?

After implementation · 2026-12-10 · topic: Page

**Choice:** Test files first, found by path (`tests/`, `test_*.py`, `*.test.ts`, `*Test.kt` …), then the order of the diff.

Why: [D9](#d9): tests are read before the code.

<a name="d39"></a>
### D39: What happens to the review when the diff changes?

After implementation · 2026-12-10 · topic: Page

**Choice:** Intent, evidence and design stay from the newest version that has them, marked "written for version N", until the agent writes them again (`start` reports `needs_overview`). Per-file entries carry over while the content of the file is unchanged. A file whose diff changed loses Viewed or its bulk acceptance and shows what changed since.

Why: No decision covered a second version. A small fix should not empty the top of the page, and an acceptance must not outlive the content it was given for.

<a name="d40"></a>
### D40: Who writes the split proposal and how does it reach the author?

After implementation · 2026-12-10 · topic: Page

**Choice:** The agent writes it into the LLM file when `render` reports the "Read" part above the limit: 2 to 5 parts in merge order. The page shows it in the Risk map, and a button adds it as a comment on the whole review. In PR mode the tool does not post that comment: the agent gives the English text for the user to add in GitHub. In local mode it is a plan, and the agent splits the branch only after the user confirms.

Why: [D14](#d14) names the two forms but not the path. The tool never posts a general review comment, and rewriting branches is the user's call.

<a name="d41"></a>
### D41: Does a question need evidence, and who enforces the filter?

After implementation · 2026-12-10 · topic: AI review · amends [D22](#d22)

**Choice:** A question needs none. The script drops every finding that is not a bug, a risk or a question, and every bug or risk without `evidence`; `render` reports how many were dropped. The evidence is shown under the finding.

Why: [D11](#d11) keeps real questions, and a question is what is left when there is no proof. Enforcing it in the script means an unconfirmed finding cannot reach the page.

<a name="d42"></a>
### D42: What does the script collect about the intent?

After implementation · 2026-12-10 · topic: Intent

**Choice:** `intent-v<N>.json`: the PR title, description and linked issues, in local mode the commit subjects, ticket keys found in the branch name and in those texts, and spec paths named there or changed in the diff. The agent reads the tickets and specs; a source it could not read is listed on the page as not read.

Why: [D8](#d8) lists the sources; this is the part of them a script can gather without judging.

<a name="d43"></a>
### D43: Where does the CI status come from?

After implementation · 2026-12-10 · topic: Evidence · amends [D9](#d9)

**Choice:** From `statusCheckRollup` of `gh pr view`, not from `gh pr checks`, refreshed on every `start`. Linked issues are read through the GraphQL API.

Why: `gh pr checks --json` and the linked-issues field of `gh pr view` are missing in older gh versions. The data is the same.

<a name="d44"></a>
### D44: Is the record in the prompt when there are no comments?

After implementation · 2026-12-10 · topic: Record

**Choice:** No. The prompt exists only when there are comments to send, and every prompt carries the record. The record is always on the page. On apply the agent repeats it in the answer and never puts it into a PR comment, the payload or the code.

Why: [D16](#d16): on the page and in the prompt, nothing to the PR. Without comments there is nothing to apply.
