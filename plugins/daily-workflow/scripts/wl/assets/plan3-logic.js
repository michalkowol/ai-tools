/*
 * daily-workflow 3-day plan page: pure logic, no DOM.
 * 3-day plan page format 3
 *
 * Copied into ~/.ai/worklog/plan-3-days/assets/ by `worklog render-plan-3-days` on every render.
 * Loaded as a classic script (ES modules do not load from file://) and exposed as globalThis.Plan3Logic,
 * so tests/plan3_logic.test.js can load it with node:vm.
 *
 * A card: {id, title, est, assumed, category ('Work' | 'Home' | 'Work+Home'), priority, deep, due, dueLabel, pr,
 * highlight, resolved (why it starts in Done), href, at, zone}; `at` and `zone` are where the renderer put it.
 * A card added on the page (`added`) has no Notion page yet: its id is a 'new-…' id made by the page, it starts in
 * the Backlog and `failed` holds why the last apply could not create it.
 * A day: {date, name, label, free (🍅 between the meetings), note}.
 * A place: {at: a day's date | 'backlog' (not processed yet) | 'later' (not for these days) | 'done', zone: 'heavy' | 'light'}.
 */
(() => {
  'use strict';

  const BACKLOG = 'backlog';
  const LATER = 'later';
  const DONE = 'done';
  const ZONES = ['heavy', 'light'];
  const MAX_HEAVY = 2;
  // Light cards a day holds next to 0, 1 and 2 heavy ones: 0 + 7, 1 + 5, 2 + 3.
  const LIGHT_LIMIT = [7, 5, 3];
  // Home cards a day holds; they are outside work time.
  const HOME_LIMIT = 2;
  // What happens in Notion to the cards in Later. The cards left in the Backlog do not change.
  const LATER_RULES = ['clear', 'next_day', 'keep'];
  const PRIORITIES = ['P1', 'P2', 'P3', 'P4'];
  // The estimates a card added on the page can have, in 🍅; 0 is the Notion value "None", the default.
  const ESTIMATES = [0, 0.25, 0.5, 1, 2, 3, 4, 5, 6, 10];

  const fmt = (n) => String(Math.round(n * 100) / 100);
  const kind = (card) => (card.deep || (card.est || 0) >= 2 ? 'heavy' : 'light');
  // A card with both categories counts as work, as in the day plan.
  const isWork = (card) => card.category !== 'Home';
  const onDay = (place) => ![BACKLOG, LATER, DONE].includes(place.at);
  // The Notion name of an estimate: "0.5 x 🍅", or "None".
  const estimateName = (est) => (est ? `${fmt(est)} x 🍅` : 'None');

  // A card added on the page from the fields of the form: {title, est, category, priority}. Anything the form
  // does not offer falls back to its default: no estimate, Work, no priority.
  function newCard(id, fields) {
    const f = fields || {};
    const est = ESTIMATES.includes(Number(f.est)) ? Number(f.est) : 0;
    return {
      id, title: String(f.title || '').trim().replace(/\s+/g, ' '), est, assumed: false,
      category: f.category === 'Home' ? 'Home' : 'Work', priority: PRIORITIES.includes(f.priority) ? f.priority : '',
      deep: false, due: '', dueLabel: '', pr: false, highlight: '', resolved: '', href: '', added: true,
      failed: String(f.failed || ''), at: BACKLOG, zone: kind({ est }),
    };
  }

  function addDays(iso, n) {
    const [y, m, d] = iso.split('-').map(Number);
    return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
  }

  // "3-day plan, Tue 15 to Thu 17 Dec": the month of the first day only when it differs from the last one's.
  function title(days) {
    if (!days.length) return 'Plan';
    const first = days[0];
    const last = days[days.length - 1];
    const head = `${days.length}-day plan, `;
    if (first === last) return `${head}${first.name} ${first.label}`;
    const month = (d) => d.label.split(' ').slice(1).join(' ');
    const from = month(first) === month(last) ? first.label.split(' ')[0] : first.label;
    return `${head}${first.name} ${from} to ${last.name} ${last.label}`;
  }

  // Where every card stands: the saved move when it still names a place of this plan, otherwise where the page
  // put the card.
  function places(cards, days, saved) {
    const valid = new Set(days.map((d) => d.date).concat([BACKLOG, LATER, DONE]));
    const out = {};
    cards.forEach((c) => {
      const s = (saved || {})[c.id];
      const base = { at: valid.has(c.at) ? c.at : BACKLOG, zone: ZONES.includes(c.zone) ? c.zone : kind(c) };
      out[c.id] = s && valid.has(s.at) ? { at: s.at, zone: ZONES.includes(s.zone) ? s.zone : base.zone } : base;
    });
    return out;
  }

  // The cards of one place, P1 first and the longest first within a priority.
  function cardsAt(cards, place, at, zone) {
    const rank = (c) => (PRIORITIES.indexOf(c.priority) + 1) || 9;
    return cards
      .filter((c) => place[c.id].at === at && (!zone || place[c.id].zone === zone))
      .sort((a, b) => rank(a) - rank(b) || (b.est || 0) - (a.est || 0));
  }

  // The capacity of a day counts cards. A zone is 'warn' at one light card over the limit and 'over' at two or
  // more; the Heavy zone is 'over' as soon as it has more cards than MAX_HEAVY.
  function dayStats(cards, place, date) {
    const h = cardsAt(cards, place, date, 'heavy').length;
    const l = cardsAt(cards, place, date, 'light').length;
    const allow = LIGHT_LIMIT[Math.min(h, MAX_HEAVY)];
    const overHeavy = Math.max(0, h - MAX_HEAVY);
    const overLight = Math.max(0, l - allow);
    return {
      n: h + l, h, l, allow, overHeavy, overLight,
      heavy: { text: `${h} of ${MAX_HEAVY}`, tone: overHeavy ? 'over' : '' },
      light: { text: `${l} of ${allow}`, tone: overLight >= 2 ? 'over' : overLight === 1 ? 'warn' : '' },
    };
  }

  // The time of a day: the 🍅 of its Work cards against the free time between the meetings. This is the one place
  // on the page that names the unit.
  function timeBar(cards, place, day) {
    const planned = cardsAt(cards, place, day.date).filter(isWork).reduce((s, c) => s + (c.est || 0), 0);
    return { planned, free: day.free, over: Math.max(0, planned - day.free), text: `${fmt(planned)} of ${fmt(day.free)} 🍅` };
  }

  // The Home cards of a day, counted apart from the time bar.
  function homeLine(cards, place, date) {
    const n = cardsAt(cards, place, date).filter((c) => !isWork(c)).length;
    return { n, over: n > HOME_LIMIT, text: n ? `Home ${n} of ${HOME_LIMIT}` : '' };
  }

  // Deadlines: 'late' when the card is planned on a day after its Due Date, 'not planned' when it stands in the
  // Backlog or in Later although it is due by the day after the plan.
  function dueState(card, place, days) {
    if (!card.due) return '';
    const at = place[card.id].at;
    if (at === DONE) return '';
    if (at === BACKLOG || at === LATER) return card.due <= addDays(days[days.length - 1].date, 1) ? 'not planned' : '';
    return at > card.due ? 'late' : '';
  }

  // How many cards are due on a day, and how many of them are not planned in time.
  function dueLine(cards, place, days, date) {
    const due = cards.filter((c) => c.due === date && place[c.id].at !== DONE);
    const late = due.filter((c) => dueState(c, place, days)).length;
    return { due: due.length, late, text: due.length ? `${due.length} due${late ? `, ${late} not in time` : ''}` : '' };
  }

  // The line under the title of a card, as [text, tone] parts: priority, Home (Work is the default), deep, PR, the
  // due date with its mark, why the card is singled out and why it starts in Done, then `new` for a card added
  // on the page and why it was not created. The estimate stands next to the title.
  function meta(card, place, days) {
    const state = dueState(card, place, days);
    return [
      card.priority ? [card.priority, card.priority === 'P1' ? 'over' : ''] : null,
      card.category === 'Home' ? ['Home', ''] : null,
      card.deep ? ['deep', ''] : null,
      card.pr ? ['PR', ''] : null,
      card.due ? [`due ${card.dueLabel || card.due}${state ? ', ' + state : ''}`, state ? 'over' : ''] : null,
      card.highlight ? [card.highlight, 'strong'] : null,
      card.resolved ? [card.resolved, 'strong'] : null,
      card.added ? ['new', 'strong'] : null,
      card.added && card.failed ? [`not created: ${card.failed.replace(/^failed:\s*/, '')}`, 'over'] : null,
    ].filter(Boolean);
  }

  // The estimate next to the title: a bare number, with ~ when it is assumed (a deep focus card without one).
  const estimate = (card) => (card.est ? `${card.assumed ? '~' : ''}${fmt(card.est)}` : '');

  // The filters: text in the title, category (W or H), priority ('-' for none), PRs and weight.
  const NO_FILTER = { text: '', cat: '', prio: '', pr: '', weight: '' };
  const filtering = (f) => Object.keys(NO_FILTER).some((k) => String(f[k] || '').trim());
  function matches(card, f) {
    const text = String(f.text || '').trim().toLowerCase();
    if (text && !card.title.toLowerCase().includes(text)) return false;
    if (f.cat === 'W' && card.category === 'Home') return false;
    if (f.cat === 'H' && card.category === 'Work') return false;
    if (f.prio && (card.priority || '-') !== f.prio) return false;
    if (f.pr === 'pr' && !card.pr) return false;
    if (f.pr === 'nopr' && card.pr) return false;
    if (f.weight && kind(card) !== f.weight) return false;
    return true;
  }

  // Cards that stand somewhere else than the page put them. A card added on the page is not counted: the prompt
  // carries it wherever it stands.
  function moved(cards, place) {
    return cards.filter((c) => {
      const p = place[c.id];
      return !c.added && (p.at !== c.at || (onDay(p) && p.zone !== c.zone));
    }).length;
  }

  // One line per card; the zone only for a card on a day, the note only when the user wrote one. A card added on
  // the page has `new` (its page id) instead of `id`, and the fields of the form in their Notion form.
  function lines(cards, place, notes) {
    return cards.map((c) => {
      const p = place[c.id];
      const line = c.added
        ? { new: c.id, title: c.title, estimate: estimateName(c.est), category: c.category, at: p.at }
        : { id: c.id, title: c.title, at: p.at };
      if (c.added && c.priority) line.priority = c.priority;
      if (onDay(p)) line.zone = p.zone;
      const note = String((notes || {})[c.id] || '').trim();
      if (note) line.note = note;
      return line;
    });
  }

  // The prompt: the apply header, the card lines, the rule for Later, the chosen Deep Work windows (only when
  // the page asks about them) and the note for the whole plan.
  function prompt(file, cardLines, later, windows, note) {
    const out = ['/daily-workflow:plan-3-days apply ' + file].concat(cardLines.map((l) => JSON.stringify(l)));
    out.push(JSON.stringify({ later: LATER_RULES.includes(later) ? later : 'clear' }));
    if (windows) out.push(JSON.stringify({ deep_work: windows }));
    const text = String(note || '').trim();
    if (text) out.push(JSON.stringify({ note: text }));
    return out.join('\n');
  }

  // The bottom bar: how many cards are not processed yet, then what the prompt carries beyond where the page put the
  // cards.
  function summary(cards, place, notes) {
    const n = moved(cards, place);
    const left = cardsAt(cards, place, BACKLOG).length;
    const added = cards.filter((c) => c.added).length;
    const written = cards.filter((c) => String((notes || {})[c.id] || '').trim()).length;
    return [left ? `${left} left in Backlog` : '', added ? `${added} new` : '', n ? `${n} moved` : '',
      written ? `${written} card ${written === 1 ? 'note' : 'notes'}` : ''].filter(Boolean).join(', ');
  }

  globalThis.Plan3Logic = {
    BACKLOG, LATER, DONE, ZONES, MAX_HEAVY, LIGHT_LIMIT, HOME_LIMIT, LATER_RULES, PRIORITIES, ESTIMATES, NO_FILTER,
    fmt, kind, isWork, onDay, estimateName, newCard, addDays, title, places, cardsAt, dayStats, timeBar, homeLine,
    dueState, dueLine, meta, estimate, filtering, matches, moved, lines, prompt, summary,
  };
})();
