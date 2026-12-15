/*
 * daily-workflow plan page: components.
 * Plan page format 10
 *
 * Copied into ~/.ai/worklog/plans/assets/ by `worklog render-plan` on every render. Do not edit the copy.
 * Light DOM custom elements (no shadow DOM), styled by plan.css (and base.css, the look shared with the other
 * pages). The renderer writes the content:
 *   <plan-page file>
 *     <header class="rail">headline, what the plan is,
 *       <plan-calendar date from to>the hour lines (.hr), then in .evs the free windows (.free) and the events: a
 *         block (.ev, data-start and data-end in minutes) followed by its popover (.pop; a busy block has none). The
 *         popover of a meeting holds a <plan-item no-check> (a note for AI, no checkbox) with the agenda points as
 *         <plan-item no-note> in its .sub; the popover of the Deep Work block holds text only.</plan-calendar>
 *     </header>
 *     <main>
 *       <plan-section name [sortable]><h2>title[<span class="sum">the 🍅 of the section</span>]</h2>
 *         <div class="items"><plan-item key label [url] [pr] [progress] [waiting-for] [no-check] [no-note] [done]>
 *           <div class="cbody">
 *             <div class="ct"><span class="t">title[<span class="links">: one link per PR the item names</span>]</span>
 *               [<span class="e">estimate</span>]</div>
 *             [<div class="m"><span class="txt">labels, reason and source as one line of text</span></div>]</div>
 *           [<div class="reqs" data-key><div class="req" data-text>stored note for AI and its result</div></div>]
 *           [<div class="sub">…</div>]</plan-item></div>
 *       </plan-section>
 *       <plan-section name><h2>title</h2><ul class="plain"><li>…</li></ul></plan-section>
 *         information (Resolved, Notion changes): plain rows, no items, so no checkbox, counter or note
 *       <plan-section name="ai_notes" class="general">the note for the whole plan and its stored notes</plan-section>
 *     </main>
 *   </plan-page>
 * The page is readable without JS. With JS every <plan-item> gets a checkbox (not with no-check) and an "add note"
 * link (not with no-note; a note for AI:
 * free text about what to do with the item), every section a "2 of 3" counter, the last section a field for a note
 * about the whole plan, and the bottom bar copies the "apply" prompt. In a sortable section the items get a grip:
 * drag it (native drag and drop) or press the arrow keys on it to reorder the list. Ticks, notes and the order live
 * in localStorage until that prompt is pasted into the session; then the plan JSON marks the items done (the done
 * attribute), stores the notes (.req) and has the lists in the new order, so they leave localStorage on the next
 * load. Items with the same `pr` (the same pull request in two sections) are ticked together. A ticked or done item
 * goes to the end of its list and is hidden; "Show done (N)" at the end of the section shows them until the reload.
 * The List / Board switch in the header (remembered in localStorage, List by default) turns the page into a board:
 * the calendar as a column on the left, then the plan lists stacked (each card only moves within its own list), In
 * progress and Waiting in the middle and Done on the right; the other sections show in the list view only. A card is dragged as a
 * whole and lands where it is dropped; dropping it into Done ticks it, into In progress or Waiting gives it a
 * `progress` (and a "waiting for" text) that the prompt sends like a tick. Cards the JSON marks done stay in Done.
 * Two cards of one pull request move together and show as one card in the middle and in Done. The order inside the
 * middle and right columns lives only in localStorage.
 * The calendar: a click on a block (or Enter or Space on it) opens its popover beside the block, one at a time; a
 * click outside it, Esc or a second click on the block closes it. On the page of today's plan a line marks the
 * current time and the events that are over are gray. A block with an agenda shows "ticked/all" after its title.
 * Load with <script defer src="..."> so all markup is parsed before upgrade.
 */
(function () {
  'use strict';

  // Key of the note for the whole plan; item keys always contain "|".
  const GENERAL = 'plan';

  const PlanLogic = {
    GENERAL,
    storageKey(file) {
      return 'daily-workflow:plan:' + file;
    },
    notesKey(file) {
      return 'daily-workflow:plan-notes:' + file;
    },
    orderKey(file) {
      return 'daily-workflow:plan-order:' + file;
    },
    progressKey(file) {
      return 'daily-workflow:plan-progress:' + file;
    },
    boardKey(file) {
      return 'daily-workflow:plan-board:' + file;
    },
    // The chosen view (list or board), the same for every plan.
    VIEW_KEY: 'daily-workflow:plan-view',
    // The board column of an item: done (ticked on the page or done in the JSON), in_progress, waiting or home (its
    // own list). progress: {key: {state, waitingFor}} moved on the page and not sent yet.
    place(item, ticks, progress) {
      if (item.done || ticks[item.key]) return 'done';
      const state = PlanLogic.stateOf(item, progress);
      return state === 'in_progress' || state === 'waiting' ? state : 'home';
    },
    stateOf(item, progress) {
      const p = progress[item.key];
      return p ? p.state || '' : item.progress || '';
    },
    waitingOf(item, progress) {
      const p = progress[item.key];
      return p && p.state === 'waiting' ? String(p.waitingFor || '') : item.waitingFor || '';
    },
    // The progress change of an item that the plan does not have yet, as prompt fields; null when there is none. A
    // tick wins: apply drops the progress of a done item.
    pendingProgress(item, ticks, progress) {
      if (item.done || ticks[item.key] || !progress[item.key]) return null;
      const state = PlanLogic.stateOf(item, progress);
      const waiting = state === 'waiting' ? PlanLogic.waitingOf(item, progress).trim() : '';
      const was = item.progress === 'waiting' ? item.waitingFor || '' : '';
      if (state === (item.progress || '') && waiting === was) return null;
      return state === 'waiting' ? { progress: state, waiting_for: waiting } : { progress: state };
    },
    // Moves the plan does not have yet; moves of unknown or done items are dropped.
    pruneProgress(items, ticks, progress) {
      const out = {};
      items.forEach((i) => { if (PlanLogic.pendingProgress(i, ticks, progress)) out[i.key] = progress[i.key]; });
      return out;
    },
    // The keys to hide in the middle and right columns: the second card of a pull request in the same column.
    hiddenTwins(items, places) {
      const seen = new Set();
      const out = new Set();
      items.forEach((i) => {
        const place = places[i.key];
        if (!i.pr || !place || place === 'home') return;
        const id = place + ' ' + i.pr;
        if (seen.has(id)) out.add(i.key); else seen.add(id);
      });
      return out;
    },
    // The new order of a list after its visible items were rearranged: keys shown elsewhere (in the middle or right
    // column) keep their position, the visible ones fill the other positions in their new order.
    fillOrder(full, visible) {
      const shown = new Set(visible);
      let i = 0;
      return full.map((k) => (shown.has(k) ? visible[i++] : k));
    },
    // The keys ticked together with `key`: every item with the same pull request URL, the item itself included.
    twins(items, key) {
      const item = items.find((i) => i.key === key);
      if (!item || !item.pr) return [key];
      return [...new Set([key].concat(items.filter((i) => i.pr === item.pr).map((i) => i.key)))];
    },
    // Ticks that are not in the JSON yet, in page order.
    pending(items, ticks) {
      return items.filter((i) => !i.done && ticks[i.key]);
    },
    // The note typed for a key, unless the plan already stores the same text for it.
    pendingNote(key, sent, notes) {
      const text = String(notes[key] || '').trim();
      return text && !(sent || []).includes(text) ? text : '';
    },
    // One line per item with a new tick, a new place on the board or a new note, in page order, then the note for
    // the whole plan, then one line per list whose order differs from the plan.
    lines(items, ticks, notes, generalSent, orders, progress) {
      const out = [];
      items.forEach((i) => {
        const done = !i.done && !!ticks[i.key];
        const moved = PlanLogic.pendingProgress(i, ticks, progress || {});
        const note = PlanLogic.pendingNote(i.key, i.sent, notes);
        if (!done && !moved && !note) return;
        const line = { key: i.key, label: i.label };
        if (done) line.done = true;
        if (moved) Object.assign(line, moved);
        if (note) line.note = note;
        out.push(line);
      });
      const general = PlanLogic.pendingNote(GENERAL, generalSent, notes);
      if (general) out.push({ key: GENERAL, label: 'Whole plan', note: general });
      return out.concat(orders || []);
    },
    prompt(file, lines) {
      return ['/daily-workflow:plan-day apply ' + file].concat(lines.map((l) => JSON.stringify(l))).join('\n');
    },
    summary(lines) {
      const done = lines.filter((l) => l.done).length;
      const moved = lines.filter((l) => 'progress' in l).length;
      const notes = lines.filter((l) => l.note).length;
      const lists = lines.filter((l) => l.order).length;
      return [done ? done + ' done' : '', moved ? moved + ' moved' : '', notes ? notes + (notes === 1 ? ' note' : ' notes') : '',
        lists ? lists + (lists === 1 ? ' list reordered' : ' lists reordered') : '']
        .filter(Boolean).join(' · ');
    },
    // Keys the JSON already marks done do not need to stay in localStorage.
    prune(items, ticks) {
      const out = {};
      const done = new Set(items.filter((i) => i.done).map((i) => i.key));
      Object.keys(ticks).forEach((k) => { if (ticks[k] && !done.has(k)) out[k] = true; });
      return out;
    },
    // Notes the plan already stores do not need to stay in localStorage; notes of unknown keys are kept.
    pruneNotes(items, notes, generalSent) {
      const sent = new Map(items.map((i) => [i.key, i.sent || []]));
      sent.set(GENERAL, generalSent || []);
      const out = {};
      Object.keys(notes).forEach((k) => {
        const text = PlanLogic.pendingNote(k, sent.get(k), notes);
        if (text) out[k] = text;
      });
      return out;
    },
    // The order the user arranged, applied to the keys the plan renders: the arranged keys that still exist come
    // first, the rest (items added since) keep the plan's order after them.
    mergeOrder(rendered, arranged) {
      const present = new Set(rendered);
      const first = (arranged || []).filter((k, i, all) => present.has(k) && all.indexOf(k) === i);
      const used = new Set(first);
      return first.concat(rendered.filter((k) => !used.has(k)));
    },
    sameOrder(a, b) {
      return a.length === b.length && a.every((k, i) => k === b[i]);
    },
    // Lists whose arranged order differs from the plan, as prompt lines; lists: [{name, keys}] as rendered.
    pendingOrders(lists, orders) {
      const out = [];
      lists.forEach((l) => {
        const keys = PlanLogic.mergeOrder(l.keys, orders[l.name]);
        if (!PlanLogic.sameOrder(keys, l.keys)) out.push({ order: l.name, keys });
      });
      return out;
    },
    // An order the plan already has does not need to stay in localStorage; orders of unknown lists are dropped.
    pruneOrders(lists, orders) {
      const out = {};
      PlanLogic.pendingOrders(lists, orders).forEach((o) => { out[o.order] = o.keys; });
      return out;
    },
    // The calendar at a moment (`now`: a Date): whether `date` (YYYY-MM-DD) is that day, the minutes since midnight,
    // and where the line of the current time stands, in minutes from `from`; null when it is another day or outside
    // the shown hours.
    calendarNow(date, from, to, now) {
      const pad = (n) => String(n).padStart(2, '0');
      const today = date === now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
      const minutes = now.getHours() * 60 + now.getMinutes();
      return { today, minutes, line: today && minutes >= from && minutes <= to ? minutes - from : null };
    },
    // Where a popover stands in the window: beside its block with the arrow on the block, or under the block when
    // there is no room beside it. block: {left, right, top, bottom}, size: {width, height} of the popover, view:
    // {width, height} of the window. `arrow` is the place of the arrow along the edge it stands on.
    popoverPlace(block, size, view) {
      const gap = 14;
      const edge = 8;
      const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi));
      const lowest = Math.max(edge, view.height - size.height - edge);
      if (block.right + gap + size.width > view.width - edge) {
        const left = clamp(block.left, edge, Math.max(edge, view.width - size.width - edge));
        return { under: true, left, top: Math.min(block.bottom + 12, lowest),
          arrow: clamp(block.left + 20 - left, 12, Math.max(12, size.width - 26)) };
      }
      const top = clamp(block.top - 10, edge, lowest);
      const aim = block.top + Math.min((block.bottom - block.top) / 2, 22);
      return { under: false, left: block.right + gap, top, arrow: clamp(aim - top - 7, 10, Math.max(10, size.height - 26)) };
    },
  };
  globalThis.PlanLogic = PlanLogic;
  if (typeof document === 'undefined') return;

  function load(key) {
    try { return JSON.parse(localStorage.getItem(key) || '{}') || {}; } catch (err) { return {}; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (err) { /* storage unavailable: lasts until reload */ }
  }
  function copy(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    const ta = document.createElement('textarea');
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    ta.remove();
    return Promise.resolve();
  }
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  };
  // Texts of the notes the plan already stores in one .reqs box.
  const sentTexts = (box) => (box ? [...box.querySelectorAll(':scope > .req')].map((r) => r.dataset.text || '') : []);
  const itemsOf = (box) => [...box.children].filter((c) => c.localName === 'plan-item');
  const keysOf = (box) => itemsOf(box).map((c) => c.getAttribute('key') || '');
  const noteInput = (placeholder) => {
    const input = el('textarea', 'field nin');
    input.rows = 2;
    input.placeholder = placeholder;
    input.setAttribute('aria-label', placeholder);
    return input;
  };

  // The handle of an item in a sortable list. A span, not a button: Firefox does not start a drag from a button.
  const grip = () => {
    const g = el('span', 'grip', '⋮⋮');
    g.draggable = true;
    g.tabIndex = 0;
    g.setAttribute('role', 'button');
    g.setAttribute('aria-label', 'Reorder: drag, or press the up and down arrow keys');
    g.title = 'Drag to reorder · ↑ ↓ on the keyboard';
    return g;
  };

  class PlanItem extends HTMLElement {
    connectedCallback() {
      if (this.mine) return;
      // A meeting in its popover cannot be ticked (no-check); an agenda point takes no note for AI (no-note).
      if (!this.hasAttribute('no-check')) {
        this.box = el('input', 'cbx');
        this.box.type = 'checkbox';
        this.box.setAttribute('aria-label', 'Done');
        this.prepend(this.box);
      }

      const reqs = this.querySelector(':scope > .reqs');
      this.sent = sentTexts(reqs);
      this.mine = el('div', 'mine');
      this.body = this.querySelector(':scope > .cbody');
      if (!this.hasAttribute('no-note')) {
        this.nbtn = el('button', 'link nbtn', 'add note');
        this.nbtn.type = 'button';
        this.nbtn.title = 'Note for AI: what to do with this item';
        // The link stands at the end of the line of text; an item without one has it on the title line.
        const text = this.body && this.body.querySelector(':scope > .m');
        const head = this.body && this.body.querySelector(':scope > .ct');
        const estimate = head && head.querySelector(':scope > .e');
        if (text) text.append(this.nbtn);
        else if (estimate) estimate.before(this.nbtn);
        else (head || this.body || this).append(this.nbtn);
      }
      const anchor = reqs || this.body || this.box;
      if (anchor) anchor.after(this.mine); else this.prepend(this.mine);
    }
    get data() {
      return { key: this.getAttribute('key') || '', label: this.getAttribute('label') || '',
        done: this.hasAttribute('done'), sent: this.sent, pr: this.getAttribute('pr') || '',
        progress: this.getAttribute('progress') || '', waitingFor: this.getAttribute('waiting-for') || '' };
    }
    get noteInput() {
      return this.mine.querySelector('.nin');
    }
    // "Waiting for" text of a card in the Waiting column of the board (shown there only, by plan.css).
    waitingInput(value) {
      if (!this.wfor) {
        this.wfor = el('input', 'field wfor');
        this.wfor.type = 'text';
        this.wfor.placeholder = 'Waiting for';
        this.wfor.setAttribute('aria-label', 'Waiting for');
        (this.body || this.box).after(this.wfor);
      }
      if (document.activeElement !== this.wfor) this.wfor.value = value;
      return this.wfor;
    }
    show(on) {
      if (!this.box) return;
      const done = this.hasAttribute('done');
      this.classList.toggle('ticked', done || on);
      this.box.checked = done || on;
      this.box.disabled = done;
      this.box.title = done ? 'Marked done in the plan' : '';
    }
    // The note typed on the page and not sent yet: click to edit.
    showNote(text) {
      this.classList.toggle('noted', !!text);
      if (this.nbtn) this.nbtn.textContent = text ? 'edit note' : 'add note';
      if (!text) { this.mine.replaceChildren(); return; }
      const view = el('div', 'mytext', 'Note: ' + text);
      view.title = 'Click to edit';
      this.mine.replaceChildren(view);
    }
    editNote(text) {
      this.classList.add('noted');
      const input = noteInput('Note for AI about this item');
      input.title = 'Enter saves, Shift+Enter starts a new line, Esc saves and closes; an empty note is removed';
      input.value = text;
      this.mine.replaceChildren(input);
      input.focus();
    }
  }

  class PlanSection extends HTMLElement {
    count() {
      const items = [...this.querySelectorAll('plan-item')];
      if (!items.length) return;
      if (!this.counter) {
        this.counter = el('span', 'cnt');
        const h2 = this.querySelector('h2');
        if (h2) h2.append(this.counter);
        // Ticked items sit at the end of their list, hidden; the button shows them (not remembered over a reload).
        this.toggle = el('button', 'link showdone');
        this.toggle.type = 'button';
        this.toggle.addEventListener('click', () => { this.classList.toggle('show-done'); this.count(); });
        this.append(this.toggle);
      }
      const ticked = items.filter((i) => i.classList.contains('ticked')).length;
      this.counter.textContent = ticked + ' of ' + items.length;
      this.toggle.hidden = ticked === 0;
      this.toggle.textContent = this.classList.contains('show-done') ? 'Hide done' : 'Show done (' + ticked + ')';
    }
  }

  // The calendar of the day in the header (or beside the board). The renderer draws it; this adds what needs the
  // clock (the line of the current time, past events in gray) and the popovers of the events.
  class PlanCalendar extends HTMLElement {
    connectedCallback() {
      if (this.blocks) return;
      this.from = Number(this.getAttribute('from')) || 0;
      this.to = Number(this.getAttribute('to')) || 0;
      this.blocks = [...this.querySelectorAll('.ev')];
      this.current = null;
      this.blocks.forEach((block) => {
        const pop = block.nextElementSibling;
        if (!pop || !pop.classList.contains('pop')) return;
        block.pop = pop;
        block.tabIndex = 0;
        block.setAttribute('role', 'button');
        block.setAttribute('aria-expanded', 'false');
        block.counter = block.querySelector('.ec');
      });
      this.line = el('div', 'now');
      this.line.hidden = true;
      const box = this.querySelector(':scope > .evs');
      if (box) box.append(this.line);

      this.addEventListener('click', (ev) => {
        const block = ev.target.closest('.ev');
        if (block && block.pop) this.toggle(block);
      });
      this.addEventListener('keydown', (ev) => {
        if ((ev.key !== 'Enter' && ev.key !== ' ') || !ev.target.pop) return;
        ev.preventDefault();
        this.toggle(ev.target);
      });
      // The path of the event, not the target: a click may replace its target (a note opens in place of its text).
      document.addEventListener('click', (ev) => {
        const open = this.current;
        if (!open) return;
        const path = ev.composedPath();
        if (!path.includes(open) && !path.includes(open.pop)) this.close();
      });
      // Esc in a note field closes the note first (the page handles it and stops the default).
      document.addEventListener('keydown', (ev) => {
        const open = this.current;
        if (ev.key !== 'Escape' || !open || ev.defaultPrevented) return;
        this.close();
        open.focus();
      });
      const place = () => this.place();
      window.addEventListener('scroll', place, { passive: true, capture: true });
      window.addEventListener('resize', place);
      if (typeof ResizeObserver !== 'undefined') this.sizes = new ResizeObserver(place);
      this.tick();
      window.setInterval(() => this.tick(), 30000);
    }
    toggle(block) {
      const same = this.current === block;
      this.close();
      if (same) return;
      this.current = block;
      block.classList.add('open');
      block.setAttribute('aria-expanded', 'true');
      block.pop.classList.add('open');
      if (this.sizes) this.sizes.observe(block.pop);
      this.place();
    }
    close() {
      const block = this.current;
      if (!block) return;
      this.current = null;
      block.classList.remove('open');
      block.setAttribute('aria-expanded', 'false');
      block.pop.classList.remove('open');
      if (this.sizes) this.sizes.unobserve(block.pop);
    }
    place() {
      const block = this.current;
      if (!block) return;
      const pop = block.pop;
      const bar = document.querySelector('.bar.on');
      const at = PlanLogic.popoverPlace(block.getBoundingClientRect(), { width: pop.offsetWidth, height: pop.offsetHeight },
        { width: window.innerWidth, height: window.innerHeight - (bar ? bar.offsetHeight : 0) });
      pop.classList.toggle('under', at.under);
      pop.style.left = at.left + 'px';
      pop.style.top = at.top + 'px';
      pop.style.setProperty('--arrow', at.arrow + 'px');
    }
    // The line of the current time and the past events, on the page of today's plan only.
    tick() {
      const now = PlanLogic.calendarNow(this.getAttribute('date') || '', this.from, this.to, new Date());
      this.blocks.forEach((b) => b.classList.toggle('past', now.today && Number(b.dataset.end) <= now.minutes));
      this.line.hidden = now.line === null;
      if (now.line !== null) this.line.style.setProperty('--at', String(now.line));
    }
    // "ticked/all" of the agenda points on every block that has an agenda.
    count() {
      this.blocks.forEach((block) => {
        if (!block.counter || !block.pop) return;
        const points = [...block.pop.querySelectorAll('.sub plan-item')];
        block.counter.textContent = points.filter((i) => i.classList.contains('ticked')).length + '/' + points.length;
      });
    }
  }

  // The board view: the sections of every left column (one gray column per group) and the columns in the middle and on
  // the right, with the calendar as a column before them. Every other section shows in the list view only.
  const BOARD_LEFT = [['code_review'], ['deep_work', 'priorities'], ['my_prs', 'needs_attention'],
    ['outside_limit', 'follow_ups']];
  const BOARD_ON = new Set(BOARD_LEFT.flat());
  const LANES = [
    { place: 'in_progress', title: 'In progress' },
    { place: 'waiting', title: 'Waiting' },
    { place: 'done', title: 'Done' },
  ];

  class PlanPage extends HTMLElement {
    connectedCallback() {
      if (this.ready) return;
      this.ready = true;
      const file = this.getAttribute('file') || location.pathname;
      this.file = file;
      this.storage = PlanLogic.storageKey(file);
      this.notesStorage = PlanLogic.notesKey(file);
      this.progressStorage = PlanLogic.progressKey(file);
      this.boardStorage = PlanLogic.boardKey(file);
      this.nodes = [...this.querySelectorAll('plan-item')];
      this.sections = [...this.querySelectorAll('plan-section')];
      this.calendar = this.querySelector('plan-calendar');
      this.editing = null;

      const general = this.querySelector('plan-section[name="ai_notes"]');
      this.generalSent = sentTexts(general && general.querySelector(':scope > .reqs[data-key="' + GENERAL + '"]'));
      this.ticks = PlanLogic.prune(this.items(), load(this.storage));
      // A meeting has no checkbox any more: a tick an older page kept for it is dropped.
      this.nodes.forEach((n) => { if (n.hasAttribute('no-check')) delete this.ticks[n.data.key]; });
      this.notes = PlanLogic.pruneNotes(this.items(), load(this.notesStorage), this.generalSent);
      this.progress = PlanLogic.pruneProgress(this.items(), this.ticks, load(this.progressStorage));
      this.boardOrder = load(this.boardStorage);
      save(this.storage, this.ticks);
      save(this.notesStorage, this.notes);
      save(this.progressStorage, this.progress);

      // Every list of items with its own items as rendered; sortable lists also get the order arranged in the browser.
      this.orderStorage = PlanLogic.orderKey(file);
      this.homes = this.sections
        .map((s) => ({ name: s.getAttribute('name') || '', section: s, box: s.querySelector(':scope > .items'),
          sortable: s.hasAttribute('sortable') }))
        .filter((l) => l.box)
        .map((l) => Object.assign(l, { keys: keysOf(l.box), items: itemsOf(l.box) }));
      this.homeOf = new Map();
      this.homes.forEach((l) => l.items.forEach((item) => this.homeOf.set(item, l)));
      this.lists = this.homes.filter((l) => l.sortable);
      this.orders = PlanLogic.pruneOrders(this.lists, load(this.orderStorage));
      save(this.orderStorage, this.orders);
      this.drag = null;
      this.lists.forEach((l) => { if (l.items.length > 1) l.items.forEach((item) => item.prepend(grip())); });

      if (general) {
        this.ginput = noteInput('Note for AI about the whole plan');
        this.ginput.value = this.notes[GENERAL] || '';
        general.querySelector('h2').after(this.ginput);
        this.ginput.addEventListener('input', () => {
          this.setNote(GENERAL, this.ginput.value);
          this.updateBar();
        });
      }

      this.bar = el('div', 'bar');
      this.counter = el('span', 'pending');
      const button = el('button', 'btn primary', 'Copy prompt');
      button.type = 'button';
      this.bar.append(this.counter, button);
      document.body.append(this.bar);

      this.addSwitch();
      this.addEventListener('change', (ev) => {
        const item = ev.target.closest('plan-item');
        if (!item || ev.target !== item.box) return;
        PlanLogic.twins(this.items(), item.data.key).forEach((key) => {
          if (ev.target.checked) this.ticks[key] = true; else delete this.ticks[key];
        });
        save(this.storage, this.ticks);
        this.layout();
        this.update();
      });
      this.addEventListener('input', (ev) => {
        const item = ev.target.classList && ev.target.classList.contains('wfor') && ev.target.closest('plan-item');
        if (!item) return;
        PlanLogic.twins(this.items(), item.data.key).forEach((key) => {
          this.progress[key] = { state: 'waiting', waitingFor: ev.target.value };
        });
        this.saveProgress();
        this.updateBar();
      });
      this.addEventListener('click', (ev) => {
        const hit = ev.target.closest('.nbtn, .mytext');
        const item = hit && hit.closest('plan-item');
        if (item) this.openNote(item);
      });
      this.addEventListener('keydown', (ev) => {
        if (ev.target.classList && ev.target.classList.contains('grip')) { this.moveByKey(ev); return; }
        if (!this.editing || ev.target !== this.editing.noteInput) return;
        if ((ev.key === 'Enter' && !ev.shiftKey) || ev.key === 'Escape') { ev.preventDefault(); this.closeNote(); }
      });
      this.addEventListener('dragstart', (ev) => {
        if (this.board) { this.boardDragStart(ev); return; }
        const item = ev.target.classList && ev.target.classList.contains('grip') && ev.target.closest('plan-item');
        const list = item && this.listOf(item);
        if (!list) return;
        this.drag = { item, list, dropped: false };
        ev.dataTransfer.effectAllowed = 'move';
        ev.dataTransfer.setData('text/plain', item.getAttribute('label') || '');
        ev.dataTransfer.setDragImage(item, 12, 12);
        // After the browser took the drag image; not at all when the drag is already over.
        requestAnimationFrame(() => { if (this.drag && this.drag.item === item) item.classList.add('dragging'); });
      });
      // While dragging, the item follows the pointer inside its own list; releasing anywhere keeps the new place,
      // Esc puts the list back.
      document.addEventListener('dragover', (ev) => {
        const d = this.drag;
        if (!d) return;
        if (d.board) { this.boardDragOver(ev); return; }
        ev.preventDefault();
        ev.dataTransfer.dropEffect = 'move';
        const over = ev.target.closest && ev.target.closest('plan-item');
        if (!over || over === d.item || over.parentElement !== d.list.box) return;
        const box = over.getBoundingClientRect();
        over[ev.clientY > box.top + box.height / 2 ? 'after' : 'before'](d.item);
      });
      document.addEventListener('drop', (ev) => {
        const d = this.drag;
        if (!d) return;
        // On the board only a drop over an allowed column counts; anywhere else the card goes back.
        if (d.board && !d.target) return;
        ev.preventDefault();
        d.dropped = true;
      });
      this.addEventListener('dragend', () => {
        const d = this.drag;
        if (!d) return;
        this.drag = null;
        d.item.classList.remove('dragging');
        if (d.board) { this.boardDrop(d); return; }
        if (d.dropped) this.commit(d.list); else this.layout();
      });
      this.addEventListener('focusout', (ev) => {
        if (this.editing && ev.target === this.editing.noteInput) this.closeNote();
      });
      button.addEventListener('click', () => {
        this.closeNote();
        copy(PlanLogic.prompt(this.file, this.lines())).then(() => {
          button.textContent = 'Copied: paste it into the session';
          window.setTimeout(() => { button.textContent = 'Copy prompt'; }, 2500);
        });
      });
      this.setView(load(PlanLogic.VIEW_KEY).view === 'board' ? 'board' : 'list');
    }
    items() {
      return this.nodes.map((n) => n.data);
    }
    lines() {
      return PlanLogic.lines(this.items(), this.ticks, this.notes, this.generalSent,
        PlanLogic.pendingOrders(this.lists, this.orders), this.progress);
    }
    listOf(item) {
      return this.lists.find((l) => l.box === item.parentElement);
    }
    // The order of a list: the plan's, with the order arranged in the browser on top.
    orderOf(list) {
      return list.sortable ? PlanLogic.mergeOrder(list.keys, this.orders[list.name]) : list.keys;
    }
    placeOf(item) {
      return this.board && BOARD_ON.has(this.homeOf.get(item)?.name)
        ? PlanLogic.place(item.data, this.ticks, this.progress) : 'home';
    }
    // Puts every item where it belongs: in the list view into its own list, in the list's order; on the board the
    // items of the board's lists into their column (the middle and right ones in the order arranged there).
    layout() {
      const lanes = { in_progress: [], waiting: [], done: [] };
      this.homes.forEach((list) => {
        const byKey = new Map();
        list.items.forEach((item) => byKey.set(item.data.key, (byKey.get(item.data.key) || []).concat(item)));
        this.orderOf(list).forEach((key) => {
          (byKey.get(key) || []).forEach((item) => {
            const place = this.placeOf(item);
            if (place === 'home') list.box.append(item); else lanes[place].push(item);
          });
        });
      });
      if (!this.board) return;
      const places = {};
      this.nodes.forEach((n) => { places[n.data.key] = this.placeOf(n); });
      const hidden = PlanLogic.hiddenTwins(this.items(), places);
      this.nodes.forEach((n) => {
        n.classList.toggle('twin', hidden.has(n.data.key));
        n.draggable = BOARD_ON.has(this.homeOf.get(n)?.name);
      });
      Object.keys(lanes).forEach((place) => {
        const box = this.lanes[place];
        const items = lanes[place];
        const keys = PlanLogic.mergeOrder(items.map((i) => i.data.key), this.boardOrder[place]);
        keys.forEach((key) => items.filter((i) => i.data.key === key).forEach((i) => box.append(i)));
        if (place === 'waiting') items.forEach((i) => i.waitingInput(PlanLogic.waitingOf(i.data, this.progress)));
      });
    }
    // The List / Board switch at the top of the header.
    addSwitch() {
      const rail = this.querySelector(':scope > .rail');
      if (!rail) return;
      this.switch = el('div', 'viewsw');
      this.switch.setAttribute('role', 'group');
      this.switch.setAttribute('aria-label', 'View');
      ['list', 'board'].forEach((view) => {
        const b = el('button', '', view === 'list' ? 'List' : 'Board');
        b.type = 'button';
        b.dataset.view = view;
        b.addEventListener('click', () => { this.setView(view); save(PlanLogic.VIEW_KEY, { view }); });
        this.switch.append(b);
      });
      rail.prepend(this.switch);
    }
    setView(view) {
      const board = view === 'board';
      if (board && !this.boardEl) this.buildBoard();
      this.board = board;
      this.classList.toggle('board-on', board);
      if (this.switch) {
        [...this.switch.children].forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === view)));
      }
      // The board's sections move into the board and back to their place in the page, and so does the calendar.
      (this.moved || []).forEach(({ section, mark, lane }) => { if (board) lane.append(section); else mark.after(section); });
      if (this.calendar && this.calendarMark) {
        this.calendar.close();
        if (board) this.boardEl.prepend(this.calendar); else this.calendarMark.after(this.calendar);
      }
      if (!board) this.nodes.forEach((n) => { n.classList.remove('twin'); n.draggable = false; });
      this.layout();
      this.update();
    }
    buildBoard() {
      const main = this.querySelector(':scope > main');
      this.boardEl = el('div', 'board');
      if (this.calendar) {
        this.calendarMark = document.createComment(' calendar ');
        this.calendar.before(this.calendarMark);
      }
      const cols = el('div', 'bcols');
      const left = el('div', 'bcol');
      const mid = el('div', 'bcol');
      const right = el('div', 'bcol');
      this.moved = [];
      BOARD_LEFT.forEach((names) => {
        const sections = names.map((n) => this.querySelector(':scope > main > plan-section[name="' + n + '"]')).filter(Boolean);
        if (!sections.length) return;
        const lane = el('div', 'lane');
        left.append(lane);
        sections.forEach((section) => {
          const mark = document.createComment(' ' + section.getAttribute('name') + ' ');
          section.before(mark);
          this.moved.push({ section, mark, lane });
        });
      });
      this.lanes = {};
      this.laneCounts = {};
      LANES.forEach((l) => {
        const lane = el('div', 'lane ' + l.place);
        lane.dataset.place = l.place;
        const h2 = el('h2', '', l.title);
        this.laneCounts[l.place] = el('span', 'cnt');
        h2.append(this.laneCounts[l.place]);
        const box = el('div', 'items drop');
        lane.append(h2, box);
        this.lanes[l.place] = box;
        (l.place === 'done' ? right : mid).append(lane);
      });
      cols.append(left, mid, right);
      this.boardEl.append(cols);
      main.prepend(this.boardEl);
    }
    // The column a dragged card may go to under the pointer: its own list (anywhere in the gray column that holds
    // it), In progress, Waiting or Done. A card the JSON marks done only moves within Done.
    targetOf(node, d) {
      const lane = node.closest && node.closest('.lane');
      if (!lane || !this.boardEl.contains(lane)) return null;
      const place = lane.dataset.place;
      if (d.item.data.done) return place === 'done' ? this.lanes.done : null;
      if (place) return this.lanes[place];
      return lane.contains(d.home.section) ? d.home.box : null;
    }
    boardDragStart(ev) {
      if (ev.target.closest && ev.target.closest('.wfor, .nin, a')) return;
      const item = ev.target.closest && ev.target.closest('plan-item');
      if (!item || !item.draggable) return;
      this.closeNote();
      this.drag = { board: true, item, home: this.homeOf.get(item), target: null, dropped: false };
      ev.dataTransfer.effectAllowed = 'move';
      ev.dataTransfer.setData('text/plain', item.getAttribute('label') || '');
      requestAnimationFrame(() => { if (this.drag && this.drag.item === item) item.classList.add('dragging'); });
    }
    // The card follows the pointer: before or after the card under it, or to the end of an empty column; it does not
    // move while the pointer is over the card itself, so it does not jump back and forth.
    boardDragOver(ev) {
      const d = this.drag;
      const box = this.targetOf(ev.target, d);
      d.target = box;
      if (!box) { ev.dataTransfer.dropEffect = 'none'; return; }
      ev.preventDefault();
      ev.dataTransfer.dropEffect = 'move';
      const over = ev.target.closest('plan-item');
      if (over === d.item) return;
      if (over && over.parentElement === box) {
        const r = over.getBoundingClientRect();
        over[ev.clientY > r.top + r.height / 2 ? 'after' : 'before'](d.item);
      } else if (d.item.parentElement !== box) {
        const first = [...box.children].find((c) => c.localName === 'plan-item' && !c.classList.contains('twin'));
        if (first && ev.clientY < first.getBoundingClientRect().top) box.prepend(d.item); else box.append(d.item);
      }
      this.countLanes();
    }
    boardDrop(d) {
      const box = d.dropped ? d.item.parentElement : null;
      const place = box && Object.keys(this.lanes).find((p) => this.lanes[p] === box);
      if (!box) { this.layout(); this.update(); return; }
      PlanLogic.twins(this.items(), d.item.data.key).forEach((key) => {
        const data = this.items().find((i) => i.key === key);
        if (!data || data.done) return;
        if (place === 'done') { this.ticks[key] = true; delete this.progress[key]; return; }
        delete this.ticks[key];
        if (place) this.progress[key] = { state: place, waitingFor: PlanLogic.waitingOf(data, this.progress) };
        else this.progress[key] = { state: '' };
      });
      save(this.storage, this.ticks);
      this.saveProgress();
      if (place) {
        this.boardOrder[place] = keysOf(box);
        save(this.boardStorage, this.boardOrder);
      } else {
        this.commit(d.home);
      }
      this.layout();
      this.update();
    }
    saveProgress() {
      this.progress = PlanLogic.pruneProgress(this.items(), this.ticks, this.progress);
      save(this.progressStorage, this.progress);
    }
    // The list was rearranged: remember its order, unless it is the plan's order again.
    commit(list) {
      if (!list.sortable) return;
      const keys = PlanLogic.fillOrder(this.orderOf(list), keysOf(list.box));
      if (PlanLogic.sameOrder(keys, list.keys)) delete this.orders[list.name]; else this.orders[list.name] = keys;
      save(this.orderStorage, this.orders);
      this.updateBar();
    }
    moveByKey(ev) {
      if (ev.key !== 'ArrowUp' && ev.key !== 'ArrowDown') return;
      ev.preventDefault();
      const item = ev.target.closest('plan-item');
      const list = item && this.listOf(item);
      const up = ev.key === 'ArrowUp';
      const other = item && (up ? item.previousElementSibling : item.nextElementSibling);
      if (!list || !other) return;
      other[up ? 'before' : 'after'](item);
      ev.target.focus();
      this.commit(list);
    }
    setNote(key, text) {
      if (String(text || '').trim()) this.notes[key] = String(text).trim(); else delete this.notes[key];
      save(this.notesStorage, this.notes);
    }
    openNote(item) {
      if (this.editing === item) return;
      this.closeNote();
      this.editing = item;
      item.editNote(this.notes[item.data.key] || '');
    }
    closeNote() {
      const item = this.editing;
      if (!item) return;
      this.editing = null;
      const input = item.noteInput;
      this.setNote(item.data.key, input ? input.value : '');
      this.update();
    }
    countLanes() {
      if (!this.board) return;
      Object.keys(this.lanes).forEach((place) => {
        this.laneCounts[place].textContent = String(itemsOf(this.lanes[place]).filter((i) => !i.classList.contains('twin')).length);
      });
    }
    update() {
      this.nodes.forEach((n) => {
        n.show(!!this.ticks[n.data.key]);
        if (n !== this.editing) n.showNote(PlanLogic.pendingNote(n.data.key, n.sent, this.notes));
      });
      this.sections.forEach((s) => s.count());
      if (this.calendar) this.calendar.count();
      this.countLanes();
      this.updateBar();
    }
    updateBar() {
      const lines = this.lines();
      this.counter.textContent = PlanLogic.summary(lines);
      this.bar.classList.toggle('on', lines.length > 0);
    }
  }

  // Items, sections and the calendar first, so the page finds them upgraded.
  customElements.define('plan-item', PlanItem);
  customElements.define('plan-section', PlanSection);
  customElements.define('plan-calendar', PlanCalendar);
  customElements.define('plan-page', PlanPage);
})();
