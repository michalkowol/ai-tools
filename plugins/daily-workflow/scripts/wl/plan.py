"""Renders plans/YYYY-MM-DD[-home].json into a fixed HTML page.

Every value is escaped and only http(s) links are kept: the plan holds text
gathered from email, Slack and transcripts, which is data, never markup.

The page is light DOM custom elements with the content inside (readable without JS):
<plan-page file> holds the header and <main>, every section is a <plan-section name>, every item a
<plan-item key label [url] [pr] [progress] [waiting-for] [done]>. An item is a title line (the title with its links,
and the estimate as a bare number on the right) and one line of text under it: the labels as plain words (`deep`,
the state of a PR, of the Deep Work block and of a Notion change), the reason and the source. The 🍅 stands once, at
the sum in the heading of Today's tasks. `assets/plan.js` adds the checkboxes, the section counters, the notes for AI
and the "Copy prompt" bar. The key is section + URL, or the text when there is no URL, so ticks and notes kept in
localStorage survive a re-render. `pr` is the item's own URL when it is a pull request: the page ticks every item with
the same `pr` together (a review card in Today's tasks and the same PR in Code review), and puts ticked items at the
end of their list, hidden behind "Show done". Resolved and Notion changes are information, not tasks: a plain
<ul class="plain"> without items, so nothing in them can be ticked or noted. The page also has a board view (List /
Board switch): the plan lists on the left, In progress and Waiting in the middle, Done on the right; `progress`
(`in_progress` or `waiting`, with `waiting_for`) is the item's place in the middle column.

An item that names several PRs carries them in `links` (label, url, optional note): every one is a separate link
right after the title. A group of bot PRs in Code review is such an item with `repo` and a title but no number and no
URL of its own, so its heading is plain text. An agenda point and a point of the daily lists is a string, or an
object with `text` and `links`; both forms have the same key.

`apply_lines` writes what was pasted back from the page into the JSON: `done: true` on object items (the key in
`done_items` for plain-text items), the notes for AI in `ai_notes` and the order of the lists the user rearranged by
drag and drop (`manual_order` names them), and `progress` / `waiting_for` of the cards moved to In progress or
Waiting on the board (a done item loses them); `set_results` stores what became of each note. The page shows the stored
notes with their results under their items."""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
from pathlib import Path
from typing import Any

from . import core

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
# The shared look of every page (the Inbox, the day plan, the 3-day plan); every page style file imports it.
BASE_STYLE = "base.css"
ASSETS = (BASE_STYLE, "plan.css", "plan.js")
PAGE_FORMAT = "9"
POMODORO_MINUTES = 30
# Key of the note for the whole plan (item keys always contain "|").
GENERAL_KEY = "plan"
GENERAL_LABEL = "Whole plan"
# Where a card stands in the middle column of the board view.
PROGRESS = ("in_progress", "waiting")
# Lists the user may reorder on the page (task lists; meetings stay in time order).
SORTABLE = ("priorities", "outside_limit", "code_review", "my_prs", "needs_attention", "tomorrow_prep", "follow_ups")

# The state of my pull request as words, and its tone: red when the next step is mine.
PR_STATES = {"waiting-review": ("waiting for review", "strong"), "changes-requested": ("changes requested", "over"),
             "ci-failing": ("CI failing", "over"), "approved": ("approved", "strong"),
             "pending-ci": ("CI pending", "strong")}


def e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def safe_url(url: Any) -> str | None:
    if isinstance(url, str) and url.startswith(("https://", "http://")):
        return url
    return None


def link(text: Any, url: Any) -> str:
    href = safe_url(url)
    return f'<a href="{e(href)}">{e(text)}</a>' if href else e(text)


def source(src: Any) -> str:
    """Where an item comes from: a link named after the source, or its name."""
    if not src:
        return ""
    if isinstance(src, str):
        return e(src)
    return link(src.get("label") or "source", src.get("url"))


def tone(text: Any, cls: str = "strong") -> str:
    """A label as a plain word in a text tone of base.css (`strong`, `over`)."""
    return f'<span class="{cls}">{e(text)}</span>' if text else ""


def estimate(value: Any) -> float:
    """The number of 🍅 in a Notion Estimate ("0.5 x 🍅"); 0 for None and for a card without one."""
    m = re.match(r"\s*(\d+(?:\.\d+)?)", str(value or ""))
    return float(m.group(1)) if m else 0.0


def deep_block() -> float:
    """One Deep Work block in 🍅 (`[deep_work].target_minutes`): what a deep focus task without an estimate counts as."""
    return float((core.config().get("deep_work") or {}).get("target_minutes") or 120) / POMODORO_MINUTES


def day_label(day: Any) -> str:
    """"Mon 23 Nov" for 2026-11-23; the value itself when it is not a date."""
    try:
        d = dt.date.fromisoformat(str(day or "")[:10])
    except ValueError:
        return str(day or "")
    return f"{d:%a} {d.day} {d:%b}"


def body(title: str, meta: list[str], est: str = "") -> str:
    """The content of an item: the title line, with the estimate on its right, and one line of text under it. `title`
    and the parts of `meta` are markup that is already escaped."""
    text = " · ".join(m for m in meta if m)
    number = f'<span class="e">{e(est)}</span>' if est else ""
    line = f'<div class="m"><span class="txt">{text}</span></div>' if text else ""
    return f'<div class="ct"><span class="t">{title}</span>{number}</div>{line}'


def links(r: Any) -> str:
    """The links an item names (`links`: label, url, optional note), each a separate link, right after the title."""
    rows = r.get("links") if isinstance(r, dict) else None
    out = []
    for x in rows if isinstance(rows, list) else []:
        if not isinstance(x, dict) or not (x.get("label") or safe_url(x.get("url"))):
            continue
        remark = f' <span class="note">({e(x.get("note"))})</span>' if x.get("note") else ""
        out.append(f'{link(x.get("label") or x.get("url"), x.get("url"))}{remark}')
    return f'<span class="links">: {" · ".join(out)}</span>' if out else ""


def bullet(v: Any) -> str:
    """A point of a plain list: a string, or an object with `text` and `links`."""
    return body(f"{e(v.get('text'))}{links(v)}" if isinstance(v, dict) else e(v), [])


def item_url(r: dict[str, Any]) -> str:
    src = r.get("source") if isinstance(r.get("source"), dict) else {}
    return safe_url(r.get("url")) or safe_url(src.get("url")) or safe_url(r.get("event_url")) or ""


def pr_url(r: dict[str, Any]) -> str:
    """The item's own URL when it is a GitHub pull request: items with the same one are ticked together."""
    url = safe_url(r.get("url")) or ""
    return url if re.match(r"https://github\.com/[^/]+/[^/]+/pull/\d+", url) else ""


def notion_url(r: dict[str, Any]) -> str:
    """The Notion card behind the item: its own URL, or the source of a review card whose URL is the PR."""
    src = r.get("source") if isinstance(r.get("source"), dict) else {}
    for url in (safe_url(r.get("url")), safe_url(src.get("url"))):
        if url and re.match(r"https://([\w-]+\.)?notion\.(so|site|com)/", url):
            return url
    return ""


def item_label(r: Any) -> str:
    if not isinstance(r, dict):
        return str(r)
    if r.get("repo") and r.get("number"):
        return f"{r['repo']}#{r['number']} {r.get('title') or ''}".strip()
    if r.get("repo"):  # a group of PRs has no number of its own
        return f"{r['repo']} {r.get('title') or ''}".strip()
    if r.get("start") and r.get("title"):
        return f"{r['start']} {r['title']}"
    return str(r.get("title") or r.get("card") or r.get("task") or r.get("text") or "")


def item_key(section: str, r: Any) -> str:
    if not isinstance(r, dict):
        return f"{section}|{r}"
    return f"{section}|{item_url(r) or item_label(r)}"


class Checks:
    """Builds the <plan-item> markup; knows which keys the JSON marks as done and which notes for AI it stores."""

    def __init__(self, plan: dict[str, Any]):
        self.done_items = set(plan.get("done_items") or [])
        self.notes: dict[str, list[dict[str, Any]]] = {}
        for n in plan.get("ai_notes") or []:
            if isinstance(n, dict) and n.get("text"):
                self.notes.setdefault(str(n.get("key") or GENERAL_KEY), []).append(n)
        self.shown: set[str] = set()

    def requests(self, key: str, with_label: bool = False) -> str:
        """The notes for AI stored for one key, each with its result."""
        rows = self.notes.get(key) or []
        if not rows:
            return ""
        self.shown.add(key)
        out = []
        for n in rows:
            result = str(n.get("result") or "")
            label = f' ({e(n.get("label"))})' if with_label and n.get("label") else ""
            became = tone(result, "strong" if result.startswith("applied") else "over") or "not carried out yet"
            out.append(f'<div class="req" data-text="{e(n.get("text"))}">Sent{label}: {e(n.get("text"))} · {became}</div>')
        return f'<div class="reqs" data-key="{e(key)}">' + "".join(out) + "</div>"

    def attrs(self, section: str, r: Any) -> str:
        key = item_key(section, r)
        done = (r.get("done") if isinstance(r, dict) else False) or key in self.done_items
        url = item_url(r) if isinstance(r, dict) else ""
        out = f' key="{e(key)}" label="{e(item_label(r))}"'
        if url:
            out += f' url="{e(url)}"'
        pr = pr_url(r) if isinstance(r, dict) else ""
        if pr:
            out += f' pr="{e(pr)}"'
        progress = r.get("progress") if isinstance(r, dict) and not done else ""
        if progress in PROGRESS:
            out += f' progress="{e(progress)}"'
            if progress == "waiting" and r.get("waiting_for"):
                out += f' waiting-for="{e(r.get("waiting_for"))}"'
        return out + (" done" if done else "")

    def item(self, section: str, r: Any, content: str, sub: str = "") -> str:
        reqs = self.requests(item_key(section, r))
        return f'<plan-item{self.attrs(section, r)}><div class="cbody">{content}</div>{reqs}{sub}</plan-item>'

    def items(self, section: str, rows: list[dict[str, Any]], render, after=None) -> str:
        rows = [r for r in rows or [] if r]
        if not rows:
            return ""
        out = []
        for r in rows:
            sub = after(r) if after else ""
            out.append(self.item(section, r, render(r), f'<div class="sub">{sub}</div>' if sub else ""))
        return '<div class="items">' + "".join(out) + "</div>"

    def bullets(self, section: str, values: list[Any]) -> str:
        values = [v for v in values or [] if v]
        if not values:
            return ""
        return '<div class="items">' + "".join(self.item(section, v, bullet(v)) for v in values) + "</div>"


def info(rows: list[dict[str, Any]], render) -> str:
    """A plain bulleted list for information: no checkbox, no counter and no note for AI."""
    rows = [r for r in rows or [] if r]
    return '<ul class="plain">' + "".join(f"<li>{render(r)}</li>" for r in rows) + "</ul>" if rows else ""


def section(name: str, title: str, content: str, extra: str = "") -> str:
    """A section with its heading; `extra` is markup that stands in the heading after the title."""
    attrs = f' name="{e(name)}"' + (" sortable" if name in SORTABLE else "")
    return f"<plan-section{attrs}><h2>{e(title)}{extra}</h2>{content}</plan-section>" if content else ""


def title_of(r: dict[str, Any]) -> str:
    """The title of an item, a link when the item has a URL, with the links it names."""
    return f'{link(r.get("title"), r.get("url")) if r.get("url") else e(r.get("title"))}{links(r)}'


def titled(r: dict[str, Any]) -> str:
    return body(title_of(r), [e(r.get("text")), e(r.get("note")), source(r.get("source"))])


def render(plan: dict[str, Any], file_label: str = "") -> str:
    mode = plan.get("mode") or "work"
    stage = plan.get("stage") or "morning"
    checks = Checks(plan)
    items, bullets = checks.items, checks.bullets
    out: list[str] = []

    about = ", ".join(
        x for x in (day_label(plan.get("date")), f"{mode} plan", "after the daily" if stage == "post-daily" else None,
                    f"{plan.get('day_class')} day" if plan.get("day_class") else None) if x
    )
    acts = "".join(
        f'<p class="act"><b>{e(a.get("range"))}</b>{e(a.get("note"))}</p>'
        for a in (plan.get("timeline") or [])[:3]
    )
    out.append(
        f'<header class="rail"><h1>{e(plan.get("headline") or "Plan for the day")}</h1>'
        f'<p class="info">{e(about)}</p>'
        + (f'<div class="acts">{acts}</div>' if acts else "")
        + "</header><main>"
    )

    dw = plan.get("deep_work") or {}
    if dw:
        status = dw.get("status") or "none"
        when = f"{dw.get('start')}–{dw.get('end')}" if dw.get("start") else ""
        label = {"scheduled": "scheduled in the calendar", "proposed": "proposed, created after the daily",
                 "none": "no window today"}.get(status, status)
        content = body(
            f'{e(dw.get("task"))}{links(dw)}{f" {e(when)}" if when else ""}',
            [tone(label), e(dw.get("note")),
             link("calendar event", dw.get("event_url")) if safe_url(dw.get("event_url")) else ""],
        )
        out.append(section("deep_work", "Deep Work", f'<div class="items">{checks.item("deep_work", dw, content)}</div>'))

    # The estimate of a task as a number of 🍅; a deep focus task without one counts as one Deep Work block.
    block = deep_block()

    def pomodoros(r: dict[str, Any]) -> tuple[float, bool]:
        est = estimate(r.get("estimate"))
        return (est, False) if est or r.get("kind") != "deep" else (block, True)

    def priority(r: dict[str, Any]) -> str:
        est, assumed = pomodoros(r)
        return body(
            title_of(r),
            [tone("deep") if r.get("kind") == "deep" else "", e(r.get("text")), e(r.get("why")), source(r.get("source"))],
            f"{'~' if assumed else ''}{est:g}" if est else "",
        )

    total = sum(pomodoros(r)[0] for r in plan.get("priorities") or [] if isinstance(r, dict))
    out.append(section("priorities", "Today's tasks", items("priorities", plan.get("priorities"), priority),
                       f'<span class="sum">{total:g} 🍅</span>' if total else ""))
    out.append(section("outside_limit", "Outside the limit", items("outside_limit", plan.get("outside_limit"), titled)))

    def review(r: dict[str, Any]) -> str:
        ref = f"{r.get('repo', '')}#{r.get('number')}" if r.get("number") else str(r.get("repo") or "")
        head = link(f"{ref} {r.get('title', '')}".strip(), r.get("url"))
        return body(f"{head}{links(r)}", [e(r.get("author")), e(f"waiting {r['waiting']}") if r.get("waiting") else "",
                                          e(r.get("reason"))])

    def my_pr(r: dict[str, Any]) -> str:
        state = str(r.get("state") or "")
        return body(f'{link(r.get("title"), r.get("url"))}{links(r)}',
                    [tone(*PR_STATES.get(state, (state.replace("-", " "), "strong"))), e(r.get("note"))])

    out.append(section("code_review", "Code review order", items("code_review", plan.get("code_review"), review)))
    out.append(section("my_prs", "My pull requests", items("my_prs", plan.get("my_prs"), my_pr)))
    out.append(section("needs_attention", "Needs attention", items("needs_attention", plan.get("needs_attention"), titled)))

    def meeting(r: dict[str, Any]) -> str:
        return body(f'{e(r.get("start"))}–{e(r.get("end"))} {e(r.get("title"))}{links(r)}', [e(r.get("note"))])

    out.append(section("meetings", "Meetings", items(
        "meetings", plan.get("meetings"), meeting,
        after=lambda r: bullets(f"agenda|{item_label(r)}", r.get("agenda")),
    )))

    daily = plan.get("daily_update") or {}
    daily_body = "".join(
        f"<h3>{e(label)}</h3>{bullets(f'daily_update.{key}', daily.get(key))}"
        for label, key in (("Yesterday", "yesterday"), ("Today", "today"), ("Blockers", "blockers"))
        if daily.get(key)
    )
    out.append(section("daily_update", "For the daily", daily_body))

    post = plan.get("post_daily") or {}
    post_body = "".join(
        f"<h3>{e(label)}</h3>{bullets(f'post_daily.{key}', post.get(key))}"
        for label, key in POST_DAILY
        if post.get(key)
    )
    out.append(section("post_daily", "After the daily", post_body))
    out.append(section("tomorrow_prep", "Prep for tomorrow", items("tomorrow_prep", plan.get("tomorrow_prep"), titled)))
    out.append(section("follow_ups", "Follow-ups", items("follow_ups", plan.get("follow_ups"), titled)))
    out.append(section("resolved", "Resolved", info(plan.get("resolved"), titled)))
    out.append(section("notion_changes", "Notion changes", info(
        plan.get("notion_changes"),
        lambda r: body(f'{link(r.get("card"), r.get("url"))}{links(r)}', [tone(r.get("status")), e(r.get("change"))]),
    )))
    # The note for the whole plan, and stored notes whose item is no longer in the plan.
    general = checks.requests(GENERAL_KEY)
    orphans = "".join(checks.requests(k, with_label=True) for k in list(checks.notes) if k not in checks.shown)
    out.append(
        '<plan-section name="ai_notes" class="general"><h2>Notes for AI</h2>'
        f"{general}{orphans}</plan-section>"
    )
    missing = plan.get("missing_sources") or []
    if missing:
        out.append(
            '<p class="info">Missing sources: '
            + "; ".join(f"{e(m.get('source'))} ({e(m.get('reason'))})" for m in missing)
            + "</p>"
        )
    out.append(f'<p class="info">Generated {e(plan.get("generated_at"))}</p></main>')
    out.insert(0, f'<plan-page file="{e(file_label)}">')
    out.append("</plan-page>")

    title = f"{plan.get('date', '')} {mode} plan"
    return (
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"UTF-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">"
        f"<meta name=\"daily-workflow-plan\" content=\"{PAGE_FORMAT}\">"
        f"<title>{e(title)}</title>"
        "<link rel=\"stylesheet\" href=\"assets/plan.css\">"
        "<script defer src=\"assets/plan.js\"></script></head>"
        "<body>"
        + "".join(out)
        + "</body></html>\n"
    )


POST_DAILY = (
    ("Plan changes", "plan_changes"), ("Team blockers", "team_blockers"),
    ("Who needs help", "needs_help"), ("Agreed", "agreed"), ("Decisions", "decisions"),
)
# Lists whose items can be ticked and noted; Resolved and Notion changes are information and are not here.
LIST_SECTIONS = ("priorities", "outside_limit", "code_review", "my_prs", "needs_attention", "meetings",
                 "tomorrow_prep", "follow_ups")


def all_items(plan: dict[str, Any]):
    """Every checkable item as (key, item); the same keys the page uses."""
    dw = plan.get("deep_work")
    if isinstance(dw, dict) and dw:
        yield item_key("deep_work", dw), dw
    for name in LIST_SECTIONS:
        for r in plan.get(name) or []:
            if not r:
                continue
            yield item_key(name, r), r
            if name == "meetings" and isinstance(r, dict):
                for a in r.get("agenda") or []:
                    if a:
                        yield item_key(f"agenda|{item_label(r)}", a), a
    for group, keys in (("daily_update", ("yesterday", "today", "blockers")),
                        ("post_daily", tuple(k for _, k in POST_DAILY))):
        for key in keys:
            for v in (plan.get(group) or {}).get(key) or []:
                if v:
                    yield item_key(f"{group}.{key}", v), v


def mark_done(plan: dict[str, Any], keys: list[str]) -> dict[str, Any]:
    """Marks the ticked items done in the plan. Returns the matched items (with their URL, so the caller can update
    Notion cards) and the unknown keys."""
    wanted = list(dict.fromkeys(keys))
    found: dict[str, dict[str, Any]] = {}
    done_items = list(plan.get("done_items") or [])
    for key, r in all_items(plan):
        if key not in wanted or key in found:
            continue
        if isinstance(r, dict):
            r["done"] = True
            r.pop("progress", None)
            r.pop("waiting_for", None)
        elif key not in done_items:
            done_items.append(key)
        found[key] = {"key": key, "label": item_label(r), "url": item_url(r) if isinstance(r, dict) else "",
                      "notion_url": notion_url(r) if isinstance(r, dict) else ""}
    if done_items:
        plan["done_items"] = done_items
    return {"done": [found[k] for k in wanted if k in found], "unknown": [k for k in wanted if k not in found]}


def reorder(plan: dict[str, Any], section: str, keys: list[str]) -> bool:
    """Puts the items of one sortable list into the order of `keys`; items that are not listed keep their order
    after them. False when the section is not a sortable list of the plan."""
    rows = plan.get(section)
    if section not in SORTABLE or not isinstance(rows, list):
        return False
    rank: dict[str, int] = {}
    for i, key in enumerate(keys):
        rank.setdefault(key, i)
    listed = [r for r in rows if r and item_key(section, r) in rank]
    rest = [r for r in rows if not (r and item_key(section, r) in rank)]
    plan[section] = sorted(listed, key=lambda r: rank[item_key(section, r)]) + rest
    return True


def set_progress(plan: dict[str, Any], lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Moves object items into In progress or Waiting (`progress`, with `waiting_for` for Waiting) or back into their
    list (`progress: ""`). Done items and plain-text items are skipped."""
    wanted = {str(line["key"]): line for line in lines if "progress" in line and line.get("done") is not True}
    out = []
    for key, r in all_items(plan):
        line = wanted.pop(key, None)
        if line is None or not isinstance(r, dict) or r.get("done"):
            continue
        progress = str(line.get("progress") or "")
        if progress in PROGRESS:
            r["progress"] = progress
        else:
            progress = ""
            r.pop("progress", None)
        waiting_for = str(line.get("waiting_for") or "").strip() if progress == "waiting" else ""
        if waiting_for:
            r["waiting_for"] = waiting_for
        else:
            r.pop("waiting_for", None)
        out.append({"key": key, "label": item_label(r), "progress": progress, "waiting_for": waiting_for})
    return out


def apply_lines(plan: dict[str, Any], lines: list[dict[str, Any]], at: str = "") -> dict[str, Any]:
    """Applies the lines pasted from the plan page. Item lines (`key`): `done: true` marks the item done, `progress`
    moves it into In progress or Waiting on the board (or back), `note` is stored in `ai_notes` with an empty result. Order lines (`order`, `keys`): the list gets the order the user
    arranged and is named in `manual_order`. Returns the done items, the notes still to carry out (with the item
    URL and whether the item is still in the plan), the reordered lists, the moved cards and the unknown keys of the
    ticks."""
    reordered = []
    for line in lines:
        section = str(line.get("order") or "")
        keys = line.get("keys")
        if section and isinstance(keys, list) and reorder(plan, section, [str(k) for k in keys]):
            reordered.append(section)
    if reordered:
        plan["manual_order"] = list(dict.fromkeys(list(plan.get("manual_order") or []) + reordered))
    lines = [line for line in lines if line.get("key")]
    result = mark_done(plan, [str(line["key"]) for line in lines if line.get("done") is True])
    result["reordered"] = list(dict.fromkeys(reordered))
    result["progress"] = set_progress(plan, lines)
    items: dict[str, Any] = {}
    for key, r in all_items(plan):
        items.setdefault(key, r)
    notes = [n for n in plan.get("ai_notes") or [] if isinstance(n, dict)]
    next_id = max([int(n.get("id") or 0) for n in notes] + [0]) + 1
    todo = []
    for line in lines:
        text = str(line.get("note") or "").strip()
        if not text:
            continue
        key = str(line["key"])
        item = items.get(key)
        entry = next((n for n in notes if n.get("key") == key and n.get("text") == text), None)
        if entry is None:
            label = GENERAL_LABEL if key == GENERAL_KEY else item_label(item) if item is not None else str(line.get("label") or "")
            entry = {"id": next_id, "key": key, "label": label, "text": text, "result": "", "at": at}
            notes.append(entry)
            next_id += 1
        elif entry.get("result"):
            continue  # the same note was already carried out
        todo.append({
            "id": entry["id"], "key": key, "label": entry.get("label") or "", "text": text,
            "url": item_url(item) if isinstance(item, dict) else "",
            "known": key == GENERAL_KEY or item is not None,
        })
    if notes:
        plan["ai_notes"] = notes
    result["notes"] = todo
    return result


def set_results(plan: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    """Stores what became of the notes for AI: {"id": 1, "result": "applied: …"} per note."""
    by_id = {n.get("id"): n for n in plan.get("ai_notes") or [] if isinstance(n, dict)}
    updated, unknown = [], []
    for r in results:
        note = by_id.get(r.get("id"))
        if note is None:
            unknown.append(r.get("id"))
            continue
        note["result"] = str(r.get("result") or "")
        updated.append(note["id"])
    return {"updated": updated, "unknown": unknown}


def copy_assets(names: tuple[str, ...], target: Path) -> None:
    """Pages link their assets relatively; overwrite them on every render so every page gets the current version."""
    target.mkdir(parents=True, exist_ok=True)
    for name in names:
        tmp = target / f".{name}.tmp"
        shutil.copyfile(ASSETS_DIR / name, tmp)
        tmp.replace(target / name)


def _write_page(json_path: Path, file_label: str) -> Path:
    plan = json.loads(json_path.read_text(encoding="utf-8"))
    html_path = json_path.with_suffix(".html")
    tmp = html_path.with_name(f".{html_path.name}.tmp")
    tmp.write_text(render(plan, file_label), encoding="utf-8")
    tmp.replace(html_path)
    return html_path


def render_file(json_path: Path, file_label: str = "") -> Path:
    """Renders the plan, then every other plan in the folder: the assets are shared, so old pages need the
    current markup too."""
    copy_assets(ASSETS, json_path.parent / "assets")
    html_path = _write_page(json_path, file_label or f"plans/{json_path.name}")
    for other in sorted(json_path.parent.glob("*.json")):
        if other.resolve() == json_path.resolve():
            continue
        try:
            _write_page(other, f"plans/{other.name}")
        except (OSError, ValueError, TypeError, AttributeError) as err:
            core.log(f"[plan] cannot re-render {other.name}: {err!r}")
    return html_path
