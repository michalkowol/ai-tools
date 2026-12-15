// node --test plugins/daily-workflow/tests/plan_logic.test.js
// Loads the plan page script the same way the browser does (a classic script on globalThis).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

vm.runInThisContext(fs.readFileSync(path.join(__dirname, '..', 'scripts', 'wl', 'assets', 'plan.js'), 'utf8'),
  { filename: 'plan.js' });
const L = globalThis.PlanLogic;
const items = [
  { key: 'priorities|https://www.notion.so/a', label: 'Task A', done: false, sent: [] },
  { key: 'code_review|https://github.com/org/shop/pull/412', label: 'org/shop#412 Batch', done: false, sent: ['ping Alice'] },
  { key: 'daily_update.today|Ship it', label: 'Ship it', done: true, sent: [] },
];

test('pending ticks skip items the JSON already marks done', () => {
  const ticks = { 'priorities|https://www.notion.so/a': true, 'daily_update.today|Ship it': true };
  assert.deepEqual(L.pending(items, ticks).map((i) => i.label), ['Task A']);
});

test('lines carry new ticks and new notes, the note for the whole plan last', () => {
  const ticks = { 'priorities|https://www.notion.so/a': true, 'daily_update.today|Ship it': true };
  const notes = {
    'priorities|https://www.notion.so/a': '  set the reminder to 1 Dec ',
    'code_review|https://github.com/org/shop/pull/412': 'ping Alice',
    'daily_update.today|Ship it': 'mention the release',
    plan: 'move everything unfinished to tomorrow',
  };
  assert.deepEqual(L.lines(items, ticks, notes, []), [
    { key: 'priorities|https://www.notion.so/a', label: 'Task A', done: true, note: 'set the reminder to 1 Dec' },
    { key: 'daily_update.today|Ship it', label: 'Ship it', note: 'mention the release' },
    { key: 'plan', label: 'Whole plan', note: 'move everything unfinished to tomorrow' },
  ]);
  assert.deepEqual(L.lines(items, {}, { plan: 'same' }, ['same']), []);
  assert.equal(L.summary(L.lines(items, ticks, notes, [])), '1 done · 3 notes');
  assert.equal(L.summary(L.lines(items, {}, { plan: 'x' }, [])), '1 note');
});

test('prompt has the apply header and one JSON line per item', () => {
  const lines = L.prompt('plans/2026-11-26.json', [
    { key: 'priorities|https://www.notion.so/a', label: 'Task A', done: true },
    { key: 'plan', label: 'Whole plan', note: 'a "quoted" note' },
  ]).split('\n');
  assert.equal(lines[0], '/daily-workflow:plan-day apply plans/2026-11-26.json');
  assert.deepEqual(JSON.parse(lines[1]), { key: 'priorities|https://www.notion.so/a', label: 'Task A', done: true });
  assert.deepEqual(JSON.parse(lines[2]), { key: 'plan', label: 'Whole plan', note: 'a "quoted" note' });
  assert.equal(lines.length, 3);
});

test('prune notes drops what the plan already stores and keeps unknown keys', () => {
  const notes = { 'code_review|https://github.com/org/shop/pull/412': 'ping Alice', 'resolved|gone': 'keep me',
    'priorities|https://www.notion.so/a': '   ', plan: 'stored' };
  assert.deepEqual(L.pruneNotes(items, notes, ['stored']), { 'resolved|gone': 'keep me' });
  assert.equal(L.pendingNote('code_review|https://github.com/org/shop/pull/412', ['ping Alice'], { 'code_review|https://github.com/org/shop/pull/412': 'ping Alice again' }), 'ping Alice again');
});

test('prune drops ticks the JSON already has and keeps unknown keys', () => {
  const ticks = { 'daily_update.today|Ship it': true, 'resolved|gone': true, 'x|off': false };
  assert.deepEqual(L.prune(items, ticks), { 'resolved|gone': true });
});

test('an arranged order goes on top of the plan order; new items keep their place after it', () => {
  assert.deepEqual(L.mergeOrder(['a', 'b', 'c', 'new'], ['c', 'gone', 'a', 'c']), ['c', 'a', 'b', 'new']);
  assert.deepEqual(L.mergeOrder(['a', 'b'], undefined), ['a', 'b']);
});

test('only lists whose order differs from the plan are pending and stay in storage', () => {
  const lists = [{ name: 'priorities', keys: ['a', 'b', 'c'] }, { name: 'code_review', keys: ['x', 'y'] }];
  const orders = { priorities: ['c', 'a', 'b'], code_review: ['x', 'y'], removed_list: ['q'] };
  assert.deepEqual(L.pendingOrders(lists, orders), [{ order: 'priorities', keys: ['c', 'a', 'b'] }]);
  assert.deepEqual(L.pruneOrders(lists, orders), { priorities: ['c', 'a', 'b'] });
  assert.deepEqual(L.pruneOrders(lists, { priorities: ['a', 'b', 'c'] }), {});
});

test('order lines come last in the prompt and are counted in the summary', () => {
  const orders = [{ order: 'priorities', keys: ['c', 'a', 'b'] }];
  const lines = L.lines(items, { 'priorities|https://www.notion.so/a': true }, { plan: 'all' }, [], orders);
  assert.deepEqual(lines.map((l) => l.order || l.key), ['priorities|https://www.notion.so/a', 'plan', 'priorities']);
  assert.equal(L.summary(lines), '1 done · 1 note · 1 list reordered');
  assert.equal(L.summary(L.lines(items, {}, {}, [], orders.concat({ order: 'code_review', keys: [] }))), '2 lists reordered');
  assert.deepEqual(JSON.parse(L.prompt('plans/x.json', lines).split('\n')[3]), { order: 'priorities', keys: ['c', 'a', 'b'] });
});

test('storage keys are per plan file', () => {
  assert.equal(L.storageKey('plans/2026-11-26.json'), 'daily-workflow:plan:plans/2026-11-26.json');
  assert.equal(L.notesKey('plans/2026-11-26.json'), 'daily-workflow:plan-notes:plans/2026-11-26.json');
  assert.equal(L.orderKey('plans/2026-11-26.json'), 'daily-workflow:plan-order:plans/2026-11-26.json');
});

test('twins are the items with the same pull request, the item itself first', () => {
  const pr = 'https://github.com/org/shop/pull/412';
  const list = [
    { key: 'priorities|' + pr, pr },
    { key: 'code_review|' + pr, pr },
    { key: 'code_review|https://github.com/org/shop/pull/413', pr: 'https://github.com/org/shop/pull/413' },
    { key: 'priorities|https://www.notion.so/a', pr: '' },
  ];
  assert.deepEqual(L.twins(list, 'code_review|' + pr), ['code_review|' + pr, 'priorities|' + pr]);
  assert.deepEqual(L.twins(list, 'priorities|https://www.notion.so/a'), ['priorities|https://www.notion.so/a']);
  assert.deepEqual(L.twins(list, 'unknown'), ['unknown']);
});

test('board place: done wins, then the move made on the page, then the progress in the JSON', () => {
  const item = { key: 'priorities|a', done: false, progress: 'in_progress', waitingFor: '' };
  assert.equal(L.place(item, {}, {}), 'in_progress');
  assert.equal(L.place(item, {}, { 'priorities|a': { state: '' } }), 'home');
  assert.equal(L.place(item, {}, { 'priorities|a': { state: 'waiting', waitingFor: 'x' } }), 'waiting');
  assert.equal(L.place(item, { 'priorities|a': true }, {}), 'done');
  assert.equal(L.place({ key: 'k', done: true }, {}, { k: { state: 'waiting' } }), 'done');
});

test('a move is a prompt line until the plan has it; a tick drops it', () => {
  const list = [
    { key: 'priorities|a', label: 'A', done: false, sent: [], progress: '', waitingFor: '' },
    { key: 'priorities|b', label: 'B', done: false, sent: [], progress: 'waiting', waitingFor: 'agent' },
    { key: 'priorities|c', label: 'C', done: false, sent: [], progress: 'in_progress', waitingFor: '' },
  ];
  const progress = {
    'priorities|a': { state: 'waiting', waitingFor: ' call ' },
    'priorities|b': { state: 'waiting', waitingFor: 'agent' },
    'priorities|c': { state: '' },
  };
  const lines = L.lines(list, {}, {}, [], [], progress);
  assert.deepEqual(lines, [
    { key: 'priorities|a', label: 'A', progress: 'waiting', waiting_for: 'call' },
    { key: 'priorities|c', label: 'C', progress: '' },
  ]);
  assert.equal(L.summary(lines), '2 moved');
  assert.deepEqual(Object.keys(L.pruneProgress(list, {}, progress)), ['priorities|a', 'priorities|c']);
  assert.deepEqual(L.lines(list, { 'priorities|a': true }, {}, [], [], progress)[0],
    { key: 'priorities|a', label: 'A', done: true });
  assert.equal(L.waitingOf(list[1], {}), 'agent');
});

test('two cards of one pull request show once in the same board column', () => {
  const pr = 'https://github.com/org/shop/pull/412';
  const list = [{ key: 'priorities|' + pr, pr }, { key: 'code_review|' + pr, pr }, { key: 'code_review|x', pr: '' }];
  assert.deepEqual([...L.hiddenTwins(list, { ['priorities|' + pr]: 'done', ['code_review|' + pr]: 'done', 'code_review|x': 'done' })],
    ['code_review|' + pr]);
  assert.deepEqual([...L.hiddenTwins(list, { ['priorities|' + pr]: 'home', ['code_review|' + pr]: 'home' })], []);
});

test('reordering the visible cards of a list keeps the place of the cards shown elsewhere', () => {
  assert.deepEqual(L.fillOrder(['a', 'b', 'c', 'd'], ['d', 'a', 'c']), ['d', 'b', 'a', 'c']);
  assert.deepEqual(L.fillOrder(['a', 'b'], ['b', 'a']), ['b', 'a']);
  assert.equal(L.progressKey('plans/x.json'), 'daily-workflow:plan-progress:plans/x.json');
  assert.equal(L.boardKey('plans/x.json'), 'daily-workflow:plan-board:plans/x.json');
});

test('the line of the current time shows on the day of the plan, inside the shown hours', () => {
  const at = (h, m) => new Date(2026, 10, 23, h, m);
  assert.deepEqual(L.calendarNow('2026-11-23', 540, 1080, at(10, 50)), { today: true, minutes: 650, line: 110 });
  assert.deepEqual(L.calendarNow('2026-11-23', 540, 1080, at(8, 59)), { today: true, minutes: 539, line: null });
  assert.deepEqual(L.calendarNow('2026-11-23', 540, 1080, at(18, 0)), { today: true, minutes: 1080, line: 540 });
  assert.deepEqual(L.calendarNow('2026-11-22', 540, 1080, at(10, 50)), { today: false, minutes: 650, line: null });
  assert.equal(L.calendarNow('', 540, 1080, at(10, 50)).today, false);
});

test('a popover stands beside its block, under it when there is no room, and stays in the window', () => {
  const size = { width: 340, height: 220 };
  // Beside the block: 14 px to the right, a little above its top, the arrow near the top of the block.
  assert.deepEqual(L.popoverPlace({ left: 44, right: 300, top: 400, bottom: 460 }, size, { width: 1440, height: 900 }),
    { under: false, left: 314, top: 390, arrow: 25 });
  // Near the bottom of the window it moves up and the arrow follows the block.
  assert.deepEqual(L.popoverPlace({ left: 44, right: 300, top: 800, bottom: 830 }, size, { width: 1440, height: 900 }),
    { under: false, left: 314, top: 672, arrow: 136 });
  // No room beside a wide block: under it, at its left edge.
  assert.deepEqual(L.popoverPlace({ left: 44, right: 800, top: 400, bottom: 460 }, size, { width: 860, height: 900 }),
    { under: true, left: 44, top: 472, arrow: 20 });
  // A block at the right edge: the popover stays inside the window.
  assert.deepEqual(L.popoverPlace({ left: 700, right: 850, top: 100, bottom: 130 }, size, { width: 860, height: 900 }),
    { under: true, left: 512, top: 142, arrow: 208 });
});
