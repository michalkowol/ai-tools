/*
 * html-review page logic
 * Page format 1
 *
 * Copied next to every review page by `html_review.py render`. The page holds its data as JSON in
 * <script id="review-data">; everything is built with textContent, so no value from git, GitHub or the LLM is
 * read as markup (the syntax colours from highlight.js keep only text and hljs classes, see syntaxPieces).
 * Browser state lives in localStorage under the review key (one key per review, so several
 * reviews never mix):
 *   viewed   - file path -> content hash the file had when it was marked Viewed
 *   comments - the user's comments and the accepted LLM findings, with `sent` once copied into a prompt
 *   llm      - LLM finding id -> "accepted" | "rejected"
 *   view     - "split" | "unified"
 */
(() => {
  'use strict';

  const data = JSON.parse(document.getElementById('review-data').textContent);
  const STORE = data.key;

  const load = () => {
    try { return JSON.parse(localStorage.getItem(STORE)) || {}; } catch (e) { return {}; }
  };
  const state = Object.assign({ viewed: {}, comments: [], llm: {}, view: 'split' }, load());
  const save = () => localStorage.setItem(STORE, JSON.stringify(state));

  // ---------- small DOM helpers ----------

  const el = (tag, attrs, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') n.className = v;
      else if (k === 'text') n.textContent = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? '' : v);
    }
    for (const kid of kids.flat(Infinity)) if (kid !== null && kid !== undefined && kid !== false) n.append(kid);
    return n;
  };
  const safeUrl = (u) => (/^https?:\/\//i.test(u || '') ? u : null);
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  const fileId = (path) => 'f-' + Array.from(path).reduce((h, c) => ((h * 31 + c.charCodeAt(0)) >>> 0), 7).toString(36);

  const files = data.files;
  const byPath = Object.fromEntries(files.map((f) => [f.path, f]));

  // ---------- anchors ----------

  const lineText = (f, side, n) => {
    for (const h of f.hunks) for (const r of h.rows) {
      const c = side === 'old' ? r.l : r.r;
      if (c && c.n === n) return c.s;
    }
    return null;
  };
  const anchorOf = (x) => (x.line === null || x.line === undefined ? null : `${x.side === 'old' ? 'old' : 'new'}:${x.line}`);
  const rangeLabel = (x) => (x.start_line ? `${x.start_line}-${x.line}` : `${x.line}`);

  const commentsFor = (path) => state.comments.filter((c) => c.path === path);
  const threadsFor = (path) => (data.threads || []).filter((t) => t.path === path);
  const isChanged = (f) => state.viewed[f.path] && state.viewed[f.path] !== f.hash;
  const isViewed = (f) => state.viewed[f.path] === f.hash;
  const openCount = (f) => commentsFor(f.path).filter((c) => !c.sent).length;

  // ---------- notes under a line ----------

  function llmNote(f, x) {
    const st = state.llm[x.id];
    // An accepted finding lives on as the comment made from it; showing both would repeat the text.
    if (st === 'accepted' && state.comments.some((c) => c.llm_id === x.id)) return null;
    const box = el('div', { class: `cmt llm ${st || ''}` },
      el('div', { class: 'chead' }, el('span', { class: `tag ${x.kind}`, text: x.kind }), el('span', { text: 'LLM' }),
        x.line !== null ? el('span', { text: `line ${rangeLabel(x)}${x.side === 'old' ? ' (old)' : ''}` }) : null,
        st ? el('span', { text: st }) : null),
      el('div', { class: 'body', text: x.text }));
    const acts = el('div', { class: 'acts' });
    if (!st) {
      acts.append(
        el('button', { class: 'btn small', text: 'Accept', onclick: () => accept(f, x, x.text) }),
        el('button', { class: 'btn small', text: 'Edit', onclick: () => {
          box.replaceChildren(editor(x.text, (text) => accept(f, x, text), () => renderFile(f)));
        } }),
        el('button', { class: 'btn small', text: 'Reject', onclick: () => { state.llm[x.id] = 'rejected'; save(); refresh(f); } }));
    } else {
      acts.append(el('button', { class: 'btn small', text: 'Undo', onclick: () => {
        delete state.llm[x.id];
        state.comments = state.comments.filter((c) => !(c.llm_id === x.id && !c.sent));
        save(); refresh(f);
      } }));
    }
    box.append(acts);
    return box;
  }

  function accept(f, x, text) {
    state.llm[x.id] = 'accepted';
    state.comments.push({ id: uid(), path: f.path, side: x.side, line: x.line, start_line: x.start_line,
                          text, origin: 'llm', llm_id: x.id, kind: x.kind, sent: false, version: data.version });
    save(); refresh(f);
  }

  function myNote(f, c) {
    const again = () => (f ? refresh(f) : refreshAll());
    const label = c.path === null ? 'whole review' : c.line === null || c.line === undefined ? 'file' : `line ${rangeLabel(c)}${c.side === 'old' ? ' (old)' : ''}`;
    const box = el('div', { class: `cmt mine ${c.sent ? 'sent' : ''}` },
      el('div', { class: 'chead' },
        el('span', { class: `tag ${c.origin === 'llm' ? 'accent' : ''}`, text: c.origin === 'llm' ? `LLM ${c.kind || ''}`.trim() : 'you' }),
        el('span', { text: label }), c.version !== data.version ? el('span', { text: `v${c.version}` }) : null,
        c.sent ? el('span', { class: 'tag positive', text: 'sent' }) : null),
      el('div', { class: 'body', text: c.text }));
    if (!c.sent) {
      box.append(el('div', { class: 'acts' },
        el('button', { class: 'btn small', text: 'Edit', onclick: () => {
          box.replaceChildren(editor(c.text, (text) => { c.text = text; save(); again(); }, () => again()));
        } }),
        el('button', { class: 'btn small', text: 'Delete', onclick: () => {
          state.comments = state.comments.filter((x) => x !== c);
          if (c.llm_id) delete state.llm[c.llm_id];
          save(); again();
        } })));
    }
    return box;
  }

  function threadNote(t) {
    const url = safeUrl(t.url);
    return el('div', { class: 'cmt thread' },
      t.comments.map((c) => [
        el('div', { class: 'chead' }, el('span', { class: 'tag', text: 'PR' }), el('strong', { text: c.user }),
          el('span', { text: c.at }), url ? el('a', { href: url, target: '_blank', rel: 'noopener', text: 'on GitHub' }) : null),
        el('div', { class: 'body', text: c.body })]));
  }

  function editor(text, onSave, onCancel) {
    const ta = el('textarea', { class: 'field', rows: 3, placeholder: 'Comment' });
    ta.value = text || '';
    const form = el('div', { class: 'editor' }, ta, el('div', { class: 'acts' },
      el('button', { class: 'btn small primary', text: 'Save', onclick: () => { if (ta.value.trim()) onSave(ta.value.trim()); } }),
      el('button', { class: 'btn small', text: 'Cancel', onclick: onCancel })));
    ta.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); if (ta.value.trim()) onSave(ta.value.trim()); }
      if (e.key === 'Escape') onCancel();
    });
    setTimeout(() => ta.focus(), 0);
    return form;
  }

  // ---------- diff tables ----------

  let selection = null; // {path, side, start, end}

  function numCell(f, side, n, cls) {
    if (n === null || n === undefined) return el('td', { class: `num empty` });
    return el('td', { class: `num ${cls}`, text: String(n), title: 'Comment on this line (shift-click for a range)',
      onclick: (e) => {
        if (e.shiftKey && selection && selection.path === f.path && selection.side === side) {
          selection = { path: f.path, side, start: Math.min(selection.start, n), end: Math.max(selection.start, n) };
        } else {
          selection = { path: f.path, side, start: n, end: n };
        }
        renderFile(f);
      } });
  }

  // ---------- syntax colours ----------
  // highlight.js comes from the CDN (see render); without it the diff has no syntax colours and the header says so.

  const hljs = window.hljs && typeof window.hljs.highlight === 'function' ? window.hljs : null;
  const LANG_BY_EXT = {
    kt: 'kotlin', kts: 'kotlin', java: 'java',
    ts: 'typescript', tsx: 'typescript', mts: 'typescript', cts: 'typescript',
    js: 'javascript', jsx: 'javascript', mjs: 'javascript', cjs: 'javascript',
    sh: 'bash', bash: 'bash', zsh: 'bash',
    xml: 'xml', html: 'xml', htm: 'xml', xhtml: 'xml', svg: 'xml', xsd: 'xml', plist: 'xml',
    json: 'json', jsonc: 'json', yml: 'yaml', yaml: 'yaml', toml: 'ini', ini: 'ini', cfg: 'ini',
    py: 'python', css: 'css', scss: 'scss', less: 'less', md: 'markdown', markdown: 'markdown',
    sql: 'sql', go: 'go', rs: 'rust', c: 'c', h: 'c', cc: 'cpp', cpp: 'cpp', hpp: 'cpp', cs: 'csharp',
    rb: 'ruby', php: 'php', swift: 'swift', lua: 'lua', pl: 'perl', r: 'r', graphql: 'graphql', gql: 'graphql',
    diff: 'diff', patch: 'diff',
  };
  const LANG_BY_NAME = { makefile: 'makefile', gnumakefile: 'makefile' };

  function languageOf(path) {
    if (!hljs) return null;
    const name = path.split('/').pop().toLowerCase();
    const ext = name.includes('.') ? name.split('.').pop() : '';
    const lang = LANG_BY_NAME[name] || LANG_BY_EXT[ext];
    return lang && hljs.getLanguage(lang) ? lang : null;
  }

  // highlight.js returns HTML: it is parsed in an inert <template> and only the text and the hljs classes of
  // its spans are kept, so nothing from the data becomes markup. Returns [[text, classes], ...].
  const SCOPE = /^(hljs-[\w-]+|[a-z]+_)$/;
  function syntaxPieces(html) {
    const tpl = document.createElement('template');
    tpl.innerHTML = html;
    const out = [];
    const walk = (node, cls) => {
      for (const k of node.childNodes) {
        if (k.nodeType === Node.TEXT_NODE) out.push([k.data, cls]);
        else if (k.nodeType === Node.ELEMENT_NODE) {
          const own = k.tagName === 'SPAN' ? [...k.classList].filter((c) => SCOPE.test(c)).join(' ') : '';
          walk(k, own || cls);
        }
      }
    };
    walk(tpl.content, '');
    return out;
  }

  function splitLines(pieces) {
    const lines = [[]];
    for (const [t, c] of pieces) {
      t.split('\n').forEach((part, i) => {
        if (i) lines.push([]);
        if (part) lines[lines.length - 1].push([part, c]);
      });
    }
    return lines;
  }

  // Each side of a hunk is highlighted as one block, so comments and strings spanning lines keep their colour.
  const syntax = new WeakMap(); // cell -> pieces of its line
  const highlighted = new WeakSet();
  function highlightFile(f) {
    if (highlighted.has(f)) return;
    highlighted.add(f);
    const language = languageOf(f.path);
    if (!language) return;
    for (const h of f.hunks) for (const side of ['l', 'r']) {
      const cells = h.rows.map((r) => r[side]).filter(Boolean);
      if (!cells.length) continue;
      let lines;
      try {
        lines = splitLines(syntaxPieces(hljs.highlight(cells.map((c) => c.s).join('\n'), { language, ignoreIllegals: true }).value));
      } catch (e) { continue; }
      if (lines.length !== cells.length) continue;
      cells.forEach((c, i) => { if (lines[i].map((p) => p[0]).join('') === c.s) syntax.set(c, lines[i]); });
    }
  }

  function appendCode(box, pieces, from, text) {
    if (!pieces) { box.append(document.createTextNode(text)); return; }
    const to = from + text.length;
    let pos = 0;
    for (const [t, c] of pieces) {
      const a = Math.max(pos, from), b = Math.min(pos + t.length, to);
      if (a < b) {
        const part = t.slice(a - pos, b - pos);
        box.append(c ? el('span', { class: c, text: part }) : document.createTextNode(part));
      }
      pos += t.length;
      if (pos >= to) break;
    }
  }

  function codeCell(cell, cls) {
    if (!cell) return el('td', { class: 'empty' });
    const td = el('td', { class: cls });
    const pieces = syntax.get(cell);
    let at = 0;
    for (const [t, changed] of cell.w || [[cell.s, false]]) {
      if (changed) { const w = el('span', { class: 'w' }); appendCode(w, pieces, at, t); td.append(w); }
      else appendCode(td, pieces, at, t);
      at += t.length;
    }
    return td;
  }

  function notesRow(f, anchors, cols, side, n) {
    const key = `${side}:${n}`;
    const kids = [];
    for (const x of f.findings) if (anchorOf(x) === key) { const n = llmNote(f, x); if (n) kids.push(n); }
    for (const t of threadsFor(f.path)) if (anchorOf(t) === key) kids.push(threadNote(t));
    for (const c of commentsFor(f.path)) if (anchorOf(c) === key) kids.push(myNote(f, c));
    if (selection && selection.path === f.path && selection.side === side && selection.end === n) {
      kids.push(editor('', (text) => {
        state.comments.push({ id: uid(), path: f.path, side, line: selection.end,
          start_line: selection.start < selection.end ? selection.start : null, text, origin: 'user', sent: false, version: data.version });
        selection = null; save(); refresh(f);
      }, () => { selection = null; renderFile(f); }));
    }
    if (!kids.length || anchors.has(key)) return null;
    anchors.add(key);
    return el('tr', { class: 'note' }, el('td', { colspan: cols }, kids));
  }

  const inSel = (f, side, n) => selection && selection.path === f.path && selection.side === side && n >= selection.start && n <= selection.end;

  function splitTable(f) {
    const anchors = new Set();
    const t = el('table', { class: 'diff split' },
      el('colgroup', {}, el('col', { class: 'num' }), el('col', {}), el('col', { class: 'num' }), el('col', {})));
    for (const h of f.hunks) {
      t.append(el('tr', { class: 'hunk' }, el('td', { colspan: 4, text: `@@ -${h.old_start} +${h.new_start} @@ ${h.header || ''}` })));
      for (const r of h.rows) {
        const lc = r.k === 'ctx' ? '' : 'del';
        const rc = r.k === 'ctx' ? '' : 'add';
        const sel = (r.l && inSel(f, 'old', r.l.n)) || (r.r && inSel(f, 'new', r.r.n));
        t.append(el('tr', { class: sel ? 'sel' : '' },
          r.l ? numCell(f, 'old', r.l.n, lc) : el('td', { class: 'num empty' }), codeCell(r.l, lc),
          r.r ? numCell(f, 'new', r.r.n, rc) : el('td', { class: 'num empty' }), codeCell(r.r, rc)));
        if (r.l && r.k !== 'ctx') { const n = notesRow(f, anchors, 4, 'old', r.l.n); if (n) t.append(n); }
        if (r.r) { const n = notesRow(f, anchors, 4, 'new', r.r.n); if (n) t.append(n); }
        if (r.l && r.k === 'ctx') { const n = notesRow(f, anchors, 4, 'old', r.l.n); if (n) t.append(n); }
      }
    }
    return t;
  }

  function unifiedTable(f) {
    const anchors = new Set();
    const t = el('table', { class: 'diff unified' },
      el('colgroup', {}, el('col', { class: 'num' }), el('col', { class: 'num' }), el('col', {})));
    const line = (side, cell, cls, oldN, newN) => {
      const sel = inSel(f, side, cell.n);
      t.append(el('tr', { class: sel ? 'sel' : '' },
        oldN !== null ? numCell(f, 'old', oldN, cls) : el('td', { class: `num ${cls}` }),
        newN !== null ? numCell(f, 'new', newN, cls) : el('td', { class: `num ${cls}` }),
        codeCell(cell, cls)));
      const n = notesRow(f, anchors, 3, side, cell.n);
      if (n) t.append(n);
      if (side === 'new' && oldN !== null) { const m = notesRow(f, anchors, 3, 'old', oldN); if (m) t.append(m); }
    };
    for (const h of f.hunks) {
      t.append(el('tr', { class: 'hunk' }, el('td', { colspan: 3, text: `@@ -${h.old_start} +${h.new_start} @@ ${h.header || ''}` })));
      let i = 0;
      while (i < h.rows.length) {
        const r = h.rows[i];
        if (r.k === 'ctx') { line('new', r.r, '', r.l.n, r.r.n); i++; continue; }
        const run = [];
        while (i < h.rows.length && h.rows[i].k === 'chg') run.push(h.rows[i++]);
        for (const x of run) if (x.l) line('old', x.l, 'del', x.l.n, null);
        for (const x of run) if (x.r) line('new', x.r, 'add', null, x.r.n);
      }
    }
    return t;
  }

  // ---------- one file ----------

  function fileSection(f) {
    const changed = isChanged(f);
    const viewed = isViewed(f);
    const box = el('section', { class: `file ${viewed ? 'collapsed' : ''}`, id: fileId(f.path) });
    const check = el('input', { type: 'checkbox' });
    check.checked = viewed;
    check.addEventListener('change', () => {
      if (check.checked) state.viewed[f.path] = f.hash; else delete state.viewed[f.path];
      save(); refresh(f);
    });
    const name = f.status === 'renamed' && f.old_path && f.old_path !== f.path ? `${f.old_path} → ${f.path}` : f.path;
    box.append(el('div', { class: 'fhead' },
      el('span', { class: 'tag', text: f.status }),
      el('span', { class: 'path', text: name }),
      el('span', { class: 'muted', text: `+${f.add} −${f.del}` }),
      changed ? el('span', { class: 'tag accent', text: 'changed since viewed' }) : null,
      el('button', { class: 'btn small', text: 'Comment on file', onclick: () => {
        box.classList.remove('collapsed');
        const slot = box.querySelector('.filenotes');
        slot.append(editor('', (text) => {
          state.comments.push({ id: uid(), path: f.path, side: 'new', line: null, start_line: null, text, origin: 'user', sent: false, version: data.version });
          save(); refresh(f);
        }, () => renderFile(f)));
      } }),
      el('label', {}, check, 'Viewed')));
    if (changed) {
      const diff = f.since && f.since[state.viewed[f.path]];
      const det = el('details', { class: 'since', open: true },
        el('summary', { text: diff ? 'What changed since you marked it Viewed' : 'Changed since you marked it Viewed (that version is not in this review)' }));
      if (diff) det.append(el('pre', {}, diff.map((ln) => el('div', { class: ln[0] === '+' ? 'p' : ln[0] === '-' ? 'm' : '', text: ln }))));
      box.append(det);
    }
    if (f.summary) box.append(el('div', { class: 'fsummary', text: f.summary }));
    const notes = el('div', { class: 'filenotes note' });
    for (const x of f.findings) if (x.line === null) { const n = llmNote(f, x); if (n) notes.append(n); }
    for (const c of commentsFor(f.path)) if (c.line === null || c.line === undefined) notes.append(myNote(f, c));
    box.append(notes);
    if (f.binary) box.append(el('div', { class: 'note', text: 'Binary file, no diff.' }));
    else if (!f.hunks.length) box.append(el('div', { class: 'note', text: 'No content changes.' }));
    else { highlightFile(f); box.append(state.view === 'unified' ? unifiedTable(f) : splitTable(f)); }
    return box;
  }

  function renderFile(f) {
    const old = document.getElementById(fileId(f.path));
    if (old) old.replaceWith(fileSection(f));
  }

  // ---------- side list, prompt ----------

  function sideList() {
    const done = files.filter(isViewed).length;
    return el('nav', { class: 'side' },
      el('h2', { text: `Files (${files.length})` }),
      el('div', { class: 'progress muted', text: `${done} of ${files.length} viewed` }),
      el('ul', {}, files.map((f) => el('li', { class: isViewed(f) ? 'viewed' : isChanged(f) ? 'changed' : '' },
        el('span', { text: isViewed(f) ? '✓' : isChanged(f) ? '●' : '·', class: 'muted' }),
        el('a', { href: `#${fileId(f.path)}`, title: f.path, text: f.path, onclick: () => {
          if (isViewed(f)) document.getElementById(fileId(f.path)).classList.remove('collapsed');
        } }),
        openCount(f) ? el('span', { class: 'count', text: String(openCount(f)) }) : null,
        el('span', { class: 'stat muted', text: `+${f.add}/−${f.del}` })))));
  }

  function promptText(list) {
    const head = data.mode === 'pr'
      ? `Mode: pr. Post these as a pending review in English (${data.meta.url || ''}).`
      : 'Mode: local. Make these changes, then regenerate the page.';
    const lines = [`/html-review:review apply ${data.dir}`, `Review ${STORE.replace(/^html-review:/, '')}, version ${data.version}. ${head}`, ''];
    list.forEach((c, i) => {
      const f = byPath[c.path];
      let where = '(whole review)';
      if (c.path !== null) where = c.line === null || c.line === undefined ? `${c.path} (file)` : `${c.path}:${rangeLabel(c)} (${c.side === 'old' ? 'old' : 'new'} side)`;
      lines.push(`${i + 1}. ${where}${c.origin === 'llm' ? ` [accepted LLM ${c.kind || 'note'}]` : ''}`);
      if (f && c.line !== null && c.line !== undefined) {
        const from = c.start_line || c.line;
        for (let n = from; n <= c.line && n < from + 3; n++) {
          const s = lineText(f, c.side, n);
          if (s !== null) lines.push(`   > ${s.trim().slice(0, 160)}`);
        }
      }
      for (const t of c.text.split('\n')) lines.push(`   ${t}`);
      lines.push('');
    });
    return lines.join('\n').trimEnd() + '\n';
  }

  function promptBox() {
    const open = state.comments.filter((c) => !c.sent);
    const sent = state.comments.filter((c) => c.sent).length;
    const ta = el('textarea', { class: 'field', readonly: true });
    ta.value = open.length ? promptText(open) : '';
    ta.placeholder = 'No comments yet: click a line number, "Comment on file", or write a comment on the whole review above.';
    const copy = el('button', { class: 'btn primary', text: 'Copy prompt', disabled: !open.length, onclick: async () => {
      try { await navigator.clipboard.writeText(ta.value); } catch (e) { ta.select(); document.execCommand('copy'); }
      for (const c of open) { c.sent = true; c.sent_at = new Date().toISOString(); }
      save(); refreshAll();
    } });
    return el('section', { class: 'promptbox', id: 'prompt' },
      el('h2', { text: 'Prompt' }),
      el('p', { class: 'muted', text: data.mode === 'pr'
        ? 'Paste it into the session: the comments become a pending review in English. Copying marks them sent.'
        : 'Paste it into the session: the agent makes the changes and regenerates this page. Copying marks them sent.' }),
      ta,
      el('div', { class: 'row' }, copy,
        el('span', { class: 'muted', text: `${open.length} open, ${sent} sent` }),
        sent ? el('button', { class: 'btn', text: 'Clear sent', onclick: () => {
          state.comments = state.comments.filter((c) => !c.sent); save(); refreshAll();
        } }) : null));
  }

  function generalBox() {
    const box = el('section', { class: 'general' }, el('h2', { text: 'Whole review' }));
    for (const c of state.comments) if (c.path === null) box.append(myNote(null, c));
    const slot = el('div');
    const add = el('button', { class: 'btn', text: 'Comment on the whole review', onclick: () => {
      slot.replaceChildren(editor('', (text) => {
        state.comments.push({ id: uid(), path: null, side: 'new', line: null, start_line: null, text, origin: 'user', sent: false, version: data.version });
        save(); refreshAll();
      }, () => slot.replaceChildren()));
    } });
    box.append(slot, add);
    return box;
  }

  function header() {
    const m = data.meta;
    const url = safeUrl(m.url);
    return el('header', { class: 'review' },
      el('div', { class: 'eyebrow' },
        el('span', { class: `tag ${data.mode === 'pr' ? 'accent' : 'positive'}`, text: data.mode === 'pr' ? 'pull request' : 'local' }),
        el('span', { text: m.repo }),
        data.mode === 'pr' ? (url ? el('a', { href: url, target: '_blank', rel: 'noopener', text: `#${m.number}` }) : el('span', { text: `#${m.number}` }))
          : el('span', { text: `${m.branch} vs ${m.base_branch}` }),
        el('span', { text: `version ${data.version} of ${data.versions.length} · ${data.at.replace('T', ' ').slice(0, 16)}` }),
        hljs ? null : el('span', { class: 'nosyntax', text: 'no syntax colours: highlight.js did not load from the CDN' })),
      el('h1', { text: m.title || STORE }),
      data.summary ? el('div', { class: 'summary', text: data.summary }) : null,
      el('div', { class: 'tools' },
        el('button', { class: 'btn', text: state.view === 'unified' ? 'Side by side' : 'Unified', onclick: () => {
          state.view = state.view === 'unified' ? 'split' : 'unified'; save(); refreshAll();
        } }),
        el('button', { class: 'btn', text: 'Expand all', onclick: () => document.querySelectorAll('.file').forEach((n) => n.classList.remove('collapsed')) }),
        el('a', { class: 'btn', href: '#prompt', text: 'Go to prompt' })));
  }

  let app;
  function refresh(f) {
    if (f) renderFile(f);
    app.querySelector('nav.side').replaceWith(sideList());
    app.querySelector('#prompt').replaceWith(promptBox());
  }
  function refreshAll() {
    const y = window.scrollY;
    app.replaceChildren(sideList(), el('div', { class: 'main' }, header(), files.map(fileSection), generalBox(), promptBox()));
    window.scrollTo(0, y);
  }

  // Comments of files no longer in the review stay in the prompt; sent ones are only kept for "Clear sent".
  customElements.define('review-app', class extends HTMLElement {
    connectedCallback() { app = this; refreshAll(); }
  });
})();
