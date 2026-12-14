/*
 * daily-workflow 3-day plan page: pure logic, no DOM.
 * 3-day plan page format 1
 *
 * Copied into ~/.ai/worklog/plan-3-days/assets/ by `worklog render-plan-3-days` on every render.
 * Loaded as a classic script (ES modules do not load from file://) and exposed as globalThis.Plan3Logic,
 * so tests/plan3_logic.test.js can load it with node:vm.
 *
 * A card: {id, title, est, assumed, category ('Work' | 'Home' | 'Work+Home'), priority, deep, project, status, due,
 * dueLabel, pr, highlight, href, at, zone}; `at` and `zone` are where the renderer put it. A day: {date, name, label,
 * free (🍅 between the meetings), freeText, note}. A place: {at: a day's date | 'later' | 'done', zone: 'heavy' | 'light'}.
 */
(() => {
  'use strict';

  const LATER = 'later';
  const DONE = 'done';
  const ZONES = ['heavy', 'light'];
  const MAX_HEAVY = 2;
  // Light cards a day holds next to 0, 1 and 2 heavy ones: 0 + 7, 1 + 5, 2 + 3.
  const LIGHT_LIMIT = [7, 5, 3];
  // Home cards a day holds; they are outside work time.
  const HOME_LIMIT = 2;
  const LATER_RULES = ['clear', 'next_day', 'keep'];
  const PRIORITIES = ['P1', 'P2', 'P3', 'P4'];

  const fmt = (n) => String(Math.round(n * 100) / 100);
  const kind = (card) => (card.deep || (card.est || 0) >= 2 ? 'heavy' : 'light');
  // A card with both categories counts as work, as in the day plan.
  const isWork = (card) => card.category !== 'Home';

  function addDays(iso, n) {
    const [y, m, d] = iso.split('-').map(Number);
    return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
  }

  // Where every card stands: the saved move when it still names a place of this plan, otherwise where the page
  // put the card.
  function places(cards, days, saved) {
    const valid = new Set(days.map((d) => d.date).concat([LATER, DONE]));
    const out = {};
    cards.forEach((c) => {
      const s = (saved || {})[c.id];
      const base = { at: valid.has(c.at) ? c.at : LATER, zone: ZONES.includes(c.zone) ? c.zone : kind(c) };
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

  // The capacity of a day counts cards: orange at one light card over the limit, red at two or more, and red as
  // soon as there are more heavy cards than MAX_HEAVY.
  function dayStats(cards, place, date) {
    const h = cardsAt(cards, place, date, 'heavy').length;
    const l = cardsAt(cards, place, date, 'light').length;
    const allow = LIGHT_LIMIT[Math.min(h, MAX_HEAVY)];
    const overHeavy = Math.max(0, h - MAX_HEAVY);
    const overLight = Math.max(0, l - allow);
    const level = overHeavy || overLight >= 2 ? 'over' : overLight === 1 ? 'warn' : 'ok';
    const text = overHeavy || overLight
      ? [overHeavy ? `${overHeavy} heavy` : '', overLight ? `${overLight} light` : ''].filter(Boolean).join(' + ') + ' over'
      : 'fits';
    return { n: h + l, h, l, allow, overHeavy, overLight, level, text };
  }

  // The time bar of a day: the 🍅 of its Work cards against the free time between the meetings. A segment that
  // starts at or after the free time is over capacity.
  function timeBar(cards, place, day) {
    let used = 0;
    const segs = cardsAt(cards, place, day.date).filter(isWork).map((c) => {
      const over = used >= day.free;
      used += c.est || 0;
      return { id: c.id, title: c.title, zone: place[c.id].zone, est: c.est || 0, over };
    }).filter((s) => s.est > 0);
    const diff = used - day.free;
    const text = `${fmt(used)} 🍅 work · ${diff > 0 ? `${fmt(diff)} over` : `${fmt(-diff)} left`}`;
    return { planned: used, free: day.free, diff, segs, text };
  }

  // The Home cards of a day, counted apart from the time bar.
  function homeLine(cards, place, date) {
    const here = cardsAt(cards, place, date).filter((c) => !isWork(c));
    const pom = here.reduce((s, c) => s + (c.est || 0), 0);
    return { n: here.length, pom, over: here.length > HOME_LIMIT,
      text: `Home ${here.length}/${HOME_LIMIT} light · ${fmt(pom)} 🍅 outside work time` };
  }

  // Deadlines: 'late' when the card is planned on a day after its Due Date, 'not planned' when it is left in Later
  // although it is due by the day after the plan.
  function dueState(card, place, days) {
    if (!card.due) return '';
    const at = place[card.id].at;
    if (at === DONE) return '';
    if (at === LATER) return card.due <= addDays(days[days.length - 1].date, 1) ? 'not planned' : '';
    return at > card.due ? 'late' : '';
  }

  // How many cards are due on a day, and how many of them are not planned in time.
  function dueLine(cards, place, days, date) {
    const due = cards.filter((c) => c.due === date && place[c.id].at !== DONE);
    const late = due.filter((c) => dueState(c, place, days)).length;
    return { due: due.length, late,
      text: due.length ? `📅 ${due.length} due this day${late ? ` · ${late} not planned in time` : ''}` : '' };
  }

  // The filters of Later: text in the title, category (W or H), priority ('-' for none), PRs and weight.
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

  // Cards that stand somewhere else than the page put them.
  function moved(cards, place) {
    return cards.filter((c) => {
      const p = place[c.id];
      return p.at !== c.at || (p.at !== LATER && p.at !== DONE && p.zone !== c.zone);
    }).length;
  }

  // One line per card; the zone only for a card on a day.
  function lines(cards, place) {
    return cards.map((c) => {
      const p = place[c.id];
      const line = { id: c.id, title: c.title, at: p.at };
      if (p.at !== LATER && p.at !== DONE) line.zone = p.zone;
      return line;
    });
  }

  // The prompt: the apply header, the card lines, the rule for Later, the chosen Deep Work windows (only when the
  // page asks about them) and the note for AI.
  function prompt(file, cardLines, later, windows, note) {
    const out = ['/daily-workflow:plan-3-days apply ' + file].concat(cardLines.map((l) => JSON.stringify(l)));
    out.push(JSON.stringify({ later: LATER_RULES.includes(later) ? later : 'clear' }));
    if (windows) out.push(JSON.stringify({ deep_work: windows }));
    const text = String(note || '').trim();
    if (text) out.push(JSON.stringify({ note: text }));
    return out.join('\n');
  }

  function summary(cards, place, days) {
    const parts = days.map((d) => {
      const s = dayStats(cards, place, d.date);
      return `${d.name} ${s.n} (${s.text})`;
    });
    parts.push(`Later ${cardsAt(cards, place, LATER).length}`, `Done ${cardsAt(cards, place, DONE).length}`);
    const n = moved(cards, place);
    if (n) parts.push(`${n} moved`);
    return parts.join(' · ');
  }

  globalThis.Plan3Logic = {
    LATER, DONE, ZONES, MAX_HEAVY, LIGHT_LIMIT, HOME_LIMIT, LATER_RULES,
    fmt, kind, isWork, addDays, places, cardsAt, dayStats, timeBar, homeLine, dueState, dueLine, matches, moved, lines,
    prompt, summary,
  };
})();
