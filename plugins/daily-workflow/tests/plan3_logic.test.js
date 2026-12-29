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

test('the title names the month of the first day only when it differs', () => {
  assert.equal(L.title(days), '3-day plan, Tue 15 to Thu 17 Dec');
  assert.equal(L.title([{ name: 'Wed', label: '30 Dec' }, { name: 'Mon', label: '4 Jan' }]), '2-day plan, Wed 30 Dec to Mon 4 Jan');
  assert.equal(L.title([days[0]]), '1-day plan, Tue 15 Dec');
  assert.equal(L.title([]), 'Plan');
});

test('saved moves win over the page, unless they name a place the plan does not have', () => {
  const a = card({ at: D1, zone: 'heavy' });
  const b = card({ at: 'backlog' });
  const c = card({ at: D2 });
  const gone = card({ at: '2026-12-01', zone: 'nope', est: 3 });
  const resolved = card({ at: 'done', resolved: 'PR merged' });
  const place = L.places([a, b, c, gone, resolved], days, {
    [a.id]: { at: 'backlog' }, [b.id]: { at: D3, zone: 'heavy' }, [c.id]: { at: '2026-01-01', zone: 'heavy' },
    [resolved.id]: { at: D1 }, other: { at: D1 },
  });
  assert.deepEqual(place[a.id], { at: 'backlog', zone: 'heavy' });
  assert.deepEqual(place[b.id], { at: D3, zone: 'heavy' });
  assert.deepEqual(place[c.id], { at: D2, zone: 'light' });
  assert.deepEqual(place[gone.id], { at: 'backlog', zone: 'heavy' });
  // A resolved card starts in Done and can be taken out of it like any other card.
  assert.deepEqual(L.places([resolved], days)[resolved.id], { at: 'done', zone: 'light' });
  assert.deepEqual(place[resolved.id], { at: D1, zone: 'light' });
  assert.equal(Object.keys(place).length, 5);
});

test('capacity: 2 + 3, 1 + 5 or 0 + 7; a zone warns at one light card over and is over at two or at a third heavy card', () => {
  const day = (heavy, light) => {
    const cards = [];
    for (let i = 0; i < heavy; i++) cards.push(card({ zone: 'heavy' }));
    for (let i = 0; i < light; i++) cards.push(card({ zone: 'light' }));
    const b = board(cards);
    return L.dayStats(b.cards, b.place, D1);
  };
  const tones = (s) => [s.heavy.tone, s.light.tone];
  assert.deepEqual([tones(day(2, 3)), tones(day(1, 5)), tones(day(0, 7))], [['', ''], ['', ''], ['', '']]);
  assert.deepEqual([day(2, 3).heavy.text, day(2, 3).light.text], ['2 of 2', '3 of 3']);
  assert.deepEqual([day(2, 4).light, day(2, 4).allow], [{ text: '4 of 3', tone: 'warn' }, 3]);
  assert.deepEqual(day(1, 7).light, { text: '7 of 5', tone: 'over' });
  assert.deepEqual([day(0, 8).light.tone, day(0, 9).light.tone, day(0, 8).light.text], ['warn', 'over', '8 of 7']);
  assert.deepEqual(day(3, 0).heavy, { text: '3 of 2', tone: 'over' });
  // Above two heavy cards the light limit stays the one for two.
  assert.deepEqual([day(4, 5).overHeavy, day(4, 5).overLight, day(4, 5).n], [2, 2, 9]);
  // The zone the user dropped a card into counts, not its estimate.
  const small = card({ est: 0.5, zone: 'light' });
  const b = board([small], { [small.id]: { at: D1, zone: 'heavy' } });
  assert.equal(L.dayStats(b.cards, b.place, D1).h, 1);
});

test('the time of a day counts only Work cards against the free time and names the unit once', () => {
  const cards = [
    card({ est: 4, priority: 'P1', zone: 'heavy' }), card({ est: 2, priority: 'P2', zone: 'heavy' }),
    card({ est: 1, priority: 'P3' }), card({ est: 1, category: 'Home' }), card({ est: 0.5, category: 'Work+Home' }),
    card({ est: 0 }), card({ est: 3, at: D2 }), card({ est: 5, at: 'backlog' }), card({ est: 5, at: 'done' }),
  ];
  const b = board(cards);
  assert.deepEqual(L.timeBar(b.cards, b.place, days[0]), { planned: 7.5, free: 6, over: 1.5, text: '7.5 of 6 🍅' });
  assert.deepEqual(L.timeBar(b.cards, b.place, days[1]), { planned: 3, free: 15, over: 0, text: '3 of 15 🍅' });
  assert.equal(L.timeBar(b.cards, b.place, days[2]).text, '0 of 12 🍅');
  // The estimate on a card is a bare number, with ~ when it is assumed.
  assert.deepEqual([L.estimate({ est: 0.5 }), L.estimate({ est: 4, assumed: true }), L.estimate({ est: 0 })], ['0.5', '~4', '']);
});

test('Home cards have their own counter with a limit of two', () => {
  const home = () => card({ category: 'Home', est: 0.5 });
  const two = board([home(), home(), card({ category: 'Work+Home' })]);
  assert.deepEqual(L.homeLine(two.cards, two.place, D1), { n: 2, over: false, text: 'Home 2 of 2' });
  const three = board([home(), home(), home()]);
  assert.deepEqual(L.homeLine(three.cards, three.place, D1), { n: 3, over: true, text: 'Home 3 of 2' });
  assert.deepEqual(L.homeLine(three.cards, three.place, D2), { n: 0, over: false, text: '' });
});

test('deadlines: late when planned after the due date, not planned when left in the Backlog and due by the day after the plan', () => {
  const onTime = card({ due: D2, at: D2 });
  const late = card({ due: D1, at: D2 });
  const overdue = card({ due: '2026-12-10', at: D1 });
  const waiting = card({ due: D3, at: 'backlog' });
  const nextDay = card({ due: '2026-12-18', at: 'backlog' });
  const far = card({ due: '2026-12-19', at: 'backlog' });
  const later = card({ due: '2026-12-18', at: 'later' });
  const done = card({ due: D1, at: 'done' });
  const none = card({ at: D3 });
  const b = board([onTime, late, overdue, waiting, nextDay, far, later, done, none]);
  assert.deepEqual([onTime, late, overdue, waiting, nextDay, far, later, done, none].map((c) => L.dueState(c, b.place, days)),
    ['', 'late', 'late', 'not planned', 'not planned', '', 'not planned', '', '']);
  assert.deepEqual(L.dueLine(b.cards, b.place, days, D1), { due: 1, late: 1, text: '1 due, 1 not in time' });
  assert.equal(L.dueLine(b.cards, b.place, days, D2).text, '1 due');
  assert.equal(L.dueLine(b.cards, b.place, days, D3).text, '1 due, 1 not in time');
  assert.equal(L.dueLine([none], L.places([none], days), days, D3).text, '');
});

test('the line of a card: priority, Home, deep, PR, the due date with its mark and the reasons', () => {
  const full = card({ priority: 'P1', category: 'Home', deep: true, pr: true, due: D1, dueLabel: 'Tue 15 Dec', at: D2,
    highlight: 'on the train', resolved: 'PR merged' });
  const plain = card({ priority: 'P3', category: 'Work+Home', due: D3, at: D1 });
  const bare = card({});
  const b = board([full, plain, bare]);
  assert.deepEqual(L.meta(full, b.place, days), [['P1', 'over'], ['Home', ''], ['deep', ''], ['PR', ''],
    ['due Tue 15 Dec, late', 'over'], ['on the train', 'strong'], ['PR merged', 'strong']]);
  // Work is the default and has no word; only P1 is marked; a due date without a label shows the date.
  assert.deepEqual(L.meta(plain, b.place, days), [['P3', ''], ['due 2026-12-17', '']]);
  assert.deepEqual(L.meta(bare, b.place, days), []);
});

test('filters: text, category, priority, PRs and weight', () => {
  const c = card({ title: 'Review the Batch import', category: 'Work+Home', priority: 'P2', pr: true, est: 2 });
  const plain = card({ title: 'Sort the shelf', category: 'Home' });
  const m = (x, f) => L.matches(x, Object.assign({}, L.NO_FILTER, f));
  assert.equal(m(c, {}), true);
  assert.deepEqual([m(c, { text: ' batch ' }), m(plain, { text: 'batch' })], [true, false]);
  assert.deepEqual([m(c, { cat: 'W' }), m(c, { cat: 'H' }), m(plain, { cat: 'W' }), m(plain, { cat: 'H' })], [true, true, false, true]);
  assert.deepEqual([m(c, { prio: 'P2' }), m(c, { prio: '-' }), m(plain, { prio: '-' })], [true, false, true]);
  assert.deepEqual([m(c, { pr: 'pr' }), m(c, { pr: 'nopr' }), m(plain, { pr: 'pr' })], [true, false, false]);
  assert.deepEqual([m(c, { weight: 'heavy' }), m(c, { weight: 'light' }), m(plain, { weight: 'light' })], [true, false, true]);
  // The count and the Clear button show only while a filter is set.
  assert.deepEqual([L.filtering(L.NO_FILTER), L.filtering({ text: '  ' }), L.filtering({ text: 'a' }),
    L.filtering(Object.assign({}, L.NO_FILTER, { pr: 'pr' }))], [false, false, true, true]);
});

test('the prompt has one line per card with its note, the rule for Later, the windows and the note for the plan', () => {
  const a = card({ title: 'A "quoted" card', at: D1, zone: 'heavy' });
  const b = card({ title: 'B', at: 'backlog' });
  const c = card({ title: 'C', at: D2 });
  const d = card({ title: 'D', at: 'backlog' });
  const cards = [a, b, c, d];
  const place = L.places(cards, days, { [b.id]: { at: D3, zone: 'heavy' }, [c.id]: { at: 'done' } });
  const notes = { [a.id]: '  split it in two ', [c.id]: '   ', gone: 'x' };
  const cardLines = L.lines(cards, place, notes);
  assert.deepEqual(cardLines, [
    { id: a.id, title: 'A "quoted" card', at: D1, zone: 'heavy', note: 'split it in two' },
    { id: b.id, title: 'B', at: D3, zone: 'heavy' },
    { id: c.id, title: 'C', at: 'done' },
    { id: d.id, title: 'D', at: 'backlog' },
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
  // The bottom bar: the cards not processed yet, then what the prompt carries beyond where the page put the cards.
  assert.equal(L.summary(cards, place, notes), '1 left in Backlog, 2 moved, 1 card note');
  assert.equal(L.summary(cards, place, { [a.id]: 'x', [b.id]: 'y' }), '1 left in Backlog, 2 moved, 2 card notes');
  assert.equal(L.summary(cards, L.places(cards, days), {}), '2 left in Backlog');
  assert.equal(L.summary([a], L.places([a], days), {}), '');
  // Later is a place without a zone, off every day.
  const off = L.places(cards, days, { [a.id]: { at: 'later' } });
  assert.deepEqual(L.lines([a], off, {}), [{ id: a.id, title: 'A "quoted" card', at: 'later' }]);
  assert.deepEqual([L.cardsAt(cards, off, 'later').length, L.dayStats(cards, off, D1).n, L.moved(cards, off)], [1, 0, 1]);
});

test('a card added on the page: the fields of the form, its line with `new`, and the summary', () => {
  const a = L.newCard('new-1', { title: '  Call   the dentist ', est: '2', category: 'Home', priority: 'P2' });
  assert.deepEqual([a.id, a.title, a.est, a.category, a.priority, a.added, a.at, a.zone, a.href],
    ['new-1', 'Call the dentist', 2, 'Home', 'P2', true, 'backlog', 'heavy', '']);
  // Without the other fields: no estimate, Work, no priority. A value the form does not offer is the default.
  const b = L.newCard('new-2', { title: 'Write the report', est: '7', category: 'Other', priority: 'P9' });
  assert.deepEqual([b.est, b.category, b.priority, b.zone], [0, 'Work', '', 'light']);
  assert.equal(L.newCard('new-3').title, '');
  assert.deepEqual([L.estimateName(0), L.estimateName(0.5), L.estimateName(10)], ['None', '0.5 x 🍅', '10 x 🍅']);
  assert.equal(L.ESTIMATES[0], 0);

  const old = card({ title: 'Old', at: 'backlog' });
  const cards = [old, a, b];
  const place = L.places(cards, days, { [a.id]: { at: D2, zone: 'light' } });
  assert.deepEqual(place[b.id], { at: 'backlog', zone: 'light' });
  assert.deepEqual(L.lines(cards, place, { [a.id]: ' project Health ' }), [
    { id: old.id, title: 'Old', at: 'backlog' },
    { new: 'new-1', title: 'Call the dentist', estimate: '2 x 🍅', category: 'Home', at: D2, priority: 'P2', zone: 'light',
      note: 'project Health' },
    { new: 'new-2', title: 'Write the report', estimate: 'None', category: 'Work', at: 'backlog' },
  ]);
  // A new card is counted like any other: no estimate puts no time on its day, a Home card is on the Home counter.
  assert.equal(L.timeBar(cards, place, days[1]).planned, 0);
  assert.equal(L.homeLine(cards, place, D2).text, 'Home 1 of 2');
  assert.equal(L.matches(a, Object.assign({}, L.NO_FILTER, { text: 'dentist', cat: 'H', prio: 'P2', weight: 'heavy' })), true);
  // It is not "moved": the prompt carries it wherever it stands.
  assert.equal(L.moved(cards, place), 0);
  assert.equal(L.summary(cards, place, { [a.id]: 'x' }), '2 left in Backlog, 2 new, 1 card note');
  assert.deepEqual(L.meta(a, place, days), [['P2', ''], ['Home', ''], ['new', 'strong']]);
  const failed = L.newCard('new-4', { title: 'x', failed: 'failed: Notion said no' });
  assert.deepEqual(L.meta(failed, L.places([failed], days), days),
    [['new', 'strong'], ['not created: Notion said no', 'over']]);
});
