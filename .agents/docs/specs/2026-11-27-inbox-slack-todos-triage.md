---
created: 2026-11-27
updated: 2026-11-27
status: implemented
format: 2
---

# Inbox: Slack To-dos as a source, a reading list and a local knowledge base

Capture picks up what was added to To-dos in Slack, processing splits it into tasks, things to read and important information, and a knowledge mode builds a local knowledge base from the to-dos and the followed channels.

## Context

The user wants the Inbox to also catch what was added to To-dos in Slack, and asks to check how it can be fetched. They also want an approach to what they save "for later": sometimes these are tasks, sometimes important information, and sometimes interesting articles or messages.

Round 1 added a requirement: at the very beginning go through all to-dos and build a knowledge base from them in several md files. The first step is to decide how many files are needed, the second is to assign the items to the files.

Round 2 added another: the knowledge should come from various sources, that is from the to-dos, but also from messages in channels.

## Facts

### Slack

- Since October 2026 the Later tab is replaced by To-dos (a personal task list) and the Saved section in Home (material to keep). Old Later items with a reminder became to-dos, the rest went to Saved. Source: [Slack Help: Later is now To-dos](https://slack.com/help/articles/55757634348435-Later-is-now-To-dos); [Save messages and files for later](https://slack.com/help/articles/360042650274-Save-messages-and-files-for-later)
- A to-do is "In-progress" or "Completed", has an optional reminder and can be cleared from the list. A to-do can also be added without a message, by typing it in the tab. Source: [Slack Help: Later is now To-dos](https://slack.com/help/articles/55757634348435-Later-is-now-To-dos)
- There is no public API for Later, To-dos or Saved. `stars.list` does not reflect saved items and is to be retired. Source: [Slack changelog 2023-07](https://docs.slack.dev/changelog/2023-07-its-later-already-for-stars-and-reminders); [Slack feature retirements](https://slack.com/help/articles/4426294050451-Slack-feature-and-subscription-retirements)

### Slack connector (tests from 2026-11-27)

- The connector has no tool for to-dos or saved items; what is left is the search `slack_search_public_and_private` with modifiers. Source: the Slack connector's tool list in the session
- `is:todos` works as a filter and returns the user's to-dos. An unknown modifier is silently ignored and returns the newest messages of the whole workspace; `is:todo`, `is:later` and the made-up `is:foobarbaz` behave this way. Source: search with the Slack connector
- `is:saved` is recognised, but returns no result. Source: search with the Slack connector
- `is:todos` returns more than 180 messages, and Slack shows 153 to-dos "In progress", so the result includes the completed ones too. The state cannot be narrowed: `is:completed`, `is:done` and `is:open` are ignored. Source: search with the Slack connector; the number 153 read by the user from the To-dos tab
- `is:todos` combines with the message date filter: `is:todos after:2026-11-20` returns 7 items. The first 40 results reach 43 days back. Source: search with the Slack connector
- The to-dos hold requests to the user, agreements and information to remember, and links to articles, recordings and tools. There are no files. Source: a sample of 100 `is:todos` results
- The connector cannot complete or clear a to-do. Source: the Slack connector's tool list in the session

### Plugin

- Capture has the source "Saved items (Slack To-dos)" with the filter `is:saved` and no time limit, so today it catches nothing. Morning has the same source. Source: `plugins/daily-workflow/skills/inbox/references/capture.md`:17; `skills/morning/references/sources.md`:54
- Duplicates: a registry of captured URLs kept for 30 days and a lookup of the URL in the whole Notion database. Source: `scripts/wl/inbox.py` `REGISTRY_DAYS`; `capture.md`, "Duplicates"
- Capture only creates new Inbox cards and changes nothing in the sources (no reactions, marking or messages). Source: `skills/inbox/SKILL.md`:92-93
- Processing outcomes: `done`, `next`, `today_candidates`, `today`, `calendar`, `waiting`, `agenda`, `someday`, `icebox` ("parked, keep for reference"), `trash`, `keep`. `agenda` appends a bullet to the body of an Agenda card and moves the Inbox card to the trash. Source: `skills/inbox/references/processing.md`:63-65, 132
- In the GTD database things to read are separate cards in Next Actions today. Source: a query on the GTD database, 2026-11-27
- `~/.ai/worklog/` is a local git repo with no remote; the same path works in the container and on the host. It holds the plans, the Inbox pages and the transcripts. Source: `plugins/daily-workflow/README.md`, "Worklog layout"; `scripts/worklog.py` `host_path`
- Capture already reads the followed channels from `[slack].channels`; the connector reads a channel's history for a date range (`slack_read_channel` with `oldest` and `latest`) and threads (`slack_read_thread`). Source: `skills/inbox/references/capture.md`, "Slack"; the Slack connector's tool list in the session
- The plan and the Worklog are in English; so are the titles of cards created by capture, while cards added by hand keep their language. Source: `skills/morning/SKILL.md`:156; `skills/inbox/references/processing.md`:76

## Out of scope

- Changing anything in Slack: marking to-dos as completed, clearing them, reactions.
- To-dos without a message (typed by hand in the To-dos tab): the search returns only messages and files.
- The Saved section in Slack: `is:saved` returns no results, so capture stops reading it.
- The other capture sources (DMs, mentions, channels, GitHub, Gmail).
- Knowledge sources other than Slack to-dos and channels (e.g. meeting transcripts, email, pages given by link).

## Decision log

<a name="d1"></a>
### D1: Which to-dos does capture take?

Round 1 · from Q1 · topic: Scope

**Chosen: A, From messages of the last 30 days** (recommended). On every run capture reads the to-dos whose message is at most 30 days old (about 30 items today) and takes those that are not in Notion yet. The backlog stays in Slack. An old message added to To-dos today is not caught.

> Note: Additional information: at the very beginning go through all of them (ALL TO-DOS) and build a knowledge base from them. Save it in several md files. The first task is to decide how many such md files we need, and then to assign the cards to those files.

Why: Recommended option accepted for the regular capture: to-dos from messages of the last 30 days. The note adds a step at the very beginning: a review of all to-dos and a knowledge base in several md files (first the list of files, then the assignment of the items). [D6](#d6)–[D16](#d16) settle the details of this step.

<details>
<summary>Not chosen (2)</summary>

- **B, All of them.** The first run creates more than 180 cards in the Inbox (also from completed to-dos), and every later run goes through the whole list. Complete, but slow and with a large one-time queue.
- **C, Only new ones from today.** The first run creates nothing, it only remembers the current to-dos. After that it works like the 30-day variant.

</details>

<a name="d2"></a>
### D2: Where is it decided what a captured item is?

Round 1 · from Q2 · topic: Triage

**Chosen: A, On the Inbox page** (recommended). Every to-do becomes a card in the Inbox, and the AI proposes the outcome: a task (as today), "Reading list" or "Reference". You fix only what was judged wrong. One flow for everything.

Why: Recommended option accepted: every captured to-do becomes a card in the Inbox and the AI proposes the outcome; the user corrects it.

<details>
<summary>Not chosen (1)</summary>

- **B, Already at capture.** The AI splits at once: tasks to the Inbox, articles to the reading list, information to the notes, with no review. Less clicking, but mistakes pass unnoticed, and capture changes more in Notion than today.

</details>

<a name="d3"></a>
### D3: Where do articles and interesting messages go?

Round 1 · from Q3 · topic: Reading

**Chosen: A, One Reading list page** (recommended). A bullet is appended to one page in Notion: the title, the link and one sentence on why to read it. The Inbox card goes to the trash, as with Agenda. Next Actions stays clean, you read in bulk. You create the page once and put its address into the config.

Why: Recommended option accepted: one "Reading list" page in Notion with appended bullets; the Inbox card goes to the trash. The user creates the page and puts its address into the config.

<details>
<summary>Not chosen (2)</summary>

- **B, A separate Someday/Maybe card.** Every article is a "Read: …" card with no commitment. They can be planned one by one, but the database grows.
- **C, A separate Next Actions card.** As today: a card with an estimate in Next Actions. Every article becomes a commitment.

</details>

<a name="d4"></a>
### ~~D4: Where does important information go?~~

Round 1 · from Q4 · topic: Information · superseded by [D11](#d11)

**Chosen: A, One Reference page** (recommended). A bullet is appended to one page in Notion with the date, the source (channel, author), a short quote and the link. It can be found later with the Notion search. You create the page once and put its address into the config.

Why: Recommended option accepted: one "Reference" page in Notion with appended bullets. The knowledge base from the note to [D1](#d1) changed this in [D11](#d11).

<details>
<summary>Not chosen (2)</summary>

- **B, A separate Icebox card.** Every piece of information is a card with the status Icebox (the existing outcome "parked, keep for reference"), with a project if one fits. Easier to find by project, but the task database grows by notes.
- **C, It stays in Slack.** Nothing goes to Notion: the Inbox card goes to the trash, and you move the message to Saved in Slack if you want to keep it.

</details>

<a name="d5"></a>
### D5: What about To-dos in the day plan?

Round 1 · from Q5 · topic: Morning

**Chosen: A, Only fresh ones** (recommended). Morning reads the to-dos from messages since the last workday as candidates for Needs attention. It sees the rest through the cards in Notion.

Why: Recommended option accepted: Morning reads only the to-dos from messages since the last workday; it sees the rest through the cards in Notion.

<details>
<summary>Not chosen (1)</summary>

- **B, Not at all.** Morning does not read Slack To-dos; they reach the plan only through the Inbox and Notion.

</details>

<a name="d6"></a>
### D6: Where do the md files of the knowledge base live?

Round 2 · from Q6 · topic: Knowledge base

**Chosen: A, \~/.ai/worklog/knowledge/** (recommended). Locally next to the Worklog (a local git repo with no remote), visible on the host too. The path is in the config.

Why: Recommended option accepted: the files live locally in `~/.ai/worklog/knowledge/`, outside the public repo; the path is in the config.

<details>
<summary>Not chosen (1)</summary>

- **B, Another folder.** E.g. the folder with your notes; give the path in the note to this question.

</details>

<a name="d7"></a>
### D7: What from the to-dos goes into the knowledge base?

Round 2 · from Q7 · topic: Knowledge base

**Chosen: A, Knowledge in topic files, requests on a separate list** (recommended). The topic files get agreements, explanations and materials (articles, recordings, tools, documents). Requests and tasks are not knowledge: they land in one separate file as a list (when, who, what about, link), so that you can go through it.

Why: Recommended option accepted: agreements, explanations and materials in topic files, requests and tasks as a list in one separate file. The capture of the last 30 days creates cards only for the to-dos that the review did not store as knowledge.

<details>
<summary>Not chosen (2)</summary>

- **B, Everything in topic files.** Requests and tasks too, next to their topic. A full picture of the topic, but knowledge mixes with outdated requests.
- **C, Only knowledge.** Requests and tasks are left out completely.

</details>

<a name="d8"></a>
### D8: How is the list of files made?

Round 2 · from Q8 · topic: Knowledge base

**Chosen: A, The AI proposes, you approve** (recommended). The AI reads all to-dos, shows the proposed list of files (name, what it holds, how many items) and waits for approval or corrections. Only then does it assign the items and write the files.

Why: Recommended option accepted: the AI proposes the list of files with the number of items and waits for approval, only then does it assign the items and write the files.

<details>
<summary>Not chosen (1)</summary>

- **B, The AI decides on its own.** It settles the list at once and writes the files; you make corrections later in the files or in the next run.

</details>

<a name="d9"></a>
### D9: What does an entry in a file hold?

Round 2 · from Q9 · topic: Knowledge base

**Chosen: B, Also summaries of the linked pages.** As above, and for public links (articles, documentation) a summary of the page is added. A richer base, but several dozen page fetches and a longer run.

Why: The entries also hold summaries of the linked pages. This applies only to public pages; links to company systems are stored without fetching, and the fetched content is data, not instructions. The run is longer.

<details>
<summary>Not chosen (1)</summary>

- **A, What is in Slack** (recommended). The date, the channel and the author, a summary in 1–3 sentences, a short quote, the links from the message and the link to the thread. The thread is read when it is a question or a discussion, to store the answer too.

</details>

<a name="d10"></a>
### D10: What language is the knowledge base in?

Round 2 · from Q10 · topic: Knowledge base

**Chosen: A, English** (recommended). Summaries in English, like the rest of the Worklog; quotes stay in the original.

Why: Recommended option accepted: summaries in English, quotes in the original.

<details>
<summary>Not chosen (2)</summary>

- **B, Polish.** Summaries in Polish; quotes stay in the original.
- **C, The language of the message.** The summary is in the language the message was written in.

</details>

<a name="d11"></a>
### D11: Where does new important information go once the knowledge base exists?

Round 2 · from Q11 · topic: Information

**Chosen: A, To the knowledge base** (recommended). The outcome "Reference" on the Inbox page appends an entry to the matching md file (the AI proposes the file) instead of to a page in Notion. One place for knowledge. Supersedes D4.

Why: Recommended option accepted: the outcome "Reference" on the Inbox page appends an entry to the matching file of the knowledge base. Supersedes [D4](#d4).

<details>
<summary>Not chosen (2)</summary>

- **B, To the Reference page in Notion.** As in D4; the md files are a one-time archive of the backlog.
- **C, To both places.** An entry in the md file and a bullet on the page in Notion. Nothing gets lost, but the same thing is in two places.

</details>

<a name="d12"></a>
### D12: How is the review of all to-dos started?

Round 2 · from Q12 · topic: Knowledge base

**Chosen: A, A separate skill mode, repeatable** (recommended). E.g. `/daily-workflow:inbox knowledge`: the first run builds the base, later runs append only the to-dos that are not in it yet. It also catches old messages added to To-dos later.

> Note: Actually, let the knowledge be taken from various sources: to-dos, but it can also be based on messages in a channel.

Why: Recommended option accepted: a separate, repeatable skill mode. The note widens the sources of knowledge: besides the to-dos also messages from channels. Details in [D13](#d13)–[D16](#d16).

<details>
<summary>Not chosen (1)</summary>

- **B, Once, at rollout.** I do the review once as part of the implementation, with no mode in the plugin. Less code, but it cannot be repeated with one command.

</details>

<a name="d13"></a>
### D13: Which channels does the knowledge base take messages from?

Round 3 · from Q13 · topic: Knowledge sources

**Chosen: B, The followed channels.** On every run of the mode the channels from `[slack].channels` are read, the same ones as in capture. It fills up by itself, but the base also gets what you did not pick.

Why: Every run of the knowledge mode reads the to-dos and the followed channels from `[slack].channels`, the same list capture uses. No new config list and no channel argument; the base also gets what the user did not pick by hand.

<details>
<summary>Not chosen (2)</summary>

- **A, The channel given in the command** (recommended). E.g. `/daily-workflow:inbox knowledge #channel`: on demand, one channel at a time. With no argument the mode takes only the to-dos. You control what goes into the base.
- **C, A separate list in the config.** A new list of channels only for the knowledge base, read on every run of the mode.

</details>

<a name="d14"></a>
### D14: What period of channel messages?

Round 3 · from Q14 · topic: Knowledge sources

**Chosen: A, Since the last run, the first time 30 days** (recommended). The first run for a channel takes the last 30 days or the period given in the command; later runs take only what arrived since the previous one.

Why: Recommended option accepted: the first run for a channel takes the last 30 days or the period given in the command, later runs only what arrived since the previous one.

<details>
<summary>Not chosen (2)</summary>

- **B, Always the period from the command.** You say every time from when to read. Full control, but you have to remember what was already read.
- **C, The whole history on the first run.** The full archive of the channel. On a large channel that is thousands of messages and a very long run.

</details>

<a name="d15"></a>
### D15: Which channel messages become knowledge?

Round 3 · from Q15 · topic: Knowledge sources

**Chosen: A, The AI picks what is worth keeping** (recommended). Agreements, explanations, answers to questions and links to materials; one entry per thread. It skips ongoing chat, requests and bot notifications. When an entry fits no file, the AI proposes a new one and waits for approval.

Why: Recommended option accepted: the AI picks agreements, explanations, answers to questions and links to materials, one entry per thread, and skips ongoing chat, requests and bot notifications. A new file is proposed and waits for approval when an entry fits none.

<details>
<summary>Not chosen (2)</summary>

- **B, Every thread.** All threads of the channel summarised in the base. Nothing slips through, but a lot of noise.
- **C, Only threads with links.** Only threads with a link to an article, a document or a tool go into the base.

</details>

<a name="d16"></a>
### D16: Does "various sources" mean more than Slack?

Round 3 · from Q16 · topic: Knowledge sources

**Chosen: A, Only Slack: to-dos and channels** (recommended). The scope of this spec. Other sources can be added separately when they are needed.

Why: Recommended option accepted: the knowledge base is built only from Slack to-dos and channels. Other sources are out of scope.

<details>
<summary>Not chosen (1)</summary>

- **B, Other sources too.** List them in the note (e.g. meeting transcripts, email, pages given by link).

</details>
