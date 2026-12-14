/*
 * daily-workflow inbox page: components.
 * Inbox page format 1
 *
 * Copied into ~/.ai/worklog/inbox/assets/ by `worklog render-inbox` on every render. Do not edit the copy.
 * Light DOM custom elements (no shadow DOM), styled by inbox.css (and base.css, the look shared with the other
 * pages). Needs inbox-logic.js loaded first.
 *
 * Content (written by the renderer, plain text and attributes only):
 *   <inbox-app file date generated-at [captured] [skipped]>
 *     <inbox-agenda name>                         an Agenda card the user can pick
 *     <inbox-knowledge file>title</inbox-knowledge>  a knowledge base file the user can pick for Reference
 *     <inbox-project name>                        an existing project the user can pick
 *     <inbox-missing source>reason</inbox-missing>  a source that failed during capture
 *     <inbox-entry entry-id age [page-url] [waiting] [result]>
 *       <inbox-original [href] [label]>original title</inbox-original>
 *       <inbox-mark [kind] [href]>text</inbox-mark>  PR state or a direct ask on Slack: approved, asked, merged, closed, reviewed
 *       <inbox-card outcome category estimate priority reminder due project agenda file>proposed title</inbox-card>
 *       <inbox-why>AI reason</inbox-why>
 *       <inbox-two-minute>the action to do right now</inbox-two-minute>   only when the two-minute rule fits
 *     </inbox-entry>
 *   </inbox-app>
 *
 * <inbox-app> reads the content once, hides it and renders one entry at a time in a white frame, then the summary
 * with the "Copy prompt" button. An entry: who waits, the original, the marks as outlined labels, every card as a
 * title with its fields (each with its name above it), the two-minute action between two lines, the reason and the
 * note for AI. The summary marks the entries that were never opened. Every value is inserted as text, links only
 * for http(s).
 * Load with <script defer src="..."> so all markup is parsed before upgrade.
 */
(() => {
  'use strict';
  const L = globalThis.InboxLogic;

  const h = (tag, attrs = {}, ...children) => {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const c of children.flat()) if (c != null && c !== false) el.append(c);
    return el;
  };
  const safeUrl = (u) => (typeof u === 'string' && /^https?:\/\//.test(u) ? u : null);
  // [text or node, tone] parts joined with a middle dot; a tone is a class of base.css.
  const parts = (node, list) => {
    list.filter(Boolean).forEach(([text, tone], i) => {
      if (i) node.append(' · ');
      node.append(tone ? h('span', { class: tone }, text) : text);
    });
    return node;
  };

  // ---------------------------------------------------------------- content elements

  class InboxCard extends HTMLElement {
    get data() {
      const a = (n) => this.getAttribute(n) || '';
      return L.normalizeCard({
        outcome: a('outcome'), title: this.textContent.trim(), category: a('category') || 'Work',
        estimate: a('estimate'), priority: a('priority'), reminder: a('reminder'), due: a('due'),
        project: a('project'), agenda: a('agenda'), file: a('file'),
      });
    }
  }

  class InboxEntry extends HTMLElement {
    get data() {
      const orig = this.querySelector('inbox-original');
      return {
        id: this.getAttribute('entry-id') || '',
        age: this.getAttribute('age') || '',
        pageUrl: safeUrl(this.getAttribute('page-url')),
        waiting: this.hasAttribute('waiting'),
        result: this.getAttribute('result') || '',
        title: orig ? orig.textContent.trim() : '',
        source: orig && orig.getAttribute('label')
          ? { label: orig.getAttribute('label'), url: safeUrl(orig.getAttribute('href')) } : null,
        marks: [...this.querySelectorAll('inbox-mark')].map((m) => ({ kind: m.getAttribute('kind') || '',
          text: m.textContent.trim(), url: safeUrl(m.getAttribute('href')) })).filter((m) => m.text),
        why: (this.querySelector('inbox-why') || {}).textContent?.trim() || '',
        twoMinute: (this.querySelector('inbox-two-minute') || {}).textContent?.trim() || '',
        cards: [...this.querySelectorAll('inbox-card')].map((c) => c.data),
      };
    }
  }

  // ---------------------------------------------------------------- app

  class InboxApp extends HTMLElement {
    connectedCallback() {
      if (this._ready) return;
      this._ready = true;
      this.file = this.getAttribute('file') || '';
      this.today = this.getAttribute('date') || new Date().toISOString().slice(0, 10);
      this.entries = [...this.querySelectorAll('inbox-entry')].map((e) => e.data).filter((e) => e.id && e.cards.length);
      this.people = [...this.querySelectorAll('inbox-agenda')].map((a) => a.getAttribute('name')).filter(Boolean);
      this.files = [...this.querySelectorAll('inbox-knowledge')].map((k) => k.getAttribute('file')).filter(Boolean);
      this.projects = [...this.querySelectorAll('inbox-project')].map((p) => p.getAttribute('name')).filter(Boolean);
      this.missing = [...this.querySelectorAll('inbox-missing')]
        .map((m) => `${m.getAttribute('source') || ''} (${m.textContent.trim()})`);
      this.key = `daily-workflow:inbox:${this.file}`;
      this.editing = null; // null | {what: 'title', card: j} | {what: 'note'}
      this.shown = null;
      this.load();
      for (const child of [...this.children]) child.hidden = true;
      this.build();
      this.render();
    }

    // ------------------------------------------------ state

    fresh() {
      return { sig: this.sig(), cur: 0, cards: this.entries.map((e) => e.cards.map(L.normalizeCard)),
        note: this.entries.map(() => ''), seen: this.entries.map(() => false), last: null };
    }
    sig() { return this.entries.map((e) => e.id).join(','); }
    load() {
      let s = null;
      try { s = JSON.parse(localStorage.getItem(this.key)); } catch { s = null; }
      this.S = s && s.sig === this.sig() ? s : this.fresh();
      this.S.cards = this.S.cards.map((cards) => cards.map(L.normalizeCard)); // state saved by an older page version
      if (!Array.isArray(this.S.seen) || this.S.seen.length !== this.count) this.S.seen = this.entries.map((_, i) => i <= this.S.cur);
    }
    save() { try { localStorage.setItem(this.key, JSON.stringify(this.S)); } catch { /* storage unavailable */ } }
    get count() { return this.entries.length; }
    get atSummary() { return this.S.cur >= this.count; }

    setField(j, field, value) {
      const i = this.S.cur;
      this.S.cards[i][j] = L.setField(this.S.cards[i][j], field, value, this.today);
      this.save();
    }
    setStatus(outcome) {
      if (this.atSummary) return;
      const i = this.S.cur;
      this.S.cards[i] = this.S.cards[i].map((c) => L.setField(c, 'outcome', outcome, this.today));
      this.S.last = i;
      this.editing = null;
      this.save();
      this.render();
      this.toast(`Status: ${L.OUTCOMES[outcome]}`, true);
    }
    addCard() {
      if (this.atSummary) return;
      const i = this.S.cur;
      const first = this.S.cards[i][0];
      // Type and reminder from the first card, the rest as a plain next action.
      this.S.cards[i].push(L.normalizeCard({ outcome: 'next', category: first.category, reminder: first.reminder,
        estimate: '0.5 x 🍅', priority: 'P2' }));
      this.editing = { what: 'title', card: this.S.cards[i].length - 1 };
      this.save();
      this.render();
    }
    removeCard(j) {
      const i = this.S.cur;
      if (this.S.cards[i].length < 2) return;
      this.S.cards[i].splice(j, 1);
      this.editing = null;
      this.save();
      this.render();
      this.toast('Card removed');
    }
    resetEntry(i) {
      this.S.cards[i] = this.entries[i].cards.map(L.normalizeCard);
      this.S.note[i] = '';
      this.S.cur = i;
      this.editing = null;
      this.save();
      this.render();
      this.toast('Reset to the AI proposal');
    }
    changed(i) { return L.entryChanged(this.entries[i].cards, this.S.cards[i], this.S.note[i]); }
    reset() {
      if (this.atSummary) return;
      if (this.changed(this.S.cur)) this.resetEntry(this.S.cur);
      else this.toast('Already matches the AI proposal');
    }
    undoLast() { if (this.S.last !== null && this.changed(this.S.last)) this.resetEntry(this.S.last); }
    go(i) {
      this.editing = null;
      this.S.cur = Math.max(0, Math.min(this.count, i));
      this.save();
      this.render();
    }
    finishTitle(keep) {
      const ed = this.editing;
      if (!ed || ed.what !== 'title') return;
      const input = this.querySelector('.tinput');
      const value = input ? input.value.trim() : '';
      this.editing = null;
      const i = this.S.cur;
      const card = this.S.cards[i][ed.card];
      if (keep && value) card.title = value;
      if (!card.title && this.S.cards[i].length > 1) this.S.cards[i].splice(ed.card, 1); // an added card without a title is dropped
      this.save();
      this.render();
    }
    finishNote() {
      if (!this.editing || this.editing.what !== 'note') return;
      const input = this.querySelector('.note-in');
      this.S.note[this.S.cur] = input ? input.value.trim() : '';
      this.editing = null;
      this.save();
      this.render();
    }
    promptText() {
      return L.prompt(this.file, this.entries.map((e, i) => ({ id: e.id, cards: this.S.cards[i], note: this.S.note[i] })));
    }

    // ------------------------------------------------ static parts

    build() {
      this.main = h('main');
      this.toastMsg = h('span');
      this.toastUndo = h('button', { class: 'link', type: 'button', onclick: () => this.undoLast() }, 'Undo');
      this.toastEl = h('div', { class: 'toast' }, this.toastMsg, this.toastUndo);
      const row = (keys, text) => h('tr', {}, h('td', { class: 'strong' }, keys), h('td', {}, text));
      this.helpEl = h('div', { class: 'overlay', onclick: (e) => { if (e.target === this.helpEl) this.help(false); } },
        h('div', { class: 'box' }, h('h2', {}, 'Shortcuts'), h('table', {},
          row('j or right arrow', 'next entry; the entry is accepted as shown'),
          row('k or left arrow', 'previous entry'),
          row('e', 'set status Done for every card of the entry'),
          row('#', 'set status Trash for every card of the entry'),
          row('+', 'add a card to the entry; “remove” takes a card out'),
          row('n', 'note for AI, shared by every card of the entry'),
          row('click the title', 'rename; Enter saves, Esc cancels'),
          row('click a field', 'change it; “New project…” in the project list asks for a name'),
          row('z', 'reset the entry to the AI proposal'),
          row('? or Esc', 'this help'))));
      // The key of a shortcut stands next to the name as plain text.
      const btn = (key, label, fn) => h('button', { type: 'button', onclick: fn }, label, ' ', h('span', { class: 'key' }, key));
      const bar = h('div', { class: 'bar' },
        btn('e', 'Done', () => this.setStatus('done')),
        btn('#', 'Trash', () => this.setStatus('trash')),
        btn('j', 'Next', () => this.go(this.S.cur + 1)),
        btn('k', 'Previous', () => this.go(this.S.cur - 1)),
        btn('+', 'Add card', () => this.addCard()),
        btn('n', 'Note', () => this.openNote()),
        btn('z', 'Reset', () => this.reset()),
        btn('?', 'Help', () => this.help()));
      const header = h('header', {},
        h('h1', {}, `Inbox, ${L.dayLabel(this.today)}`),
        h('span', { class: 'info' }, this.headerNote()),
        h('button', { class: 'btn', type: 'button', onclick: () => this.resetAll() }, 'Reset all'));
      this.append(header, this.main, bar, this.toastEl, this.helpEl);
      document.addEventListener('keydown', (e) => this.onKey(e));
      this.addEventListener('focusout', (e) => {
        if (this.editing?.what === 'note' && e.target.classList.contains('note-in')) this.finishNote();
        else if (this.editing?.what === 'title' && e.target.classList.contains('tinput')) this.finishTitle(true);
      });
    }
    headerNote() {
      const parts = [];
      const cap = this.getAttribute('captured');
      if (cap !== null) parts.push(`${cap} captured, ${this.getAttribute('skipped') || 0} duplicates skipped`);
      const quick = this.entries.filter((e) => e.twoMinute).length;
      if (quick) parts.push(`${quick} under 2 minutes`);
      return parts.join(' · ');
    }
    resetAll() {
      if (!confirm('Reset all entries to the AI proposal?')) return;
      this.S = this.fresh();
      this.editing = null;
      this.save();
      this.render();
    }
    openNote() {
      if (this.atSummary) return;
      this.editing = { what: 'note' };
      this.render();
    }

    // ------------------------------------------------ rendering

    render() {
      const fly = this.shown !== this.S.cur;
      this.shown = this.S.cur;
      if (!this.count) {
        this.main.replaceChildren(h('div', { class: 'entry' }, h('h2', {}, 'Inbox zero'),
          h('p', { class: 'info' }, 'No entries to process.')));
        return;
      }
      if (!this.atSummary && !this.S.seen[this.S.cur]) { this.S.seen[this.S.cur] = true; this.save(); }
      const body = this.atSummary ? this.renderSummary() : this.renderEntry();
      if (fly) body.classList.add('fly');
      this.main.replaceChildren(this.renderProgress(), body);
      const input = this.querySelector('.tinput, .note-in');
      if (input) {
        input.focus();
        if (input.classList.contains('tinput')) input.select();
        else input.setSelectionRange(input.value.length, input.value.length);
      }
    }

    renderProgress() {
      const seg = (i, title) => h('span', {
        title, onclick: () => this.go(i),
        class: ['seg', i === this.S.cur ? 'cur' : i < this.S.cur ? 'ok' : '', i === this.count ? 'last' : '',
          this.entries[i]?.twoMinute ? 'two' : ''].filter(Boolean).join(' '),
      });
      // The only place that says how many entries there are.
      return h('div', { class: 'progress' },
        this.entries.map((e, i) => seg(i, e.title)),
        seg(this.count, 'Summary'),
        h('span', { class: 'pos' }, this.atSummary ? 'Summary' : `Entry ${this.S.cur + 1} of ${this.count}`));
    }

    // A field changed by the user has a border in the accent colour.
    modified(j, field) {
      return L.fieldChanged(this.entries[this.S.cur].cards[j], this.S.cards[this.S.cur][j], field) ? ' mod' : '';
    }

    select(j, field, name, current, options) {
      return h('label', { class: 'lf' }, name, h('select', {
        class: `field${this.modified(j, field)}`,
        onchange: (e) => { this.setField(j, field, e.target.value); this.render(); },
      }, options.map(([v, label]) => h('option', { value: v, selected: v === current }, label))));
    }

    // The browser calendar, past dates allowed; "clear" next to the name removes the date.
    dateField(j, field, name) {
      const value = this.S.cards[this.S.cur][j][field];
      const set = (v) => { this.setField(j, field, v); this.render(); };
      return h('div', { class: 'lf' },
        h('span', { class: 'ln' }, name,
          value ? h('button', { type: 'button', class: 'link', 'aria-label': `Clear the ${name}`, onclick: () => set('') }, 'clear') : null),
        h('input', { type: 'date', class: `field${this.modified(j, field)}`, value, 'aria-label': name,
          title: value ? L.formatDate(value, this.today) : null, onchange: (e) => set(e.target.value) }));
    }

    renderFields(j) {
      const c = this.S.cards[this.S.cur][j];
      const f = L.FIELDS[c.outcome];
      const out = [this.select(j, 'outcome', 'Status', c.outcome, Object.entries(L.OUTCOMES))];
      if (f.includes('category')) out.push(this.select(j, 'category', 'Category', L.categoryLabel(c.category), Object.keys(L.CATEGORIES).map((k) => [k, k])));
      if (f.includes('estimate')) out.push(this.select(j, 'estimate', 'Estimate', c.estimate, [['', 'no estimate'], ...L.ESTIMATES.map((v) => [v, v])]));
      if (f.includes('priority')) out.push(this.select(j, 'priority', 'Priority', c.priority, [['', 'no priority'], ...L.PRIORITIES.map((v) => [v, v])]));
      if (f.includes('reminder')) out.push(this.dateField(j, 'reminder', 'Reminder'));
      if (f.includes('due')) out.push(this.dateField(j, 'due', 'Due'));
      if (f.includes('agenda')) {
        const people = c.agenda && !this.people.includes(c.agenda) ? [...this.people, c.agenda] : this.people;
        out.push(this.select(j, 'agenda', 'Person', c.agenda, [['', 'choose person'], ...people.map((p) => [p, p])]));
      }
      if (f.includes('file')) {
        // A file the AI proposed that is not in the base yet stays a choice; apply creates it.
        const proposed = [c.file, this.entries[this.S.cur].cards[j]?.file]
          .filter((v, k, all) => v && !this.files.includes(v) && all.indexOf(v) === k);
        out.push(this.select(j, 'file', 'File', c.file, [['', 'choose file'], ...this.files.map((v) => [v, v]),
          ...proposed.map((v) => [v, `${v} (new file)`])]));
      }
      if (f.includes('project')) out.push(this.projectField(j));
      return h('div', { class: 'fields' }, out);
    }

    // The existing projects, "no project" and "New project…", which asks for a name; apply creates that project.
    projectField(j) {
      const card = this.S.cards[this.S.cur][j];
      return h('label', { class: 'lf' }, 'Project', h('select', {
        class: `field${this.modified(j, 'project')}`,
        onchange: (e) => {
          let value = e.target.value;
          if (value === L.NEW_PROJECT) value = L.projectName(this.projects, prompt('Name of the new project')) || card.project;
          this.setField(j, 'project', value);
          this.render();
        },
      }, L.projectOptions(this.projects, card.project)
        .map(([v, label]) => h('option', { value: v, selected: v === card.project }, label))));
    }

    renderCard(j, n) {
      const i = this.S.cur;
      const c = this.S.cards[i][j];
      const base = this.entries[i].cards[j];
      const by = !base ? 'added by you' : c.title !== base.title ? 'edited by you' : '';
      const editing = this.editing?.what === 'title' && this.editing.card === j;
      const title = editing
        ? h('input', { class: 'field tinput', value: c.title, placeholder: 'Title of the new card', 'aria-label': 'Title' })
        : h('h2', { class: 'ptitle' + (c.outcome === 'trash' ? ' trash' : '') + (c.title ? '' : ' empty'), title: 'Click to rename',
          onclick: () => { this.editing = { what: 'title', card: j }; this.render(); } },
          c.title || 'Click to add a title', by ? [' ', h('span', { class: 'by' }, by)] : null);
      return h('div', { class: n > 1 ? 'sub multi' : 'sub' },
        n > 1 ? h('div', { class: 'subhead' }, h('span', { class: 'info' }, `Card ${j + 1}`),
          h('button', { class: 'link', type: 'button', onclick: () => this.removeCard(j) }, 'remove')) : null,
        title,
        this.renderFields(j));
    }

    renderNote(n) {
      const note = this.S.note[this.S.cur];
      if (this.editing?.what === 'note') {
        const about = n > 1 ? 'Note for AI about every card of this entry' : 'Note for AI about this entry';
        return h('textarea', { class: 'field note-in', rows: '2', placeholder: about, 'aria-label': about,
          title: 'Enter saves, Shift+Enter starts a new line, Esc saves and closes' }, note);
      }
      if (note) {
        return h('p', { class: 'note', title: 'Click to edit', onclick: () => this.openNote() },
          `Note${n > 1 ? ' (every card)' : ''}: ${note}`);
      }
      return h('button', { class: 'link', type: 'button', onclick: () => this.openNote() },
        n > 1 ? 'add note (for every card above)' : 'add note');
    }

    renderEntry() {
      const i = this.S.cur;
      const e = this.entries[i];
      const cards = this.S.cards[i];
      const n = cards.length;
      const origTitle = e.pageUrl ? h('a', { href: e.pageUrl, target: '_blank', rel: 'noopener' }, e.title) : e.title;
      const source = e.source
        ? (e.source.url ? h('a', { href: e.source.url, target: '_blank', rel: 'noopener' }, e.source.label) : e.source.label)
        : 'added by hand';
      const waits = [e.waiting ? ['someone is waiting', 'strong'] : null, e.age ? [`waiting ${e.age}`] : null,
        e.result ? [e.result] : null].filter(Boolean);
      return h('div', { class: 'entry' },
        waits.length ? parts(h('p', { class: 'info' }), waits) : null,
        h('p', { class: 'info' }, 'Original: ', origTitle, ' · ', source),
        e.marks.length ? h('p', { class: 'marks' }, e.marks.map((m) => (m.url
          ? h('a', { class: `mark ${m.kind}`, href: m.url, target: '_blank', rel: 'noopener' }, m.text)
          : h('span', { class: `mark ${m.kind}` }, m.text)))) : null,
        cards.map((c, j) => this.renderCard(j, n)),
        e.twoMinute ? this.renderTwoMinute(e) : null,
        h('button', { class: 'link addcard', type: 'button', onclick: () => this.addCard() }, 'add card'),
        e.why ? h('p', { class: 'why' }, e.why) : null,
        this.renderNote(n));
    }

    // The two-minute rule: the concrete action, a link to where it is done and "Done, next". Inside the frame of the
    // entry the block has no box of its own: a line above it and one below it set it apart.
    renderTwoMinute(e) {
      const url = e.source?.url || e.pageUrl;
      const label = e.source?.url ? e.source.label : 'Notion card';
      return h('div', { class: 'quick' },
        h('p', { class: 'strong' }, 'Do it now, under 2 minutes'),
        h('p', { class: 'qa' }, e.twoMinute),
        h('div', { class: 'qb' },
          url ? h('a', { class: 'btn primary', href: url, target: '_blank', rel: 'noopener' }, `Open ${label}`) : null,
          h('button', { class: 'btn', type: 'button', title: 'Set Done for every card and go to the next entry',
            onclick: () => { this.setStatus('done'); this.go(this.S.cur + 1); } }, 'Done, next')));
    }

    renderSummary() {
      // A row per entry: what it was, then every card as its new title with what was set under it. An entry that
      // was never opened goes with the AI proposal and says so.
      const rows = this.entries.map((e, i) => h('tr', { class: 'go', onclick: () => this.go(i) },
        h('td', {}, String(i + 1)),
        h('td', {}, e.title, this.S.seen[i] ? null : h('span', { class: 'set' }, 'not opened')),
        h('td', {},
          this.S.cards[i].map((c) => h('div', { class: 'srow' },
            c.outcome !== 'trash' && c.outcome !== 'keep' ? h('span', { class: 'new' }, c.title) : null,
            h('span', { class: L.incomplete(c) ? 'set warn' : 'set' }, L.summary(c, this.today)))),
          this.S.note[i] ? h('div', { class: 'srow set' }, `Note: ${this.S.note[i]}`) : null)));
      const incomplete = this.S.cards.flat().filter(L.incomplete).length;
      const sent = L.sendSummary(this.entries.map((e, i) => ({ id: e.id, cards: this.S.cards[i], note: this.S.note[i] })));
      return h('div', { class: 'entry' },
        h('h2', {}, 'Summary'),
        h('table', {}, h('tr', {}, h('th', {}, '#'), h('th', {}, 'Inbox entry'), h('th', {}, 'Cards')), rows),
        incomplete ? h('p', { class: 'warn' }, `${incomplete} card(s) without a person (Agenda) or a file (Reference): apply skips them.`) : null,
        this.missing.length ? h('p', { class: 'info' }, `Missing sources: ${this.missing.join('; ')}`) : null,
        h('div', { class: 'send' },
          h('button', { class: 'btn primary', type: 'button', onclick: () => this.copy(this.promptText()) }, 'Copy prompt'),
          h('span', { class: 'info' }, sent)));
    }

    copy(text) {
      const done = () => this.toast('Copied');
      if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(done, () => this.copyFallback(text, done));
      else this.copyFallback(text, done);
    }
    copyFallback(text, done) {
      const ta = h('textarea', {}, text);
      document.body.append(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
      done();
    }

    toast(message, undo = false) {
      this.toastMsg.textContent = message;
      this.toastUndo.hidden = !undo;
      this.toastEl.classList.add('on');
      clearTimeout(this._toast);
      this._toast = setTimeout(() => this.toastEl.classList.remove('on'), 4000);
    }
    help(on) { this.helpEl.classList.toggle('on', on === undefined ? !this.helpEl.classList.contains('on') : on); }

    // ------------------------------------------------ keyboard

    onKey(e) {
      if (this.editing?.what === 'title') {
        if (e.key === 'Enter') { e.preventDefault(); this.finishTitle(true); }
        else if (e.key === 'Escape') { e.preventDefault(); this.finishTitle(false); }
        return;
      }
      if (this.editing?.what === 'note') {
        if ((e.key === 'Enter' && !e.shiftKey) || e.key === 'Escape') { e.preventDefault(); this.finishNote(); }
        return;
      }
      const tag = e.target?.tagName;
      if (tag === 'SELECT') { if (e.key === 'Escape') e.target.blur(); return; }
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (this.helpEl.classList.contains('on')) {
        if (e.key === 'Escape' || e.key === '?') { e.preventDefault(); this.help(false); }
        return;
      }
      const actions = {
        e: () => this.setStatus('done'), '#': () => this.setStatus('trash'), '+': () => this.addCard(),
        j: () => this.go(this.S.cur + 1), ArrowRight: () => this.go(this.S.cur + 1),
        k: () => this.go(this.S.cur - 1), ArrowLeft: () => this.go(this.S.cur - 1),
        z: () => this.reset(), n: () => this.openNote(), '?': () => this.help(), Escape: () => this.help(true),
      };
      if (actions[e.key]) { e.preventDefault(); actions[e.key](); }
    }
  }

  customElements.define('inbox-card', InboxCard);
  customElements.define('inbox-entry', InboxEntry);
  customElements.define('inbox-app', InboxApp);
})();
