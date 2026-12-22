/*
 * risk-review page logic
 * Page format 1
 *
 * Copied next to every review page by `risk_review.py render`. The page holds its data as JSON in
 * <script id="review-data">; everything is built with textContent, so no value from git, GitHub or the LLM is
 * read as markup (the syntax colours from highlight.js keep only text and hljs classes, see syntaxPieces). The one
 * exception is the SVG that Mermaid draws in strict mode, see loadMermaid.
 * Every file has a group ("production", "test", "other") and a level: "read" (line by line, needs Viewed), "skim"
 * and "skip" (accepted together, one click per level of a group, or marked Viewed one by one). Browser state lives in localStorage under the review key (one key per review):
 *   viewed   - "read" file path -> content hash the file had when it was marked Viewed
 *   looked   - "skim" or "skip" file path -> content hash the file had when it was marked Viewed
 *   accepted - "skim" or "skip" file path -> content hash the file had when its level was accepted
 *   comments - the user's comments and the accepted LLM findings, with `sent` once copied into a prompt
 *   last     - the last copied prompt: {text, at, count}, for "Copy again"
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
  const state = Object.assign({ viewed: {}, looked: {}, accepted: {}, comments: [], llm: {}, view: 'split' }, load());
  state.comments = state.comments.filter((c) => c.origin !== 'split'); // split proposals of an earlier version of the page
  const save = () => localStorage.setItem(STORE, JSON.stringify(state));

  // ---------- small DOM helpers ----------

  const el = (tag, attrs, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') n.className = v;
      else if (k === 'text') n.textContent = v;
      else if (k === 'md') n.append(...formatted(v));
      else if (k === 'mdline') n.append(...formatted(v, true));
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? '' : v);
    }
    for (const kid of kids.flat(Infinity)) if (kid !== null && kid !== undefined && kid !== false) n.append(kid);
    return n;
  };
  // `code` and ``` blocks of a text as elements, the rest as text; `line` keeps a block inline, for one-line places.
  const inlineCode = (t) => t.split(/((?<!`)(`+)(?!`)[^\n]+?(?<!`)\2(?!`))/).reduce((out, part, i) => {
    if (i % 3 === 1) out.push(el('code', { text: part.replace(/^`+|`+$/g, '').trim() || part }));
    else if (i % 3 === 0 && part) out.push(part);
    return out;
  }, []);
  function formatted(text, line) {
    return String(text).split(/(?:^|\n)[ \t]*```[^\n`]*\n([\s\S]*?)\n?[ \t]*```[ \t]*(?:\n|$)/).flatMap((part, i) => {
      if (i % 2 === 0) return inlineCode(part);
      return [line ? el('code', { text: part }) : el('pre', { class: 'code', text: part })];
    });
  }
  const safeUrl = (u) => (/^https?:\/\//i.test(u || '') ? u : null);
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  const fileId = (path) => 'f-' + Array.from(path).reduce((h, c) => ((h * 31 + c.charCodeAt(0)) >>> 0), 7).toString(36);

  const files = data.files;
  const byPath = Object.fromEntries(files.map((f) => [f.path, f]));
  const lineId = (path, n) => `${fileId(path)}-L${n}`;

  // ---------- paths and test references ----------

  // A test reference is "path::name"; one without "::" is a path when that file is in the review, else free text.
  const parseTest = (ref) => {
    const i = ref.indexOf('::');
    if (i >= 0) return { path: ref.slice(0, i), name: ref.slice(i + 2) };
    return byPath[ref] ? { path: ref, name: '' } : { path: null, name: ref };
  };

  // The file name, with as many parent folders as it takes when another file of the page has the same name.
  const known = new Set(files.map((f) => f.path));
  if (data.evidence) {
    for (const b of data.evidence.behaviours) {
      b.files.forEach((p) => known.add(p));
      for (const t of b.tests) { const { path } = parseTest(t); if (path) known.add(path); }
    }
  }
  const short = new Map();
  const shortName = (path) => {
    if (short.has(path)) return short.get(path);
    const parts = path.split('/');
    let name = path;
    for (let i = parts.length - 1; i > 0; i--) {
      const tail = parts.slice(i).join('/');
      if (![...known].some((p) => p !== path && (p === tail || p.endsWith(`/${tail}`)))) { name = tail; break; }
    }
    short.set(path, name);
    return name;
  };

  // The line of a test in the diff of its file, on the new side: the first added line, else the first context
  // line, on which the last part of the name stands as a whole word.
  const testLine = (f, name) => {
    const word = /\s/.test(name.trim()) ? name.trim() : name.trim().replace(/[[(].*$/, '').split(/::|[#.]/).pop();
    if (!word) return null;
    const re = new RegExp(`(^|[^\\w$])${word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}($|[^\\w$])`);
    let ctx = null;
    for (const h of f.hunks) for (const r of h.rows) {
      if (!r.r || !re.test(r.r.s)) continue;
      if (r.k !== 'ctx') return r.r.n;
      if (ctx === null) ctx = r.r.n;
    }
    return ctx;
  };

  // A link into the diff, to a line or to the file. A collapsed file opens first, then the browser scrolls.
  const showFile = (path) => {
    const box = document.getElementById(fileId(path));
    if (!box) return;
    box.classList.remove('collapsed');
    const group = box.closest('details');
    if (group) group.open = true;
  };
  const diffLink = (path, line, attrs, ...kids) => el('a', Object.assign({}, attrs,
    { href: `#${line ? lineId(path, line) : fileId(path)}`, onclick: () => showFile(path) }), kids);

  // A path on one line: when it does not fit, its start is cut and its end stays, as in the side list.
  const pathLine = (path, link) => {
    const attrs = { class: 'pathline mono', title: path };
    const text = el('bdi', { text: path });
    return link ? el('a', Object.assign(attrs, { href: `#${fileId(path)}` }), text) : el('span', attrs, text);
  };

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
  // The mark of a file: Viewed for a "read" file; for the others their own Viewed ("looked") or the bulk acceptance
  // of the level. "looked" is kept apart from "viewed", so a file raised to "read" later still has to be read.
  const markOf = (f) => (f.level === 'read' ? state.viewed[f.path] : state.looked[f.path] || state.accepted[f.path]);
  const isLooked = (f) => f.level !== 'read' && state.looked[f.path] === f.hash;
  const isChanged = (f) => !!markOf(f) && markOf(f) !== f.hash;
  const isDone = (f) => markOf(f) === f.hash;
  // Risk of the fragments of a file: 1 very low (dark green) to 5 critical (red). A line covered by several
  // fragments of its side gets the highest level.
  const RISK_NAME = { 1: 'very low', 2: 'low', 3: 'medium', 4: 'high', 5: 'critical' };
  const fragmentsAt = (f, side, n) => f.fragments.filter((x) => x.side === side && n >= x.line && n <= x.end_line);
  const riskOf = (f, side, n) => Math.max(0, ...fragmentsAt(f, side, n).map((x) => x.level));
  // The (i) of a fragment stands at its first line shown in the diff, which can be after x.line.
  const shownLines = new Map();
  const fragmentStart = (f, x) => {
    if (!shownLines.has(f.path)) {
      const lines = { old: [], new: [] };
      for (const h of f.hunks) for (const r of h.rows) { if (r.l) lines.old.push(r.l.n); if (r.r) lines.new.push(r.r.n); }
      shownLines.set(f.path, lines);
    }
    return shownLines.get(f.path)[x.side].find((n) => n >= x.line && n <= x.end_line);
  };
  const rowClass = (sel) => (sel ? 'sel' : '');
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
      el('div', { class: 'body', md: x.text }),
      x.evidence ? el('div', { class: 'evidence' }, el('span', { class: 'muted', text: 'Evidence: ' }), formatted(x.evidence)) : null);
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
    const who = c.origin === 'llm' ? `LLM ${c.kind || ''}`.trim() : 'you';
    const box = el('div', { class: `cmt mine ${c.sent ? 'sent' : ''}` },
      el('div', { class: 'chead' },
        el('span', { class: `tag ${c.origin === 'llm' ? 'accent' : ''}`, text: who }),
        el('span', { text: label }), c.version !== data.version ? el('span', { text: `v${c.version}` }) : null,
        c.sent ? el('span', { class: 'tag positive', text: 'sent' }) : null),
      el('div', { class: 'body', md: c.text }));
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
        el('div', { class: 'body', md: c.body })]));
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

  // The popover with the AI comment on a fragment: one at a time, next to its (i). Hovering (i) opens it until the
  // pointer leaves both; a click pins it. A pinned popover is not replaced by hovering another (i).
  let popover = null; // {box, x, pinned}
  let hoverTimer = null;
  const HOVER_OPEN = 120; // ms, so that a pointer passing over (i) opens nothing
  const HOVER_CLOSE = 250; // ms, time to move from (i) onto the popover
  const later = (ms, fn) => { clearTimeout(hoverTimer); hoverTimer = setTimeout(fn, ms); };
  const closePopover = () => { clearTimeout(hoverTimer); if (popover) { popover.box.remove(); popover = null; } };
  const leavePopover = () => {
    clearTimeout(hoverTimer);
    if (popover && !popover.pinned) later(HOVER_CLOSE, closePopover);
  };
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closePopover(); });
  document.addEventListener('click', (e) => {
    if (popover && !popover.box.contains(e.target) && !e.target.closest('.rinfo')) closePopover();
  });
  window.addEventListener('resize', closePopover);

  function clickInfo(btn, x) {
    clearTimeout(hoverTimer);
    if (!popover || popover.x !== x) openPopover(btn, x, true);
    else if (popover.pinned) closePopover();
    else popover.pinned = true;
  }
  function hoverInfo(btn, x) {
    clearTimeout(hoverTimer);
    if (popover && (popover.pinned || popover.x === x)) return;
    later(HOVER_OPEN, () => { if (btn.isConnected) openPopover(btn, x, false); });
  }

  function openPopover(btn, x, pinned) {
    closePopover();
    const range = x.end_line > x.line ? `lines ${x.line}-${x.end_line}` : `line ${x.line}`;
    const box = el('div', { class: 'riskpop', role: 'dialog', onmouseenter: () => clearTimeout(hoverTimer), onmouseleave: leavePopover },
      el('button', { class: 'x', title: 'Close', text: '✕', onclick: closePopover }),
      el('div', { class: 'rphead' }, el('span', { class: `rchip rk${x.level}`, text: `risk: ${RISK_NAME[x.level]}` }),
        el('span', { class: 'muted', text: `${range}${x.side === 'old' ? ' (old)' : ''} · AI` })),
      x.title ? el('div', { class: 'rptitle', md: x.title }) : null,
      x.why ? el('div', { class: 'rptext', md: x.why }) : null,
      x.check ? el('div', { class: 'rptext' }, el('span', { class: 'rplabel', text: 'Check ' }), formatted(x.check)) : null);
    document.body.append(box);
    const b = btn.getBoundingClientRect();
    const left = Math.min(b.right + 8, window.innerWidth - box.offsetWidth - 12);
    box.style.left = `${Math.max(12, left) + window.scrollX}px`;
    box.style.top = `${b.top - 6 + window.scrollY}px`;
    popover = { box, x, pinned };
  }

  function numCell(f, side, n, cls) {
    if (n === null || n === undefined) return el('td', { class: `num empty` });
    const level = riskOf(f, side, n);
    const starts = f.fragments.filter((x) => x.side === side && fragmentStart(f, x) === n);
    const infos = starts.map((x) => el('button', { class: 'rinfo', text: 'i', 'aria-label': `AI comment: ${RISK_NAME[x.level]} risk`,
      title: '', // the popover is the tooltip; an empty title also hides the one of the cell
      onmouseenter: (e) => hoverInfo(e.currentTarget, x), onmouseleave: leavePopover,
      onclick: (e) => { e.stopPropagation(); clickInfo(e.currentTarget, x); } }));
    return el('td', { class: `num ${cls} ${level ? `rk${level}` : ''} ${infos.length ? 'hasinfo' : ''}`,
      id: side === 'new' ? lineId(f.path, n) : null, text: String(n),
      title: level ? `${RISK_NAME[level]} risk · comment on this line (shift-click for a range)` : 'Comment on this line (shift-click for a range)',
      onclick: (e) => {
        if (e.shiftKey && selection && selection.path === f.path && selection.side === side) {
          selection = { path: f.path, side, start: Math.min(selection.start, n), end: Math.max(selection.start, n) };
        } else {
          selection = { path: f.path, side, start: n, end: n };
        }
        renderFile(f);
      } }, infos);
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
        t.append(el('tr', { class: rowClass(sel) },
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
      t.append(el('tr', { class: rowClass(sel) },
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

  // ---------- groups and levels ----------

  // The files are split into groups, in this order, and every group into its levels. The path gives the group of a
  // file and the LLM can move it; the group never changes the level.
  const GROUPS = ['production', 'test', 'other'];
  const GROUP_NAME = { production: 'Production code', test: 'Test code', other: 'Other' };
  // An empty group shows its head with this note; an empty "other" group is left out.
  const GROUP_EMPTY = { production: 'No production code in this change.', test: 'No test files in this change.' };
  const filesIn = (group) => files.filter((f) => f.group === group);
  const groupShown = (group) => group !== 'other' || filesIn(group).length > 0;
  const movedMark = (f) => (f.group_source === 'llm'
    ? el('span', { class: 'tag accent', text: 'group set by the LLM', title: `By its path: ${GROUP_NAME[f.group_by_path]}` }) : null);
  // The same mark for a collapsed set of "Skip" files, where the file heads are hidden.
  const movedInSet = (fs) => {
    const n = fs.filter((f) => f.group_source === 'llm').length;
    if (!n) return null;
    return el('span', { class: 'tag accent', text: n === fs.length ? 'group set by the LLM' : `group set by the LLM: ${n} of ${fs.length}` });
  };

  const LEVELS = ['read', 'skim', 'skip'];
  const LEVEL_NAME = { read: 'Read line by line', skim: 'Skim', skip: 'Skip' };
  const LEVEL_HINT = {
    read: 'Risky changes. Read every line and mark each file Viewed.',
    skim: 'Lower risk. Glance through them; mark a file Viewed, or accept the rest together.',
    skip: 'Mechanical changes, found by the rules and never by the LLM. Collapsed; accept them together, or mark a file you looked into Viewed.',
  };
  const filesAt = (group, level) => files.filter((f) => f.group === group && f.level === level);
  const finished = () => files.length > 0 && files.every(isDone);
  const linesOf = (list) => list.reduce((n, f) => n + f.add + f.del, 0);
  const count = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  const sourceLabel = (f) => {
    const [kind, name] = (f.source || '').split(':');
    if (kind === 'rule') return `rule "${name}" in the repo`;
    if (kind === 'built-in') return `built-in rule "${name}"`;
    if (kind === 'mechanical') return 'detected from the diff';
    if (kind === 'llm') return 'rated by the LLM';
    if (kind === 'llm-raised') return `raised by the LLM, ${f.rule}`;
    return 'not rated';
  };

  // ---------- keeping the place ----------

  // Runs a change that collapses or expands a part of the page and scrolls so that one edge of the node `find`
  // returns (before and after the change) stays where it was in the window. The page does it itself and does not
  // count on the scroll anchoring of the browser.
  function keepPlace(find, edge, change) {
    const before = find().getBoundingClientRect()[edge];
    change();
    const node = find();
    if (node) window.scrollBy(0, node.getBoundingClientRect()[edge] - before);
  }

  // ---------- one file ----------

  // "Viewed" is in the head of a file and in a bar below its diff. Marking a file collapses it: after a click in the
  // head the head stays in place, after a click below the diff what follows the file does. In a "skim" or "skip"
  // file it takes the place of the acceptance.
  function viewedBox(f, where) {
    const check = el('input', { type: 'checkbox' });
    const marks = f.level === 'read' ? state.viewed : state.looked;
    check.checked = marks[f.path] === f.hash;
    check.addEventListener('change', () => {
      if (check.checked) marks[f.path] = f.hash; else delete marks[f.path];
      if (f.level !== 'read') delete state.accepted[f.path];
      save();
      const box = () => document.getElementById(fileId(f.path));
      if (where === 'head') keepPlace(() => box().querySelector('.fhead'), 'top', () => refresh(f));
      else keepPlace(box, 'bottom', () => refresh(f));
    });
    return el('label', {}, check, 'Viewed');
  }

  function fileSection(f) {
    const changed = isChanged(f);
    const done = isDone(f);
    const byViewed = f.level === 'read' || !!state.looked[f.path];
    const box = el('section', { class: `file ${f.level} ${done ? 'collapsed' : ''}`, id: fileId(f.path) });
    const name = f.status === 'renamed' && f.old_path && f.old_path !== f.path ? `${f.old_path} → ${f.path}` : f.path;
    const head = el('div', { class: 'fhead' },
      el('span', { class: `tag ${f.level}`, text: f.level }),
      el('span', { class: 'tag', text: f.status }),
      movedMark(f),
      el('span', { class: 'path', text: name, title: 'Show or hide the diff', onclick: () => box.classList.toggle('collapsed') }),
      el('span', { class: 'muted', text: `+${f.add} −${f.del}` }),
      changed ? el('span', { class: 'tag accent', text: byViewed ? 'changed since viewed' : 'changed since accepted' }) : null,
      el('button', { class: 'btn small', text: 'Comment on file', onclick: () => {
        box.classList.remove('collapsed');
        const slot = box.querySelector('.filenotes');
        slot.append(editor('', (text) => {
          state.comments.push({ id: uid(), path: f.path, side: 'new', line: null, start_line: null, text, origin: 'user', sent: false, version: data.version });
          save(); refresh(f);
        }, () => renderFile(f)));
      } }));
    if (done && !byViewed) head.append(el('span', { class: 'tag positive', text: 'accepted' }));
    head.append(viewedBox(f, 'head'));
    box.append(head, el('div', { class: 'freason' }, el('strong', { text: `Why ${f.level}: ` }), formatted(f.reason || 'no reason given'),
      el('span', { class: 'muted', text: ` (${sourceLabel(f)})` })));
    // The orange and red fragments, highest first: what makes the file worth reading line by line.
    const high = f.fragments.filter((x) => x.level >= 4).sort((a, b) => b.level - a.level || a.line - b.line);
    if (high.length) {
      box.append(el('ul', { class: 'riskyparts' }, high.map((x) => el('li', {},
        el('a', { class: `rchip rk${x.level}`, href: x.side === 'new' ? `#${lineId(f.path, fragmentStart(f, x) || x.line)}` : `#${fileId(f.path)}`,
          text: `${x.end_line > x.line ? `lines ${x.line}-${x.end_line}` : `line ${x.line}`}${x.side === 'old' ? ' (old)' : ''}` }),
        ' ', formatted(x.title || RISK_NAME[x.level])))));
    }
    if (changed) {
      const diff = f.since && f.since[markOf(f)];
      const what = byViewed ? 'marked it Viewed' : 'accepted it';
      const det = el('details', { class: 'since', open: true },
        el('summary', { text: diff ? `What changed since you ${what}` : `Changed since you ${what} (that version is not in this review)` }));
      if (diff) det.append(el('pre', {}, diff.map((ln) => el('div', { class: ln[0] === '+' ? 'p' : ln[0] === '-' ? 'm' : '', text: ln }))));
      box.append(det);
    }
    if (f.summary) box.append(el('div', { class: 'fsummary', md: f.summary }));
    const notes = el('div', { class: 'filenotes note' });
    for (const x of f.findings) if (x.line === null) { const n = llmNote(f, x); if (n) notes.append(n); }
    for (const c of commentsFor(f.path)) if (c.line === null || c.line === undefined) notes.append(myNote(f, c));
    box.append(notes);
    if (f.binary) box.append(el('div', { class: 'note', text: 'Binary file, no diff.' }));
    else if (!f.hunks.length) box.append(el('div', { class: 'note', text: 'No content changes.' }));
    else { highlightFile(f); box.append(state.view === 'unified' ? unifiedTable(f) : splitTable(f)); }
    box.append(el('div', { class: 'ffoot' }, viewedBox(f, 'foot')));
    return box;
  }

  function renderFile(f) {
    const old = document.getElementById(fileId(f.path));
    if (old) old.replaceWith(fileSection(f));
  }

  // ---------- level sections ----------

  // The bulk acceptance of a "skim" or "skip" level of one group, in the level head and below its last file: it takes
  // the files not done yet, and Undo clears the whole level, Viewed included. After a click in the head the head
  // stays in place, after a click at the bottom what follows the level does.
  function levelActions(group, level, where) {
    const list = filesAt(group, level);
    const left = list.filter((f) => !isDone(f));
    const section = () => document.getElementById(`level-${group}-${level}`);
    const set = (accept) => {
      const change = () => {
        for (const f of accept ? left : list) {
          delete state.looked[f.path];
          if (accept) state.accepted[f.path] = f.hash; else delete state.accepted[f.path];
        }
        save(); refreshAll();
      };
      if (where === 'head') keepPlace(() => section().querySelector('.lhead'), 'top', change);
      else keepPlace(section, 'bottom', change);
    };
    if (!left.length) {
      return [el('span', { class: 'tag positive', text: list.every(isLooked) ? 'viewed' : 'accepted' }),
        el('button', { class: 'btn small', text: 'Undo', onclick: () => set(false) })];
    }
    return [el('button', { class: 'btn small primary',
      text: level === 'skim' ? `Accept ${count(left.length, 'file')} as skimmed` : `Accept ${count(left.length, 'file')} on evidence`,
      onclick: () => set(true) })];
  }

  function levelHead(group, level) {
    const list = filesAt(group, level);
    const done = list.filter(isDone).length;
    const head = el('div', { class: 'lhead' },
      el('h3', { text: `${LEVEL_NAME[level]} (${list.length})` }),
      el('span', { class: 'muted', text: `${linesOf(list)} changed lines` }));
    if (level === 'read') {
      head.append(el('span', { class: `tag ${done === list.length ? 'positive' : ''}`, text: `${done} of ${list.length} viewed` }));
    } else {
      const looked = list.filter(isLooked).length;
      if (looked && looked < list.length) head.append(el('span', { class: 'tag', text: `${looked} of ${list.length} viewed` }));
      head.append(...levelActions(group, level, 'head'));
    }
    return head;
  }

  function levelFoot(group, level) {
    if (level === 'read') return null;
    return el('div', { class: 'lfoot' },
      el('span', { class: 'muted', text: `End of ${LEVEL_NAME[level]} in ${GROUP_NAME[group]} (${filesAt(group, level).length})` }),
      levelActions(group, level, 'foot'));
  }

  // "Skip" files stay collapsed in sets named by their reason, e.g. "Renamed, content unchanged. 14 files".
  const openSets = new Set();
  function skipSets(group, list) {
    const sets = new Map();
    for (const f of list) {
      const key = f.reason || 'Mechanical change';
      if (!sets.has(key)) sets.set(key, []);
      sets.get(key).push(f);
    }
    return [...sets].map(([reason, fs]) => {
      const key = `${group}:${reason}`;
      const det = el('details', { class: 'mech', open: openSets.has(key) },
        el('summary', {}, el('span', { class: 'label', mdline: reason }),
          el('span', { class: 'muted', text: ` ${count(fs.length, 'file')}, ${linesOf(fs)} changed lines ` }), movedInSet(fs)),
        fs.map(fileSection));
      det.addEventListener('toggle', () => { if (det.open) openSets.add(key); else openSets.delete(key); });
      return det;
    });
  }

  function levelSection(group, level) {
    const list = filesAt(group, level);
    if (!list.length) return null;
    return el('section', { class: `level ${level}`, id: `level-${group}-${level}` }, levelHead(group, level),
      el('p', { class: 'muted hint', text: LEVEL_HINT[level] }),
      level === 'skip' ? skipSets(group, list) : list.map(fileSection), levelFoot(group, level));
  }

  function groupSection(group) {
    if (!groupShown(group)) return null;
    const list = filesIn(group);
    return el('section', { class: `group ${group}`, id: `group-${group}` },
      el('div', { class: 'ghead' }, el('h2', { text: `${GROUP_NAME[group]} (${list.length})` }),
        list.length ? el('span', { class: 'muted', text: `${linesOf(list)} changed lines` }) : null),
      list.length ? LEVELS.map((level) => levelSection(group, level)) : el('p', { class: 'muted', text: GROUP_EMPTY[group] }));
  }

  // ---------- intent, evidence, design ----------

  const bullets = (items) => el('ul', {}, items.map((t) => el('li', { md: t })));
  const stale = () => (data.overview_version && data.overview_version !== data.version
    ? el('span', { class: 'tag accent', text: `written for version ${data.overview_version}` }) : null);
  const boxHead = (title) => el('div', { class: 'bhead' }, el('h2', { text: title }), stale());
  const sub = (title, body) => el('div', { class: 'sub' }, el('h3', { text: title }), body);

  function intentBox() {
    const it = data.intent;
    const box = el('section', { class: 'box', id: 'intent' }, boxHead('Intent'));
    if (!it) { box.append(el('p', { class: 'muted', text: 'No intent was written for this review.' })); return box; }
    const verdict = { yes: ['positive', 'the diff does it'], partly: ['accent', 'the diff does it partly'], no: ['bug', 'the diff does not do it'] }[it.matches];
    box.append(...[
      it.summary ? el('div', { class: 'lead', md: it.summary }) : null,
      verdict || it.verdict ? el('div', { class: 'verdict' }, verdict ? el('span', { class: `tag ${verdict[0]}`, text: verdict[1] }) : null, it.verdict ? [' ', formatted(it.verdict)] : null) : null,
      it.sources.length ? sub('Sources', el('ul', { class: 'marks' }, it.sources.map((s) => el('li', {},
        el('span', { class: `tag ${s.read ? 'positive' : 'bug'}`, text: s.read ? 'read' : 'not read' }), ' ',
        safeUrl(s.url) ? el('a', { href: s.url, target: '_blank', rel: 'noopener', text: s.label }) : el('span', { text: s.label }),
        s.note ? el('span', { class: 'muted' }, ' ', formatted(s.note, true)) : null)))) : null,
      it.beyond.length ? sub('Beyond the intent', bullets(it.beyond)) : null,
      it.missing.length ? sub('Missing from the diff', bullets(it.missing)) : null,
      it.checklist.length ? sub('Checklist', el('ul', { class: 'marks' }, it.checklist.map((c) => el('li', {},
        el('span', { class: `tag ${c.state === 'done' ? 'positive' : c.state === 'missing' ? 'bug' : ''}`, text: c.state }), ' ', formatted(c.text),
        c.source ? el('span', { class: 'muted', text: ` (${c.source})` }) : null)))) : null].filter(Boolean));
    return box;
  }

  function evidenceBox() {
    const ev = data.evidence;
    const box = el('section', { class: 'box', id: 'evidence' }, boxHead('Evidence'));
    const ci = !data.checks || !data.checks.length ? el('p', { class: 'muted', text: 'GitHub reports no checks for this pull request.' })
      : el('ul', { class: 'marks' }, data.checks.map((c) => el('li', {},
        el('span', { class: `tag ${c.state === 'pass' ? 'positive' : c.state === 'fail' ? 'bug' : ''}`, text: c.state || '?' }), ' ',
        safeUrl(c.url) ? el('a', { href: c.url, target: '_blank', rel: 'noopener', text: c.name }) : c.name)));
    box.append(sub('CI', ci));
    if (!ev) { box.append(el('p', { class: 'muted', text: 'No test evidence was written for this review.' })); return box; }
    const bare = ev.behaviours.filter((b) => !b.tests.length).length;
    const testRef = (ref) => {
      const { path, name } = parseTest(ref);
      if (!path) return el('span', { class: 'mono', text: name });
      const attrs = { class: 'mono', title: ref };
      const text = name ? `${shortName(path)} › ${name}` : shortName(path);
      const f = byPath[path];
      return f ? diffLink(path, name ? testLine(f, name) : null, attrs, text) : el('span', attrs, text);
    };
    const codeRef = (path) => {
      const attrs = { class: 'mono', title: path };
      return byPath[path] ? diffLink(path, null, attrs, shortName(path)) : el('span', attrs, shortName(path));
    };
    box.append(sub('Changed behaviour and the tests that check it', ev.behaviours.length
      ? [el('ul', { class: 'marks behaviours' }, ev.behaviours.map((b) => el('li', {},
          el('span', { class: `tag ${b.tests.length ? 'positive' : 'bug'}`, text: b.tests.length ? count(b.tests.length, 'test') : 'no test' }),
          el('div', {}, el('div', { class: 'what', md: b.text }),
            b.tests.map((t) => el('div', { class: 'ref' }, testRef(t))),
            b.files.length ? el('div', { class: 'ref' }, el('span', { class: 'muted', text: 'Code: ' }),
              b.files.map((p, i) => [i ? ', ' : null, codeRef(p)])) : null)))),
        bare ? el('p', { class: 'warn', text: `${count(bare, 'behaviour change')} without a test.` }) : null]
      : el('p', { class: 'muted', text: 'No behaviour changes were listed.' })));
    if (ev.tests.length) {
      box.append(sub('Tests in this change', el('ul', { class: 'marks testfiles' }, ev.tests.map((t) => el('li', {},
        el('span', { class: `tag ${t.verdict === 'weak' ? 'bug' : 'positive'}`, text: t.verdict }),
        el('div', {}, el('div', {}, pathLine(t.path, !!byPath[t.path])), t.note ? el('div', { md: t.note }) : null))))));
    }
    return box;
  }

  // Mermaid comes from the CDN, pinned with SRI, and only when the review has diagrams; the page does not wait for
  // it. Labels are written by the LLM from the content of the PR: Mermaid runs in strict mode with text labels, and
  // links are taken out of the finished SVG. A diagram that cannot be drawn shows its code.
  const loadMermaid = () => new Promise((resolve, reject) => {
    const s = el('script', { src: data.mermaid.url, integrity: data.mermaid.sri, crossorigin: 'anonymous', referrerpolicy: 'no-referrer' });
    s.onload = () => {
      window.mermaid.initialize({
        startOnLoad: false, securityLevel: 'strict', suppressErrorRendering: true, htmlLabels: false, theme: 'base',
        fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
        themeVariables: { primaryColor: '#FFFFFF', primaryBorderColor: '#87867F', primaryTextColor: '#141413', lineColor: '#87867F',
                          secondaryColor: '#F0EEE6', tertiaryColor: '#FAF9F5', fontSize: '14px' },
      });
      resolve(window.mermaid);
    };
    s.onerror = () => reject(new Error('Mermaid did not load from the CDN'));
    document.head.append(s);
  });

  // The page adds these classes to flowcharts and state diagrams; the LLM only puts `:::added` on a node.
  const CHANGE = { added: ['new', '#DCEBCB', '#788C5D'], changed: ['changed', '#FBE6B8', '#C8962A'], removed: ['removed', '#F8D3C7', '#B4342A'] };
  const CLASS_DEFS = Object.entries(CHANGE).map(([k, [, fill, stroke]]) =>
    `classDef ${k} fill:${fill},stroke:${stroke},color:#141413${k === 'removed' ? ',stroke-dasharray:5 3' : ''}`).join('\n');
  const takesClasses = (code) => /^\s*(flowchart|graph|stateDiagram)/.test(code.replace(/^\s*%%.*$/gm, ''));

  function enlarge(svg) {
    const [, , w, h] = (svg.getAttribute('viewBox') || '0 0 800 600').split(/\s+/).map(Number);
    const big = svg.cloneNode(true);
    // As large as the window allows, but never below the natural size: a very large diagram scrolls.
    const scale = Math.max(1, Math.min((window.innerWidth * 0.96 - 48) / w, (window.innerHeight * 0.94 - 72) / h));
    big.style.maxWidth = 'none';
    big.style.width = `${w * scale}px`;
    big.style.height = `${h * scale}px`;
    const box = el('dialog', { class: 'zoom', onclick: (e) => { if (e.target === box) box.close(); }, onclose: () => box.remove() },
      el('button', { class: 'x', title: 'Close', text: '✕', onclick: () => box.close() }), el('div', { class: 'zoomed' }, big));
    document.body.append(box);
    box.showModal();
  }

  // Drawn once; a redraw of the page reuses the same nodes.
  let figures = null;
  function diagrams() {
    const list = data.design.diagrams;
    if (figures || !list.length) return figures || [];
    const slots = list.map((d) => el('div', { class: 'drawing' }, el('span', { class: 'muted', text: 'Drawing the diagram…' })));
    figures = list.map((d, i) => {
      const used = takesClasses(d.code) ? Object.keys(CHANGE).filter((k) => new RegExp(`(:::|\\bclass\\s.*\\s)${k}\\b`).test(d.code)) : [];
      return el('figure', { class: 'diagram' }, d.title ? el('figcaption', { mdline: d.title }) : null, slots[i],
        used.length ? el('div', { class: 'legend muted' }, used.map((k) => el('span', {}, el('i', { class: k }), CHANGE[k][0]))) : null);
    });
    const failed = (slot, d, why) => slot.replaceChildren(
      el('div', { class: 'muted', text: `The diagram could not be drawn: ${why}. Its code:` }), el('pre', { class: 'code', text: d.code }));
    loadMermaid().then(async (mermaid) => {
      for (const [i, d] of list.entries()) {
        try {
          const { svg } = await mermaid.render(`diagram-${i}`, takesClasses(d.code) ? `${d.code}\n${CLASS_DEFS}` : d.code);
          const tpl = document.createElement('template');
          tpl.innerHTML = svg;
          const node = tpl.content.querySelector('svg');
          node.querySelectorAll('a').forEach((a) => a.replaceWith(...a.childNodes));
          slots[i].replaceChildren(el('button', { class: 'draw', title: 'Enlarge', 'aria-label': 'Enlarge the diagram', onclick: () => enlarge(node) }, node));
        } catch (e) {
          failed(slots[i], d, String((e && e.message) || e).split('\n')[0].replace(/[.:]\s*$/, ''));
        }
      }
    }).catch((e) => list.forEach((d, i) => failed(slots[i], d, e.message)));
    return figures;
  }

  function designBox() {
    const d = data.design;
    const box = el('section', { class: 'box', id: 'design' }, boxHead('Design'));
    if (!d) { box.append(el('p', { class: 'muted', text: 'No design description was written for this review.' })); return box; }
    if (d.text) box.append(el('div', { class: 'prose', md: d.text }));
    box.append(...diagrams());
    if (d.questions.length) {
      box.append(sub('Check yourself', [
        el('p', { class: 'muted', text: 'Answer in your head, then open the answer. Nothing here blocks the review.' }),
        d.questions.map((q) => el('details', { class: 'quiz' }, el('summary', { mdline: q.q }), el('div', { class: 'prose', md: q.a })))]));
    }
    return box;
  }

  // ---------- review record ----------

  const RECORD = [['read', 'Read line by line'], ['skimmed', 'Skimmed'], ['evidence', 'Accepted on evidence'], ['open', 'Not reviewed yet']];
  function record() {
    const paths = (level, done) => files.filter((f) => f.level === level && isDone(f) === done).map((f) => f.path);
    return { read: paths('read', true), skimmed: files.filter((f) => (f.level === 'skim' && isDone(f)) || isLooked(f)).map((f) => f.path),
             evidence: files.filter((f) => f.level === 'skip' && isDone(f) && !isLooked(f)).map((f) => f.path),
             open: files.filter((f) => !isDone(f)).map((f) => f.path) };
  }

  function recordBox() {
    const r = record();
    return el('section', { class: 'box', id: 'record' },
      el('div', { class: 'bhead' }, el('h2', { text: 'Review record' }),
        el('span', { class: `tag ${finished() ? 'positive' : ''}`, text: finished() ? 'review finished' : `${r.open.length} of ${count(files.length, 'file')} left` })),
      el('p', { class: 'muted', text: 'What you read and what you accepted without reading. It stays here and in the prompt; nothing of it goes to the pull request.' }),
      el('table', { class: 'map record' }, el('colgroup', {}, el('col', { class: 'label' }), el('col', {})),
        RECORD.map(([k, label]) => el('tr', {}, el('td', { text: `${label} (${r[k].length})` }),
          el('td', {}, r[k].length ? r[k].map((p) => el('div', {}, pathLine(p, false))) : '-')))));
  }

  // ---------- side list: files and comments ----------

  // What waits for me: an LLM finding without a decision and a comment of mine not yet copied into a prompt. An
  // accepted finding is a comment of mine. Handled: a rejected finding, an accepted one whose comment is gone, and
  // a sent comment. Comments on the whole review belong to no file.
  const pendingFindings = (f) => f.findings.filter((x) => !state.llm[x.id]);
  const handledFindings = (f) => f.findings.filter((x) => state.llm[x.id] && !state.comments.some((c) => c.llm_id === x.id));
  const waitingIn = (f) => pendingFindings(f).length + openCount(f);
  const handledIn = (f) => handledFindings(f).length + commentsFor(f.path).filter((c) => c.sent).length;
  const llmWaiting = () => files.reduce((n, f) => n + pendingFindings(f).length, 0);
  const mineWaiting = () => state.comments.filter((c) => !c.sent && (c.path === null || byPath[c.path])).length;

  // The state of the side list lives only in the page: the open tab, the group, the filter and the closed folders.
  const side = { tab: 'files', group: GROUPS.find(groupShown), filter: 'waiting', closed: new Set() };

  const SVG = 'http://www.w3.org/2000/svg';
  const icon = (cls, size, d, fill) => {
    const svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('viewBox', '0 0 16 16');
    svg.setAttribute('width', size);
    svg.setAttribute('height', size);
    svg.setAttribute('class', cls);
    const p = document.createElementNS(SVG, 'path');
    p.setAttribute('d', d);
    if (fill) p.setAttribute('fill', 'currentColor');
    else { p.setAttribute('fill', 'none'); p.setAttribute('stroke', 'currentColor'); p.setAttribute('stroke-width', '1.4'); p.setAttribute('stroke-linejoin', 'round'); }
    svg.append(p);
    return svg;
  };
  const BUBBLE = 'M2 3.5A1.5 1.5 0 0 1 3.5 2h9A1.5 1.5 0 0 1 14 3.5v6A1.5 1.5 0 0 1 12.5 11H8l-3 3v-3H3.5A1.5 1.5 0 0 1 2 9.5z';
  const FOLDER = 'M1.75 3h4l1.5 1.5h7a.75.75 0 0 1 .75.75v7.5a.75.75 0 0 1-.75.75H1.75a.75.75 0 0 1-.75-.75v-9A.75.75 0 0 1 1.75 3z';
  const bubble = (on, title) => el('span', { class: `bub ${on ? 'on' : ''}`, title }, icon('', 13, BUBBLE, false));
  // The comment icon of a file: clay while something waits, grey when everything is handled, none without anything.
  const fileBubble = (f) => {
    const w = waitingIn(f);
    if (w) return bubble(true, `${w} waiting for you`);
    return handledIn(f) ? bubble(false, 'all handled') : null;
  };
  const hasNotes = (f) => waitingIn(f) + handledIn(f) > 0;

  function fileRow(f, depth, name) {
    return el('li', { class: `tf ${isDone(f) ? 'viewed' : isChanged(f) ? 'changed' : ''}`, 'data-depth': depth },
      el('span', { class: 'mk muted', text: isDone(f) ? '✓' : isChanged(f) ? '●' : '·' }),
      el('a', { class: 'nm', href: `#${fileId(f.path)}`, title: f.path, text: name, onclick: () => showFile(f.path) }),
      fileBubble(f),
      el('span', { class: 'stat muted', text: `+${f.add}/−${f.del}` }));
  }

  // A directory tree of the files of one level: folders first, then files, by name; a folder whose only child is a
  // folder is joined with it into one path. A closed folder shows the clay icon when something waits inside.
  function tree(fs, key) {
    const root = { dirs: {}, files: {} };
    for (const f of fs) {
      const parts = f.path.split('/');
      let n = root;
      for (const d of parts.slice(0, -1)) n = n.dirs[d] = n.dirs[d] || { dirs: {}, files: {} };
      n.files[parts[parts.length - 1]] = f;
    }
    const anyWaiting = (n) => Object.values(n.files).some((f) => waitingIn(f) > 0) || Object.values(n.dirs).some(anyWaiting);
    const rows = [];
    const walk = (node, depth, prefix) => {
      for (const k of Object.keys(node.dirs).sort()) {
        let name = k;
        let child = node.dirs[k];
        while (!Object.keys(child.files).length && Object.keys(child.dirs).length === 1) {
          const k2 = Object.keys(child.dirs)[0];
          name += `/${k2}`;
          child = child.dirs[k2];
        }
        const id = `${key}:${prefix}${name}`;
        const closed = side.closed.has(id);
        rows.push(el('li', { class: 'td', 'data-depth': depth, title: name, onclick: () => {
          if (closed) side.closed.delete(id); else side.closed.add(id);
          refreshSide();
        } },
          el('span', { class: 'chev', text: closed ? '▸' : '▾' }), icon('fd', 14, FOLDER, true),
          el('span', { class: 'nm', text: name }),
          closed && anyWaiting(child) ? bubble(true, 'something inside waits for you') : null));
        if (!closed) walk(child, depth + 1, `${prefix}${name}/`);
      }
      for (const k of Object.keys(node.files).sort()) rows.push(fileRow(node.files[k], depth, k));
    };
    walk(root, 0, '');
    for (const r of rows) r.style.setProperty('--d', r.dataset.depth);
    return el('ul', { class: 'tree' }, rows);
  }

  function filesView() {
    const group = side.group;
    const all = filesIn(group);
    const left = all.filter((f) => !isDone(f)).length;
    const llm = llmWaiting();
    const mine = mineWaiting();
    const progress = [finished() ? 'Review finished' : `${left} of ${all.length} left in ${GROUP_NAME[group]}`,
      llm ? `LLM: ${llm} waiting` : null, mine ? `You: ${mine}` : null].filter(Boolean).join(' · ');
    return [
      el('div', { class: 'gtabs' }, GROUPS.filter(groupShown).map((g) => el('button', {
        class: `gt ${g === group ? 'on' : ''}`, title: GROUP_NAME[g], onclick: () => {
          side.group = g;
          refreshSide();
          const target = document.getElementById(`group-${g}`);
          if (target) target.scrollIntoView();
        } },
        GROUP_NAME[g].replace(/ code$/, ''), ' ', el('span', { class: 'n', text: String(filesIn(g).length) }),
        filesIn(g).some((f) => waitingIn(f) > 0) ? el('span', { class: 'gdot', title: 'something waits for you here' }) : null))),
      el('div', { class: 'progress muted', text: progress }),
      all.length ? null : el('div', { class: 'progress muted', text: GROUP_EMPTY[group] }),
      LEVELS.map((level) => {
        const fs = filesAt(group, level);
        if (!fs.length) return null;
        const head = el('h4', {}, el('a', { href: `#level-${group}-${level}`, text: `${LEVEL_NAME[level]} (${fs.length})` }));
        if (level !== 'skip') return [head, tree(fs, `${group}:${level}`)];
        const noted = fs.filter(hasNotes);
        return [head,
          el('div', { class: 'progress muted', text: `${fs.every(isDone) ? 'accepted' : 'collapsed on the page'}${noted.length ? '; with comments:' : ''}` }),
          noted.length ? tree(noted, `${group}:${level}`) : null];
      }),
    ];
  }

  // One row of the Comments tab; a click opens the file and scrolls to the line (to the file for the old side).
  function noteRow(path, tag, tagClass, line, side_, text, handled) {
    const where = line === null || line === undefined ? (path === null ? '' : 'file') : `L${line}${side_ === 'old' ? ' (old)' : ''}`;
    const target = path === null ? 'general' : line !== null && line !== undefined && side_ !== 'old' ? lineId(path, line) : fileId(path);
    return el('a', { class: `pc ${handled ? 'done' : ''}`, href: `#${target}`, title: text, onclick: () => { if (path !== null) showFile(path); } },
      el('span', { class: `tag mini ${tagClass}`, text: tag }), el('span', { class: 'ln', text: where }), el('span', { class: 'tx', mdline: text }));
  }

  function commentsView() {
    const all = side.filter === 'all';
    const mineRow = (c) => noteRow(c.path, 'you', 'me', c.line, c.side, c.text, c.sent);
    const general = state.comments.filter((c) => c.path === null && (all || !c.sent));
    const blocks = [];
    if (general.length) blocks.push(el('div', { class: 'pf', text: 'Whole review' }), general.map(mineRow));
    for (const f of files) {
      const items = [
        ...pendingFindings(f).map((x) => ({ x, handled: false })),
        ...(all ? handledFindings(f).map((x) => ({ x, handled: true })) : []),
        ...commentsFor(f.path).filter((c) => all || !c.sent).map((c) => ({ c, handled: c.sent })),
      ].sort((a, b) => ((a.x || a.c).line ?? -1) - ((b.x || b.c).line ?? -1));
      if (!items.length) continue;
      blocks.push(el('div', { class: 'pf', title: f.path }, el('bdi', { text: f.path })),
        items.map(({ x, c, handled }) => (c ? mineRow(c)
          : noteRow(f.path, x.kind, x.kind, x.line, x.side, x.text, handled))));
    }
    return [
      el('div', { class: 'seg' }, [['waiting', 'Waiting'], ['all', 'All']].map(([k, text]) => el('button', {
        class: side.filter === k ? 'on' : '', text, onclick: () => { side.filter = k; refreshSide(); } }))),
      blocks.length ? blocks : el('div', { class: 'progress muted', text: all ? 'No LLM findings and no comments.' : 'Nothing waits for you.' }),
    ];
  }

  function sideList() {
    const jump = (items) => el('ul', { class: 'jump' }, items.map(([id, text]) => el('li', {}, el('a', { href: `#${id}`, text }))));
    const waiting = llmWaiting() + mineWaiting();
    const tab = (k, ...kids) => el('button', { class: `tab ${side.tab === k ? 'on' : ''}`, onclick: () => { side.tab = k; refreshSide(); } }, kids);
    return el('nav', { class: 'side' },
      el('div', { class: 'tabs' }, tab('files', `Files (${files.length})`),
        tab('comments', 'Comments', waiting ? el('b', { text: String(waiting), title: 'waiting for you' }) : null)),
      jump([['intent', 'Intent'], ['evidence', 'Evidence'], ['design', 'Design']]),
      side.tab === 'files' ? filesView() : commentsView(),
      jump([['record', 'Review record'], ['prompt', 'Prompt']]));
  }

  // Redraws the side list and keeps its scroll position.
  function refreshSide() {
    const old = app.querySelector('nav.side');
    const top = old ? old.scrollTop : 0;
    const nav = sideList();
    if (old) old.replaceWith(nav);
    nav.scrollTop = top;
  }

  // ---------- prompt ----------

  function promptText(list) {
    const head = `Mode: pr. Post these as a pending review in English (${data.meta.url || ''}).`;
    const r = record();
    const short = (paths) => (paths.length > 25 ? `${paths.slice(0, 25).join(', ')} and ${paths.length - 25} more` : paths.join(', ') || 'none');
    const lines = [`/risk-review:review apply ${data.dir}`, `Review ${STORE.replace(/^risk-review:/, '')}, version ${data.version}. ${head}`, '',
      'Review record (for me, never for the pull request):',
      ...RECORD.map(([k, label]) => `- ${label.toLowerCase()} (${r[k].length}): ${short(r[k])}`), ''];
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

  // The clipboard API first; where the browser refuses it, a text field outside the view and the old copy command.
  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch (e) { /* falls through */ }
    const ta = el('textarea', { class: 'offscreen' });
    ta.value = text;
    document.body.append(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    ta.remove();
    return ok;
  }

  const clock = (iso) => {
    const d = new Date(iso);
    const pad = (n) => String(n).padStart(2, '0');
    const time = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
    return d.toDateString() === new Date().toDateString() ? time : `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${time}`;
  };

  let copiedUntil = 0; // the button says "Copied" until then
  let copyFailed = false;

  // With new comments the button copies them and marks them sent; with none it copies the last prompt again.
  function promptBox() {
    const open = state.comments.filter((c) => !c.sent);
    const sent = state.comments.filter((c) => c.sent).length;
    const last = state.last;
    const copy = el('button', { class: 'btn primary', disabled: !open.length && !last,
      text: Date.now() < copiedUntil ? 'Copied' : !open.length && last ? 'Copy again' : 'Copy prompt', onclick: async () => {
        const text = open.length ? promptText(open) : last.text;
        copyFailed = !(await copyText(text));
        if (copyFailed) { refreshPrompt(); return; }
        const at = new Date().toISOString();
        for (const c of open) { c.sent = true; c.sent_at = at; }
        state.last = { text, at, count: open.length || last.count };
        save();
        copiedUntil = Date.now() + 2000;
        setTimeout(refreshPrompt, 2050);
        refreshAll();
      } });
    const status = !open.length && !last
      ? 'No comments yet: click a line number, "Comment on file", or write a comment on the whole review above.'
      : [open.length ? count(open.length, 'new comment') : 'no new comments',
         last ? `last copied ${clock(last.at)} (${count(last.count, 'comment')})` : null].filter(Boolean).join(' · ');
    return el('section', { class: 'promptbox', id: 'prompt' },
      el('h2', { text: 'Prompt' }),
      el('p', { class: 'muted', text: 'Paste it into the session: the comments become a pending review in English. '
        + 'Copying marks the comments sent; with no new comments the button copies the last prompt again.' }),
      el('div', { class: 'row' }, copy,
        el('span', { class: 'muted', text: status }),
        copyFailed ? el('span', { class: 'tag bug', text: 'not copied: the browser blocked the clipboard' }) : null,
        sent ? el('button', { class: 'btn', text: `Clear sent (${sent})`, onclick: () => {
          state.comments = state.comments.filter((c) => !c.sent);
          delete state.last;
          save(); refreshAll();
        } }) : null));
  }

  function generalBox() {
    const box = el('section', { class: 'general', id: 'general' }, el('h2', { text: 'Whole review' }));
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
        el('span', { class: 'tag accent', text: 'pull request' }),
        el('span', { text: m.repo }),
        url ? el('a', { href: url, target: '_blank', rel: 'noopener', text: `#${m.number}` }) : el('span', { text: `#${m.number}` }),
        el('span', { text: `version ${data.version} of ${data.versions.length} · ${data.at.replace('T', ' ').slice(0, 16)}` }),
        hljs ? null : el('span', { class: 'nosyntax', text: 'no syntax colours: highlight.js did not load from the CDN' })),
      el('h1', { mdline: m.title || STORE }),
      data.summary ? el('div', { class: 'summary', md: data.summary }) : null,
      data.rules && data.rules.error ? el('p', { class: 'warn', text: `Rules file: ${data.rules.error}.` }) : null,
      el('div', { class: 'tools' },
        el('button', { class: 'btn', text: state.view === 'unified' ? 'Side by side' : 'Unified', onclick: () => {
          state.view = state.view === 'unified' ? 'split' : 'unified'; save(); refreshAll();
        } }),
        el('button', { class: 'btn', text: 'Expand all', onclick: () => {
          document.querySelectorAll('.file').forEach((n) => n.classList.remove('collapsed'));
          document.querySelectorAll('details.mech').forEach((n) => { n.open = true; });
        } }),
        el('a', { class: 'btn', href: '#prompt', text: 'Go to prompt' })));
  }

  let app;
  function refresh(f) {
    if (f) {
      renderFile(f);
      const head = app.querySelector(`#level-${f.group}-${f.level} > .lhead`);
      if (head) head.replaceWith(levelHead(f.group, f.level));
      const foot = app.querySelector(`#level-${f.group}-${f.level} > .lfoot`);
      if (foot) foot.replaceWith(levelFoot(f.group, f.level));
    }
    refreshSide();
    app.querySelector('#record').replaceWith(recordBox());
    app.querySelector('#prompt').replaceWith(promptBox());
  }
  function refreshPrompt() {
    const box = app.querySelector('#prompt');
    if (box) box.replaceWith(promptBox());
  }
  function refreshAll() {
    const y = window.scrollY;
    const old = app.querySelector('nav.side');
    const top = old ? old.scrollTop : 0;
    app.replaceChildren(sideList(), el('div', { class: 'main' }, header(), intentBox(), evidenceBox(), designBox(),
      GROUPS.map(groupSection), generalBox(), recordBox(), promptBox()));
    app.querySelector('nav.side').scrollTop = top;
    window.scrollTo(0, y);
  }

  // Comments of files no longer in the review stay in the prompt; sent ones are only kept for "Clear sent".
  customElements.define('review-app', class extends HTMLElement {
    connectedCallback() { app = this; refreshAll(); }
  });
})();
