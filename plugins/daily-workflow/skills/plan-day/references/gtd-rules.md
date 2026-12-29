# Notion ✅ GTD: model and planning rules

IDs are in `~/.ai/worklog/config.toml` under `[notion]`.

## Connection

- Tools: `notion-fetch` (pages, databases, views), `notion-query-data-sources` (SQL mode or `mode: "view"`), `notion-update-page`, `notion-create-pages`.
- SQL mode has an hourly limit. Use view mode or `notion-fetch`.

## Fields

| Field | Type | Values |
|---|---|---|
| Name | title | task name |
| Status | select | Inbox, Next Actions, In progress, Today candidates, Today, Done (today), Done, Agenda, Projects, Calendar, Icebox, Waiting for, Someday/Maybe, Errands |
| Category | multi_select | Work, Home (a card can have both) |
| Estimate | select | 0.25 x 🍅, 0.5 x 🍅, 1 x 🍅, 2 x 🍅, 3 x 🍅, 4 x 🍅, 5 x 🍅, 6 x 🍅, 10 x 🍅, None |
| Tags | multi_select | P1, P2, P3, P4, ♻️ Recurring |
| Project | select | only existing options |
| Reminder | date | the day (or time) to work on the card |
| Due Date | date | hard deadline |
| URL | url | link, e.g. to the Jira ticket |

In SQL, dates are `date:Reminder:start`, `date:Due Date:start`, and the URL is `userDefined:URL`.

## Statuses

- **Next Actions**: the main to-do list. Cards of the current 3-day plan have a Reminder on their day (Reminder
  horizon below).
- **Today candidates**: only cards for the current days.
- **Today** / **In progress**: what is being done today / now. The 3-day board sets Today on the cards of its first
  day.
- **Done (today)** / **Done**: finished.
- **Waiting for**: waiting on someone. The Reminder is the day to follow up.
- **Agenda**: cards named after a person (e.g. "Alice"), the body holds topics to discuss with them.
- **Errands**, **Calendar** (fixed appointments), **Projects**, **Someday/Maybe**, **Icebox**.

## Estimates and priorities

- Light task: ≤ 1 x 🍅. Heavy task: ≥ 2 x 🍅. `None` for Agenda, Errands and work tracked in Jira.
- Deep focus: a card whose URL is a Jira ticket (`<[jira].base_url>/browse/<KEY>-…`) of a project in
  `[worklog].jira_project_keys`. It counts as heavy whatever its Estimate.
- One priority tag per card: P1, P2, P3 or P4. ♻️ Recurring can sit next to it.

## Views used by the day plan

- Top (`view_top`): Reminder ≤ today or Due Date ≤ tomorrow, not Done.
- Overdue (`view_overdue`): Reminder or Due Date before today, not Done.
- Waiting For (`view_waiting_for`): only Waiting for. Take cards with Reminder ≤ today: follow-ups for today.
- Agenda / Errands (`view_agenda_errands`): Agenda cards. Match the card name to attendees of today's meetings.

## 3-day board (`plan-3-days`)

The days are planned on the board of `/daily-workflow:plan-3-days`: every card is put on one of the next three
working days, into Later (not for these days) or into Done. The Backlog holds the cards not processed yet.

- On the board: cards that are not Done with a Reminder or a Due Date up to today + 6 days, or with Status Today,
  Today candidates or In progress. Off the board: ♻️ Recurring cards (also when they are in Today), Agenda,
  Waiting for and Calendar.
- A card that is already dealt with (its PR is merged or closed, its Jira ticket is Done, the review was given,
  the thread or the email was answered) starts in Done with the reason on it. That is a proposal: nothing changes
  in Notion before the pasted prompt, and the user can move the card out of Done.
- A day has a Heavy zone (≥ 2 x 🍅 or deep focus) and a Light zone (≤ 1 x 🍅). It holds 2 heavy + 3 light, 1 heavy
  + 5 light or 0 heavy + 7 light. One light card over the limit turns the count of the Light zone amber, two or
  more red; a third heavy card turns the count of the Heavy zone red at once.
- The colours are information only. A day over its limit is the user's choice: never ask about it, never propose
  moves and never plan it again because of it.
- Two more signals on a day: its time compares the 🍅 of the Work cards with the free time between the meetings,
  and Home cards have their own counter with a limit of 2 light a day.
- What the pasted prompt of the board saves: the cards of the first day get Status Today and a Reminder on that day
  (an In progress card keeps its Status), the cards of the other days Status Next Actions and a Reminder on their
  day, Done cards Status Done. Cards in Later follow the rule chosen on the page; by default they lose the
  Reminder and go to Next Actions, and an In progress card always does. Cards left in the Backlog do not change. The zone is not stored in Notion.
- A note for AI written on a card of the board may change that card: any field and the Status, the body is only
  appended. It is carried out after the Status and Reminder of the board, so it wins over them and over the
  rule for Later.
- A card added on the board ("Add card") is created by the pasted prompt: an action title made from the typed one,
  Category and Estimate from the form (Work and None when not changed), the priority tag when one was chosen, and
  the Status and Reminder of its place like every card of the board. Left in the Backlog it is Next Actions.

## Reminder horizon

- Only the cards of the current 3-day plan have a Reminder. A Next Actions card with a priority gets no Reminder
  beyond the plan: its priority decides when it enters the next plan.
- The Reminder stays on ♻️ Recurring, Calendar, Waiting for and In progress cards.
- A hard deadline goes to Due Date, never to the Reminder.

## Workday plan (Work mode)

- Today's tasks are exactly the cards with Status Today or In progress, or with a Reminder on today. The 3-day
  board put them there: the day plan picks no task, drops none and proposes no Reminders. There is no limit on
  their number; the capacity of the board replaces it.
- Only cards with Category Work (cards with both Work and Home count).
- Outside the limit: ♻️ Recurring cards (e.g. "Morning code review", "Language practice", "GTD Weekly Review" on Friday, "Weekly team report"), Waiting for follow-ups, fixed Calendar appointments, Agenda topics.
- A sprint ticket without a card gets one from the Inbox capture (`capture.md` of the inbox skill), not from the day plan.

## Home mode plan

- Only cards with Category Home.
- Max 2 light (≤ 1 x 🍅) Home tasks, every day (the Saturday rule).
- Outside the limit as in Work mode: ♻️ Recurring, Waiting for follow-ups, Calendar appointments.
- No calendar block.

## Rules for changes

- Never change Notion without the user's consent. Show the change plan first, apply after an explicit yes.
- One exception: the inbox skill's capture creates new cards with Status Inbox without asking. It never changes existing cards; processing applies only what the user filled in on the inbox page.
- The `apply` prompt pasted from the 3-day board is the consent for the Statuses and Reminders listed under "3-day board", for creating the cards added on the page, for the Deep Work blocks chosen on the page and for the clear notes for AI written on cards, each for its own card; an unclear note, or one that cannot be undone, is asked about first. On a card without a note it changes nothing else: Estimate, tags, Project and Due Date stay.
- The `apply` prompt pasted from the day plan page sets Status `Done (today)` on the ticked Notion cards and carries out the clear notes for AI written on the page without asking again; an unclear note, or one that cannot be undone, is asked about first. It changes nothing else.
- Every card must have Status, Category and Estimate, otherwise it lands in the Inbox view.
- Tags and projects only from existing options. Never create a new project; the one exception is a project name the user typed on the inbox page, which the inbox `apply` creates.
- The morning day plan proposes no changes. `update` proposes only the Reminders of the tasks that the daily added to or took off today, home mode only the Reminders of today's home tasks; nothing else unless the user asks.
