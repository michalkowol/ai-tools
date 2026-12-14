// node --test plugins/daily-workflow/tests/plan3_logic.test.js
// Loads the page logic the same way the browser does (a classic script on globalThis).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'scripts', 'wl', 'assets', 'plan3-logic.js'), 'utf8'),
  { filename: 'plan3-logic.js' });
const L = globalThis.Plan3Logic;

const D1 = '2026-12-15';
const D2 = '2026-12-16';
const D3 = '2026-12-17';
const days = [
  { date: D1, name: 'Tue', label: '15 Dec', free: 6 },
  { date: D2, name: 'Wed', label: '16 Dec', free: 15 },
  { date: D3, name: 'Thu', label: '17 Dec', free: 12 },
];
let n = 0;
const card = (o) => Object.assign({ id: 'c' + (++n), title: 'Card ' + n, est: 1, category: 'Work', priority: '', deep: false,
  due: '', pr: false, at: D1, zone: 'light' }, o);
const board = (cards, saved) => ({ cards, place: L.places(cards, days, saved) });

test('a card is heavy from 2 🍅 or when it is deep focus', () => {
  assert.equal(L.kind({ est: 2 }), 'heavy');
  assert.equal(L.kind({ est: 1.5 }), 'light');
  assert.equal(L.kind({ est: 0, deep: true }), 'heavy');
  assert.equal(L.kind({}), 'light');
});

test('saved moves win over the page, unless they name a place the plan does not have', () => {
  const a = card({ at: D1, zone: 'heavy' });
  const b = card({ at: 'later' });
  const c = card({ at: D2 });
  const gone = card({ at: '2026-12-01', zone: 'nope', est: 3 });
  const place = L.places([a, b, c, gone], days,
    { [a.id]: { at: 'later' }, [b.id]: { at: D3, zone: 'heavy' }, [c.id]: { at: '2026-01-01', zone: 'heavy' }, other: { at: D1 } });
  assert.deepEqual(place[a.id], { at: 'later', zone: 'heavy' });
  assert.deepEqual(place[b.id], { at: D3, zone: 'heavy' });
  assert.deepEqual(place[c.id], { at: D2, zone: 'light' });
  assert.deepEqual(place[gone.id], { at: 'later', zone: 'heavy' });
  assert.equal(Object.keys(place).length, 4);
});

test('capacity: 2 + 3, 1 + 5 or 0 + 7, orange at one light card over, red at two or at a third heavy card', () => {
  const day = (heavy, light) => {
    const cards = [];
    for (let i = 0; i < heavy; i++) cards.push(card({ zone: 'heavy' }));
    for (let i = 0; i < light; i++) cards.push(card({ zone: 'light' }));
    const b = board(cards);
    return L.dayStats(b.cards, b.place, D1);
  };
  assert.deepEqual([day(2, 3).level, day(1, 5).level, day(0, 7).level], ['ok', 'ok', 'ok']);
  assert.equal(day(2, 3).text, 'fits');
  assert.deepEqual([day(2, 4).level, day(2, 4).text, day(2, 4).allow], ['warn', '1 light over', 3]);
  assert.deepEqual([day(1, 7).level, day(1, 7).text], ['over', '2 light over']);
  assert.deepEqual([day(0, 8).level, day(0, 9).level], ['warn', 'over']);
  assert.deepEqual([day(3, 0).level, day(3, 0).text], ['over', '1 heavy over']);
  assert.equal(day(4, 5).text, '2 heavy + 2 light over');
  // The zone the user dropped a card into counts, not its estimate.
  const small = card({ est: 0.5, zone: 'light' });
  const b = board([small], { [small.id]: { at: D1, zone: 'heavy' } });
  assert.equal(L.dayStats(b.cards, b.place, D1).h, 1);
});

test('the time bar counts only Work cards against the free time', () => {
  const cards = [
    card({ est: 4, priority: 'P1', zone: 'heavy' }), card({ est: 2, priority: 'P2', zone: 'heavy' }),
    card({ est: 1, priority: 'P3' }), card({ est: 1, category: 'Home' }), card({ est: 0.5, category: 'Work+Home' }),
    card({ est: 0 }), card({ est: 3, at: D2 }),
  ];
  const b = board(cards);
  const bar = L.timeBar(b.cards, b.place, days[0]);
  assert.equal(bar.planned, 7.5);
  assert.equal(bar.diff, 1.5);
  assert.equal(bar.text, '7.5 🍅 work · 1.5 over');
  // P1 first; the card that starts at the free time (6 🍅) is over it, a card without an estimate has no segment.
  assert.deepEqual(bar.segs.map((s) => [s.est, s.zone, s.over]),
    [[4, 'heavy', false], [2, 'heavy', false], [1, 'light', true], [0.5, 'light', true]]);
  assert.equal(L.timeBar(b.cards, b.place, days[1]).text, '3 🍅 work · 12 left');
  assert.equal(L.timeBar(b.cards, b.place, days[2]).text, '0 🍅 work · 12 left');
});

test('Home cards have their own counter with a limit of two', () => {
  const home = () => card({ category: 'Home', est: 0.5 });
  const two = board([home(), home(), card({ category: 'Work+Home' })]);
  assert.deepEqual(L.homeLine(two.cards, two.place, D1), { n: 2, pom: 1, over: false, text: 'Home 2/2 light · 1 🍅 outside work time' });
  const three = board([home(), home(), home()]);
  assert.equal(L.homeLine(three.cards, three.place, D1).over, true);
  assert.equal(L.homeLine(three.cards, three.place, D2).n, 0);
});

test('deadlines: late when planned after the due date, not planned when left in Later and due by the day after the plan', () => {
  const onTime = card({ due: D2, at: D2 });
  const late = card({ due: D1, at: D2 });
  const overdue = card({ due: '2026-12-10', at: D1 });
  const waiting = card({ due: D3, at: 'later' });
  const nextDay = card({ due: '2026-12-18', at: 'later' });
  const far = card({ due: '2026-12-19', at: 'later' });
  const done = card({ due: D1, at: 'done' });
  const none = card({ at: D3 });
  const b = board([onTime, late, overdue, waiting, nextDay, far, done, none]);
  assert.deepEqual([onTime, late, overdue, waiting, nextDay, far, done, none].map((c) => L.dueState(c, b.place, days)),
    ['', 'late', 'late', 'not planned', 'not planned', '', '', '']);
  assert.deepEqual(L.dueLine(b.cards, b.place, days, D1), { due: 1, late: 1, text: '📅 1 due this day · 1 not planned in time' });
  assert.equal(L.dueLine(b.cards, b.place, days, D2).text, '📅 1 due this day');
  assert.equal(L.dueLine(b.cards, b.place, days, D3).text, '📅 1 due this day · 1 not planned in time');
  assert.equal(L.dueLine([none], L.places([none], days), days, D3).text, '');
});

test('filters of Later: text, category, priority, PRs and weight', () => {
  const c = card({ title: 'Review the Batch import', category: 'Work+Home', priority: 'P2', pr: true, est: 2 });
  const plain = card({ title: 'Sort the shelf', category: 'Home' });
  const all = { text: '', cat: '', prio: '', pr: '', weight: '' };
  const m = (x, f) => L.matches(x, Object.assign({}, all, f));
  assert.equal(m(c, {}), true);
  assert.deepEqual([m(c, { text: ' batch ' }), m(plain, { text: 'batch' })], [true, false]);
  assert.deepEqual([m(c, { cat: 'W' }), m(c, { cat: 'H' }), m(plain, { cat: 'W' }), m(plain, { cat: 'H' })], [true, true, false, true]);
  assert.deepEqual([m(c, { prio: 'P2' }), m(c, { prio: '-' }), m(plain, { prio: '-' })], [true, false, true]);
  assert.deepEqual([m(c, { pr: 'pr' }), m(c, { pr: 'nopr' }), m(plain, { pr: 'pr' })], [true, false, false]);
  assert.deepEqual([m(c, { weight: 'heavy' }), m(c, { weight: 'light' }), m(plain, { weight: 'light' })], [true, false, true]);
});

test('the prompt has one line per card, the Later rule, the windows and the note', () => {
  const a = card({ title: 'A "quoted" card', at: D1, zone: 'heavy' });
  const b = card({ title: 'B', at: 'later' });
  const c = card({ title: 'C', at: D2 });
  const cards = [a, b, c];
  const place = L.places(cards, days, { [b.id]: { at: D3, zone: 'heavy' }, [c.id]: { at: 'done' } });
  const cardLines = L.lines(cards, place);
  assert.deepEqual(cardLines, [
    { id: a.id, title: 'A "quoted" card', at: D1, zone: 'heavy' },
    { id: b.id, title: 'B', at: D3, zone: 'heavy' },
    { id: c.id, title: 'C', at: 'done' },
  ]);
  const text = L.prompt('plan-3-days/2026-12-15.json', cardLines, 'next_day', ['w1'], '  keep Thursday free ').split('\n');
  assert.equal(text[0], '/daily-workflow:plan-3-days apply plan-3-days/2026-12-15.json');
  assert.deepEqual(text.slice(1).map((l) => JSON.parse(l)),
    cardLines.concat([{ later: 'next_day' }, { deep_work: ['w1'] }, { note: 'keep Thursday free' }]));
  // No windows on the page: no deep_work line. An empty list means "no block". An unknown rule is the default one.
  const plain = L.prompt('f.json', [], 'bogus', null, ' ').split('\n');
  assert.deepEqual(plain, ['/daily-workflow:plan-3-days apply f.json', '{"later":"clear"}']);
  assert.equal(L.prompt('f.json', [], 'keep', [], '').split('\n')[2], '{"deep_work":[]}');
  assert.equal(L.moved(cards, place), 2);
  assert.equal(L.summary(cards, place, days), 'Tue 1 (fits) · Wed 0 (fits) · Thu 1 (fits) · Later 0 · Done 1 · 2 moved');
});
