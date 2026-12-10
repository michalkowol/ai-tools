#!/usr/bin/env python3
"""risk-review: a code review page that sorts a change by risk, for a pull request or for local changes.

Subcommands:
  start [PR]        detect the mode, save the current diff as a new version when it changed, rate every file with
                    the rules (read, skim, skip or not rated), collect the CI checks and the intent data, print it
  render DIR        write DIR/index.html and DIR/assets/ from the versions and the LLM file
  payload DIR       read review comments (JSON on stdin), check them against the diff, write a pending review payload

Review folder: .risk-review/ in the root of the repo (one review per worktree), or
$RISK_REVIEW_HOME/<owner>/<repo>/pr-<n> or .../branch-<name> when the variable is set. Written only by this script:
  .gitignore        "*", so the folder ignores itself and never shows in git status or in the local diff
  review.json       mode, repo, PR, key and the list of versions
  v<N>.json         the diff of version N: files (hunks, a content hash, the level from the rules), the rules, checks
  v<N>.patch        the raw diff of version N, for the LLM
  intent-v<N>.json  what the script knows about the intent: PR title and body, linked issues, ticket keys, specs
  llm-v<N>.json     intent, evidence, design, levels and findings written for version N (by the agent)
  payload-v<N>.json the pending review payload built by `payload`
  index.html        the page; assets/ holds review.css and review.js

Levels: "read" (line by line), "skim" and "skip". Rules decide first: .agents/review-rules.toml from the base branch
(never from the change under review), then the built-in rules; the first rule that matches the path counts. A rule
that says "read" always holds. Otherwise a change with no content (a pure rename, whitespace only) is "skip", then
the level of the rule, then "skip" for a generated-file marker on an unchanged line. The LLM rates the files no rule
rated and can only raise a level; it never gives "skip". A file nobody rated is "read".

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
import tomllib
import urllib.parse
from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
ASSETS = ("review.css", "review.js")
PAGE_FORMAT = "1"
# highlight.js "common" build from jsDelivr, pinned with SRI; without it the page shows no syntax colours
HLJS_URL = "https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.12.0/build/highlight.min.js"
HLJS_SRI = "sha384-wjfDDhOPPdjtva8vWBhWeVprSpmxisEu5aYT3q1JyACqXpdKpo3PWZTMVq24MBix"
MAX_UNTRACKED_BYTES = 200_000
MAX_WORD_DIFF = 400
KINDS = ("bug", "risk", "q")
LEVELS = ("skip", "skim", "read")  # rising
RULES_FILE = ".agents/review-rules.toml"
SPLIT_ABOVE = 400


REPO_DIR = ".risk-review"


def review_folder(repo: str, leaf: str) -> Path:
    """.risk-review in the repo root (cwd after start's chdir); RISK_REVIEW_HOME keeps one folder per review."""
    base = os.environ.get("RISK_REVIEW_HOME")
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


# ---------------------------------------------------------------- rules and levels

BUILTIN_RULES = [
    {"name": "lockfiles", "level": "skip", "reason": "Lockfile, written by the package manager.",
     "paths": ["package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb",
               "poetry.lock", "uv.lock", "Pipfile.lock", "Cargo.lock", "Gemfile.lock", "composer.lock", "go.sum",
               "gradle.lockfile", "flake.lock", "*.lock"]},
    {"name": "generated", "level": "skip", "reason": "Generated, not written by hand.",
     "paths": ["**/generated/**", "**/__generated__/**", "*.min.js", "*.min.css", "*.pb.go", "*_pb2.py", "*_pb2.pyi",
               "*.g.dart", "*.generated.*"]},
    {"name": "security", "level": "read", "reason": "Security: auth, permissions, secrets, cryptography.",
     "paths": ["**/auth/**", "**/authn/**", "**/authz/**", "**/oauth/**", "**/security/**", "**/permissions/**",
               "**/crypto/**", "**/secrets/**", "*permission*", "*secret*", "*credential*", "*password*", "*oauth*",
               "*jwt*", "*login*", "*authoriz*", "*authentic*", "CODEOWNERS"]},
    {"name": "data-and-money", "level": "read",
     "reason": "Data and money: migrations, schema changes, billing and payments, user data.",
     "paths": ["**/migrations/**", "**/migration/**", "**/db/migrate/**", "*.sql", "schema.*", "*.prisma",
               "**/billing/**", "**/payments/**", "**/payment/**", "**/invoices/**", "**/pricing/**", "*billing*",
               "*payment*", "*invoice*"]},
    {"name": "infrastructure", "level": "read",
     "reason": "Infrastructure: CI, deploy, environment configuration, dependencies.",
     "paths": [".github/workflows/**", ".github/actions/**", ".github/dependabot.yml", ".gitlab-ci.yml",
               ".circleci/**", "Jenkinsfile*", "Dockerfile*", "docker-compose*", "*.tf", "*.tfvars", "**/terraform/**",
               "**/helm/**", "**/k8s/**", "**/kubernetes/**", "**/deploy/**", "**/infra/**",
               ".env*", "application*.yml", "application*.yaml",
               "application*.properties", "package.json", "pyproject.toml", "requirements*.txt", "Pipfile",
               "build.gradle*", "settings.gradle*", "libs.versions.toml", "pom.xml", "go.mod", "Cargo.toml",
               "Gemfile", "composer.json"]},
    {"name": "contracts", "level": "read",
     "reason": "Contracts: public API, event and message formats, shared libraries.",
     "paths": ["*openapi*", "*swagger*", "*asyncapi*", "*.proto", "*.graphql", "*.graphqls", "*.avsc",
               "**/contracts/**"]},
]
INDENT_SENSITIVE = {"py", "pyi", "yml", "yaml", "mk", "haml", "pug", "slim", "coffee", "nim", "fs", "fsx", "hs",
                    "sass", "styl", "makefile", "gnumakefile"}
GENERATED_MARK = re.compile(r"@generated|DO NOT EDIT|Code generated by|auto-?generated", re.IGNORECASE)
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|specs?|testing)/|(^|/)test_[^/]*$|[._-](test|spec)\.[^/]+$"
                       r"|[a-z0-9](Tests?|Spec|IT)\.[A-Za-z]+$")
TICKET = re.compile(r"\b[A-Z][A-Z0-9]{1,9}-\d+\b")
SPEC_REF = re.compile(r"\.agents/docs/specs/[\w./-]+\.html")


def glob_re(pattern: str) -> re.Pattern:
    """Like .gitignore: ** crosses folders, * and ? stay in one, a pattern without / matches the name anywhere."""
    p = pattern.strip().lstrip("/")
    if "/" not in p:
        p = "**/" + p
    out, i = "", 0
    while i < len(p):
        if p.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif p.startswith("**", i):
            out, i = out + ".*", i + 2
        elif p[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif p[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(p[i]), i + 1
    return re.compile(out + r"\Z", re.IGNORECASE)


def compile_rules(rules: list[dict]) -> list[dict]:
    return [{**r, "_re": [glob_re(p) for p in r["paths"]]} for r in rules]


def parse_rules(text: str | None) -> dict:
    """.agents/review-rules.toml -> {file, split_above, rules, error}; a rule that is not valid is left out."""
    out = {"file": text is not None, "split_above": SPLIT_ABOVE, "rules": [], "error": None}
    if text is None:
        return out
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        out["error"] = f"{RULES_FILE} is not valid TOML: {e}"
        return out
    n = data.get("split_above")
    if isinstance(n, int) and not isinstance(n, bool) and n > 0:
        out["split_above"] = n
    elif n is not None:
        out["error"] = "split_above must be a number above 0"
    rules = data.get("rule", [])
    if not isinstance(rules, list):
        out["error"] = "rules are written as [[rule]] tables"
        return out
    for i, r in enumerate(rules):
        paths = r.get("paths") if isinstance(r, dict) else None
        if not isinstance(r, dict) or r.get("level") not in LEVELS or not isinstance(paths, list) or not paths \
                or not all(isinstance(x, str) and x.strip() for x in paths):
            out["error"] = f"rule {i + 1} needs level (read, skim or skip) and paths"
            continue
        out["rules"].append({"name": str(r.get("name") or f"rule {i + 1}"), "level": r["level"], "paths": paths,
                             "reason": str(r.get("reason") or "")})
    return out


def repo_rules_text(meta: dict) -> str | None:
    """The rules file as it is on the base branch: the change under review never supplies its own rules."""
    if meta["mode"] == "pr":
        ref = urllib.parse.quote(meta["base_branch"], safe="")
        p = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw",
                            f"repos/{meta['repo']}/contents/{RULES_FILE}?ref={ref}"], capture_output=True, text=True)
        return p.stdout if p.returncode == 0 else None
    p = subprocess.run(["git", "show", f"{meta['base']}:{RULES_FILE}"], capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else None


def whitespace_only(f: dict) -> bool:
    """Every hunk has the same words in the same order on both sides, so only the amount of whitespace and the line
    breaks differ (whitespace that appears or disappears between two characters is a change). Where indentation
    carries meaning (Python, YAML, Makefile ...) only trailing whitespace and blank lines may differ."""
    strict = f["path"].rsplit("/", 1)[-1].lower().rsplit(".", 1)[-1] in INDENT_SENSITIVE
    for h in f["hunks"]:
        old = [ln["s"] for ln in h["lines"] if ln["t"] == "del"]
        new = [ln["s"] for ln in h["lines"] if ln["t"] == "add"]
        if strict:
            same = [x.rstrip() for x in old if x.strip()] == [x.rstrip() for x in new if x.strip()]
        else:
            same = " ".join(old).split() == " ".join(new).split()
        if not same:
            return False
    return bool(f["hunks"])


def generated_marker(f: dict) -> bool:
    """A generated-file marker in the first lines of the file, on lines the change did not touch: a marker the
    change itself adds does not count, or a change could hide behind it."""
    first = f["hunks"][0]["lines"] if f["hunks"] else []
    return any(ln["t"] == "ctx" and ln["n"] <= 5 and GENERATED_MARK.search(ln["s"]) for ln in first)


def rate(f: dict, repo_rules: list[dict], builtin: list[dict]) -> dict:
    """The level the rules give a file: {level: read | skim | skip | None (not rated), source, reason}."""
    paths = {f["path"], f.get("old_path") or f["path"]}
    if RULES_FILE in paths:
        return {"level": "read", "source": "built-in:rules-file", "reason": "Changes the review rules of this repo."}
    rule = next(({"level": r["level"], "source": f"{origin}:{r['name']}", "reason": r["reason"]}
                 for origin, rules in (("rule", repo_rules), ("built-in", builtin)) for r in rules
                 if any(rx.match(p) for rx in r["_re"] for p in paths)), None)
    if rule and rule["level"] == "read":
        return rule  # a rule that says "read" holds, also for a rename or a whitespace-only change
    if not f["binary"]:
        if f["status"] == "renamed" and not f["hunks"]:
            return {"level": "skip", "source": "mechanical:rename", "reason": "Renamed, content unchanged."}
        if whitespace_only(f):
            return {"level": "skip", "source": "mechanical:whitespace", "reason": "Whitespace-only change."}
    if rule:
        return rule
    if not f["binary"] and generated_marker(f):
        return {"level": "skip", "source": "mechanical:generated", "reason": "Marked as generated in the file header."}
    return {"level": None, "source": "", "reason": ""}


def final_level(det: dict, entry: dict | None) -> dict:
    """The LLM rates what no rule rated and can raise a level. It never lowers one and never gives "skip"."""
    llm = (entry or {}).get("level")
    llm = llm if llm in ("skim", "read") else None
    why = str((entry or {}).get("reason") or "").strip()
    if det.get("level") is None:
        if llm:
            return {"level": llm, "source": "llm", "reason": why}
        return {"level": "read", "source": "default", "reason": "Not rated by a rule or by the LLM, so read it."}
    if llm and LEVELS.index(llm) > LEVELS.index(det["level"]):
        return {"level": llm, "source": "llm-raised", "reason": why or "Raised by the LLM.",
                "rule": f"{det['source']} gave {det['level']}"}
    return {"level": det["level"], "source": det["source"], "reason": det["reason"]}


def rate_files(files: list[dict], rules: dict) -> None:
    repo_rules, builtin = compile_rules(rules["rules"]), compile_rules(BUILTIN_RULES)
    for f in files:
        f["det"] = rate(f, repo_rules, builtin)
        f["is_test"] = bool(TEST_PATH.search(f["path"]))


def intent_data(meta: dict, files: list[dict], pr: dict | None) -> dict:
    """What the script can tell about the intent of the change. All of it is data for the agent to read."""
    branch = meta.get("head_branch") or meta.get("branch") or ""
    out = {"mode": meta["mode"], "branch": branch}
    texts = [meta.get("title") or ""]
    if pr:
        out.update({"title": pr.get("title") or "", "body": pr.get("body") or "", "url": pr.get("url"),
                    "issues": pr.get("issues") or []})
        texts.append(out["body"])
    else:
        log = git("log", "--format=%s", f"{meta['base']}..HEAD", check=False)
        out["commits"] = [x for x in log.split("\n") if x][:50]
        texts += out["commits"]
    keys = [k.upper() for k in re.findall(r"\b[A-Za-z][A-Za-z0-9]{1,9}-\d+\b", branch)]
    keys += [k for t in texts for k in TICKET.findall(t)]
    out["ticket_candidates"] = list(dict.fromkeys(keys))
    specs = [m for t in texts for m in SPEC_REF.findall(t)] + [f["path"] for f in files if SPEC_REF.fullmatch(f["path"])]
    out["specs"] = sorted(set(specs))
    return out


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
        "--json", "number,url,title,body,state,headRefName,baseRefName,headRefOid,statusCheckRollup"]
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


ISSUES_QUERY = ("query($owner: String!, $name: String!, $number: Int!) { repository(owner: $owner, name: $name) { "
                "pullRequest(number: $number) { closingIssuesReferences(first: 20) { nodes { number url title } } } } }")


def pr_issues(repo: str, number: int) -> list[dict]:
    """The issues the PR closes. Read through GraphQL: older gh has no such field in `pr view --json`."""
    owner, name = repo.split("/", 1)
    p = subprocess.run(["gh", "api", "graphql", "-f", f"query={ISSUES_QUERY}", "-f", f"owner={owner}",
                        "-f", f"name={name}", "-F", f"number={number}"], capture_output=True, text=True)
    try:
        nodes = json.loads(p.stdout)["data"]["repository"]["pullRequest"]["closingIssuesReferences"]["nodes"]
    except (ValueError, KeyError, TypeError):
        return []
    return [{"number": i.get("number"), "url": i.get("url"), "title": i.get("title") or ""}
            for i in nodes or [] if isinstance(i, dict)]


CHECK_STATE = {"SUCCESS": "pass", "NEUTRAL": "skipping", "SKIPPED": "skipping", "FAILURE": "fail", "ERROR": "fail",
               "TIMED_OUT": "fail", "ACTION_REQUIRED": "fail", "STARTUP_FAILURE": "fail", "CANCELLED": "cancel"}


def pr_checks(rollup) -> list[dict] | None:
    """statusCheckRollup of `gh pr view` -> [{name, state: pass | fail | pending | skipping | cancel, url}],
    or None when GitHub reports no checks."""
    out = []
    for c in rollup if isinstance(rollup, list) else []:
        if not isinstance(c, dict):
            continue
        if c.get("__typename") == "StatusContext" or "context" in c:
            name, result, url = c.get("context"), c.get("state"), c.get("targetUrl")
        else:
            name = " / ".join(x for x in (c.get("workflowName"), c.get("name")) if x)
            result = c.get("conclusion") if c.get("status") == "COMPLETED" else None
            url = c.get("detailsUrl")
        out.append({"name": name or "?", "state": CHECK_STATE.get(str(result or "").upper(), "pending"), "url": url})
    return out or None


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
                "key": f"risk-review:{repo}#{pr['number']}"}
        folder = review_folder(repo, f"pr-{pr['number']}")
        prepare_folder(folder, meta["key"])
        threads = pr_threads(repo, pr["number"])
        checks = pr_checks(pr.get("statusCheckRollup"))
        pr["issues"] = pr_issues(repo, pr["number"])
    else:
        repo = repo_slug()
        branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()
        base_ref = default_branch()
        base = git("merge-base", "HEAD", base_ref).strip()
        key = f"risk-review:{repo}@{branch}"
        folder = review_folder(repo, f"branch-{slug(branch)}")
        prepare_folder(folder, key)  # before the diff, so its .gitignore keeps the folder out of the untracked files
        patch = git("diff", "--no-color", "--no-ext-diff", "-M", base) + untracked_patch()
        meta = {"mode": "local", "repo": repo, "branch": branch, "base_branch": base_ref, "base": base,
                "head": git("rev-parse", "HEAD").strip(), "title": f"{branch} vs {base_ref}", "key": key}
        threads, checks = [], None
    files = build_files(patch)
    rules = parse_rules(repo_rules_text(meta))
    rate_files(files, rules)
    review = read_json(folder / "review.json", {}) or {}
    versions = review.get("versions") or []
    last = read_json(folder / f"v{versions[-1]['n']}.json") if versions else None
    same = bool(last) and [(f["path"], f["hash"]) for f in last["files"]] == [(f["path"], f["hash"]) for f in files] \
        and last.get("meta", {}).get("head") == meta["head"]
    if same:
        n = versions[-1]["n"]
        # PR threads, checks and the rules on the base branch can change without a code change
        last.update({"threads": threads, "checks": checks, "rules": rules, "files": files})
        write_json(folder / f"v{n}.json", last)
    else:
        n = (versions[-1]["n"] + 1) if versions else 1
        write_json(folder / f"v{n}.json", {"n": n, "at": now, "meta": meta, "files": files, "threads": threads,
                                           "checks": checks, "rules": rules})
        (folder / f"v{n}.patch").write_text(patch, encoding="utf-8")
        versions.append({"n": n, "at": now, "head": meta["head"]})
    review.update({**meta, "versions": versions})
    write_json(folder / "review.json", review)
    write_json(folder / f"intent-v{n}.json", intent_data(meta, files, pr))
    llm_now = read_json(folder / f"llm-v{n}.json") or {}
    print(json.dumps({
        "mode": meta["mode"], "key": meta["key"], "dir": str(folder), "version": n, "new_version": not same,
        "patch": str(folder / f"v{n}.patch"), "intent_file": str(folder / f"intent-v{n}.json"),
        "llm_file": str(folder / f"llm-v{n}.json"), "llm_written": bool(llm_now),
        "needs_overview": not any(llm_now.get(k) for k in OVERVIEW),
        # "skip" files need no entry: the agent writes one only to raise the level
        "needs_llm": [f["path"] for f in files if f["det"]["level"] != "skip" and not llm_covers(folder, n, f)],
        "not_rated": [f["path"] for f in files if f["det"]["level"] is None],
        "files": [{"path": f["path"], "status": f["status"], "add": f["add"], "del": f["del"], "test": f["is_test"],
                   "level": f["det"]["level"], "source": f["det"]["source"]} for f in files],
        "rules": {"file": RULES_FILE if rules["file"] else None, "from": meta["base_branch"],
                  "error": rules["error"], "split_above": rules["split_above"]},
        "read_lines": sum(f["add"] + f["del"] for f in files if f["det"]["level"] == "read"),
        "checks": None if checks is None else {s: sum(1 for c in checks if c["state"] == s)
                                                for s in sorted({c["state"] for c in checks})},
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


def clean_findings(entry: dict, f: dict, prefix: str) -> tuple[list[dict], int]:
    """Findings that may reach the page: bug and risk with evidence, and questions. Returns them and how many
    were dropped (another kind, or a bug or risk the agent did not confirm with evidence)."""
    new_lines = {r["r"]["n"] for h in f["hunks"] for r in side_rows(h) if r.get("r")}
    old_lines = {r["l"]["n"] for h in f["hunks"] for r in side_rows(h) if r.get("l")}
    out, dropped = [], 0
    for i, x in enumerate(entry.get("findings") or []):
        if not isinstance(x, dict) or not str(x.get("text") or "").strip():
            continue
        evidence = str(x.get("evidence") or "").strip()
        if x.get("kind") not in KINDS or (x["kind"] != "q" and not evidence):
            dropped += 1
            continue
        side = "old" if x.get("side") == "old" else "new"
        line = x.get("line")
        if line is not None and line not in (old_lines if side == "old" else new_lines):
            line = None  # not in the diff: shown as a file comment
        start = x.get("start_line") if line is not None else None
        out.append({"id": f"{prefix}{i + 1}", "kind": x["kind"], "side": side, "line": line,
                    "start_line": start if isinstance(start, int) and start < line else None,
                    "text": str(x["text"]).strip(), "evidence": evidence})
    return out, dropped


def clean_risky(entry: dict, f: dict) -> list[dict]:
    """The risky parts of a file: line ranges of the new side that touch the diff."""
    new_lines = {r["r"]["n"] for h in f["hunks"] for r in side_rows(h) if r.get("r")}
    out = []
    for x in entry.get("risky") or []:
        if not isinstance(x, dict) or not isinstance(x.get("line"), int):
            continue
        end = x["end_line"] if isinstance(x.get("end_line"), int) and x["end_line"] >= x["line"] else x["line"]
        if any(x["line"] <= n <= end for n in new_lines):
            out.append({"line": x["line"], "end_line": end, "text": str(x.get("text") or "").strip()})
    return out


OVERVIEW = ("intent", "evidence", "design")


def _texts(v, limit: int = 60) -> list[str]:
    return [str(x).strip() for x in (v if isinstance(v, list) else []) if isinstance(x, (str, int, float)) and str(x).strip()][:limit]


def _dicts(v, limit: int = 60) -> list[dict]:
    return [x for x in (v if isinstance(v, list) else []) if isinstance(x, dict)][:limit]


def _text(v) -> str:
    return str(v).strip() if isinstance(v, (str, int, float)) else ""


def clean_overview(llm: dict) -> dict:
    """The parts of the LLM file about the whole change, reduced to the fields the page shows."""
    part = lambda k: llm.get(k) if isinstance(llm.get(k), dict) else {}
    intent, evidence, design = part("intent"), part("evidence"), part("design")
    return {
        "intent": {
            "summary": _text(intent.get("summary")),
            "matches": intent.get("matches") if intent.get("matches") in ("yes", "partly", "no") else "",
            "verdict": _text(intent.get("verdict")),
            "sources": [{"label": _text(x.get("label")), "url": _text(x.get("url")), "read": x.get("read") is not False,
                         "note": _text(x.get("note"))} for x in _dicts(intent.get("sources")) if _text(x.get("label"))],
            "beyond": _texts(intent.get("beyond")), "missing": _texts(intent.get("missing")),
            "checklist": [{"text": _text(x.get("text")), "source": _text(x.get("source")),
                           "state": x.get("state") if x.get("state") in ("done", "missing", "unclear") else "unclear"}
                          for x in _dicts(intent.get("checklist")) if _text(x.get("text"))],
        } if intent else None,
        "evidence": {
            "behaviours": [{"text": _text(x.get("text")), "tests": _texts(x.get("tests")), "files": _texts(x.get("files"))}
                           for x in _dicts(evidence.get("behaviours")) if _text(x.get("text"))],
            "tests": [{"path": _text(x.get("path")), "verdict": "weak" if x.get("verdict") == "weak" else "ok",
                       "note": _text(x.get("note"))} for x in _dicts(evidence.get("tests")) if _text(x.get("path"))],
        } if evidence else None,
        "design": {
            "text": _text(design.get("text")),
            "questions": [{"q": _text(x.get("q")), "a": _text(x.get("a"))} for x in _dicts(design.get("questions"))
                          if _text(x.get("q")) and _text(x.get("a"))][:3],
        } if design else None,
    }


def clean_split(llm: dict) -> list[dict]:
    return [{"title": _text(x.get("title")), "why": _text(x.get("why")), "files": _texts(x.get("files"), 200)}
            for x in _dicts(llm.get("split"), 12) if _text(x.get("title"))]


def cmd_render(folder: Path) -> None:
    versions = load_versions(folder)
    review = read_json(folder / "review.json")
    current = versions[-1]
    llm_now = read_json(folder / f"llm-v{current['n']}.json") or {}
    # The parts about the whole change come from the newest LLM file that has them.
    overview_src, overview_v, summary = {}, None, llm_now.get("summary")
    for v in reversed(versions):
        llm = llm_now if v["n"] == current["n"] else (read_json(folder / f"llm-v{v['n']}.json") or {})
        if overview_v is None and any(llm.get(k) for k in OVERVIEW):
            overview_src, overview_v = llm, v["n"]
        summary = summary or llm.get("summary")
    by_path_old: dict[str, dict[str, list[str]]] = {}
    for v in versions[:-1]:
        for f in v["files"]:
            by_path_old.setdefault(f["path"], {})[f["hash"]] = patch_text(f)
    rules = current.get("rules") or parse_rules(None)
    files, dropped, default_read = [], 0, []
    for f in current["files"]:
        entry, from_v = llm_for_file(folder, versions, f)
        level = final_level(f.get("det") or {"level": None, "source": "", "reason": ""}, entry)
        if level["source"] == "default":
            default_read.append(f["path"])
        findings, lost = clean_findings(entry, f, f"{f['hash'][:8]}-") if entry else ([], 0)
        dropped += lost
        since = {}
        now_text = patch_text(f)
        for h, old_text in (by_path_old.get(f["path"]) or {}).items():
            if h != f["hash"]:
                since[h] = [ln for ln in difflib.unified_diff(old_text, now_text, lineterm="", n=2)][2:]
        files.append({
            "path": f["path"], "old_path": f.get("old_path"), "status": f["status"], "binary": f["binary"],
            "add": f["add"], "del": f["del"], "hash": f["hash"], "is_test": bool(f.get("is_test")),
            "level": level["level"], "source": level["source"], "reason": level["reason"], "rule": level.get("rule", ""),
            "risky": clean_risky(entry, f) if entry else [],
            "hunks": [{"header": h["header"], "old_start": h["old_start"], "new_start": h["new_start"],
                       "rows": side_rows(h)} for h in f["hunks"]],
            "summary": _text((entry or {}).get("summary")), "llm_version": from_v, "findings": findings,
            "since": since,
        })
    order = {"read": 0, "skim": 1, "skip": 2}
    files.sort(key=lambda f: (order[f["level"]], not f["is_test"]))  # stable: tests first, then the diff order
    read_lines = sum(f["add"] + f["del"] for f in files if f["level"] == "read")
    split = clean_split(llm_now)
    data = {
        "format": PAGE_FORMAT, "key": review["key"], "dir": str(folder), "mode": review["mode"],
        "meta": current["meta"], "version": current["n"], "at": current["at"],
        "versions": [{"n": v["n"], "at": v["at"]} for v in versions],
        "language": llm_now.get("language") or "", "summary": _text(summary),
        "overview_version": overview_v, **clean_overview(overview_src),
        "rules": {"file": RULES_FILE if rules.get("file") else None, "error": rules.get("error"),
                  "from": current["meta"].get("base_branch")},
        "read_lines": read_lines, "split_above": rules.get("split_above") or SPLIT_ABOVE, "split": split,
        "checks": current.get("checks"), "files": files, "threads": current.get("threads") or [],
    }
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    title = f"Risk review: {current['meta'].get('title') or review['key']}"
    html = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"UTF-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n"
        f"<meta name=\"risk-review\" content=\"{PAGE_FORMAT}\">\n"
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
    print(json.dumps({
        "page": str(folder / "index.html"), "version": current["n"],
        "levels": {k: sum(1 for f in files if f["level"] == k) for k in ("read", "skim", "skip")},
        "read_lines": read_lines,
        "split": {"limit": data["split_above"], "over": read_lines > data["split_above"], "proposal": bool(split)},
        "dropped_findings": dropped, "read_by_default": default_read,
        "open": f"open {open_path(folder / 'index.html')}",
    }, ensure_ascii=False))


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
