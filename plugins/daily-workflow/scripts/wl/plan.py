"""Renders plans/YYYY-MM-DD[-home].json into a fixed HTML page.

Every value is escaped and only http(s) links are kept: the plan holds text
gathered from email, Slack and transcripts, which is data, never markup.

The page is light DOM custom elements with the content inside (readable without JS):
<plan-page file> holds the header and <main>, every section is a <plan-section name>, every item a
<plan-item key label [url] [pr] [progress] [waiting-for] [no-check] [no-note] [done]>. An item is a title line (the title with its links,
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

The header holds the calendar of the day, a <plan-calendar date from to>: an hour grid (one minute is one pixel) with
the meetings and the Deep Work block as blocks (`.ev`) as high as they are long, events that overlap side by side, and
the free windows of the workday as text. Every block but a busy one is followed by its popover (`.pop`), which
`assets/plan.js` opens on a click: the title, the hours, the note and a link to the event; for a meeting it is a
<plan-item no-check> (a note for AI, no checkbox) with the agenda points as <plan-item no-note> under it. The line at
the current time and the graying of past events are added by `assets/plan.js`. There is no Meetings section.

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
PAGE_FORMAT = "10"
POMODORO_MINUTES = 30
# The calendar of the day: an event shorter than this has its title and hours on one line, a gap of the workday at
# least this long is named as free time, and an event without a usable end is drawn this long.
SHORT_EVENT_MINUTES = 30
FREE_WINDOW_MINUTES = 30
DEFAULT_EVENT_MINUTES = 30
# Answers to an invitation that leave the time open: drawn with a dashed border. A declined event is not drawn.
OPEN_RESPONSES = {"needs_action": "not answered", "tentative": "answered maybe"}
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


def minutes(value: Any) -> int | None:
    """Minutes since midnight for "HH:MM"; None for anything else."""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(value or "").strip())
    if not m or int(m.group(2)) > 59:
        return None
    total = int(m.group(1)) * 60 + int(m.group(2))
    return total if total <= 24 * 60 else None


def duration(length: int) -> str:
    """"1 h 30 min" for 90 minutes."""
    hours, rest = divmod(length, 60)
    return " ".join(x for x in (f"{hours} h" if hours else "", f"{rest} min" if rest or not hours else "") if x)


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

    def is_done(self, section: str, r: Any) -> bool:
        return bool((r.get("done") if isinstance(r, dict) else False) or item_key(section, r) in self.done_items)

    def attrs(self, section: str, r: Any, check: bool = True, note: bool = True) -> str:
        """`check=False`: an item that cannot be ticked (`no-check`); `note=False`: one without a note for AI
        (`no-note`)."""
        key = item_key(section, r)
        done = check and self.is_done(section, r)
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
        return out + ("" if check else " no-check") + ("" if note else " no-note") + (" done" if done else "")

    def item(self, section: str, r: Any, content: str, sub: str = "", check: bool = True, note: bool = True) -> str:
        reqs = self.requests(item_key(section, r))
        return (f'<plan-item{self.attrs(section, r, check, note)}><div class="cbody">{content}</div>{reqs}{sub}'
                "</plan-item>")

    def items(self, section: str, rows: list[dict[str, Any]], render, after=None) -> str:
        rows = [r for r in rows or [] if r]
        if not rows:
            return ""
        out = []
        for r in rows:
            sub = after(r) if after else ""
            out.append(self.item(section, r, render(r), f'<div class="sub">{sub}</div>' if sub else ""))
        return '<div class="items">' + "".join(out) + "</div>"

    def bullets(self, section: str, values: list[Any], note: bool = True) -> str:
        values = [v for v in values or [] if v]
        if not values:
            return ""
        return '<div class="items">' + "".join(self.item(section, v, bullet(v), note=note) for v in values) + "</div>"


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


DEEP_WORK_STATES = {"scheduled": "scheduled in the calendar", "proposed": "proposed, created after the daily",
                    "none": "no window today"}


def _span(row: dict[str, Any]) -> tuple[int, int] | None:
    """The start and the end of an event in minutes. An event that ends before it starts runs past midnight and is
    cut at the end of the day; one without a usable end is DEFAULT_EVENT_MINUTES long. None for an event without a
    start time."""
    start = minutes(row.get("start"))
    if start is None:
        return None
    end = minutes(row.get("end"))
    if end is not None and end < start:
        end = 24 * 60
    elif end is None or end == start:
        end = min(start + DEFAULT_EVENT_MINUTES, 24 * 60)
    return (start, end) if end > start else None


def _response(row: dict[str, Any]) -> str:
    """The user's answer to the invitation, in one spelling: `needsAction` of the Calendar API is `needs_action`."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])|[\s-]+", "_", str(row.get("response") or "").strip()).lower()


def day_events(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """What the calendar draws, in time order: the Deep Work block, once, from `deep_work` (scheduled or proposed),
    and the meetings. Left out: a declined meeting, an event without a start time and a `meetings` row that is the
    Deep Work block (marked `deep_work`, the same event URL or the same hours)."""
    out = []
    dw = plan.get("deep_work") if isinstance(plan.get("deep_work"), dict) else {}
    block = _span(dw) if dw.get("status") in ("scheduled", "proposed") else None
    if block:
        out.append({"kind": "deep", "start": block[0], "end": block[1], "row": dw})
    rows = plan.get("meetings")
    for r in rows if isinstance(rows, list) else []:
        span = _span(r) if isinstance(r, dict) else None
        if not span or _response(r) == "declined":
            continue
        same_event = safe_url(r.get("event_url")) and r.get("event_url") == dw.get("event_url")
        if block and (r.get("deep_work") or same_event or span == block):
            continue
        out.append({"kind": "busy" if r.get("busy") else "meeting", "start": span[0], "end": span[1], "row": r})
    return sorted(out, key=lambda ev: (ev["start"], -ev["end"]))


def side_by_side(events: list[dict[str, Any]]) -> None:
    """Events that overlap stand side by side: sets the column of every event (`col`) and the number of columns of
    its group of overlapping events (`cols`). `events` are in time order."""
    groups: list[list[dict[str, Any]]] = []
    end = -1
    for ev in events:
        if not groups or ev["start"] >= end:
            groups.append([])
            end = -1
        group = groups[-1]
        used = {x["col"] for x in group if x["end"] > ev["start"]}
        ev["col"] = next(c for c in range(len(group) + 1) if c not in used)
        group.append(ev)
        end = max(end, ev["end"])
    for group in groups:
        cols = max(ev["col"] for ev in group) + 1
        for ev in group:
            ev["cols"] = cols


def day_range(events: list[dict[str, Any]], home: bool) -> tuple[int, int, tuple[int, int]]:
    """The hours the calendar shows (the workday from `[workday]`, widened to the events, in whole hours) and the
    hours in which free windows are named: the workday, or all the shown hours in home mode."""
    workday = core.config().get("workday") or {}
    start, end = minutes(workday.get("start")), minutes(workday.get("end"))
    if start is None or end is None or end <= start:
        start, end = 9 * 60, 17 * 60 + 30
    first = min([start] + [ev["start"] for ev in events])
    last = max([end] + [ev["end"] for ev in events])
    lo, hi = first // 60 * 60, -(-last // 60) * 60
    return lo, hi, ((lo, hi) if home else (start, end))


def free_windows(events: list[dict[str, Any]], lo: int, hi: int) -> list[tuple[int, int]]:
    """The gaps of at least FREE_WINDOW_MINUTES between `lo` and `hi` that no event takes. `events` are in time order."""
    out, at = [], lo
    for ev in events:
        until = min(ev["start"], hi)
        if until - at >= FREE_WINDOW_MINUTES:
            out.append((at, until))
        at = max(at, ev["end"])
    if hi - at >= FREE_WINDOW_MINUTES:
        out.append((at, hi))
    return out


def _clock(value: int) -> str:
    return f"{value // 60:02d}:{value % 60:02d}"


def _popover(title: str, name: str, button: str, meta: list[str], note: Any) -> tuple[str, str]:
    """The content of a popover (the title line with the link to the event on its right, the line with the day and
    the hours, the note of the event) and its opening tag. `title` and the parts of `meta` are escaped markup."""
    text = " · ".join(m for m in meta if m)
    remark = f'<p class="pn">{e(note)}</p>' if note else ""
    content = (f'<div class="ct"><span class="t">{title}</span>{button}</div>'
               f'<div class="m"><span class="txt">{text}</span></div>{remark}')
    return content, f'<div class="pop" role="dialog" aria-label="{e(name)}">'


def _event(ev: dict[str, Any], lo: int, day: str, checks: Checks) -> str:
    """One block of the calendar and, after it, its popover. A busy block has no popover."""
    r, start, end = ev["row"], ev["start"], ev["end"]
    length = end - start
    hours = f"{_clock(start)}–{_clock(end)}"
    size = "short" if length < SHORT_EVENT_MINUTES else "tall"
    place = (f' data-start="{start}" data-end="{end}"'
             f' style="--at:{start - lo};--len:{length};--col:{ev["col"]};--cols:{ev["cols"]}"')
    if ev["kind"] == "busy":
        return (f'<div class="ev busy {size}"{place}><span class="et">Busy</span>'
                f'<span class="eh">{hours}</span></div>')
    url = safe_url(r.get("event_url"))
    button = f'<a class="btn" href="{e(url)}">Open in Calendar</a>' if url else ""
    when = [e(day), hours, e(duration(length))]
    if ev["kind"] == "deep":
        heading = str((core.config().get("deep_work") or {}).get("event_title") or "Deep Work")
        name = f"{heading}: {r.get('task')}" if r.get("task") else heading
        state = "proposed" if r.get("status") == "proposed" else "scheduled"
        content, opening = _popover(f"{e(name)}{links(r)}", name, button, when + [tone(DEEP_WORK_STATES[state])],
                                    r.get("note"))
        return (f'<div class="ev deep {state} {size}"{place} title="{e(name)} {hours}"><span class="et">{e(name)}</span>'
                f'<span class="eh">{hours}</span></div>{opening}<div class="cbody">{content}</div></div>')
    name = str(r.get("title") or "")
    waiting = OPEN_RESPONSES.get(_response(r))
    content, opening = _popover(f"{e(name)}{links(r)}", name, button, when + [tone(waiting)], r.get("note"))
    section = f"agenda|{item_label(r)}"
    points = [v for v in r.get("agenda") or [] if v] if isinstance(r.get("agenda"), list) else []
    agenda = checks.bullets(section, points, note=False)
    counter = f'<span class="ec">{sum(checks.is_done(section, v) for v in points)}/{len(points)}</span>' if points else ""
    sub = f'<div class="sub"><h3>Agenda</h3>{agenda}</div>' if agenda else ""
    return (f'<div class="ev {"maybe " if waiting else ""}{size}"{place} title="{e(name)} {hours}">'
            f'<span class="et">{e(name)}{" ?" if waiting else ""}{counter}</span><span class="eh">{hours}</span></div>'
            f'{opening}{checks.item("meetings", r, content, sub, check=False)}</div>')


def calendar(plan: dict[str, Any], checks: Checks) -> str:
    """The calendar of the day for the header: the hour lines, the free windows and the events with their popovers."""
    events = day_events(plan)
    side_by_side(events)
    lo, hi, free = day_range(events, (plan.get("mode") or "work") == "home")
    day = day_label(plan.get("date"))
    hours = "".join(f'<div class="hr" style="--at:{h - lo}"><span>{h // 60}</span></div>' for h in range(lo, hi + 1, 60))
    windows = "".join(f'<div class="free" style="--at:{a - lo};--len:{b - a}">{duration(b - a)} free</div>'
                      for a, b in free_windows(events, *free))
    blocks = "".join(_event(ev, lo, day, checks) for ev in events)
    return (f'<plan-calendar date="{e(str(plan.get("date") or "")[:10])}" from="{lo}" to="{hi}" style="--total:{hi - lo}">'
            f'{hours}<div class="evs">{windows}{blocks}</div></plan-calendar>')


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
    out.append(
        f'<header class="rail"><h1>{e(plan.get("headline") or "Plan for the day")}</h1>'
        f'<p class="info">{e(about)}</p>{calendar(plan, checks)}</header><main>'
    )

    dw = plan.get("deep_work") or {}
    if dw:
        status = dw.get("status") or "none"
        when = f"{dw.get('start')}–{dw.get('end')}" if dw.get("start") else ""
        label = DEEP_WORK_STATES.get(status, status)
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
# Lists whose items have a key (a tick or a note for AI); Resolved and Notion changes are information and are not
# here. The meetings are not a section of the page: they stand on the calendar, with the note for AI and the agenda
# points in their popovers.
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
