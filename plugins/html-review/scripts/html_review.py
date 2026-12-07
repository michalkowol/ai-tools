#!/usr/bin/env python3
"""html-review: a code review page for a pull request or for the local changes of a branch.

Subcommands:
  start [PR]        detect the mode, save the current diff as a new version when it changed, print the review
  render DIR        write DIR/index.html and DIR/assets/ from the versions and the LLM comments
  payload DIR       read review comments (JSON on stdin), check them against the diff, write a pending review payload

Review folder: .html-review/ in the root of the repo (one review per worktree), or
$HTML_REVIEW_HOME/<owner>/<repo>/pr-<n> or .../branch-<name> when the variable is set. Written only by this script:
  .gitignore        "*", so the folder ignores itself and never shows in git status or in the local diff
  review.json       mode, repo, PR, key and the list of versions
  v<N>.json         the diff of version N: files, hunks, side-by-side rows, a content hash per file
  v<N>.patch        the raw diff of version N, for the LLM
  llm-v<N>.json     the LLM summary and findings written for version N (by the agent)
  payload-v<N>.json the pending review payload built by `payload`
  index.html        the page; assets/ holds review.css and review.js

Every value from git, GitHub or the LLM is data: the page embeds it as JSON and the script builds the DOM with
textContent, so nothing is interpreted as markup.
"""
from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
ASSETS = ("review.css", "review.js")
PAGE_FORMAT = "1"
# highlight.js "common" build from jsDelivr, pinned with SRI; without it the page shows no syntax colours
HLJS_URL = "https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.12.0/build/highlight.min.js"
HLJS_SRI = "sha384-wjfDDhOPPdjtva8vWBhWeVprSpmxisEu5aYT3q1JyACqXpdKpo3PWZTMVq24MBix"
MAX_UNTRACKED_BYTES = 200_000
MAX_WORD_DIFF = 400
KINDS = ("bug", "risk", "nit", "q", "note")


REPO_DIR = ".html-review"


def review_folder(repo: str, leaf: str) -> Path:
    """.html-review in the repo root (cwd after start's chdir); HTML_REVIEW_HOME keeps one folder per review."""
    base = os.environ.get("HTML_REVIEW_HOME")
    if base:
        return Path(base).expanduser() / slug(repo.split("/")[0]) / slug(repo.split("/")[-1]) / leaf
    return Path.cwd() / REPO_DIR


def prepare_folder(folder: Path, key: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    other = (read_json(folder / "review.json", {}) or {}).get("key")
    if other and other != key:
        fail(f"{folder} holds another review ({other}); remove it (rm -rf {shell_path(folder)}) and run start again")


def fail(msg: str, code: int = 1):
    print(json.dumps({"error": msg}), file=sys.stderr)
    sys.exit(code)


def run(args: list[str], cwd: str | None = None, check: bool = True) -> str:
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        fail(f"{' '.join(args[:3])} failed: {p.stderr.strip()[:300]}")
    return p.stdout if p.returncode == 0 else ""


def write_json(path: Path, data) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ---------------------------------------------------------------- diff

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)$")


def _strip(path: str) -> str:
    return path[2:] if path[:2] in ("a/", "b/") else path


def parse_patch(text: str) -> list[dict]:
    """Unified diff -> files with hunks of lines {t: ctx|add|del, o, n, s}."""
    files: list[dict] = []
    cur = hunk = None
    old_left = new_left = 0
    for line in text.split("\n"):
        if hunk is not None and (old_left > 0 or new_left > 0):
            if line.startswith("\\"):
                continue
            tag, body = line[:1], line[1:]
            if tag == "+":
                hunk["lines"].append({"t": "add", "o": None, "n": hunk["_n"], "s": body})
                hunk["_n"] += 1
                new_left -= 1
            elif tag == "-":
                hunk["lines"].append({"t": "del", "o": hunk["_o"], "n": None, "s": body})
                hunk["_o"] += 1
                old_left -= 1
            else:  # context; an empty line is a context line whose leading space was trimmed
                hunk["lines"].append({"t": "ctx", "o": hunk["_o"], "n": hunk["_n"], "s": body})
                hunk["_o"] += 1
                hunk["_n"] += 1
                old_left -= 1
                new_left -= 1
            continue
        if line.startswith("\\"):
            continue
        if line.startswith("diff --git "):
            m = re.match(r"diff --git (?:\"?a/)(.*?)\"? (?:\"?b/)(.*?)\"?$", line)
            cur = {"path": m.group(2) if m else "", "old_path": m.group(1) if m else "", "status": "modified",
                   "binary": False, "hunks": []}
            files.append(cur)
            hunk = None
            continue
        if cur is None:
            continue
        if line.startswith("new file mode"):
            cur["status"] = "added"
        elif line.startswith("deleted file mode"):
            cur["status"] = "deleted"
        elif line.startswith("rename from "):
            cur["status"], cur["old_path"] = "renamed", line[12:]
        elif line.startswith("rename to "):
            cur["path"] = line[10:]
        elif line.startswith("Binary files ") or line.startswith("GIT binary patch"):
            cur["binary"] = True
        elif line.startswith("--- ") and hunk is None:
            src = line[4:].strip()
            if src != "/dev/null":
                cur["old_path"] = _strip(src)
        elif line.startswith("+++ ") and hunk is None:
            dst = line[4:].strip()
            if dst != "/dev/null":
                cur["path"] = _strip(dst)
        else:
            m = HUNK.match(line)
            if m:
                o, ol, n, nl = int(m.group(1)), int(m.group(2) or 1), int(m.group(3)), int(m.group(4) or 1)
                hunk = {"old_start": o, "old_lines": ol, "new_start": n, "new_lines": nl, "header": m.group(5),
                        "lines": [], "_o": o, "_n": n}
                cur["hunks"].append(hunk)
                old_left, new_left = ol, nl
    for f in files:
        for h in f["hunks"]:
            h.pop("_o", None)
            h.pop("_n", None)
    return files


TOKEN = re.compile(r"\w+|\s+|[^\w\s]")


def word_diff(a: str, b: str):
    """Segments [text, changed] of both lines, or None when the lines share too little to be worth it."""
    if len(a) > MAX_WORD_DIFF or len(b) > MAX_WORD_DIFF:
        return None
    ta, tb = TOKEN.findall(a), TOKEN.findall(b)
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    if sm.ratio() < 0.3:
        return None
    left, right = [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if i2 > i1:
            left.append(["".join(ta[i1:i2]), op != "equal"])
        if j2 > j1:
            right.append(["".join(tb[j1:j2]), op != "equal"])
    return left, right


def side_rows(hunk: dict) -> list[dict]:
    """Side-by-side rows: context on both sides; a run of deletions paired with the following additions."""
    rows, lines, i = [], hunk["lines"], 0
    while i < len(lines):
        if lines[i]["t"] == "ctx":
            ln = lines[i]
            rows.append({"k": "ctx", "l": {"n": ln["o"], "s": ln["s"]}, "r": {"n": ln["n"], "s": ln["s"]}})
            i += 1
            continue
        dels, adds = [], []
        while i < len(lines) and lines[i]["t"] == "del":
            dels.append(lines[i])
            i += 1
        while i < len(lines) and lines[i]["t"] == "add":
            adds.append(lines[i])
            i += 1
        for j in range(max(len(dels), len(adds))):
            d = dels[j] if j < len(dels) else None
            a = adds[j] if j < len(adds) else None
            row = {"k": "chg", "l": {"n": d["o"], "s": d["s"]} if d else None,
                   "r": {"n": a["n"], "s": a["s"]} if a else None}
            if d and a:
                wd = word_diff(d["s"], a["s"])
                if wd:
                    row["l"]["w"], row["r"]["w"] = wd
            rows.append(row)
    return rows


def content_hash(f: dict) -> str:
    """The hunks' lines without line numbers: a change elsewhere in the file that only shifts lines keeps it."""
    h = hashlib.sha256(f"{f['status']}\0{f.get('old_path')}\0{f['path']}\0{f['binary']}".encode())
    for hunk in f["hunks"]:
        for ln in hunk["lines"]:
            h.update(f"\n{ln['t']}{ln['s']}".encode("utf-8", "surrogateescape"))
    return h.hexdigest()[:16]


def patch_text(f: dict) -> list[str]:
    out = []
    for h in f["hunks"]:
        out.append(f"@@ {h['header']}".rstrip())
        out += [{"ctx": " ", "add": "+", "del": "-"}[ln["t"]] + ln["s"] for ln in h["lines"]]
    return out


def build_files(patch: str) -> list[dict]:
    files = []
    for f in parse_patch(patch):
        add = sum(1 for h in f["hunks"] for ln in h["lines"] if ln["t"] == "add")
        rem = sum(1 for h in f["hunks"] for ln in h["lines"] if ln["t"] == "del")
        files.append({**f, "add": add, "del": rem, "hash": content_hash(f)})
    return files


# ---------------------------------------------------------------- git and GitHub

def git(*args: str, check: bool = True) -> str:
    return run(["git", *args], check=check)


def repo_slug() -> str:
    url = git("remote", "get-url", "origin", check=False).strip()
    m = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?$", url)
    if m:
        return f"{m.group(1)}/{m.group(2)}"
    return "local/" + Path(git("rev-parse", "--show-toplevel").strip()).name


def default_branch() -> str:
    ref = git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", check=False).strip()
    if ref:
        return ref.split("refs/remotes/", 1)[1]
    for name in ("origin/main", "origin/master", "main", "master"):
        if git("rev-parse", "--verify", "--quiet", name, check=False).strip():
            return name
    fail("no default branch found (origin/HEAD, main or master)")


def untracked_patch() -> str:
    out = []
    for path in git("ls-files", "--others", "--exclude-standard", "-z").split("\0"):
        if not path:
            continue
        p = Path(path)
        try:
            data = p.read_bytes()
        except OSError:
            continue
        out.append(f"diff --git a/{path} b/{path}\nnew file mode 100644")
        if b"\0" in data[:8000] or len(data) > MAX_UNTRACKED_BYTES:
            out.append(f"Binary files /dev/null and b/{path} differ")
            continue
        lines = data.decode("utf-8", "replace").split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        if not lines:
            continue
        out.append(f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@")
        out += ["+" + ln for ln in lines]
    return "\n".join(out) + ("\n" if out else "")


def pr_info(ref: str | None) -> dict | None:
    args = ["gh", "pr", "view"] + ([ref] if ref else []) + [
        "--json", "number,url,title,state,headRefName,baseRefName,headRefOid"]
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0:
        if ref:
            fail(f"gh pr view {ref} failed: {p.stderr.strip()[:300]}")
        return None
    info = json.loads(p.stdout)
    if not ref and info.get("state") != "OPEN":
        return None
    return info


def pr_repo(url: str) -> str:
    m = re.search(r"github\.com/([^/]+)/([^/]+)/pull/", url or "")
    return f"{m.group(1)}/{m.group(2)}" if m else repo_slug()


def pr_threads(repo: str, number: int) -> list[dict]:
    """Existing review comments that still have a line in the current diff, as read-only threads."""
    p = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/pulls/{number}/comments"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        return []
    try:
        raw = json.loads("[" + p.stdout.replace("][", "],[") + "]")
        items = [c for page in raw for c in (page if isinstance(page, list) else [page])]
    except ValueError:
        return []
    threads: dict[int, dict] = {}
    for c in sorted(items, key=lambda c: c.get("created_at") or ""):
        root = c.get("in_reply_to_id") or c.get("id")
        if root not in threads:
            if c.get("line") is None:
                continue
            threads[root] = {"path": c.get("path"), "line": c.get("line"), "start_line": c.get("start_line"),
                             "side": "old" if c.get("side") == "LEFT" else "new", "url": c.get("html_url"),
                             "comments": []}
        threads[root]["comments"].append({"user": (c.get("user") or {}).get("login", ""), "body": c.get("body", ""),
                                          "at": (c.get("created_at") or "")[:16].replace("T", " ")})
    return list(threads.values())


# ---------------------------------------------------------------- commands

def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-") or "x"


def cmd_start(ref: str | None) -> None:
    if not git("rev-parse", "--is-inside-work-tree", check=False).strip():
        fail("not inside a git repository")
    os.chdir(git("rev-parse", "--show-toplevel").strip())
    pr = pr_info(ref)
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    if pr:
        repo = pr_repo(pr["url"])
        patch = run(["gh", "pr", "diff", str(pr["number"]), "--repo", repo])
        meta = {"mode": "pr", "repo": repo, "number": pr["number"], "url": pr["url"], "title": pr["title"],
                "head": pr["headRefOid"], "head_branch": pr["headRefName"], "base_branch": pr["baseRefName"],
                "key": f"html-review:{repo}#{pr['number']}"}
        folder = review_folder(repo, f"pr-{pr['number']}")
        prepare_folder(folder, meta["key"])
        threads = pr_threads(repo, pr["number"])
    else:
        repo = repo_slug()
        branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()
        base_ref = default_branch()
        base = git("merge-base", "HEAD", base_ref).strip()
        key = f"html-review:{repo}@{branch}"
        folder = review_folder(repo, f"branch-{slug(branch)}")
        prepare_folder(folder, key)  # before the diff, so its .gitignore keeps the folder out of the untracked files
        patch = git("diff", "--no-color", "--no-ext-diff", "-M", base) + untracked_patch()
        meta = {"mode": "local", "repo": repo, "branch": branch, "base_branch": base_ref, "base": base,
                "head": git("rev-parse", "HEAD").strip(), "title": f"{branch} vs {base_ref}", "key": key}
        threads = []
    files = build_files(patch)
    review = read_json(folder / "review.json", {}) or {}
    versions = review.get("versions") or []
    last = read_json(folder / f"v{versions[-1]['n']}.json") if versions else None
    same = bool(last) and [(f["path"], f["hash"]) for f in last["files"]] == [(f["path"], f["hash"]) for f in files] \
        and last.get("meta", {}).get("head") == meta["head"]
    if same:
        n = versions[-1]["n"]
        last["threads"] = threads  # PR threads can change without a code change
        write_json(folder / f"v{n}.json", last)
    else:
        n = (versions[-1]["n"] + 1) if versions else 1
        write_json(folder / f"v{n}.json", {"n": n, "at": now, "meta": meta, "files": files, "threads": threads})
        (folder / f"v{n}.patch").write_text(patch, encoding="utf-8")
        versions.append({"n": n, "at": now, "head": meta["head"]})
    review.update({**meta, "versions": versions})
    write_json(folder / "review.json", review)
    llm_done = (folder / f"llm-v{n}.json").exists()
    print(json.dumps({
        "mode": meta["mode"], "key": meta["key"], "dir": str(folder), "version": n, "new_version": not same,
        "patch": str(folder / f"v{n}.patch"), "llm_file": str(folder / f"llm-v{n}.json"), "llm_written": llm_done,
        "needs_llm": [f["path"] for f in files if not llm_covers(folder, n, f)],
        "files": [{"path": f["path"], "status": f["status"], "add": f["add"], "del": f["del"]} for f in files],
        "threads": len(threads), **({"url": meta["url"]} if meta["mode"] == "pr" else {}),
    }, ensure_ascii=False, indent=1))


def load_versions(folder: Path) -> list[dict]:
    review = read_json(folder / "review.json")
    if not review:
        fail(f"{folder} is not a review folder (no review.json): run start first")
    out = []
    for v in review.get("versions") or []:
        data = read_json(folder / f"v{v['n']}.json")
        if data:
            out.append(data)
    if not out:
        fail(f"{folder} has no versions: run start first")
    return out


def llm_for_file(folder: Path, versions: list[dict], f: dict) -> tuple[dict | None, int | None]:
    """The newest LLM comments on this file written for a version in which the file had the same content."""
    for v in reversed(versions):
        same = next((x for x in v["files"] if x["path"] == f["path"] and x["hash"] == f["hash"]), None)
        if not same:
            continue
        llm = read_json(folder / f"llm-v{v['n']}.json") or {}
        entry = (llm.get("files") or {}).get(f["path"])
        if entry:
            return entry, v["n"]
    return None, None


def llm_covers(folder: Path, n: int, f: dict) -> bool:
    versions = [read_json(folder / f"v{i}.json") for i in range(1, n + 1)]
    return llm_for_file(folder, [v for v in versions if v], f)[0] is not None


def clean_findings(entry: dict, f: dict, prefix: str) -> list[dict]:
    new_lines = {r["r"]["n"] for h in f["hunks"] for r in side_rows(h) if r.get("r")}
    old_lines = {r["l"]["n"] for h in f["hunks"] for r in side_rows(h) if r.get("l")}
    out = []
    for i, x in enumerate(entry.get("findings") or []):
        if not isinstance(x, dict) or not str(x.get("text") or "").strip():
            continue
        side = "old" if x.get("side") == "old" else "new"
        line = x.get("line")
        if line is not None and line not in (old_lines if side == "old" else new_lines):
            line = None  # not in the diff: shown as a file comment
        start = x.get("start_line") if line is not None else None
        out.append({"id": f"{prefix}{i + 1}", "kind": x.get("kind") if x.get("kind") in KINDS else "note",
                    "side": side, "line": line, "start_line": start if isinstance(start, int) and start < line else None,
                    "text": str(x["text"]).strip()})
    return out


def cmd_render(folder: Path) -> None:
    versions = load_versions(folder)
    review = read_json(folder / "review.json")
    current = versions[-1]
    llm_now = read_json(folder / f"llm-v{current['n']}.json") or {}
    summary = llm_now.get("summary")
    if not summary:
        for v in reversed(versions[:-1]):
            summary = (read_json(folder / f"llm-v{v['n']}.json") or {}).get("summary")
            if summary:
                break
    by_path_old: dict[str, dict[str, list[str]]] = {}
    for v in versions[:-1]:
        for f in v["files"]:
            by_path_old.setdefault(f["path"], {})[f["hash"]] = patch_text(f)
    files = []
    for f in current["files"]:
        entry, from_v = llm_for_file(folder, versions, f)
        since = {}
        now_text = patch_text(f)
        for h, old_text in (by_path_old.get(f["path"]) or {}).items():
            if h != f["hash"]:
                since[h] = [ln for ln in difflib.unified_diff(old_text, now_text, lineterm="", n=2)][2:]
        files.append({
            "path": f["path"], "old_path": f.get("old_path"), "status": f["status"], "binary": f["binary"],
            "add": f["add"], "del": f["del"], "hash": f["hash"],
            "hunks": [{"header": h["header"], "old_start": h["old_start"], "new_start": h["new_start"],
                       "rows": side_rows(h)} for h in f["hunks"]],
            "summary": (entry or {}).get("summary", ""), "llm_version": from_v,
            "findings": clean_findings(entry or {}, f, f"{f['hash'][:8]}-") if entry else [],
            "since": since,
        })
    data = {
        "format": PAGE_FORMAT, "key": review["key"], "dir": str(folder), "mode": review["mode"],
        "meta": current["meta"], "version": current["n"], "at": current["at"],
        "versions": [{"n": v["n"], "at": v["at"]} for v in versions],
        "language": llm_now.get("language") or "", "summary": summary or "",
        "files": files, "threads": current.get("threads") or [],
    }
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    title = f"Review: {current['meta'].get('title') or review['key']}"
    html = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"UTF-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n"
        f"<meta name=\"html-review\" content=\"{PAGE_FORMAT}\">\n"
        f"<title>{escape(title)}</title>\n<link rel=\"stylesheet\" href=\"assets/review.css\">\n"
        f"<script defer src=\"{HLJS_URL}\" integrity=\"{HLJS_SRI}\" crossorigin=\"anonymous\" referrerpolicy=\"no-referrer\"></script>\n"
        "<script defer src=\"assets/review.js\"></script>\n</head>\n<body>\n"
        f"<script type=\"application/json\" id=\"review-data\">{blob}</script>\n"
        "<review-app></review-app>\n</body>\n</html>\n"
    )
    (folder / "assets").mkdir(exist_ok=True)
    for name in ASSETS:
        shutil.copyfile(ASSETS_DIR / name, folder / "assets" / name)
    (folder / "index.html").write_text(html, encoding="utf-8")
    print(json.dumps({"page": str(folder / "index.html"), "version": current["n"],
                      "open": f"open {open_path(folder / 'index.html')}"}, ensure_ascii=False))


def escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def open_path(p: Path) -> str:
    """Relative to the repo root when the page is in a repo: the container and the host see the repo at different paths."""
    top = run(["git", "-C", str(p.parent), "rev-parse", "--show-toplevel"], check=False).strip()
    if top:
        try:
            return shell_path(p.resolve().relative_to(Path(top).resolve()))
        except ValueError:
            pass
    return shell_path(p)


def shell_path(p: Path) -> str:
    s = str(p)
    h = str(Path.home())
    if s.startswith(h + os.sep):
        s = "~" + s[len(h):]
    return s if re.fullmatch(r"[~\w./@#+-]+", s) else "'" + s.replace("'", "'\\''") + "'"


def cmd_payload(folder: Path, comments: list) -> None:
    """Comments [{path, line, start_line?, side?: new|old, body} | {path, file: true, body}] -> pending review."""
    versions = load_versions(folder)
    review = read_json(folder / "review.json")
    if review.get("mode") != "pr":
        fail("payload is only for a pull request review")
    current = versions[-1]
    files = {f["path"]: f for f in current["files"]}
    out, rejected = [], []
    for c in comments:
        if not isinstance(c, dict) or not str(c.get("body") or "").strip():
            rejected.append({"comment": c, "reason": "needs a body"})
            continue
        f = files.get(c.get("path"))
        if not f:
            rejected.append({"comment": c, "reason": "file is not in the diff"})
            continue
        hunks = [[r for r in side_rows(h)] for h in f["hunks"]]
        if c.get("file"):
            first = next((r["r"]["n"] for rows in hunks for r in rows if r.get("r")), None)
            side = "RIGHT"
            if first is None:
                first = next((r["l"]["n"] for rows in hunks for r in rows if r.get("l")), None)
                side = "LEFT"
            if first is None:
                rejected.append({"comment": c, "reason": "file has no commentable line"})
                continue
            out.append({"path": f["path"], "line": first, "side": side, "body": c["body"].strip()})
            continue
        side = "LEFT" if c.get("side") == "old" else "RIGHT"
        key = "l" if side == "LEFT" else "r"
        line, start = c.get("line"), c.get("start_line")
        hunk_of = lambda n: next((i for i, rows in enumerate(hunks) if any(r.get(key) and r[key]["n"] == n for r in rows)), None)
        h_line = hunk_of(line)
        if h_line is None:
            rejected.append({"comment": c, "reason": f"line {line} ({'old' if side == 'LEFT' else 'new'} side) is not in the diff"})
            continue
        item = {"path": f["path"], "line": line, "side": side, "body": c["body"].strip()}
        if isinstance(start, int) and start < line:
            if hunk_of(start) != h_line:
                rejected.append({"comment": c, "reason": f"lines {start}-{line} are not in one hunk"})
                continue
            item.update({"start_line": start, "start_side": side})
        out.append(item)
    payload = {"commit_id": current["meta"]["head"], "comments": out}
    path = folder / f"payload-v{current['n']}.json"
    write_json(path, payload)
    print(json.dumps({
        "payload": str(path), "comments": len(out), "rejected": rejected,
        "command": f"gh api -X POST repos/{review['repo']}/pulls/{review['number']}/reviews --input {shell_path(path)}",
    }, ensure_ascii=False, indent=1))


def main(argv: list[str]) -> None:
    if not argv:
        sys.exit(__doc__)
    cmd, args = argv[0], argv[1:]
    if cmd == "start":
        cmd_start(args[0] if args else None)
    elif cmd == "render" and args:
        cmd_render(Path(args[0]).expanduser())
    elif cmd == "payload" and args:
        try:
            comments = json.load(sys.stdin)
        except ValueError as e:
            fail(f"stdin is not JSON: {e}")
        cmd_payload(Path(args[0]).expanduser(), comments if isinstance(comments, list) else [])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
