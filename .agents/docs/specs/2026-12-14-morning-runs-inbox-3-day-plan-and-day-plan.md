---
created: 2026-12-14
updated: 2026-12-14
status: implemented
format: 2
---

# daily-workflow: Morning runs the Inbox, the 3-day plan and the day plan in order

`/daily-workflow:morning` becomes the one command for the morning. Today's `morning` skill (the day plan) gets a new name, and the 3-day plan enters the plugin as a new skill.

## Context

Three things follow each other in the morning: emptying the Inbox, spreading the cards over the next three days and the plan for today. Today these are three separate commands, and one of them (the 3-day plan) is a skill in another repo. The user wants one command, `/daily-workflow:morning`, that runs them in order.

- Today's `morning` skill (the day plan) gets another name, and the name `morning` moves to the skill that ties everything together.
- The 3-day plan enters the plugin from the skill in `plan-3-days.zip`.
- The order is fixed: Inbox, 3-day plan, day plan. Each next step reads from Notion what the previous one set.
- Each skill also works on its own, as today.
- One person uses the plugin: no migration and no aliases for the old commands.
- The repo is public: the skill from the zip enters without data from the other repo (database ID, project keys, names). Their place is `~/.ai/worklog/config.toml`, and examples use neutral names.

## Facts

### The plugin today

- The plugin has three skills: `morning` (the day plan; modes: no argument, `update`, `home`, `apply <file>`), `inbox` (capture and processing, `process`, `apply <file>`, `knowledge`) and `worklog`. Source: `plugins/daily-workflow/skills/*/SKILL.md`
- `morning` has three reference files: `sources.md`, `gtd-rules.md`, `plan-schema.md`. `inbox` reads `../morning/references/gtd-rules.md`. Source: `skills/inbox/SKILL.md:19`
- The prompt from the day plan page is `/daily-workflow:morning apply <file>`; tests check it. The prompt from the Inbox page is `/daily-workflow:inbox apply <file>`. Source: `scripts/wl/assets/plan.js:148`, `tests/plan_logic.test.js:47`, `tests/test_worklog.py` (6 places), `scripts/wl/assets/inbox-logic.js:138`
- "morning" as the skill name is also in the plugin README (8), `plugin.json` (description and keyword), `config.example.toml` (2), `marketplace.json`, the main README, `skills/inbox/SKILL.md`, `processing.md` and one docstring. The `stage: "morning"` field of the plan JSON is the stage before the daily, not the skill name. Source: `grep -rci morning`, 2026-12-14; `scripts/wl/plan.py:219`
- `render-plan` renders every `plans/*.json` again and copies `plan.js`, so old pages get the new prompt at the next render. A 3-day plan file placed in `plans/` would be rendered as a day plan. Source: `scripts/wl/plan.py:519-531`
- The day plan page already has dragging of cards between columns (the Board view). Source: `scripts/wl/assets/plan.js`; spec `2026-12-08-plan-page-kanban-board`
- The environment has a skill `anthropic-skills:morning`. Earlier decision: the name `morning`, always with the `daily-workflow:` prefix, no general phrases in the description. Source: spec `2026-11-27-rename-briefing-to-morning`, D4
- No skill in the repo runs another skill today; `inbox` only reads the other skill's reference file by a relative path. Source: `grep` over `plugins/*/skills`, 2026-12-14

### The skill from the zip

- The zip holds `SKILL.md` and `template.html`: the 3-day plan as an html-spec with one round. The page has a board `<local-estimate-board>` with cards `<local-card>`: a backlog, three days with heavy / light zones, capacity colours, filters, a "Done / outdated" bucket, a question about the backlog cards and a question about Deep Work. Source: `plan-3-days.zip`
- `template.html` from the zip uses the board tags and their attributes (`days`, `capacity`, `buckets`, `catalog`, `filters`; on a card `p1`, `preset`, `highlight`, `est`, `meta`, `href`), but does not define them: it loads `assets/local-components.js`. That file is in the `notion` folder, added to the session later; the skill and the template in that folder are identical to the zip. The `local-components.js` of this repo has 8 lines and no component. Source: zip, `template.html`; `diff` of the zip with `notion/.claude/skills/plan-3-days`, 2026-12-14; `.agents/docs/specs/assets/local-components.js`
- The board component has 426 lines and two elements: `local-estimate-board` and `local-card`. In days mode it draws each day as a box with two zones side by side and computes the capacity rule: orange at one light card over the limit, red at two or at a heavy card over the maximum. It has a backlog with filters (text, category, priority, PR, weight), buckets under the days, a preset applied once per browser, P1 and ★ marks, a link to Notion, and clicking a card and then a zone as a replacement for dragging. The labels are in Polish, written into the code. Source: `notion/.agents/docs/specs/assets/local-components.js` (untracked folder with real data; not copied into the repo)
- The component is tied to html-spec: each card has a hidden `<spec-question>` with an option for every zone, its place on the board is the answer to that question saved in the html-spec localStorage, and `<spec-prompt>` builds the prompt. It has no time bar, no Work / Home split and no deadline marks. Source: `local-components.js`: `connectedCallback` (hidden questions), `_move`, `_refresh`
- The skill refers to the "Reminder horizon" rule from the other repo's `AGENTS.md`: only the cards of the current plan have a Reminder; Next Actions cards with a priority get no Reminder beyond the plan, because priority decides about entering the next plan; the Reminder stays on ♻️ Recurring, Calendar, Waiting for and In progress cards, and hard deadlines go to Due Date. The plugin's `gtd-rules.md` does not have this rule. Source: `notion/AGENTS.md`, Planning rules; `grep` in `skills/morning/references/gtd-rules.md`, 2026-12-14
- Day capacity: 2 heavy + 3 light, 1 + 5 or 0 + 7. Heavy is ≥ 2 🍅 or deep focus, light is ≤ 1 🍅. The day colour is information only: an overloaded day is accepted without questions and without a second round. Source: zip, `SKILL.md`, Capacity
- The board gets the not-Done cards with a Reminder or Due Date up to today + 6 days, or with Status Today / Today candidates / In progress. ♻️ Recurring, Agenda, Waiting for and Calendar stay off the board. Source: zip, `SKILL.md`, section 1
- At the start only Today / In progress cards stand on the first day, the rest is in the backlog. Source: zip, `SKILL.md`, section 2 (`preset`)
- A filled plan page from real use (an example added in the session) shows the board input: one `<local-card>` per card with its own `qid`, so the choice for each card goes into the prompt as the answer to a hidden question; the day note lists meetings, the existing Deep Work block and hard deadlines. The page does not define the board, it loads `assets/local-components.js`. Source: example plan page, untracked, with real data; not copied into the repo
- In this example every card has `preset` on the day of its Reminder (all three days), although `SKILL.md` from the zip describes `preset` only for Today / In progress cards. There is no Deep Work question, because a block with the marker already existed. The plan starts on the next working day, because the workday had ended. Source: example plan page, Facts section and `preset` attributes
- A mockup of six board layouts (A Columns, B Zones, C Time, D List, E Slots, F Zones + time) and eight extras switched on separately in layout F, on made-up cards, with as many cards per day as the example. Source: `~/.ai/worklog/mockups/plan-3-days-2026-12-14.html`, outside the repo
- Patterns from other tools that the extras build on: a counter of planned time above the day list and rolling over of unfinished tasks (Sunsama); a limit in the column header as a "count / limit" counter, red when exceeded and advisory only (WIP limits in kanban boards); a limit line and a red part above it in workload views; a mark for every day a task was postponed (Amazing Marvin); planning as much as was finished lately ("yesterday's weather" from XP); a separate work date and hard deadline (Todoist, Things). Source: web search, 2026-12-14: help.sunsama.com, experienceleague.adobe.com (Workfront), confluence.atlassian.com (capacity view), help.amazingmarvin.com, martinfowler.com/bliki/YesterdaysWeather.html, todoist.com/help
- The pasted prompt with the answers is consent and is applied in the same turn: the first day gets Status Today and a Reminder, the second and third Next Actions and a Reminder, the bucket Status Done, the backlog according to the answer (by default no Reminder), and Deep Work blocks with the marker are created in the calendar. Source: zip, `SKILL.md`, sections 3-4
- The skill hardcodes things from the other repo: the Notion database ID, the Jira project key as the definition of deep focus, references to that repo's `AGENTS.md`, spec file names and the Polish language of the page. In the plugin their counterparts are in the config: `[notion].data_source`, `[worklog].jira_project_keys`, `[deep_work]`. Source: zip, `SKILL.md`; `config.example.toml`
- Before handing over the page the skill checks it in a browser (Playwright). The plugin's pages are built by a renderer with tests and have no such step. Source: zip, `SKILL.md`, section 2; `tests/`

### The order and the places where the skills disagree

- Two of the three steps end with a page the user works on and a prompt pasted back: the Inbox page and the board. Every `apply` ends the turn with a summary. Source: `skills/inbox/SKILL.md`, Apply; zip, `SKILL.md`, section 3
- The day plan picks the tasks itself: max 4 (1 deep focus, 1 heavy, 2 light), and max 3 on days without a sprint ticket. It saves the pick as a Reminder, the Status stays Next Actions. Source: `skills/morning/references/gtd-rules.md:48-55`
- The day plan proposes, with consent, two changes in Notion: the Reminders of today's tasks and cards for sprint tickets without a card. Jira is a source of the day plan only. Source: `gtd-rules.md:55`, `gtd-rules.md:71`; `sources.md:42`
- Today's rule for such a card covers one ticket, the one in the deep focus slot: Category Work, the ticket URL, Estimate None, Reminder on the first day of the slot, Due Date on the last. Source: `gtd-rules.md:55`
- Deep Work in the day plan: the skill picks a window; when there is a daily today, the block is only proposed and `update` creates it. Before creating it, the skill looks for today's event with the marker and moves it. Source: `skills/morning/SKILL.md:46`, Calendar block
- Today only the day plan reads the Jira sprint: tickets assigned to the user, from open sprints, not Done, ordered by priority and last change. Inbox capture has three sources (Slack, GitHub, Gmail) and skips candidates whose URL already has a card in Notion. Source: `skills/morning/references/sources.md:42-48`; `skills/inbox/references/capture.md`; `skills/inbox/SKILL.md`, Capture, step 4
- The day plan takes its candidates from the Top and Overdue views (Reminder ≤ today), so after the board it sees what the board set. Source: `gtd-rules.md:41-46`

## Out of scope

- Migration and aliases: the old command name of the day plan stops working, old prompts are fixed by hand.
- Inbox capture and processing, except the new source from [D7](#d7) and [D14](#d14).
- Resuming the chain after compaction or in another session ([D3](#d3)).
- The `update`, `home` and `apply` modes of the day plan, except the command name and what follows from the decisions.
- Day capacity in the zones (2 + 3, 1 + 5, 0 + 7) and its colours: they come from the zip unchanged. The time bar and the Home counter from [D9](#d9) and [D10](#d10) are extra signals.
- Board extras that were not chosen in [D10](#d10): drop preview, changes and undo, day timeline, keys, postponed count, usual pace.
- The path `~/.ai/worklog/plans/` and the `stage` field of the day plan.
- Work Logger (hooks), the `worklog` skill and the knowledge base.
- Existing specs and their titles in `INDEX.md`.
- The skill and the board component in the other repo: they stay as they are ([D12](#d12)).

## Decision log

<a name="d1"></a>
### D1: How to name the two skills: the day plan (today's `morning`) and the 3-day plan?

Round 1 · from Q1 · topic: Names

**Chosen: A, plan-day and plan-3-days** (recommended). The names share a beginning, and `plan-3-days` is the name from the zip.

Why: Recommendation accepted: `/daily-workflow:plan-day` and `/daily-workflow:plan-3-days`. The `update`, `home` and `apply` modes stay with the day plan, and `morning` has no modes.

<details>
<summary>Not chosen (3)</summary>

- **B, day and three-days.** Shortest to type: `/daily-workflow:day update`.
- **C, today and plan-3-days.** The day plan named after what it is about. The names do not form a pair.
- **D, day-plan and three-day-plan.** Nouns, as in the plugin's texts ("the day plan").

</details>

<a name="d2"></a>
### D2: What is the 3-day plan page in the plugin?

Round 1 · from Q2 · topic: 3-day plan · outcome: dropped

**Chosen: Other.**

> Note: but there is template.html?

Why: The note is a question, not a choice. `template.html` from the zip is a page template that only uses the board tags; their code is in the other repo's `local-components.js`. The question returns with this explanation as Q10 ([D11](#d11)).

<details>
<summary>Not chosen (2)</summary>

- **A, A worklog page, like the Inbox and the day plan** (recommended). JSON and HTML in `~/.ai/worklog`, the board in the plugin's assets, an `apply` prompt with one line per card. Works from any repo and without html-spec, and the JSON in the Worklog repo is the history of the plans. I write the board from scratch from the zip's description; if you attach `local-components.js` from the other repo, I move it over.
- **B, Stays an html-spec, as in the zip.** Least work, but `morning` then works only in a repo that has html-spec and this board, and the plan lands there as a spec.

</details>

<a name="d3"></a>
### D3: How does `morning` know that it should go on after the prompt from the page is pasted?

Round 1 · from Q4 · topic: Morning

**Chosen: C, Session memory only.** The `morning` skill tells the session to go on after every `apply`. Nothing to build, but it is lost after compaction and when the prompt is pasted in another session.

Why: The simplest version chosen: nothing to build in the pages or in state. The `morning` skill tells the session to start the next step after every `apply`. After compaction or in another session the chain does not resume, and the next step is run by hand with its own command.

<details>
<summary>Not chosen (2)</summary>

- **A, The prompt copied from the page says it** (recommended). A page made by `morning` has the next step in its JSON, the prompt gets one more line, and `apply` starts that step after its summary. Works after compaction and in another session; a page made outside `morning` starts nothing.
- **B, A state file in the Worklog.** `morning` saves the day and the step in `~/.ai/worklog/state/`, and every `apply` of the Inbox and of the 3-day plan reads it. The pages stay unchanged, but an `apply` of an older page on the same day also pulls the chain.

</details>

<a name="d4"></a>
### D4: Which steps run every morning?

Round 1 · from Q5 · topic: Morning

**Chosen: A, Always all three** (recommended). A step with nothing to show (an empty Inbox after capture, no cards for the board) is skipped without a page and the chain goes on.

Why: Recommendation accepted: a fixed order every morning, and an empty step does not stop the chain.

<details>
<summary>Not chosen (2)</summary>

- **B, The 3-day plan only when today has no plan yet.** On the second and third day of the previous plan `morning` goes from the Inbox straight to the day plan. Less clicking, but new cards from the Inbox wait for the next planning.
- **C, morning asks at the start.** One question with the three steps ticked; you untick what to skip.

</details>

<a name="d5"></a>
### D5: Where do the cards stand on the board at the start?

Round 1 · from Q6 · topic: 3-day plan

**Chosen: A, On the day of their Reminder** (recommended). A card with a Reminder on one of the three days starts on that day (zone by estimate), Today / In progress cards on the first day, the rest in the backlog. Yesterday's plan is the starting point, you move only what changed.

Why: Recommendation accepted: with daily planning, yesterday's layout is the starting point. This changes the zip's rule, where only Today / In progress cards were laid out at the start.

<details>
<summary>Not chosen (1)</summary>

- **B, As in the zip: only Today / In progress on the first day.** The rest starts in the backlog, so every morning you lay the cards out again.

</details>

<a name="d6"></a>
### D6: Who picks today's tasks once the board has laid out the cards?

Round 1 · from Q7 · topic: Day plan

**Chosen: A, The board** (recommended). The day plan takes as today's tasks exactly the cards with Status Today / In progress or with a Reminder on today; it adds nothing, drops nothing and proposes no Reminders. The limit of 4 tasks leaves `gtd-rules.md`, the board capacity replaces it. The day plan adds the rest: review, Needs attention, meetings, the day timeline, the daily update.

Why: Recommendation accepted: one rule per day. The day plan does not pick tasks and proposes no Reminders; the board capacity replaces the limit of 4 tasks from `gtd-rules.md`.

<details>
<summary>Not chosen (2)</summary>

- **B, The day plan picks once more.** From the first day's cards it takes at most 4 by the current limits and shows the others separately. Two rules for the same day.
- **C, The board, and the day plan warns.** Like A, plus one line in the plan when the day exceeds the old limit of 4 tasks.

</details>

<a name="d7"></a>
### D7: When is the Notion card created for a sprint ticket that has none?

Round 1 · from Q8 · topic: Day plan

**Chosen: B, In Inbox capture.** A sprint ticket without a card becomes an Inbox entry, goes through the Inbox page and then through the board. One place where cards are created, but one more entry to click.

Why: Cards are created in one place: Inbox capture gets a new source, the Jira sprint. The ticket goes through the Inbox page and is on the board the same morning. The day plan no longer proposes cards for tickets.

<details>
<summary>Not chosen (2)</summary>

- **A, Before the board, without asking** (recommended). The 3-day plan step reads the sprint from Jira and creates the missing cards the way capture creates Inbox cards: only new cards, no changes to existing ones. The ticket is on the board as a deep focus card.
- **C, As today: in the day plan, with consent.** The consent rules stay unchanged; the ticket gets onto the board only the next morning.

</details>

<a name="d8"></a>
### D8: Who sets the Deep Work block?

Round 1 · from Q9 · topic: Deep Work

**Chosen: A, The board plans, the day plan guards today's** (recommended). The board asks about the windows for the three days and creates the blocks. When today already has a block with the marker, the day plan shows it as planned and picks no other window; `update` after the daily may move it. When today has no block, the day plan works as now.

Why: Recommendation accepted: one block per day, planned on the board. The day plan does not create a second one and picks no other window.

<details>
<summary>Not chosen (2)</summary>

- **B, Only the day plan.** The Deep Work question leaves the board, the block is created every day as now.
- **C, Only the board.** The day plan and `update` neither create nor move the block, they only show it.

</details>

<a name="d9"></a>
### D9: Which board layout?

Round 2 · from Q12 · topic: 3-day plan

**Chosen: F, Zones + time** (recommended). Layout B with the time bar from C above every day: the zones count cards (2 + 3, 1 + 5, 0 + 7), and the bar compares the planned 🍅 with the free time between meetings. Two signals at once, so the day header is taller.

> Note: I like B, but a counter above the day like in C would be nice

Why: Layout F from the mockup chosen: the zones from B and the time bar from C above every day. Option F came from this note and was shown in the mockup before the extras were chosen. It assumes a board written in the plugin ([D12](#d12)).

<details>
<summary>Not chosen (5)</summary>

- **A, Columns.** Three day columns. You drop a card on a day, and heavy / light follows from the estimate. Three drop targets, so dragging is fastest; you cannot mark a small card as heavy.
- **B, Zones.** Like today's board: each day has a heavy zone and a light zone, and you pick the zone when dropping. Six drop targets.
- **C, Time.** Days as lanes. A card is as wide as its estimate, and the bar compares the planned 🍅 with the free time between meetings and gives the day its colour. Changes the capacity rule from card count to time.
- **D, List.** No dragging: a row per card, buttons or keys set the day. Fastest with many cards, but the days do not stand side by side.
- **E, Slots.** Capacity drawn as empty slots: 2 heavy and up to 7 light, the excess goes to "Over capacity". The limit is visible before the drop, but the layout takes the most space.

</details>

<a name="d10"></a>
### D10: Which extras for the board?

Round 2 · from Q13 · topic: 3-day plan

**Chosen: A, Work / Home** (recommended). The bar counts only Work cards against work time, and Home cards have a separate counter with a limit of 2 light a day.

**Chosen: B, Deadlines** (recommended). A card planned after its Due Date gets a red mark, and so does a card with a near deadline left in Later. The day header says how many cards are due that day.

> Note: work/home, Deadlines

Why: Two extras chosen for layout F ([D9](#d9)). The other six are out, including the recommended ones: drop preview, and changes and undo. The zone counters count cards as before; the time bar and the Home counter are extra signals.

<details>
<summary>Not chosen (6)</summary>

- **C, Drop preview** (recommended). While dragging, the bars of the other days show how many 🍅 there will be after the drop.
- **D, Changes and undo** (recommended). A moved card has a "was Tue" mark, a list of changes is under the board, and Ctrl+Z undoes a move. It shows what the prompt will change in Notion.
- **E, Day timeline.** A 9:00–17:30 bar with the meetings, the Deep Work block and the longest free window. Shows where the free time is, not only how much.
- **F, Keys.** You point at a card and press 1 / 2 / 3 (day), 0 (Later), x (Done), h / l (heavy / light).
- **G, Postponed count.** A ↻ mark with the number of plans in which the card was planned and moved on. From 4 it is red: time for Later or Done.
- **H, Usual pace.** A second tick on the bar: how many 🍅 you finish on a usual day, counted from the last plans.

</details>

<a name="d11"></a>
### D11: What is the 3-day plan page in the plugin? (again, after the explanation)

Round 2 · from Q10 · topic: 3-day plan · outcome: dropped

> Note: I added the whole notion folder

Why: The question assumed that the board code was not available. After the folder was added the code is available, and the layout and the extras are already chosen ([D9](#d9), [D10](#d10)), so the question returns in a new form as Q14 ([D12](#d12)).

<details>
<summary>Options (3)</summary>

- **A, A worklog page, the board written in the plugin** (recommended). JSON and HTML in `~/.ai/worklog`, the prompt `/daily-workflow:plan-3-days apply <file>` with one line per card. The board is built in the plugin's assets from `template.html` and the description in `SKILL.md`. Works from any repo and without html-spec, and the JSON in the Worklog repo is the history of the plans.
- **B, A worklog page, the board moved from the other repo.** Like A, but instead of writing the board from scratch I move your component. For that I need `local-components.js` from the other repo: put it in the root directory or give the path in the note.
- **C, Stays an html-spec, as in the zip.** The plugin gets `SKILL.md` and `template.html` with no change in how it works. `morning` then works only in a repo that has html-spec and this board in its `local-components.js`, and the plan lands there as a spec.

</details>

<a name="d12"></a>
### D12: What is the 3-day plan page in the plugin, now that the board code is available?

Round 2 · from Q14 · topic: 3-day plan · amended by [D23](#d23)

**Chosen: A, A worklog page, the board in the plugin based on your component** (recommended). JSON and HTML in `~/.ai/worklog`, the prompt `/daily-workflow:plan-3-days apply <file>` with one line per card; works from any repo. Carried over from the component: the capacity rule with its colours, the filters, clicking a card and a zone instead of dragging, the preset once per browser, the P1 and ★ marks, the link to Notion. New: saving the choice without html-spec, the time bar, the Home counter and the deadlines. The backlog is under the days as Later, as in the mockup.

Why: Recommendation accepted: the 3-day plan is a worklog page like the Inbox and the day plan, so `morning` works from any repo. The board lives in the plugin's assets and takes over from the component what the option lists; the choice is saved without html-spec, and the time bar, the Home counter and the deadlines from [D9](#d9) and [D10](#d10) are new. The component in the other repo is not changed.

<details>
<summary>Not chosen (1)</summary>

- **B, Stays an html-spec, the component extended in the other repo.** The plugin gets the skill and the template, and the time bar, the Home counter and the deadlines go into the other repo's `local-components.js`. Least new code, but `morning` then works only in a repo with html-spec and this board, and the board code stays outside the plugin.

</details>

<a name="d13"></a>
### D13: What language is the board page in?

Round 2 · from Q3 · topic: 3-day plan

**Chosen: A, English** (recommended). Like the other pages of the plugin and the rule "English in the plan and the Worklog": Mon / Tue, Heavy / Light.

Why: Recommendation accepted: the board page is in English like the other pages of the plugin. The Polish labels written into the component are not carried over.

<details>
<summary>Not chosen (1)</summary>

- **B, Polish, as in the zip.** Pon / Wt, ciężkie / lekkie. The only Polish page in the plugin.

</details>

<a name="d14"></a>
### D14: Which sprint tickets does capture turn into Inbox entries?

Round 2 · from Q11 · topic: Inbox

**Chosen: A, Every open ticket of mine in an open sprint** (recommended). Assigned to me, not Done, from a project in `[worklog].jira_project_keys`, without a card in Notion. Several entries at once at the start of a sprint, single ones later.

Why: Recommendation accepted; it sets the scope of the new capture source from [D7](#d7). Capture skips URLs that already have a card, so each ticket reaches the Inbox once. The proposal on the Inbox page stays as in today's rule: Work, Estimate None, the ticket URL, Reminder and Due Date from the sprint slot.

<details>
<summary>Not chosen (2)</summary>

- **B, Only the first by priority.** One ticket per capture: the first on the list (priority, then last change) that has no card. Fewer entries, but the next tickets show up only on the following days.
- **C, Only In Progress tickets.** The card is created when you start the ticket in Jira. The board does not see tickets you have not started yet.

</details>

<a name="d15"></a>
### D15: Where does the 3-day plan live, and which commands handle it?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** The plan is `~/.ai/worklog/plan-3-days/<first day>.json` with the page next to it and its own assets (`plan3.css`, `plan3-logic.js`, `plan3-components.js`) in `plan-3-days/assets/`. Two CLI commands: `worklog render-plan-3-days <file>` and `worklog plan-3-days-apply <file>`.

Why: [D12](#d12) says `~/.ai/worklog` without a folder. `render-plan` renders every JSON in `plans/` as a day plan, so the 3-day plan needs its own folder and its own assets. A plan made again for the same first day replaces the file.

<a name="d16"></a>
### D16: Which days does the board cover?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** The next three working days starting today, and starting on the next working day once `[workday].end` has passed; a day the user names wins. Sunday and days off are skipped. A Saturday can be one of the days: it has no work time (`free_minutes: 0`) and the note "Home cards only".

Why: The zip starts today and only writes the Home limit into the note of a Saturday; the example page started on the next working day because the workday had ended. With the time bar from [D9](#d9) a Saturday needs a free time of 0, otherwise Work cards would look as if they fit.

<a name="d17"></a>
### D17: What is the free time on the time bar?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** `[workday].start` to `[workday].end` minus the meetings of the day (overlapping ones counted once), in 🍅 of 30 minutes. An event with the Deep Work marker is not subtracted. `free_minutes` on a day replaces the computed value. The skill writes the meetings into the JSON and the renderer counts; the page reads no calendar.

Why: [D9](#d9) says "the free time between meetings" without a rule. A Deep Work block is time for the cards, not a meeting, and a 🍅 with its break takes 30 minutes.

<a name="d18"></a>
### D18: How does a deep focus card without an estimate count on the time bar?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** As one Deep Work block: `[deep_work].target_minutes` in 🍅, shown with a `~` (e.g. `~4 🍅`). It starts in the Heavy zone.

Why: Sprint ticket cards have Estimate None ([D14](#d14)), so the days with the most work would have an empty time bar.

<a name="d19"></a>
### D19: What is a deep focus card?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** A card whose URL property is a Jira ticket (`<[jira].base_url>/browse/<KEY>-…`) of a project in `[worklog].jira_project_keys`. The rule is in `gtd-rules.md`, and the skill sets `deep` on such a card in the plan JSON.

Why: The zip names one project key as the definition, and the repo is public, so the definition reads the config. The ticket URL is what Inbox capture puts on a sprint ticket card ([D7](#d7)), so no tag and no new field is needed.

<a name="d20"></a>
### D20: What exactly do the deadline marks and the Home counter count?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** `late`: a card on a day after its Due Date. `not planned`: a card left in Later whose Due Date is no later than one day after the last day of the plan. A card in Done gets no mark. The day header counts the cards due that day and how many of them have a mark. The Home counter counts every Home card of the day, in either zone, and turns red above 2; a card with both categories counts as Work.

Why: [D10](#d10) says "a near deadline" and "2 light a day" without limits. A card due the day after the plan can be done in time only inside this plan. Counting only the Light zone would hide a Home card dragged into Heavy.

<a name="d21"></a>
### D21: What happens to the cards left in Later?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** The page asks one question with three rules: no Reminder and Status Next Actions (the default), a Reminder on the next working day after the plan, or no change. An In progress card left in Later is never changed. The "Reminder horizon" rule behind the default is now a section of the plugin's `gtd-rules.md`.

Why: In the zip this is a question of the spec, and the rule is in the other repo's `AGENTS.md`; the plugin had neither. The default keeps the rule: only the cards of the current plan have a Reminder.

<a name="d22"></a>
### D22: How does `apply` find what to change in Notion?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** The prompt has one line for every card of the board. `plan-3-days-apply` compares the place of each card with its Status and Reminder in the JSON and prints only the fields that differ; then it writes the new values and the places into the JSON. First day: Status Today (an In progress card keeps its Status) and the Reminder. Other days: Next Actions and the Reminder. Done: Status Done. Nothing else on a card changes, and the zone is stored only in the plan JSON.

Why: The facts give the targets, not how the difference is found. This way the same prompt pasted twice changes nothing, a card moved back is still seen, and the page rendered after `apply` shows the applied places.

<a name="d23"></a>
### D23: How long does the browser keep the moves?

After implementation · 2026-12-14 · topic: 3-day plan · amends [D12](#d12)

**Choice:** Until the plan is made again. The moves, the answers and the note are kept in localStorage per plan file and are dropped when `generated_at` of the page changes; the cards then start from Notion again ([D5](#d5)).

Why: [D12](#d12) carries over "the preset once per browser" from the component, where every plan is a new file. Here a plan made again for the same first day has the same file name ([D15](#d15)), so the old moves would hide what Notion says now.

<a name="d24"></a>
### D24: Does the board have a note for AI?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** Yes, one field under the questions. Its text goes into the prompt as a `note` line. `apply` carries out a clear note within what the skill changes anyway (Status and Reminder of the cards on the board, the marked Deep Work blocks), asks about an unclear one and does not carry out a note that asks for more. A note already stored in the JSON is not sent again.

Why: The Inbox page and the day plan page have notes for AI, and in the html-spec version the note field of a question did this job. One field is enough: the board has one round and no per-card discussion.

<a name="d25"></a>
### D25: How are the Deep Work windows chosen on the board?

After implementation · 2026-12-14 · topic: Deep Work

**Choice:** The page asks only when a card on the board is deep focus and the marked blocks in the calendar do not cover it. It offers at most 3 free windows as checkboxes, the recommended one ticked. Every ticked window becomes one block; none ticked means no block. A window on a day that already has a marked block moves that block.

Why: [D8](#d8) says that the board asks about the windows for the three days. The number of windows and the recommendation come from the zip; checkboxes allow a block on more than one day, and moving keeps one block a day.

<a name="d26"></a>
### D26: Is the page checked in a browser before it is handed over?

After implementation · 2026-12-14 · topic: 3-day plan

**Choice:** No. The skill renders the page and answers. The renderer and the board logic are covered by tests (`tests/test_worklog.py`, `tests/plan3_logic.test.js`).

Why: The zip checks the page with Playwright because it is written by hand from a template. Here the code builds the page, as it builds the Inbox and the day plan pages, and those have no such step.

<a name="d27"></a>
### D27: How does the day plan read today's tasks?

After implementation · 2026-12-14 · topic: Day plan

**Choice:** One SQL query on `[notion].data_source`: cards that are not Done with Status Today or In progress, or with a Reminder on today; Category Work, without ♻️ Recurring. When SQL mode is over its hourly limit: the Top view filtered the same way, with a line in `missing_sources`.

Why: [D6](#d6) says which cards, not how to read them. The Top view needs a Reminder, and a card set to Today on the Inbox page may have none.

<a name="d28"></a>
### D28: Do `update` and home mode still propose Notion changes?

After implementation · 2026-12-14 · topic: Day plan

**Choice:** Yes, with consent as before, and only these: `update` proposes the Reminders of the tasks that the daily added to or took off today, home mode the Reminders of today's home tasks. The morning plan proposes nothing and ends without the approval question.

Why: [D6](#d6) takes the proposals out of the morning plan. `update` and `home` are out of scope, but they shared the rule that was removed, so it is written again for them.

<a name="d29"></a>
### D29: What does the Inbox proposal for a sprint ticket look like?

After implementation · 2026-12-14 · topic: Inbox

**Choice:** The title stays the ticket key and summary (e.g. "PROJ-1234 Cursor pagination for the orders API"), not an action. Outcome `next`, Category Work, Estimate None, no priority, Reminder on the first day of the ticket's slot in the sprint and Due Date on the last. The source line of the card gives the ticket status and the sprint with its dates. A size or two-minute rule never makes it `trash` or `done`.

Why: [D14](#d14) keeps the fields of the old rule; the title and the priority were open. Other entries get an action title, but the board and the day plan show this card as the deep focus task, and the key is how the user knows it. Its days come from the sprint slot, not from a priority.

<a name="d30"></a>
### D30: What does the chain say at a stop, and what happens when a step cannot run?

After implementation · 2026-12-14 · topic: Morning

**Choice:** A step that ends with a page ends the turn with one more line: the next step starts by itself after the prompt of the page is pasted here, and in another session it is run with its own command, which the line names. A failed source is handled as the step says and does not stop the chain. When a step cannot run at all (e.g. Notion is not connected), the chain says why and stops.

Why: [D3](#d3) and [D4](#d4) cover the order and the empty steps. The chain lives only in session memory, so at every stop the user has to see how to go on without it.
