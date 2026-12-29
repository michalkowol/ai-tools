"""The 3-day plan: `plan-3-days/YYYY-MM-DD.json` and the board page next to it.

The page is declarative markup for the components in `assets/` (`<plan3-board>` with `<plan3-day>`, `<plan3-card>`,
`<plan3-window>`), copied next to the page on every render. Every value from Notion and the calendar is escaped plain
text and only http(s) links are kept; the per-run HTML holds content only, the look and behaviour live in the assets.

The renderer decides where a card starts: in Done when the skill found it resolved (`resolved` holds the reason, e.g.
a merged PR), on the first day when its Status is Today or In progress, on the day of its Reminder when that is one
of the plan's days, otherwise in the Backlog. No card starts in Later: that is where the user puts a card that is
not for the days of the plan. A heavy card (deep focus, or an estimate of 2 x 🍅 or more) starts in
the Heavy zone, the others in Light. A placement stored by `apply_lines` wins over that.

The free time of a day is the workday from `[workday]` minus the meetings (a Deep Work block is time to work, so it
is not subtracted), shown as 🍅 of POMODORO_MINUTES each. A deep focus card without an estimate (work tracked in Jira
has none) counts as one Deep Work block of `[deep_work].target_minutes` on the time bar.

`apply_lines` takes the lines pasted back from the page (one per card, with the note for AI written on it, the rule
for the cards in Later, the chosen Deep Work windows and the note for the whole plan), stores them in the
JSON and returns the Notion changes: only the Status and Reminder that differ from what the JSON holds. The caller
applies them, so the JSON then holds the new values. The notes on cards are kept in `notes`; `set_results` stores
what became of each.

A card added on the page has no Notion page yet: its line has `new` (the id the page gave it) instead of `id`.
`apply_lines` keeps such cards in `new_cards` and returns them in `create` with the Status and Reminder of their
place; the caller creates them in Notion and `set_results` moves each created card into `cards`, with `new` kept on
it so the page can drop its own copy."""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

from . import core
from . import plan
from .plan import POMODORO_MINUTES, e, estimate, safe_url

PAGE_FORMAT = "3"
ASSETS = (plan.BASE_STYLE, "plan3.css", "plan3-logic.js", "plan3-components.js")
BACKLOG, LATER, DONE = "backlog", "later", "done"
# What happens to the cards in Later: no Reminder, a Reminder on the next working day after the plan, no change. A card
# left in the Backlog was not processed, so nothing changes in it.
LATER_RULES = ("clear", "next_day", "keep")
FIRST_DAY_STATUSES = ("Today", "In progress")
ZONES = ("heavy", "light")
# What a card added on the page can have: the Notion values of Estimate (None is the default) and the priority tags.
ESTIMATES = ("None", "0.25 x 🍅", "0.5 x 🍅", "1 x 🍅", "2 x 🍅", "3 x 🍅", "4 x 🍅", "5 x 🍅", "6 x 🍅", "10 x 🍅")
PRIORITIES = ("P1", "P2", "P3", "P4")
DOW = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def plans_dir() -> Path:
    return core.home() / "plan-3-days"


def iso_day(value: Any) -> str:
    """The YYYY-MM-DD part of a date or a date with time; empty when it is not a date."""
    text = str(value or "")[:10]
    try:
        dt.date.fromisoformat(text)
    except ValueError:
        return ""
    return text


def day_name(day: str) -> tuple[str, str]:
    """("Tue", "15 Dec") for 2026-12-15."""
    d = dt.date.fromisoformat(day)
    return DOW[d.weekday()], f"{d.day} {MON[d.month - 1]}"


def zone_of(card: dict[str, Any]) -> str:
    return "heavy" if card.get("deep") or estimate(card.get("estimate")) >= 2 else "light"


def day_dates(data: dict[str, Any]) -> list[str]:
    days = [iso_day(d.get("date")) for d in data.get("days") or [] if isinstance(d, dict)]
    return list(dict.fromkeys(d for d in days if d))


def cards_of(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [c for c in data.get("cards") or [] if isinstance(c, dict) and c.get("id")]


def new_cards_of(data: dict[str, Any]) -> list[dict[str, Any]]:
    """The cards added on the page that are not in Notion yet."""
    return [n for n in data.get("new_cards") or [] if isinstance(n, dict) and n.get("new") and n.get("title")]


def start_place(card: dict[str, Any], days: list[str]) -> dict[str, str]:
    """Where the card stands before the user moves anything."""
    if card.get("resolved"):
        return {"at": DONE, "zone": zone_of(card)}
    if card.get("status") in FIRST_DAY_STATUSES:
        return {"at": days[0], "zone": zone_of(card)}
    reminder = iso_day(card.get("reminder"))
    return {"at": reminder if reminder in days else BACKLOG, "zone": zone_of(card)}


def place_of(data: dict[str, Any], card: dict[str, Any], days: list[str]) -> dict[str, str]:
    stored = (data.get("placed") or {}).get(str(card.get("id")))
    if isinstance(stored, dict) and stored.get("at") in (*days, BACKLOG, LATER, DONE):
        return {"at": stored["at"], "zone": stored.get("zone") if stored.get("zone") in ZONES else zone_of(card)}
    return start_place(card, days)


def _minutes(value: Any) -> int | None:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(value or "").strip())
    if not m or int(m.group(1)) > 24 or int(m.group(2)) > 59:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def _clock(value: Any) -> str:
    n = _minutes(value)
    return "" if n is None else f"{n // 60}:{n % 60:02d}"


def free_minutes(day: dict[str, Any], workday: dict[str, Any] | None = None) -> int:
    """`free_minutes` of the day when it is given, otherwise the workday minus its meetings."""
    given = day.get("free_minutes")
    if isinstance(given, (int, float)) and not isinstance(given, bool):
        return max(0, int(given))
    workday = workday or {}
    start, end = _minutes(workday.get("start") or "09:00"), _minutes(workday.get("end") or "17:30")
    if start is None or end is None or end <= start:
        return 0
    busy = []
    for m in day.get("meetings") or []:
        if not isinstance(m, dict) or m.get("deep_work"):
            continue
        a, b = _minutes(m.get("start")), _minutes(m.get("end"))
        if a is None or b is None:
            continue
        a, b = max(a, start), min(b, end)
        if b > a:
            busy.append((a, b))
    taken, last = 0, start
    for a, b in sorted(busy):
        a = max(a, last)
        if b > a:
            taken += b - a
            last = b
    return end - start - taken


def _day_note(day: dict[str, Any]) -> str:
    parts = []
    for m in day.get("meetings") or []:
        if not isinstance(m, dict) or not m.get("title"):
            continue
        when = "–".join(x for x in (_clock(m.get("start")), _clock(m.get("end"))) if x)
        parts.append(f"{m['title']} {when}".strip())
    if day.get("note"):
        parts.append(str(day["note"]))
    return ", ".join(parts)


def _attrs(pairs: list[tuple[str, Any]]) -> str:
    out = []
    for name, value in pairs:
        if value is True:
            out.append(f" {name}")
        elif value not in (None, False, ""):
            out.append(f' {name}="{e(value)}"')
    return "".join(out)


def _category(value: Any) -> str:
    cats = set(value) if isinstance(value, list) else {str(value or "Work")}
    if {"Work", "Home"} <= cats:
        return "Work+Home"
    return "Home" if "Home" in cats else "Work"


def _number(value: float) -> str:
    return f"{value:g}"


def _date_label(day: str) -> str:
    return " ".join(day_name(day)) if day else ""


def page_title(days: list[str]) -> str:
    """"3-day plan, Tue 15 to Thu 17 Dec": the month of the first day only when it differs from the last one's. The
    heading of the page (`title` in plan3-logic.js) follows the same rule."""
    (name, label), (last_name, last_label) = day_name(days[0]), day_name(days[-1])
    head = f"{len(days)}-day plan, {name} "
    if days[0] == days[-1]:
        return head + label
    start = label.split(" ")[0] if label.split(" ")[1:] == last_label.split(" ")[1:] else label
    return f"{head}{start} to {last_name} {last_label}"


def notes_of(data: dict[str, Any]) -> list[dict[str, Any]]:
    """The notes for AI written on cards, in the order they were pasted."""
    return [n for n in data.get("notes") or [] if isinstance(n, dict) and n.get("card") and n.get("text")]


def render(data: dict[str, Any], file_label: str) -> str:
    days = day_dates(data)
    if not days:
        raise ValueError("the plan JSON needs `days` with at least one `date` (YYYY-MM-DD)")
    config = core.config()
    workday = config.get("workday") or {}
    deep_block = plan.deep_block()
    next_day = iso_day(data.get("next_day"))
    rule = data.get("later") if data.get("later") in LATER_RULES else ""
    board = _attrs([
        ("file", file_label), ("date", data.get("date")), ("generated-at", data.get("generated_at")),
        ("next-day", next_day), ("next-day-label", _date_label(next_day)), ("later", rule),
        ("applied-at", data.get("applied_at")), ("note", data.get("note")),
    ])
    out = []
    by_date = {iso_day(d.get("date")): d for d in data.get("days") or [] if isinstance(d, dict)}
    for day in days:
        free = free_minutes(by_date[day], workday)
        name, label = day_name(day)
        out.append(
            f"  <plan3-day{_attrs([('date', day), ('name', name), ('label', label), ('free', str(free // POMODORO_MINUTES))])}>"
            f"{e(_day_note(by_date[day]))}</plan3-day>\n"
        )
    for card in cards_of(data):
        est = estimate(card.get("estimate"))
        assumed = not est and bool(card.get("deep"))
        if assumed:
            est = deep_block
        where = place_of(data, card, days)
        due = iso_day(card.get("due"))
        out.append(
            "  <plan3-card" + _attrs([
                ("card-id", card.get("id")), ("href", safe_url(card.get("url"))), ("est", _number(est) if est else ""),
                ("assumed", assumed),
                ("category", _category(card.get("category"))),
                ("priority", card.get("priority") if card.get("priority") in PRIORITIES else ""),
                ("deep", bool(card.get("deep"))),
                ("due", due), ("due-label", _date_label(due)), ("pr", bool(card.get("pr"))),
                ("highlight", card.get("highlight")), ("resolved", card.get("resolved")),
                ("new-id", card.get("new")), ("at", where["at"]), ("zone", where["zone"]),
            ]) + f">{e(card.get('title'))}</plan3-card>\n"
        )
    known = {str(c["id"]) for c in cards_of(data)}
    for note in notes_of(data):
        if str(note["card"]) in known:
            out.append(f"  <plan3-note{_attrs([('card-id', note['card']), ('result', note.get('result'))])}>"
                       f"{e(note['text'])}</plan3-note>\n")
    # A card added on the page stays in the browser until it is created; the page only learns why that failed.
    for new in new_cards_of(data):
        if new.get("result"):
            out.append(f"  <plan3-new{_attrs([('new-id', new['new'])])}>{e(new['result'])}</plan3-new>\n")
    deep = data.get("deep_work") if isinstance(data.get("deep_work"), dict) else {}
    chosen = deep.get("chosen") if isinstance(deep.get("chosen"), list) else None
    for w in deep.get("windows") or []:
        day = iso_day(w.get("date")) if isinstance(w, dict) else ""
        if not day or not w.get("id") or _minutes(w.get("start")) is None or _minutes(w.get("end")) is None:
            continue
        label = f"{_date_label(day)} {_clock(w.get('start'))}–{_clock(w.get('end'))}"
        picked = w["id"] in chosen if chosen is not None else bool(w.get("recommended"))
        out.append(f"  <plan3-window{_attrs([('window-id', w['id']), ('label', label), ('chosen', picked)])}>"
                   f"{e(w.get('note'))}</plan3-window>\n")
    if deep.get("note"):
        out.append(f"  <plan3-deep-note>{e(deep.get('note'))}</plan3-deep-note>\n")
    for m in data.get("missing_sources") or []:
        if isinstance(m, dict):
            out.append(f"  <plan3-missing{_attrs([('source', m.get('source'))])}>{e(m.get('reason'))}</plan3-missing>\n")
    title = page_title(days)
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"UTF-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n"
        f"<meta name=\"daily-workflow-plan-3-days\" content=\"{PAGE_FORMAT}\">\n"
        f"<title>{e(title)}</title>\n"
        "<link rel=\"stylesheet\" href=\"assets/plan3.css\">\n"
        "<script defer src=\"assets/plan3-logic.js\"></script>\n"
        "<script defer src=\"assets/plan3-components.js\"></script>\n"
        "</head>\n<body>\n"
        "<noscript>This page needs JavaScript.</noscript>\n"
        f"<plan3-board{board}>\n{''.join(out)}</plan3-board>\n"
        "</body>\n</html>\n"
    )


def render_file(json_path: Path, file_label: str) -> Path:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    page = render(data, file_label)
    plan.copy_assets(ASSETS, json_path.parent / "assets")
    html_path = json_path.with_suffix(".html")
    tmp = html_path.with_name(f".{html_path.name}.tmp")
    tmp.write_text(page, encoding="utf-8")
    tmp.replace(html_path)
    return html_path


def _target(card: dict[str, Any], at: str, days: list[str], rule: str, next_day: str) -> dict[str, str]:
    """The Status and Reminder a card should have for its place on the board; empty when the place changes nothing."""
    status = str(card.get("status") or "")
    if at == DONE:
        return {"status": "Done"}
    if at == BACKLOG:
        return {}
    if at == LATER:
        # An In progress card is put off on purpose, whatever the rule says. `put_off` keeps that for a prompt pasted
        # again, when the Status is no longer In progress.
        if status == "In progress" or card.get("put_off"):
            return {"status": "Next Actions", "reminder": ""}
        if rule == "keep":
            return {}
        return {"status": "Next Actions", "reminder": next_day if rule == "next_day" else ""}
    if at == days[0]:
        return {"status": status if status == "In progress" else "Today", "reminder": at}
    return {"status": "Next Actions", "reminder": at}


def _new_card(line: dict[str, Any], title: str, at: str, old: dict[str, Any] | None) -> dict[str, Any]:
    """A card added on the page, from its line: the fields of the form in their Notion form, anything else falls
    back to the default (no estimate, Work, no priority)."""
    estimate_name = line.get("estimate") if line.get("estimate") in ESTIMATES else "None"
    card = {
        "new": str(line["new"]), "title": title, "category": ["Home"] if line.get("category") == "Home" else ["Work"],
        "estimate": estimate_name, "priority": line.get("priority") if line.get("priority") in PRIORITIES else "",
        "at": at, "zone": "", "status": "", "reminder": "", "result": "",
    }
    card["zone"] = line.get("zone") if line.get("zone") in ZONES else zone_of(card)
    # Why the last try failed stays on the card until it is created.
    if old and old.get("result"):
        card["result"] = str(old["result"])
    return card


def apply_lines(data: dict[str, Any], lines: list[dict[str, Any]], at: str = "") -> dict[str, Any]:
    """Applies the lines pasted from the board. Card lines (`id`, `at`: a day of the plan, `backlog`, `later` or `done`,
    `zone`, and `note` when the user wrote one on the card) are stored in `placed` and `notes`; `{"later": …}` is the
    rule for the cards in Later, `{"deep_work": […]}` the chosen windows, `{"note": …}` the note for the
    whole plan. A note the JSON already stores is not returned again, so pasting the same prompt twice carries
    nothing out twice. Returns the Notion changes (only the Status and Reminder that differ, an empty `reminder`
    clears the date), the count per place, the chosen windows with the deep focus cards of their day, the new notes
    and the unknown ids. The cards in the JSON get the new Status and Reminder.

    A line with `new` instead of `id` is a card added on the page (`title`, `estimate`, `category`, `priority`). It is
    kept in `new_cards` and returned in `create` with the Status and Reminder of its place, for the caller to create
    in Notion; a card in the Backlog, or in Later under the rule `keep`, is Next Actions without a
    Reminder, because it has nothing to keep. The
    pasted lines are the whole board, so a card added on the page that is no longer among them is dropped. Once
    `set_results` stored the Notion page of such a card, its line counts as the line of that card: the same prompt
    pasted again creates nothing. Until then the card is returned again, and so is the note written on it."""
    days = day_dates(data)
    if not days:
        raise ValueError("the plan JSON needs `days` with at least one `date` (YYYY-MM-DD)")
    cards = {str(c["id"]): c for c in cards_of(data)}
    next_day = iso_day(data.get("next_day"))
    rule = next((str(line["later"]) for line in lines if line.get("later") in LATER_RULES),
                data.get("later") or "clear")
    if rule not in LATER_RULES or (rule == "next_day" and not next_day):
        rule = "clear"
    placed = dict(data.get("placed") or {})
    notes = notes_of(data)
    next_id = max([n.get("id") for n in notes if isinstance(n.get("id"), int)] or [0]) + 1
    created = {str(c["new"]): c for c in cards.values() if c.get("new")}
    before = {str(n["new"]): n for n in new_cards_of(data)}
    # A note on a card that is still not in Notion was not carried out: it comes back with its card.
    notes = [n for n in notes if str(n["card"]) not in before]
    last_note = {str(n["card"]): str(n["text"]) for n in notes}
    pending: dict[str, dict[str, Any]] = {}
    new_notes, unknown = [], []
    for line in lines:
        if "id" not in line and "new" not in line:
            continue
        added = "id" not in line
        key = str(line["new"] if added else line["id"])
        # A card added on the page that is in Notion by now is a card like any other.
        card = created.get(key) if added else cards.get(key)
        if card is not None:
            added, key = False, str(card["id"])
        title = " ".join(str(line.get("title") or "").split()) if added else ""
        if line.get("at") not in (*days, BACKLOG, LATER, DONE) or (added and not title) or (not added and card is None):
            unknown.append(key)
            continue
        if added:
            card = pending[key] = _new_card(line, title, line["at"], before.get(key))
        else:
            placed[key] = {"at": line["at"], "zone": line.get("zone") if line.get("zone") in ZONES else zone_of(card)}
        text = str(line["note"]).strip() if isinstance(line.get("note"), str) else ""
        if text and last_note.get(key) != text:
            owner = key if added else card["id"]
            notes.append({"id": next_id, "card": owner, "text": text, "result": "", "at": at})
            new_notes.append({"id": next_id, "card": owner, "title": card.get("title") or "",
                              "url": safe_url(card.get("url")) or "", "text": text})
            last_note[key] = text
            next_id += 1
    data["placed"] = placed
    data["later"] = rule
    if notes or "notes" in data:
        data["notes"] = notes
    create = []
    for new in pending.values():
        target = _target(new, new["at"], days, rule, next_day)
        new["status"] = target.get("status") or "Next Actions"
        new["reminder"] = target.get("reminder") or ""
        create.append({k: new[k] for k in ("new", "title", "category", "estimate", "priority", "status", "reminder")})
    if pending or "new_cards" in data:
        data["new_cards"] = list(pending.values())

    changes, unchanged = [], 0
    for card in cards.values():
        where = place_of(data, card, days)
        change = {}
        target = _target(card, where["at"], days, rule, next_day)
        if where["at"] == LATER and card.get("status") == "In progress":
            card["put_off"] = True
        elif where["at"] != LATER:
            card.pop("put_off", None)
        for field, value in target.items():
            current = iso_day(card.get(field)) if field == "reminder" else str(card.get(field) or "")
            if current != value:
                change[field] = value
                card[field] = value
        if change:
            changes.append({"id": card["id"], "title": card.get("title") or "", "url": safe_url(card.get("url")) or "",
                            **change})
        else:
            unchanged += 1

    deep = data.get("deep_work") if isinstance(data.get("deep_work"), dict) else {}
    windows = {str(w.get("id")): w for w in deep.get("windows") or [] if isinstance(w, dict) and w.get("id")}
    picked = next((line["deep_work"] for line in lines if isinstance(line.get("deep_work"), list)), None)
    blocks = []
    if picked is not None:
        deep["chosen"] = [str(i) for i in picked if str(i) in windows]
        data["deep_work"] = deep
        on_board = [(place_of(data, c, days)["at"], c) for c in cards.values() if c.get("deep")]
        planned = [(day, c) for day, c in on_board if day in days]
        for wid in deep["chosen"]:
            w = windows[wid]
            day = iso_day(w.get("date"))
            same_day = [c for d, c in planned if d == day]
            blocks.append({
                "id": wid, "date": day, "start": w.get("start"), "end": w.get("end"),
                "cards": [{"title": c.get("title") or "", "url": safe_url(c.get("url")) or "", "day": d}
                          for d, c in (planned if not same_day else [(day, c) for c in same_day])],
            })
    # A card line carries the note of that card; the note for the whole plan has a line of its own.
    note = next((str(line["note"]).strip() for line in lines
                 if "id" not in line and isinstance(line.get("note"), str)), "")
    if note == str(data.get("note") or ""):
        note = ""  # the same note was already carried out
    if note:
        data["note"] = note
    data["applied_at"] = at
    counts = {day: {"heavy": 0, "light": 0} for day in days}
    backlog = later = done = 0
    for where in [place_of(data, card, days) for card in cards.values()] + list(pending.values()):
        if where["at"] == BACKLOG:
            backlog += 1
        elif where["at"] == LATER:
            later += 1
        elif where["at"] == DONE:
            done += 1
        else:
            counts[where["at"]][where["zone"]] += 1
    return {
        "changes": changes, "unchanged": unchanged, "unknown": list(dict.fromkeys(unknown)),
        "days": [{"date": day, **counts[day]} for day in days], "backlog": backlog, "later": later,
        "done": done, "later_rule": rule, "deep_work": blocks, "note": note, "notes": new_notes, "create": create,
    }


def set_results(data: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    """Stores what became of the notes on cards, {"id": 1, "result": "applied: …"} per note, and of the cards added
    on the page: {"new": "<its id on the page>", "id": "<Notion page id>", "url": "…", "title": "<the title it got>"}
    for a created card, {"new": "…", "result": "failed: …"} for one that could not be created. A created card moves
    from `new_cards` into `cards`, to the place it had on the board, and its notes follow it; a failed one stays in
    `new_cards` with the reason, so the next pasted prompt returns it in `create` again."""
    by_id = {n.get("id"): n for n in notes_of(data)}
    pending = {str(n["new"]): n for n in new_cards_of(data)}
    known = {str(c["id"]) for c in cards_of(data)}
    updated, created, failed, unknown = [], [], [], []
    for r in results:
        if "new" in r:
            key = str(r["new"])
            new = pending.get(key)
            page = str(r.get("id") or "").strip()
            if new is None or page in known:
                unknown.append(key)
            elif page and not str(r.get("result") or "").startswith("failed"):
                data.setdefault("cards", []).append({
                    "id": page, "url": safe_url(r.get("url")) or "",
                    "title": " ".join(str(r.get("title") or "").split()) or new["title"],
                    "category": new["category"], "estimate": new["estimate"], "priority": new["priority"],
                    "status": new["status"], "reminder": new["reminder"], "new": key,
                })
                data.setdefault("placed", {})[page] = {"at": new["at"], "zone": new["zone"]}
                for note in data.get("notes") or []:
                    if isinstance(note, dict) and str(note.get("card")) == key:
                        note["card"] = page
                data["new_cards"] = [n for n in data["new_cards"] if n is not new]
                del pending[key]
                known.add(page)
                created.append(page)
            else:
                new["result"] = str(r.get("result") or "failed: no Notion page id")
                failed.append(key)
            continue
        note = by_id.get(r.get("id"))
        if note is None:
            unknown.append(r.get("id"))
            continue
        note["result"] = str(r.get("result") or "")
        updated.append(note["id"])
    return {"updated": updated, "created": created, "failed": failed, "unknown": unknown}
