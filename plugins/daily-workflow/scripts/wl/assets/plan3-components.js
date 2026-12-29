/*
 * daily-workflow 3-day plan page: components.
 * 3-day plan page format 3
 *
 * Copied into ~/.ai/worklog/plan-3-days/assets/ by `worklog render-plan-3-days` on every render. Do not edit the copy.
 * Light DOM custom elements (no shadow DOM), styled by plan3.css; the logic is in plan3-logic.js. The renderer
 * writes the content:
 *   <plan3-board file date generated-at [next-day next-day-label] [later] [applied-at] [note]>
 *     <plan3-day date name label free>meetings and the note of the day</plan3-day>
 *     <plan3-card card-id [href] [est] [assumed] category [priority] [deep] [due due-label] [pr] [highlight]
 *                 [resolved] [new-id] at zone>title</plan3-card>   new-id: the page id it had as a card added here
 *     <plan3-new new-id>why the last apply could not create this card added on the page</plan3-new>
 *     <plan3-note card-id [result]>a note for AI that was already pasted</plan3-note>
 *     <plan3-window window-id label [chosen]>note</plan3-window>     a free window for a Deep Work block
 *     <plan3-deep-note>…</plan3-deep-note>
 *     <plan3-missing source>reason</plan3-missing>
 *   </plan3-board>
 * The page is flat: the Backlog (the cards not processed yet) with the filters on top, the days as columns with a
 * Heavy and a Light zone, Later (the cards not for these days) as the last column, Done under them. The card is the only box. A day shows its time once (the 🍅 of the Work cards against the free time
 * between the meetings, as a number and a bar), then its Home cards and its deadlines. A card is moved by
 * dragging only. A box drawn from any empty place selects the cards it touches, Cmd/Ctrl+click adds or removes one,
 * and dragging one of the selected cards moves them all; Esc or a click on an empty place clears the selection. The
 * filters dim the cards that do not match,
 * wherever they stand. Every card can get a note for AI.
 * "Add card" next to the Backlog opens a form (title, estimate, category, priority) for a card that is not in Notion
 * yet. Such a card starts in the Backlog, is planned like any other and can be edited and deleted; apply creates it
 * in Notion, and the page drops its own copy once the renderer writes the card with that `new-id`.
 * Where the cards stand, the cards added here, the notes and the answers live in localStorage until the prompt of
 * the bottom bar is pasted into the session; a plan made again (another generated-at) starts from the page.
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
  // [text, tone] parts joined with a middle dot; a tone is a class.
  const parts = (node, list) => {
    list.forEach(([text, tone], i) => {
      if (i) node.append(' · ');
      node.append(tone ? el('span', tone, text) : text);
    });
    return node;
  };
  const RULE_TEXT = { clear: 'clear the Reminder', keep: 'leave as they are' };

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
        free: Number(n.getAttribute('free')) || 0, note: n.textContent.trim(),
      }));
      this.cards = kids('plan3-card').map((n) => ({
        id: n.getAttribute('card-id'), title: n.textContent.trim(), href: n.getAttribute('href') || '',
        est: Number(n.getAttribute('est')) || 0, assumed: n.hasAttribute('assumed'),
        category: n.getAttribute('category') || 'Work', priority: n.getAttribute('priority') || '',
        deep: n.hasAttribute('deep'), due: n.getAttribute('due') || '', dueLabel: n.getAttribute('due-label') || '',
        pr: n.hasAttribute('pr'), highlight: n.getAttribute('highlight') || '', resolved: n.getAttribute('resolved') || '',
        at: n.getAttribute('at'), zone: n.getAttribute('zone'), created: n.getAttribute('new-id') || '',
      }));
      // The cards added on the page that apply has created since (by the id the page gave them), and why it could
      // not create the others.
      this.created = new Set(this.cards.map((c) => c.created).filter(Boolean));
      this.failed = {};
      kids('plan3-new').forEach((n) => { this.failed[n.getAttribute('new-id')] = n.textContent.trim(); });
      // The notes that were already pasted, per card, oldest first.
      this.sent = {};
      kids('plan3-note').forEach((n) => {
        const id = n.getAttribute('card-id');
        (this.sent[id] = this.sent[id] || []).push({ text: n.textContent.trim(), result: n.getAttribute('result') || '' });
      });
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
      this.filter = { ...L.NO_FILTER };
      this.selected = new Set();
      this.editing = null;
      this.form = null;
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
      // The cards added on the page live in the browser until apply creates them; then the page has them from
      // Notion and the copy kept here goes.
      (Array.isArray(saved.added) ? saved.added : []).forEach((a) => {
        if (!a || typeof a.id !== 'string' || this.created.has(a.id) || this.cards.some((c) => c.id === a.id)) return;
        const card = L.newCard(a.id, { ...a, failed: this.failed[a.id] });
        if (card.title) this.cards.push(card);
      });
      const base = this.defaults();
      this.place = L.places(this.cards, this.days, saved.place);
      this.later = L.LATER_RULES.includes(saved.later) && (saved.later !== 'next_day' || this.nextDay)
        ? saved.later : base.later;
      const ids = new Set(this.windows.map((w) => w.id));
      this.deep = Array.isArray(saved.deep) ? saved.deep.filter((id) => ids.has(id)) : base.deep;
      this.note = typeof saved.note === 'string' ? saved.note : this.sentNote;
      // A note that was pasted already is shown as sent, not as a note still to send.
      this.notes = {};
      this.cards.forEach((c) => {
        const text = saved.notes && typeof saved.notes[c.id] === 'string' ? saved.notes[c.id] : '';
        const last = (this.sent[c.id] || []).slice(-1)[0];
        if (text.trim() && !(last && last.text === text.trim())) this.notes[c.id] = text;
      });
    }

    save() {
      const added = this.cards.filter((c) => c.added)
        .map((c) => ({ id: c.id, title: c.title, est: c.est, category: c.category, priority: c.priority }));
      const state = { gen: this.gen, place: this.place, added, later: this.later, deep: this.deep, note: this.note,
        notes: this.notes };
      try { localStorage.setItem(this.key, JSON.stringify(state)); } catch (err) { /* storage unavailable: lasts until reload */ }
    }

    build() {
      const applied = this.getAttribute('applied-at');
      const info = [applied ? 'Applied ' + applied.slice(0, 16).replace('T', ' ') : '',
        this.missing.length ? 'Missing sources: ' + this.missing.join('; ') : ''].filter(Boolean).join('. ');
      const head = add(el('header', 'top'), el('h1', null, L.title(this.days)), info ? el('p', 'info', info) : null);

      this.backlogEl = this.section(L.BACKLOG, 'backlog', 'Backlog');
      this.addBtn = el('button', 'btn add', 'Add card');
      this.addBtn.type = 'button';
      this.addBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.openForm(this.form && !this.form.id ? null : {});
      });
      this.formEl = el('form', 'addform');
      this.formEl.hidden = true;
      this.backlogEl.head.append(this.addBtn, this.filters());
      this.backlogEl.insertBefore(this.formEl, this.backlogEl.cards);
      this.laterEl = this.section(L.LATER, 'later', 'Later');
      this.doneEl = this.section(L.DONE, 'done', 'Done');

      this.daysEl = el('div', 'days');
      this.daysEl.style.setProperty('--days', String(this.days.length + 1));
      this.days.forEach((d) => {
        const ui = { time: el('span', 'time'), fill: el('i'), extra: el('i', 'x'), tick: el('u'), sub: el('p', 'sub') };
        ui.heavy = this.zone(d.date, 'heavy', 'Heavy');
        ui.light = this.zone(d.date, 'light', 'Light');
        add(this.daysEl, add(el('section', 'day'),
          add(el('div', 'dh'), el('h2', null, `${d.name} ${d.label}`), ui.time),
          add(el('div', 'bar'), ui.fill, ui.extra, ui.tick), ui.sub,
          d.note ? el('p', 'meet', d.note) : null, ui.heavy, ui.light));
        d.ui = ui;
      });
      this.daysEl.append(this.laterEl);

      this.nodes = new Map();
      this.cards.forEach((c) => this.nodes.set(c.id, this.cardNode(c)));

      this.sumEl = el('span', 'sum');
      const reset = el('button', 'btn', 'Reset');
      reset.type = 'button';
      reset.addEventListener('click', () => {
        if (!window.confirm('Put every card back where the page had it?')) return;
        Object.assign(this, this.defaults());
        this.selected.clear();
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
      this.replaceChildren(head, this.backlogEl, this.daysEl, this.doneEl, this.answersEl,
        add(el('footer', 'bottom'), this.sumEl, reset, this.copyBtn));
      this.selecting();
    }

    // Selecting cards with a box. It starts at any place without a card or a control; the cards it touches become the
    // selection. A press without a drag clears the selection, and so does Esc.
    selecting() {
      const busy = '.card, a, button, input, select, textarea, label, .bottom';
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && !e.target.closest('input, select, textarea')) this.select([]);
      });
      document.addEventListener('mousedown', (e) => {
        const root = document.documentElement;
        // Beyond the client area is the scrollbar of the window.
        if (e.button || e.target.closest(busy) || e.clientX >= root.clientWidth || e.clientY >= root.clientHeight) return;
        // No text selection while the box is drawn; a field that is being edited still has to lose the focus.
        e.preventDefault();
        if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
        const from = { x: e.pageX, y: e.pageY };
        let at = { x: e.clientX, y: e.clientY };
        let box = null;
        const draw = () => {
          const x = at.x + window.scrollX;
          const y = at.y + window.scrollY;
          if (!box && Math.abs(x - from.x) + Math.abs(y - from.y) < 6) return;
          if (!box) { box = el('div', 'lasso'); document.body.append(box); }
          Object.assign(box.style, { left: `${Math.min(x, from.x)}px`, top: `${Math.min(y, from.y)}px`,
            width: `${Math.abs(x - from.x)}px`, height: `${Math.abs(y - from.y)}px` });
          const b = box.getBoundingClientRect();
          this.select([...this.nodes].filter(([, node]) => {
            const r = node.getBoundingClientRect();
            return r.left < b.right && r.right > b.left && r.top < b.bottom && r.bottom > b.top;
          }).map(([id]) => id));
        };
        const move = (m) => { at = { x: m.clientX, y: m.clientY }; draw(); };
        const stop = () => {
          document.removeEventListener('mousemove', move);
          document.removeEventListener('scroll', draw);
          document.removeEventListener('mouseup', stop);
          window.removeEventListener('blur', stop);
          if (box) box.remove(); else this.select([]);
        };
        document.addEventListener('mousemove', move);
        document.addEventListener('scroll', draw);
        document.addEventListener('mouseup', stop);
        window.addEventListener('blur', stop);
      });
    }

    // A drop target: a zone of a day, the Backlog, Later or Done.
    target(node, at, zone) {
      node.addEventListener('dragover', (e) => { e.preventDefault(); node.classList.add('over'); });
      node.addEventListener('dragleave', () => node.classList.remove('over'));
      node.addEventListener('drop', (e) => {
        e.preventDefault();
        node.classList.remove('over');
        if (this.dragging) this.move(this.dragging, at, zone);
      });
      return node;
    }

    zone(at, zone, label) {
      const node = el('div', 'zone');
      node.count = el('span', 'count');
      node.cards = el('div', 'stack');
      add(node, add(el('h3', null, label), node.count), node.cards);
      node.setAttribute('aria-label', `${label} zone`);
      return this.target(node, at, zone);
    }

    // The Backlog, Later and Done: a heading with the number of cards and the cards in a grid.
    section(at, cls, label) {
      const node = el('section', 'tray ' + cls);
      node.count = el('span', 'count');
      node.head = add(el('div', 'th'), add(el('h2', null, label), node.count));
      node.cards = el('div', 'grid');
      add(node, node.head, node.cards);
      node.setAttribute('aria-label', label);
      return this.target(node, at);
    }

    filters() {
      const bar = el('div', 'filters');
      const input = Object.assign(el('input', 'field'), { type: 'search', placeholder: 'Search' });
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
        select('weight', 'Weight', [['', 'Light and heavy'], ['light', 'Light'], ['heavy', 'Heavy']])];
      this.clearBtn = el('button', 'btn', 'Clear');
      this.clearBtn.type = 'button';
      this.clearBtn.addEventListener('click', () => {
        controls.forEach((c) => { c.value = ''; });
        this.filter = { ...L.NO_FILTER };
        this.applyFilters();
      });
      this.shownEl = el('span', 'shown');
      return add(bar, ...controls, this.shownEl, this.clearBtn);
    }

    // The form under the name of the Backlog: a new card ({}), or a card added on the page that is edited ({id}).
    // Only the title is required; the estimate, the category and the priority start at their defaults (no
    // estimate, Work, no priority). After "Add" the form stays open, empty, for the next card.
    openForm(form) {
      this.form = form;
      const f = this.formEl;
      f.hidden = !form;
      f.replaceChildren();
      if (!form) return;
      const card = form.id ? this.cards.find((c) => c.id === form.id) : null;
      const title = Object.assign(el('input', 'field title'), { type: 'text', value: card ? card.title : '',
        placeholder: 'Title of the new card', maxLength: 200 });
      title.setAttribute('aria-label', 'Title');
      const select = (label, options, value) => {
        const s = el('select', 'field');
        s.setAttribute('aria-label', label);
        options.forEach(([v, text]) => s.append(Object.assign(el('option', null, text), { value: v })));
        s.value = value;
        return s;
      };
      const est = select('Estimate', L.ESTIMATES.map((n) => [String(n), n ? L.estimateName(n) : 'No estimate']),
        String(card ? card.est : 0));
      const cat = select('Category', [['Work', 'Work'], ['Home', 'Home']], card ? card.category : 'Work');
      const prio = select('Priority', [['', 'No priority']].concat(L.PRIORITIES.map((x) => [x, x])), card ? card.priority : '');
      const ok = el('button', 'btn primary', card ? 'Save' : 'Add');
      ok.type = 'submit';
      const close = el('button', 'btn', card ? 'Cancel' : 'Close');
      close.type = 'button';
      close.addEventListener('click', () => this.openForm(null));
      f.onsubmit = (e) => {
        e.preventDefault();
        const fields = { title: title.value, est: est.value, category: cat.value, priority: prio.value };
        if (!fields.title.trim()) { title.focus(); return; }
        if (card) this.change(card, fields); else this.addCard(fields);
        this.openForm(card ? null : {});
      };
      f.onkeydown = (e) => { if (e.key === 'Escape') this.openForm(null); };
      add(f, title, est, cat, prio, ok, close);
      window.setTimeout(() => title.focus());
    }

    // A card added on the page has no Notion page yet: the page gives it an id, apply sends it back with the
    // Notion page.
    addCard(fields) {
      const id = 'new-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
      const card = L.newCard(id, fields);
      this.cards.push(card);
      this.nodes.set(id, this.cardNode(card));
      this.place[id] = { at: card.at, zone: card.zone };
      this.refresh();
    }

    change(card, fields) {
      Object.assign(card, L.newCard(card.id, { ...fields, failed: card.failed }));
      this.refresh();
    }

    remove(card) {
      if (!window.confirm(`Delete "${card.title}"? It is not in Notion yet.`)) return;
      this.cards = this.cards.filter((c) => c !== card);
      this.nodes.delete(card.id);
      delete this.place[card.id];
      delete this.notes[card.id];
      this.selected.delete(card.id);
      if (this.editing === card.id) this.editing = null;
      if (this.form && this.form.id === card.id) this.openForm(null);
      this.refresh();
    }

    cardNode(c) {
      const node = el('article', 'card');
      node.draggable = true;
      node.addEventListener('dragstart', (e) => {
        // A selected card takes the whole selection along, any other card goes alone.
        this.dragging = this.selected.has(c.id) ? [...this.selected] : [c.id];
        e.dataTransfer.setData('text/plain', c.id);
        e.dataTransfer.effectAllowed = 'move';
        if (this.dragging.length > 1) {
          const ghost = el('div', 'ghost', `${this.dragging.length} cards`);
          document.body.append(ghost);
          e.dataTransfer.setDragImage(ghost, 10, 10);
          window.setTimeout(() => ghost.remove());
        }
        this.dragging.forEach((id) => this.nodes.get(id).classList.add('dragging'));
      });
      node.addEventListener('dragend', () => {
        this.nodes.forEach((n) => n.classList.remove('dragging'));
        this.dragging = null;
      });
      // A plain click does nothing.
      node.addEventListener('click', (e) => {
        if (!(e.metaKey || e.ctrlKey) || e.target.closest('a, button, textarea')) return;
        this.select(this.selected.has(c.id) ? [...this.selected].filter((id) => id !== c.id) : [...this.selected, c.id]);
      });
      return node;
    }

    // The content of a card: the title with the estimate, one line of text, the notes. The deadline mark depends
    // on where the card stands.
    fill(c) {
      const node = this.nodes.get(c.id);
      const editing = this.editing === c.id;
      const note = (this.notes[c.id] || '').trim();
      node.className = ['card', c.highlight ? 'hl' : '', c.added ? 'added' : '', this.selected.has(c.id) ? 'selected' : '',
        note || editing ? 'noted' : ''].filter(Boolean).join(' ');
      // Text cannot be selected inside a draggable element, so the card does not drag while its note is written.
      node.draggable = !editing;
      const noteBtn = el('button', 'link', note ? 'edit note' : 'add note');
      noteBtn.type = 'button';
      noteBtn.addEventListener('click', (e) => { e.stopPropagation(); this.edit(editing ? null : c.id); });
      const open = c.href ? Object.assign(el('a', 'link', 'Notion'), { href: c.href, target: '_blank', rel: 'noopener' }) : null;
      // A card added on the page is not in Notion yet, so it can still be edited and deleted here.
      const own = (text, act) => {
        const b = el('button', 'link', text);
        b.type = 'button';
        b.addEventListener('click', (e) => { e.stopPropagation(); act(); });
        return b;
      };
      const out = [
        add(el('div', 'ct'), el('span', 't', c.title), el('span', 'e', L.estimate(c))),
        add(el('div', 'm'), parts(el('span', 'txt'), L.meta(c, this.place, this.days)), noteBtn,
          c.added ? own('edit', () => this.openForm({ id: c.id })) : null,
          c.added ? own('delete', () => this.remove(c)) : null, open),
      ];
      (this.sent[c.id] || []).forEach((s) => {
        out.push(parts(el('p', 'n sent'), [['Sent: ' + s.text, ''], s.result ? [s.result, 'strong'] : null].filter(Boolean)));
      });
      if (editing) {
        const ta = Object.assign(el('textarea', 'field'), { rows: 2, value: this.notes[c.id] || '',
          placeholder: 'Note for AI about this card' });
        ta.setAttribute('aria-label', 'Note for AI about this card');
        ta.addEventListener('input', () => { this.notes[c.id] = ta.value; this.save(); });
        ta.addEventListener('blur', () => this.edit(null));
        ta.addEventListener('keydown', (e) => { if (e.key === 'Escape') ta.blur(); });
        out.push(ta);
        window.setTimeout(() => ta.focus());
      } else if (note) out.push(el('p', 'n', 'Note: ' + note));
      node.replaceChildren(...out);
      return node;
    }

    edit(id) {
      if (this.editing === id) return;
      const before = this.editing;
      this.editing = id;
      if (before && !(this.notes[before] || '').trim()) delete this.notes[before];
      this.cards.filter((c) => c.id === before || c.id === id).forEach((c) => this.fill(c));
      this.sum();
      this.save();
    }

    select(ids) {
      this.selected = new Set(ids);
      this.nodes.forEach((node, id) => node.classList.toggle('selected', this.selected.has(id)));
      this.sum();
    }

    // The left side of the bottom bar: the number of selected cards, otherwise the summary of the plan.
    sum() {
      const n = this.selected.size;
      this.sumEl.textContent = n ? `${n} selected` : L.summary(this.cards, this.place, this.notes);
    }

    move(ids, at, zone) {
      ids.filter((id) => this.place[id]).forEach((id) => { this.place[id] = { at, zone: zone || this.place[id].zone }; });
      this.select([]);
      this.refresh();
    }

    // The filters act on every card of the board: a card that does not match is dimmed where it stands.
    applyFilters() {
      const on = L.filtering(this.filter);
      let shown = 0;
      this.cards.forEach((c) => {
        const ok = !on || L.matches(c, this.filter);
        this.nodes.get(c.id).classList.toggle('dim', !ok);
        if (ok) shown += 1;
      });
      this.shownEl.textContent = on ? `${shown} of ${this.cards.length} match` : '';
      this.clearBtn.hidden = !on;
    }

    refresh() {
      const { cards, place, days } = this;
      const bars = days.map((d) => L.timeBar(cards, place, d));
      const scale = Math.max(1, ...bars.map((b) => Math.max(b.free, b.planned)));
      days.forEach((d, i) => {
        const ui = d.ui;
        const bar = bars[i];
        ui.time.textContent = bar.text;
        ui.time.classList.toggle('over', bar.over > 0);
        ui.fill.style.width = `${(Math.min(bar.planned, bar.free) / scale) * 100}%`;
        ui.extra.style.left = `${(bar.free / scale) * 100}%`;
        ui.extra.style.width = `${(bar.over / scale) * 100}%`;
        ui.tick.style.left = `${(bar.free / scale) * 100}%`;
        const home = L.homeLine(cards, place, d.date);
        const due = L.dueLine(cards, place, days, d.date);
        ui.sub.replaceChildren();
        parts(ui.sub, [home.text ? [home.text, home.over ? 'over' : ''] : null,
          due.text ? [due.text, due.late ? 'over' : ''] : null].filter(Boolean));
        const s = L.dayStats(cards, place, d.date);
        L.ZONES.forEach((zone) => {
          const z = ui[zone];
          z.count.textContent = s[zone].text;
          z.count.className = ['count', s[zone].tone].filter(Boolean).join(' ');
          z.cards.replaceChildren(...L.cardsAt(cards, place, d.date, zone).map((c) => this.fill(c)));
        });
      });
      [[this.backlogEl, L.BACKLOG], [this.laterEl, L.LATER], [this.doneEl, L.DONE]].forEach(([section, at]) => {
        const here = L.cardsAt(cards, place, at);
        section.count.textContent = String(here.length);
        section.cards.replaceChildren(...here.map((c) => this.fill(c)));
      });
      this.applyFilters();
      this.sum();
      this.save();
    }

    // Under the board: what happens to the cards in Later, the Deep Work windows and the note for the
    // whole plan.
    renderAnswers() {
      const line = (label) => add(el('div', 'line'), el('span', 'k', label));
      const option = (type, name, checked, text, onChange) => {
        const input = Object.assign(el('input'), { type, name, checked });
        input.addEventListener('change', () => onChange(input.checked));
        return add(el('label'), input, ' ' + text);
      };
      const rule = line('Cards in Later');
      L.LATER_RULES.filter((r) => r !== 'next_day' || this.nextDay).forEach((r) => {
        rule.append(option('radio', 'plan3-later', this.later === r,
          r === 'next_day' ? `Reminder on ${this.nextDay}` : RULE_TEXT[r], () => { this.later = r; this.save(); }));
      });
      const out = [rule];
      if (this.windows.length) {
        const deep = line('Deep Work block');
        this.windows.forEach((w) => {
          const label = option('checkbox', 'plan3-deep', this.deep.includes(w.id), w.label, (on) => {
            this.deep = this.windows.map((x) => x.id).filter((id) => (id === w.id ? on : this.deep.includes(id)));
            this.save();
          });
          if (w.note) label.title = w.note;
          deep.append(label);
        });
        out.push(deep);
        if (this.deepNote) out.push(el('p', 'info', this.deepNote));
      }
      const note = Object.assign(el('textarea', 'field'), { rows: 2, value: this.note,
        placeholder: 'Note for AI about the whole plan' });
      note.setAttribute('aria-label', 'Note for AI about the whole plan');
      note.addEventListener('input', () => { this.note = note.value; this.save(); });
      out.push(note);
      this.answersEl.replaceChildren(...out);
    }

    prompt() {
      const note = this.note.trim() === this.sentNote.trim() ? '' : this.note;
      return L.prompt(this.file, L.lines(this.cards, this.place, this.notes), this.later,
        this.windows.length ? this.deep : null, note);
    }
  }

  customElements.define('plan3-board', Plan3Board);
})();
