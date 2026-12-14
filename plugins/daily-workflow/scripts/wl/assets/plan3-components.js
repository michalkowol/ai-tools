/*
 * daily-workflow 3-day plan page: components.
 * 3-day plan page format 1
 *
 * Copied into ~/.ai/worklog/plan-3-days/assets/ by `worklog render-plan-3-days` on every render. Do not edit the copy.
 * Light DOM custom elements (no shadow DOM), styled by plan3.css; the logic is in plan3-logic.js. The renderer
 * writes the content:
 *   <plan3-board file date generated-at [next-day next-day-label] [later] [applied-at] [note]>
 *     <plan3-day date name label free free-text>meetings and the note of the day</plan3-day>
 *     <plan3-card card-id [href] [est] [assumed] category [priority] [deep] [project] [status] [due due-label] [pr]
 *                 [highlight] at zone>title</plan3-card>
 *     <plan3-window window-id label [chosen]>note</plan3-window>     a free window for a Deep Work block
 *     <plan3-deep-note>…</plan3-deep-note>
 *     <plan3-missing source>reason</plan3-missing>
 *   </plan3-board>
 * The board draws every day as a column with a Heavy and a Light zone, Later and Done below them. Above the zones
 * of a day: the capacity pill (the zones count cards), the time bar (the 🍅 of the Work cards against the free time
 * between the meetings, the part over it hatched), the Home counter and the cards due that day. A card is dragged
 * to a zone, or clicked (Enter on the keyboard) and then the zone is clicked. A card planned after its Due Date, or
 * left in Later although it is due, gets a red mark. Later has filters; they only hide cards there.
 * Where the cards stand, the answers and the note live in localStorage until the prompt of the bottom bar is pasted
 * into the session; a plan made again (another generated-at) starts from the page.
 * Load with <script defer src="..."> after plan3-logic.js, so all markup is parsed before upgrade.
 */
(() => {
  'use strict';
  const L = globalThis.Plan3Logic;
  if (typeof document === 'undefined' || !L) return;

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  };
  const add = (parent, ...children) => { parent.append(...children.filter(Boolean)); return parent; };
  const CAT = { 'Work': 'W', 'Home': 'H', 'Work+Home': 'W+H' };
  const LATER_TEXT = {
    clear: ['No Reminder, stays in Next Actions', 'Priority decides when the card comes back to a plan.'],
    next_day: ['Reminder on the next working day', 'The card comes back at the next planning.'],
    keep: ['No change', 'The card keeps its Reminder; an old one shows up as overdue.'],
  };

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

  class Plan3Board extends HTMLElement {
    connectedCallback() {
      if (this.built) return;
      this.built = true;
      const kids = (name) => [...this.children].filter((c) => c.localName === name);
      this.file = this.getAttribute('file') || '';
      this.days = kids('plan3-day').map((n) => ({
        date: n.getAttribute('date'), name: n.getAttribute('name') || '', label: n.getAttribute('label') || '',
        free: Number(n.getAttribute('free')) || 0, freeText: n.getAttribute('free-text') || '', note: n.textContent.trim(),
      }));
      this.cards = kids('plan3-card').map((n) => ({
        id: n.getAttribute('card-id'), title: n.textContent.trim(), href: n.getAttribute('href') || '',
        est: Number(n.getAttribute('est')) || 0, assumed: n.hasAttribute('assumed'),
        category: n.getAttribute('category') || 'Work', priority: n.getAttribute('priority') || '',
        deep: n.hasAttribute('deep'), project: n.getAttribute('project') || '', status: n.getAttribute('status') || '',
        due: n.getAttribute('due') || '', dueLabel: n.getAttribute('due-label') || '', pr: n.hasAttribute('pr'),
        highlight: n.getAttribute('highlight') || '', at: n.getAttribute('at'), zone: n.getAttribute('zone'),
      }));
      this.windows = kids('plan3-window').map((n) => ({
        id: n.getAttribute('window-id'), label: n.getAttribute('label') || '', chosen: n.hasAttribute('chosen'),
        note: n.textContent.trim(),
      }));
      this.deepNote = kids('plan3-deep-note').map((n) => n.textContent.trim()).join(' ');
      this.missing = kids('plan3-missing').map((n) => `${n.getAttribute('source') || ''} (${n.textContent.trim()})`);
      this.nextDay = this.getAttribute('next-day-label') || '';
      this.sentNote = this.getAttribute('note') || '';
      this.key = 'daily-workflow:plan-3-days:' + this.file;
      this.gen = this.getAttribute('generated-at') || '';
      this.filter = { text: '', cat: '', prio: '', pr: '', weight: '' };
      this.selected = null;
      this.load();
      this.build();
      this.refresh();
      this.classList.add('ready');
    }

    defaults() {
      return {
        place: L.places(this.cards, this.days, {}),
        later: L.LATER_RULES.includes(this.getAttribute('later')) ? this.getAttribute('later') : 'clear',
        deep: this.windows.filter((w) => w.chosen).map((w) => w.id),
      };
    }

    load() {
      let saved = null;
      try { saved = JSON.parse(localStorage.getItem(this.key) || 'null'); } catch (err) { saved = null; }
      // A plan made again starts from the page, not from the moves of the plan it replaced.
      if (!saved || saved.gen !== this.gen) saved = {};
      const base = this.defaults();
      this.place = L.places(this.cards, this.days, saved.place);
      this.later = L.LATER_RULES.includes(saved.later) && (saved.later !== 'next_day' || this.nextDay) ? saved.later : base.later;
      const ids = new Set(this.windows.map((w) => w.id));
      this.deep = Array.isArray(saved.deep) ? saved.deep.filter((id) => ids.has(id)) : base.deep;
      this.note = typeof saved.note === 'string' ? saved.note : this.sentNote;
    }

    save() {
      const state = { gen: this.gen, place: this.place, later: this.later, deep: this.deep, note: this.note };
      try { localStorage.setItem(this.key, JSON.stringify(state)); } catch (err) { /* storage unavailable: lasts until reload */ }
    }

    build() {
      const first = this.days[0];
      const last = this.days[this.days.length - 1];
      const applied = this.getAttribute('applied-at');
      const range = first === last ? `${first.name} ${first.label}` : `${first.name} ${first.label} – ${last.name} ${last.label}`;
      const head = add(el('header', 'top'),
        el('div', 'eyebrow', ['3-day plan', range, applied ? 'applied ' + applied.slice(0, 16).replace('T', ' ') : ''].filter(Boolean).join(' · ')),
        el('h1', null, 'Where does every card go?'),
        el('p', 'hint', 'Drag a card to a day, into Heavy (2 🍅 or more, or deep focus) or Light, or click a card and then a zone. '
          + 'A day holds 2 heavy + 3 light, 1 + 5 or 0 + 7: one light card too many turns it orange, more turn it red. '
          + 'The colour is information only. The bar compares the 🍅 of the Work cards with the free time between the meetings.'));

      this.daysEl = el('div', 'days');
      this.daysEl.style.setProperty('--days', String(this.days.length));
      this.days.forEach((d) => {
        const ui = { lv: el('span', 'lv'), bar: el('div', 'bar'), cap: el('i', 'cap'), barlabel: el('div', 'barlabel'),
          home: el('div', 'xline'), due: el('div', 'xline') };
        ui.cap.append(el('span', null, `${d.freeText} · ${d.free} 🍅`));
        ui.heavy = this.zone(d.date, 'heavy', 'Heavy');
        ui.light = this.zone(d.date, 'light', 'Light');
        ui.box = add(el('section', 'day'),
          add(el('div', 'dn'), el('span', 'name', d.name), el('span', 'date', d.label), ui.lv),
          add(el('div', 'barwrap'), ui.bar, ui.cap), ui.barlabel, ui.home, ui.due,
          d.note ? el('div', 'note', d.note) : null, ui.heavy, ui.light);
        d.ui = ui;
        this.daysEl.append(ui.box);
      });

      this.laterEl = this.bucket(L.LATER, 'later');
      this.doneEl = this.bucket(L.DONE, 'done');
      this.laterEl.cards.before(this.filters());
      const tray = add(el('div', 'tray'), this.laterEl, this.doneEl);

      this.nodes = new Map();
      this.cards.forEach((c) => this.nodes.set(c.id, this.cardNode(c)));

      const missing = this.missing.length ? el('p', 'missing', 'Missing sources: ' + this.missing.join('; ')) : null;
      this.sumEl = el('span', 'sum');
      const reset = el('button', 'btn', 'Reset');
      reset.type = 'button';
      reset.addEventListener('click', () => {
        if (!window.confirm('Put every card back where the page had it?')) return;
        Object.assign(this, this.defaults());
        this.renderAnswers();
        this.refresh();
      });
      this.copyBtn = el('button', 'btn primary', 'Copy prompt');
      this.copyBtn.type = 'button';
      this.copyBtn.addEventListener('click', () => {
        copy(this.prompt()).then(() => {
          this.copyBtn.textContent = 'Copied: paste it into the session';
          window.setTimeout(() => { this.copyBtn.textContent = 'Copy prompt'; }, 2500);
        });
      });
      this.answersEl = el('section', 'answers');
      this.renderAnswers();
      this.replaceChildren(...[head, this.daysEl, tray, this.answersEl, missing,
        add(el('footer', 'bottom'), this.sumEl, reset, this.copyBtn)].filter(Boolean));
      this.addEventListener('click', () => this.select(null));
    }

    // A drop target: a zone of a day, Later or Done.
    target(node, at, zone) {
      node.tabIndex = 0;
      node.addEventListener('dragover', (e) => { e.preventDefault(); node.classList.add('over'); });
      node.addEventListener('dragleave', () => node.classList.remove('over'));
      node.addEventListener('drop', (e) => {
        e.preventDefault();
        node.classList.remove('over');
        const id = this.dragging || (e.dataTransfer && e.dataTransfer.getData('text/plain'));
        if (id) this.move(id, at, zone);
      });
      const drop = (e) => {
        if (!this.selected || e.target.closest('.card, .filters')) return;
        e.stopPropagation();
        this.move(this.selected, at, zone);
      };
      node.addEventListener('click', drop);
      node.addEventListener('keydown', (e) => {
        if (e.target === node && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); drop(e); }
      });
      (this.targets = this.targets || []).push(node);
      return node;
    }

    zone(at, zone, label) {
      const node = el('div', 'zone ' + zone);
      node.count = el('span');
      node.cards = el('div', 'stack');
      node.hint = el('div', 'drop-hint', 'Drop here');
      add(node, add(el('div', 'gl'), el('span', null, label), node.count), node.cards, node.hint);
      node.setAttribute('aria-label', `${label} zone`);
      return this.target(node, at, zone);
    }

    bucket(at, cls) {
      const node = el('section', 'bucket ' + cls);
      node.title_ = el('span');
      node.small = el('small');
      node.cards = el('div', 'chips');
      add(node, add(el('h3'), node.title_, node.small), node.cards);
      return this.target(node, at);
    }

    filters() {
      const bar = el('div', 'filters');
      const input = Object.assign(el('input', 'field'), { type: 'search', placeholder: 'Search in the title…' });
      input.setAttribute('aria-label', 'Search in the title');
      input.addEventListener('input', () => { this.filter.text = input.value; this.applyFilters(); });
      const select = (name, label, options) => {
        const s = el('select', 'field');
        s.setAttribute('aria-label', label);
        options.forEach(([value, text]) => s.append(Object.assign(el('option', null, text), { value })));
        s.addEventListener('change', () => { this.filter[name] = s.value; this.applyFilters(); });
        return s;
      };
      const controls = [input,
        select('cat', 'Category', [['', 'Work and Home'], ['W', 'Work'], ['H', 'Home']]),
        select('prio', 'Priority', [['', 'Any priority'], ['P1', 'P1'], ['P2', 'P2'], ['P3', 'P3'], ['P4', 'P4'], ['-', 'No priority']]),
        select('pr', 'Pull requests', [['', 'PRs and the rest'], ['pr', 'Only PRs'], ['nopr', 'No PRs']]),
        select('weight', 'Weight', [['', 'Light and heavy'], ['light', 'Light (1 🍅 or less)'], ['heavy', 'Heavy (2 🍅 or more, deep)']])];
      const clear = el('button', 'btn', 'Clear');
      clear.type = 'button';
      clear.addEventListener('click', () => {
        controls.forEach((c) => { c.value = ''; });
        this.filter = { text: '', cat: '', prio: '', pr: '', weight: '' };
        this.applyFilters();
      });
      this.shownEl = el('span', 'shown');
      return add(bar, ...controls, clear, this.shownEl);
    }

    cardNode(c) {
      const node = el('article', 'card');
      node.draggable = true;
      node.tabIndex = 0;
      node.addEventListener('dragstart', (e) => {
        this.dragging = c.id;
        e.dataTransfer.setData('text/plain', c.id);
        e.dataTransfer.effectAllowed = 'move';
        node.classList.add('dragging');
      });
      node.addEventListener('dragend', () => { node.classList.remove('dragging'); this.dragging = null; });
      node.addEventListener('click', (e) => {
        if (e.target.closest('a')) return;
        e.stopPropagation();
        this.select(this.selected === c.id ? null : c.id);
      });
      node.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); this.select(this.selected === c.id ? null : c.id); }
      });
      return node;
    }

    // The content of a card; the deadline mark depends on where the card stands.
    fill(c) {
      const node = this.nodes.get(c.id);
      const p = this.place[c.id];
      const onDay = p.at !== L.LATER && p.at !== L.DONE;
      node.className = ['card', onDay ? p.zone : L.kind(c), c.priority === 'P1' ? 'p1' : '', c.highlight ? 'hl' : '',
        this.selected === c.id ? 'selected' : ''].filter(Boolean).join(' ');
      const title = el('div', 't', c.title);
      if (c.highlight) title.prepend(el('span', 'star', `★ ${c.highlight} `));
      if (c.href) {
        const a = Object.assign(el('a', null, '↗'), { href: c.href, target: '_blank', rel: 'noopener', title: 'Open in Notion' });
        a.setAttribute('aria-label', 'Open in Notion');
        title.append(' ', a);
      }
      const late = L.dueState(c, this.place, this.days);
      const chip = (cls, text) => el('span', 'chip ' + cls, text);
      const chips = [
        c.est ? chip('est', `${c.assumed ? '~' : ''}${L.fmt(c.est)} 🍅`) : null,
        chip('cat', CAT[c.category] || 'W'),
        c.priority ? chip(c.priority === 'P1' ? 'pri pri1' : 'pri', c.priority) : null,
        c.deep ? chip('deep', 'deep') : null,
        c.project ? chip('proj', `📁 ${c.project}`) : null,
        c.due ? chip(late ? 'due late' : 'due', `📅 ${c.dueLabel || c.due}${late ? ' · ' + late : ''}`) : null,
        c.status ? chip('st', c.status) : null,
        c.pr ? chip('pr', 'PR') : null,
      ];
      node.replaceChildren(title, add(el('div', 'm'), ...chips));
      return node;
    }

    select(id) {
      if (this.selected === id) return;
      this.selected = id;
      this.nodes.forEach((node, cardId) => node.classList.toggle('selected', cardId === id));
      (this.targets || []).forEach((t) => t.classList.toggle('armed', !!id));
    }

    move(id, at, zone) {
      const p = this.place[id];
      if (!p) return;
      this.place[id] = { at, zone: zone || p.zone };
      this.select(null);
      this.refresh();
    }

    applyFilters() {
      const later = L.cardsAt(this.cards, this.place, L.LATER);
      let shown = 0;
      later.forEach((c) => {
        const ok = L.matches(c, this.filter);
        this.nodes.get(c.id).classList.toggle('filtered', !ok);
        if (ok) shown += 1;
      });
      this.shownEl.textContent = later.length ? `shown: ${shown}/${later.length}` : '';
    }

    refresh() {
      const { cards, place, days } = this;
      const scale = Math.max(1, ...days.map((d) => Math.max(d.free, L.timeBar(cards, place, d).planned)));
      days.forEach((d) => {
        const s = L.dayStats(cards, place, d.date);
        const ui = d.ui;
        ui.box.className = `day lv-${s.level}`;
        ui.lv.textContent = s.text;
        const bar = L.timeBar(cards, place, d);
        ui.bar.replaceChildren(...bar.segs.map((seg) => {
          const n = el('span', `seg ${seg.zone}${seg.over ? ' overcap' : ''}`);
          n.style.width = `${(seg.est / scale) * 100}%`;
          n.title = `${seg.title} · ${L.fmt(seg.est)} 🍅`;
          return n;
        }));
        const capPct = (d.free / scale) * 100;
        ui.cap.style.left = `${capPct}%`;
        ui.cap.classList.toggle('left', capPct > 55);
        ui.barlabel.textContent = bar.text;
        ui.barlabel.classList.toggle('bad', bar.diff > 0);
        const home = L.homeLine(cards, place, d.date);
        ui.home.textContent = home.n ? home.text : '';
        ui.home.classList.toggle('bad', home.over);
        const due = L.dueLine(cards, place, days, d.date);
        ui.due.textContent = due.text;
        ui.due.classList.toggle('bad', due.late > 0);
        [['heavy', `${s.h}/${L.MAX_HEAVY}`, s.overHeavy], ['light', `${s.l}/${s.allow}`, s.overLight]].forEach(([zone, count, over]) => {
          const z = ui[zone];
          const here = L.cardsAt(cards, place, d.date, zone);
          z.count.textContent = count;
          z.count.classList.toggle('bad', over > 0);
          z.cards.replaceChildren(...here.map((c) => this.fill(c)));
          z.hint.hidden = here.length > 0;
        });
      });
      const later = L.cardsAt(cards, place, L.LATER);
      const done = L.cardsAt(cards, place, L.DONE);
      this.laterEl.title_.textContent = `Later · ${later.length}`;
      this.laterEl.small.textContent = 'not in these days: '
        + (this.later === 'next_day' ? `Reminder on ${this.nextDay}` : this.later === 'keep' ? 'no change' : 'no Reminder, stays in Next Actions');
      this.laterEl.cards.replaceChildren(...later.map((c) => this.fill(c)));
      this.doneEl.title_.textContent = `Done / not relevant · ${done.length}`;
      this.doneEl.cards.replaceChildren(...done.map((c) => this.fill(c)));
      this.applyFilters();
      this.sumEl.textContent = L.summary(cards, place, days);
      this.save();
    }

    // The two questions and the note for AI under the board.
    renderAnswers() {
      const group = (title, text) => add(el('fieldset', 'q'), el('legend', null, title), text ? el('p', 'qhint', text) : null);
      const option = (type, name, checked, title, text, onChange) => {
        const input = Object.assign(el('input'), { type, name, checked });
        input.addEventListener('change', () => onChange(input.checked));
        return add(el('label', 'opt'), input, add(el('span'), el('b', null, title), text ? el('span', 'ohint', ' ' + text) : null));
      };
      const later = group('What happens to the cards left in Later?');
      L.LATER_RULES.filter((rule) => rule !== 'next_day' || this.nextDay).forEach((rule) => {
        const [title, text] = LATER_TEXT[rule];
        later.append(option('radio', 'plan3-later', this.later === rule,
          rule === 'next_day' ? `Reminder on ${this.nextDay}` : title, text, () => { this.later = rule; this.refresh(); }));
      });
      const out = [later];
      if (this.windows.length) {
        const deep = group('When is the Deep Work block?',
          ['One block per chosen window, for the deep focus cards of that day. None chosen: no block is created or moved.', this.deepNote]
            .filter(Boolean).join(' '));
        this.windows.forEach((w) => {
          deep.append(option('checkbox', 'plan3-deep', this.deep.includes(w.id), w.label, w.note, (on) => {
            this.deep = this.windows.map((x) => x.id).filter((id) => (id === w.id ? on : this.deep.includes(id)));
            this.save();
          }));
        });
        out.push(deep);
      }
      const note = Object.assign(el('textarea', 'field'), { rows: 2, value: this.note,
        placeholder: 'e.g. keep Thursday afternoon free' });
      note.setAttribute('aria-label', 'Note for AI');
      note.addEventListener('input', () => { this.note = note.value; this.save(); });
      out.push(add(group('Note for AI', 'Free text about this plan. A clear note is carried out with the prompt.'), note));
      this.answersEl.replaceChildren(...out);
    }

    prompt() {
      const note = this.note.trim() === this.sentNote.trim() ? '' : this.note;
      return L.prompt(this.file, L.lines(this.cards, this.place), this.later, this.windows.length ? this.deep : null, note);
    }
  }

  customElements.define('plan3-board', Plan3Board);
})();
