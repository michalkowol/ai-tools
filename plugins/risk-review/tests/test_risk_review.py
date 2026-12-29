import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "risk_review.py"
sys.path.insert(0, str(SCRIPT.parent))

import risk_review as rr  # noqa: E402

PATCH = """diff --git a/app.py b/app.py
index 1111111..2222222 100644
--- a/app.py
+++ b/app.py
@@ -1,4 +1,5 @@ def main():
 import os
-x = compute(1)
+x = compute(2)
+--- not a header
 print(x)

@@ -20,2 +21,2 @@ def tail():
-old = 1
+new = 1
 end()
\\ No newline at end of file
diff --git a/img.png b/img.png
new file mode 100644
Binary files /dev/null and b/img.png differ
diff --git a/a.txt b/b.txt
similarity index 90%
rename from a.txt
rename to b.txt
"""


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def one_file(path, old, new, context=(), status_lines=""):
    """A patch of one file with one hunk: context lines first, then the old lines replaced by the new ones."""
    body = [f" {x}" for x in context] + [f"-{x}" for x in old] + [f"+{x}" for x in new]
    head = f"@@ -1,{len(context) + len(old)} +1,{len(context) + len(new)} @@"
    return f"diff --git a/{path} b/{path}\n{status_lines}--- a/{path}\n+++ b/{path}\n{head}\n" + "\n".join(body) + "\n"


def rated(patch, repo_rules=()):
    files = rr.build_files(patch)
    rr.rate_files(files, {"rules": list(repo_rules)})
    return {f["path"]: f["det"] for f in files}


FAKE_GH = r"""#!/usr/bin/env python3
import json, os, subprocess, sys
a = sys.argv[1:]
pr = json.load(open(os.path.join(os.environ["FAKE_GH"], "pr.json")))
if a[:2] == ["pr", "view"]:
    n = int(a[2].rstrip("/").split("/")[-1])
    print(json.dumps({**pr, "number": n, "url": f"https://github.com/org/repo/pull/{n}", "state": "OPEN",
                      "headRefOid": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()}))
elif a[:2] == ["pr", "diff"]:
    sys.stdout.write(subprocess.run(["git", "diff", "--no-color", "-M", pr["baseRefName"]], capture_output=True, text=True).stdout)
elif a[:1] == ["api"] and "/contents/" in a[-1]:
    path, ref = a[-1].split("/contents/", 1)[1].split("?ref=")
    sys.exit(subprocess.run(["git", "show", f"{ref}:{path}"]).returncode)
elif a[:2] == ["api", "graphql"]:
    print("{}")
else:
    print("[]")
"""


def fake_gh(root, pr):
    """A gh on PATH that answers from the git repo in the working directory: the PR is the branch against main."""
    bin_dir = Path(root) / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(FAKE_GH)
    (bin_dir / "gh").chmod(0o755)
    (Path(root) / "pr.json").write_text(json.dumps(pr))
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "FAKE_GH": str(root)}


def page_data(folder):
    return json.loads((Path(folder) / "index.html").read_text().split('id="review-data">')[1].split("</script>")[0])


class ParseTest(unittest.TestCase):
    def test_hunks_binary_rename_and_dash_lines(self):
        files = rr.parse_patch(PATCH)
        self.assertEqual([(f["path"], f["status"], f["binary"]) for f in files],
                         [("app.py", "modified", False), ("img.png", "added", True), ("b.txt", "renamed", False)])
        self.assertEqual(files[2]["old_path"], "a.txt")
        first, second = files[0]["hunks"]
        self.assertEqual([(ln["t"], ln["o"], ln["n"], ln["s"]) for ln in first["lines"]], [
            ("ctx", 1, 1, "import os"), ("del", 2, None, "x = compute(1)"), ("add", None, 2, "x = compute(2)"),
            ("add", None, 3, "--- not a header"), ("ctx", 3, 4, "print(x)"), ("ctx", 4, 5, "")])
        self.assertEqual(first["header"], "def main():")
        self.assertEqual([ln["t"] for ln in second["lines"]], ["del", "add", "ctx"])

    def test_hash_ignores_line_numbers(self):
        a = rr.build_files(PATCH)[0]["hash"]
        b = rr.build_files(PATCH.replace("@@ -20,2 +21,2 @@", "@@ -30,2 +31,2 @@"))[0]["hash"]
        c = rr.build_files(PATCH.replace("+new = 1", "+new = 2"))[0]["hash"]
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)


class RulesTest(unittest.TestCase):
    def test_globs_work_like_gitignore(self):
        hit = lambda pattern, path: bool(rr.glob_re(pattern).match(path))
        self.assertTrue(hit("**/auth/**", "src/auth/guard.py"))
        self.assertTrue(hit("**/auth/**", "auth/guard.py"))
        self.assertFalse(hit("**/auth/**", "src/author.py"))
        self.assertTrue(hit("*.lock", "deep/down/yarn.lock"))       # no slash: the name in any folder
        self.assertTrue(hit("docs/*.md", "docs/a.md"))
        self.assertFalse(hit("docs/*.md", "docs/deep/a.md"))        # * stays in one folder
        self.assertFalse(hit("docs/*.md", "src/docs/a.md"))         # a slash anchors the pattern at the root
        self.assertTrue(hit("docs/**", "docs/deep/a.md"))
        self.assertTrue(hit("Dockerfile*", "svc/dockerfile.dev"))   # case does not matter
        self.assertFalse(hit("*.sql", "a.sqlite"))

    def test_rules_file(self):
        # split_above is a key of older versions: ignored, not an error
        out = rr.parse_rules('split_above = 150\n[[rule]]\nname = "ui"\nlevel = "skim"\npaths = ["ui/**"]\nreason = "R"\n')
        self.assertEqual((out["file"], out["error"]), (True, None))
        self.assertEqual(out["rules"], [{"name": "ui", "level": "skim", "paths": ["ui/**"], "reason": "R"}])
        self.assertEqual(rr.parse_rules(None), {"file": False, "rules": [], "error": None})

    def test_a_broken_rule_is_left_out_and_reported(self):
        out = rr.parse_rules('[[rule]]\nlevel = "ignore"\npaths = ["a/**"]\n[[rule]]\nlevel = "read"\npaths = ["b/**"]\n')
        self.assertEqual([r["paths"] for r in out["rules"]], [["b/**"]])
        self.assertIn("rule 1", out["error"])
        broken = rr.parse_rules("[[rule]\nlevel = ")
        self.assertEqual(broken["rules"], [])
        self.assertIn("not valid TOML", broken["error"])

    def test_builtin_rules(self):
        patch = "".join(one_file(p, ["a = 1"], ["a = 2"]) for p in (
            "src/auth/guard.py", "db/migrations/0002_add.py", ".github/workflows/ci.yml", "api/openapi.yaml",
            "package-lock.json", "src/generated/client.ts", "src/view.py", ".agents/review-rules.toml"))
        got = {p: (d["level"], d["source"]) for p, d in rated(patch).items()}
        self.assertEqual(got, {
            "src/auth/guard.py": ("read", "built-in:security"),
            "db/migrations/0002_add.py": ("read", "built-in:data-and-money"),
            ".github/workflows/ci.yml": ("read", "built-in:infrastructure"),
            "api/openapi.yaml": ("read", "built-in:contracts"),
            "package-lock.json": ("skip", "built-in:lockfiles"),
            "src/generated/client.ts": ("skip", "built-in:generated"),
            "src/view.py": (None, ""),
            ".agents/review-rules.toml": ("read", "built-in:rules-file"),
        })

    def test_repo_rules_come_first_and_the_first_match_counts(self):
        rules = [{"name": "fixtures", "level": "skim", "paths": ["**/auth/fixtures/**"], "reason": "F"},
                 {"name": "views", "level": "read", "paths": ["src/view.py"], "reason": "V"},
                 {"name": "all", "level": "skim", "paths": ["src/**"], "reason": "A"},
                 {"name": "toml", "level": "skip", "paths": ["*.toml"], "reason": "T"}]
        patch = "".join(one_file(p, ["a = 1"], ["a = 2"]) for p in (
            "src/auth/fixtures/users.py", "src/auth/guard.py", "src/view.py", ".agents/review-rules.toml"))
        got = {p: (d["level"], d["source"]) for p, d in rated(patch, rules).items()}
        self.assertEqual(got, {
            "src/auth/fixtures/users.py": ("skim", "rule:fixtures"),
            "src/auth/guard.py": ("skim", "rule:all"),            # the repo refines the built-in rules
            "src/view.py": ("read", "rule:views"),
            ".agents/review-rules.toml": ("read", "built-in:rules-file"),  # no rule lowers the rules file itself
        })

    def test_mechanical_changes_are_skip(self):
        rename = "diff --git a/old.txt b/new.txt\nsimilarity index 100%\nrename from old.txt\nrename to new.txt\n"
        patch = (rename
                 + one_file("fmt.js", ["if (a) { b() }"], ["if (a) {", "    b()", "}"])
                 + one_file("real.js", ["if (a) { b() }"], ["if (a) { c() }"])
                 + one_file("glued.js", ["return x"], ["returnx"])
                 + one_file("indent.py", ["x = 1", "    y = 2"], ["x = 1", "y = 2"])
                 + one_file("trail.py", ["x = 1   ", "", "y = 2"], ["x = 1", "y = 2"]))
        got = {p: (d["level"], d["source"]) for p, d in rated(patch).items()}
        self.assertEqual(got, {
            "new.txt": ("skip", "mechanical:rename"),
            "fmt.js": ("skip", "mechanical:whitespace"),
            "real.js": (None, ""),
            "glued.js": (None, ""),                                # whitespace that disappears is a change
            "indent.py": (None, ""),                               # indentation carries meaning in Python
            "trail.py": ("skip", "mechanical:whitespace"),
        })

    def test_a_read_rule_holds_for_mechanical_changes(self):
        rename = ("diff --git a/db/migrations/0002_a.sql b/db/migrations/0001_a.sql\nsimilarity index 100%\n"
                  "rename from db/migrations/0002_a.sql\nrename to db/migrations/0001_a.sql\n")
        moved_out = ("diff --git a/src/auth/guard.py b/src/guard.py\nsimilarity index 100%\n"
                     "rename from src/auth/guard.py\nrename to src/guard.py\n")
        patch = rename + moved_out + one_file("src/auth/token.js", ["a( b )"], ["a(b)"])
        got = {p: (d["level"], d["source"]) for p, d in rated(patch).items()}
        self.assertEqual(got, {
            "db/migrations/0001_a.sql": ("read", "built-in:data-and-money"),
            "src/guard.py": ("read", "built-in:security"),         # the old path matches too
            "src/auth/token.js": ("read", "built-in:security"),
        })

    def test_generated_marker_counts_only_on_an_unchanged_line(self):
        patch = (one_file("client.ts", ["a = 1"], ["a = 2"], context=["// Code generated by tool. DO NOT EDIT."])
                 + one_file("sneaky.ts", ["a = 1"], ["// @generated", "a = evil()"])
                 + one_file("late.ts", ["a = 1"], ["a = 2"], context=["x"] * 5 + ["// @generated"]))
        got = {p: (d["level"], d["source"]) for p, d in rated(patch).items()}
        self.assertEqual(got, {"client.ts": ("skip", "mechanical:generated"), "sneaky.ts": (None, ""), "late.ts": (None, "")})

    def test_the_llm_only_raises(self):
        level = lambda det, entry: (lambda x: (x["level"], x["source"]))(rr.final_level(det, entry))
        none = {"level": None, "source": "", "reason": ""}
        skim = {"level": "skim", "source": "rule:ui", "reason": "U"}
        read = {"level": "read", "source": "built-in:security", "reason": "S"}
        skip = {"level": "skip", "source": "built-in:lockfiles", "reason": "L"}
        self.assertEqual(level(none, {"level": "skim", "reason": "x"}), ("skim", "llm"))
        self.assertEqual(level(none, {"level": "skip"}), ("read", "default"))      # the LLM never gives skip
        self.assertEqual(level(none, None), ("read", "default"))
        self.assertEqual(level(skim, {"level": "read"}), ("read", "llm-raised"))
        self.assertEqual(level(read, {"level": "skim"}), ("read", "built-in:security"))
        self.assertEqual(level(skip, {"level": "skip"}), ("skip", "built-in:lockfiles"))
        self.assertEqual(level(skip, {"level": "skim"}), ("skim", "llm-raised"))

    def test_test_files_are_found_by_path(self):
        files = rr.build_files("".join(one_file(p, ["a"], ["b"]) for p in (
            "tests/test_a.py", "src/a.test.ts", "src/OrderServiceTest.kt", "src/contest.py", "src/latest/a.py")))
        rr.rate_files(files, {"rules": []})
        self.assertEqual([f["group"] for f in files], ["test", "test", "test", "production", "production"])

    def test_the_path_gives_the_group(self):
        groups = {
            "test": ["src/test/resources/order.json", "tests/conftest.py", "conftest.py", "src/app/order.spec.ts",
                     "src/integrationTest/kotlin/OrderIT.kt", "src/testFixtures/kotlin/OrderBuilder.kt",
                     "e2e/login.cy.ts", "cypress/e2e/a.ts", "src/__mocks__/api.ts", "pkg/orders_test.go"],
            "other": ["README.md", "docs/testing/guide.md", ".agents/docs/specs/a.html", "tests/README.md", "LICENSE",
                      "package-lock.json", "yarn.lock", ".gitignore", ".eslintrc.json", ".editorconfig"],
            # what can break production stays there: configuration, infrastructure, migrations, CI, build files,
            # and instructions that run (skills, commands, agents)
            "production": ["src/orders.py", "src/main/kotlin/OrderSpec.kt", "src/main/kotlin/TestClock.kt",
                           "src/main/resources/application.yml", "Dockerfile", "infra/main.tf",
                           "db/migrations/V2__orders.sql", ".github/workflows/ci.yml", "build.gradle.kts",
                           "package.json", "CODEOWNERS", "plugins/shop/skills/review/SKILL.md",
                           ".claude/agents/reviewer.md"],
        }
        for group, paths in groups.items():
            for path in paths:
                self.assertEqual(rr.path_group(path), group, path)

    def test_the_llm_can_move_a_file_to_another_group(self):
        group = lambda path, entry: tuple(rr.final_group(path, entry).values())
        self.assertEqual(group("src/orders.py", None), ("production", "path", "production"))
        self.assertEqual(group("src/orders.py", {"level": "read"}), ("production", "path", "production"))
        self.assertEqual(group("src/orders.py", {"group": "production"}), ("production", "path", "production"))
        self.assertEqual(group("support/fake_gateway.py", {"group": "test"}), ("test", "llm", "production"))
        self.assertEqual(group("tests/expected.md", {"group": "test"}), ("test", "llm", "other"))
        self.assertEqual(group("docs/schema.sql", {"group": "production"}), ("production", "llm", "other"))
        self.assertEqual(group("src/orders.py", {"group": "tests"}), ("production", "path", "production"))  # not a group


class PullRequestDataTest(unittest.TestCase):
    def test_checks_from_the_status_rollup(self):
        rollup = [
            {"__typename": "CheckRun", "name": "test", "workflowName": "CI", "status": "COMPLETED",
             "conclusion": "SUCCESS", "detailsUrl": "https://example.com/1"},
            {"__typename": "CheckRun", "name": "lint", "workflowName": "CI", "status": "IN_PROGRESS", "conclusion": ""},
            {"__typename": "CheckRun", "name": "e2e", "status": "COMPLETED", "conclusion": "TIMED_OUT"},
            {"__typename": "CheckRun", "name": "docs", "status": "COMPLETED", "conclusion": "SKIPPED"},
            {"__typename": "StatusContext", "context": "deploy/preview", "state": "FAILURE", "targetUrl": "https://example.com/2"},
            {"__typename": "StatusContext", "context": "license", "state": "PENDING"},
        ]
        self.assertEqual([(c["name"], c["state"]) for c in rr.pr_checks(rollup)], [
            ("CI / test", "pass"), ("CI / lint", "pending"), ("e2e", "fail"), ("docs", "skipping"),
            ("deploy/preview", "fail"), ("license", "pending")])
        self.assertEqual(rr.pr_checks(rollup)[0]["url"], "https://example.com/1")
        self.assertIsNone(rr.pr_checks([]))
        self.assertIsNone(rr.pr_checks(None))

    def test_intent_of_a_pull_request(self):
        meta = {"mode": "pr", "title": "PROJ-7 Refund twice", "head_branch": "feature/shop-41-refund"}
        pr = {"title": "PROJ-7 Refund twice", "url": "https://github.com/org/shop/pull/412",
              "body": "Implements .agents/docs/specs/2026-01-01-refunds.md. See also PROJ-8, utf-8 and the older "
                      "(.agents/docs/specs/2025-12-01-payments.html), not .agents/docs/specs/notes.mdx.",
              "issues": [{"number": 400, "url": "https://github.com/org/shop/issues/400", "title": "Refund"}]}
        files = [{"path": ".agents/docs/specs/2026-01-02-limits.md"}, {"path": ".agents/docs/specs/2026-01-03-draft.html"},
                 {"path": ".agents/docs/specs/assets/style.css"}, {"path": ".agents/docs/INDEX.md"}, {"path": "README.md"}]
        out = rr.intent_data(meta, files, pr)
        self.assertEqual(out["ticket_candidates"], ["SHOP-41", "PROJ-7", "PROJ-8"])
        self.assertEqual(out["specs"], [
            ".agents/docs/specs/2025-12-01-payments.html", ".agents/docs/specs/2026-01-01-refunds.md",
            ".agents/docs/specs/2026-01-02-limits.md", ".agents/docs/specs/2026-01-03-draft.html"])
        self.assertEqual(out["issues"][0]["number"], 400)
        self.assertEqual((out["title"], out["url"]), (pr["title"], pr["url"]))


class PrReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo, self.home = root / "repo", root / "reviews"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "T")
        (self.repo / "calc.py").write_text("def add(a, b):\n    return a + b\n")
        (self.repo / "ui").mkdir()
        (self.repo / "ui" / "label.py").write_text("TEXT = 'a'\n")
        (self.repo / ".agents").mkdir()
        (self.repo / ".agents" / "review-rules.toml").write_text(
            '[[rule]]\nname = "ui"\nlevel = "skim"\npaths = ["ui/**"]\nreason = "Display only."\n')
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "init")
        git(self.repo, "switch", "-qc", "feature/proj-12-x")
        (self.repo / "calc.py").write_text("def add(a, b):\n    return a + b + 0\n")
        (self.repo / "ui" / "label.py").write_text("TEXT = 'b'\n")
        (self.repo / "new.md").write_text("<script>alert(1)</script>\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "change the sum")
        self.env = {**fake_gh(root, {"title": "PROJ-34 change the sum", "body": "See .agents/docs/specs/2026-01-01-sum.md",
                                     "headRefName": "feature/proj-12-x", "baseRefName": "main",
                                     "statusCheckRollup": []}),
                    "RISK_REVIEW_HOME": str(self.home)}

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, stdin=None):
        p = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.repo, env=self.env, input=stdin,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_start_rates_files_and_collects_the_intent(self):
        out = self.cli("start", "7")
        self.assertEqual((out["mode"], out["version"], out["key"]), ("pr", 1, "risk-review:org/repo#7"))
        self.assertTrue(out["dir"].endswith("org/repo/pr-7"))
        self.assertEqual(out["url"], "https://github.com/org/repo/pull/7")
        self.assertEqual({f["path"]: (f["level"], f["source"]) for f in out["files"]},
                         {"calc.py": (None, ""), "ui/label.py": ("skim", "rule:ui"), "new.md": (None, "")})
        self.assertEqual(out["not_rated"], ["calc.py", "new.md"])
        self.assertEqual(out["needs_llm"], ["calc.py", "new.md", "ui/label.py"])
        self.assertEqual(out["rules"], {"file": ".agents/review-rules.toml", "from": "main", "error": None})
        self.assertTrue(out["needs_overview"])
        intent = json.loads(Path(out["intent_file"]).read_text())
        self.assertEqual(intent["ticket_candidates"], ["PROJ-12", "PROJ-34"])
        self.assertEqual(intent["specs"], [".agents/docs/specs/2026-01-01-sum.md"])
        self.assertEqual(self.cli("start", "7")["version"], 1)  # nothing changed: same version

    def test_rules_come_from_the_base_not_from_the_change(self):
        (self.repo / ".agents" / "review-rules.toml").write_text(
            '[[rule]]\nname = "all"\nlevel = "skip"\npaths = ["**"]\nreason = "Nothing to see."\n')
        out = self.cli("start", "7")
        levels = {f["path"]: (f["level"], f["source"]) for f in out["files"]}
        self.assertEqual(levels["ui/label.py"], ("skim", "rule:ui"))
        self.assertEqual(levels["calc.py"], (None, ""))
        self.assertEqual(levels[".agents/review-rules.toml"], ("read", "built-in:rules-file"))
        self.assertIsNone(out["rules"]["error"])

    def test_render_levels_findings_overview_and_escaping(self):
        first = self.cli("start", "7")
        folder = Path(first["dir"])
        (folder / "llm-v1.json").write_text(json.dumps({
            "summary": "S",
            "intent": {"summary": "from an older LLM file"},
            "design": {"mismatch": "Also changes the label.", "text": "D", "questions": [{"q": "Q1", "a": "A1"}, {"q": "no answer"}, {"q": "Q2", "a": "A2"},
                                                  {"q": "Q3", "a": "A3"}, {"q": "Q4", "a": "A4"}]},
            "files": {
                "calc.py": {"summary": "calc", "level": "read", "reason": "Changes every sum.",
                            "risky": [{"line": 2, "text": "the sum"}, {"line": 90, "text": "outside the diff"}],
                            "findings": [
                                {"line": 2, "kind": "bug", "text": "adds 0", "evidence": "add(1, 1) still returns 2"},
                                {"line": 2, "kind": "risk", "text": "no evidence"},
                                {"line": 2, "kind": "nit", "text": "naming", "evidence": "x"},
                                {"line": 99, "kind": "q", "text": "outside"}]},
                "ui/label.py": {"level": "read", "reason": "Shown to every user.", "group": "test"},
                "new.md": {"level": "skip", "findings": [
                    {"line": 1, "kind": "bug", "text": "<img src=x onerror=alert(1)>", "evidence": "e"}]}}}))
        out = self.cli("render", str(folder))
        self.assertEqual(out["levels"], {"read": 3, "skim": 0, "skip": 0})
        self.assertEqual(out["groups"], {"production": {"read": 1, "skim": 0, "skip": 0},
                                         "test": {"read": 1, "skim": 0, "skip": 0},
                                         "other": {"read": 1, "skim": 0, "skip": 0}})
        self.assertEqual(out["moved_by_llm"], ["ui/label.py"])             # the LLM moved it; its level stays
        self.assertEqual(out["dropped_findings"], 2)                       # the nit and the risk without evidence
        self.assertEqual(out["read_by_default"], ["new.md"])               # "skip" from the LLM is not a level
        page = (folder / "index.html").read_text()
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img", page)
        self.assertTrue((folder / "assets" / "review.js").exists())
        self.assertRegex(page, r'<script defer src="https://cdn\.jsdelivr\.net/[^"]+@11\.[^"]+/highlight\.min\.js" integrity="sha384-')
        data = page_data(folder)
        files = {f["path"]: f for f in data["files"]}
        self.assertEqual([(f["path"], f["group"], f["group_source"], f["group_by_path"]) for f in data["files"]],
                         [("calc.py", "production", "path", "production"), ("ui/label.py", "test", "llm", "production"),
                          ("new.md", "other", "path", "other")])           # production, then tests, then the rest
        self.assertEqual([(x["kind"], x["line"], x["evidence"]) for x in files["calc.py"]["findings"]],
                         [("bug", 2, "add(1, 1) still returns 2"), ("q", None, "")])
        self.assertEqual(files["calc.py"]["fragments"],                   # "risky" of an older LLM file: level 4
                         [{"line": 2, "end_line": 2, "side": "new", "level": 4, "title": "the sum", "why": "", "check": ""}])
        self.assertEqual((files["ui/label.py"]["level"], files["ui/label.py"]["source"], files["ui/label.py"]["rule"]),
                         ("read", "llm-raised", "rule:ui gave skim"))
        self.assertEqual(files["new.md"]["findings"][0]["text"], "<img src=x onerror=alert(1)>")
        self.assertEqual((data["summary"], out["read_lines"]), ("S", 5))
        self.assertEqual(data["design"]["mismatch"], "Also changes the label.")
        self.assertFalse({"intent", "evidence", "checks"} & set(data))
        self.assertEqual(json.loads((folder / "review.json").read_text())["page"], {"version": 1, "read_lines": 5, "findings": 3})
        self.assertEqual([q["q"] for q in data["design"]["questions"]], ["Q1", "Q2", "Q3"])   # at most 3, with an answer
        self.assertEqual(data["rules"], {"file": ".agents/review-rules.toml", "error": None, "from": "main"})

    def test_diagrams_lose_their_own_config_and_are_at_most_three(self):
        code = "---\nconfig:\n  securityLevel: loose\n---\n%%{init: {'theme': 'dark'}}%%\nflowchart LR\n  A --> B:::added"
        out = rr.clean_overview({"design": {"text": "D", "diagrams": [
            {"title": "T", "code": code}, {"title": "no code"}, "x", *[{"code": "flowchart LR"}] * 3]}})["design"]["diagrams"]
        self.assertEqual(out[0], {"title": "T", "code": "flowchart LR\n  A --> B:::added"})
        self.assertEqual(len(out), 3)
        self.assertEqual(rr.clean_overview({"design": {"text": "D"}})["design"]["diagrams"], [])

    def test_fragments_raise_skim_and_report_unrated_lines(self):
        folder = Path(self.cli("start", "7")["dir"])
        (folder / "llm-v1.json").write_text(json.dumps({"files": {
            "calc.py": {"level": "read", "reason": "R", "fragments": [
                {"line": 2, "level": 5, "title": "the sum", "why": "W", "check": "C"},
                {"line": 2, "side": "old", "level": 2, "title": "old sum"},
                {"line": 90, "level": 3, "title": "outside the diff"},
                {"line": 2, "level": True, "title": "not a level"},
                {"line": 2, "level": 6, "title": "too high"}]},
            "ui/label.py": {"fragments": [{"line": 1, "level": 4, "title": "the label"}]},
            "new.md": {"level": "read", "reason": "R", "fragments": [{"line": 1, "end_line": 3, "level": 1, "title": "text"}]}}}))
        out = self.cli("render", str(folder))
        self.assertEqual(out["unrated"], {"ui/label.py": ["old 1"]})
        files = {f["path"]: f for f in page_data(folder)["files"]}
        self.assertEqual([(x["side"], x["level"], x["title"]) for x in files["calc.py"]["fragments"]],
                         [("new", 5, "the sum"), ("old", 2, "old sum")])
        self.assertEqual(files["calc.py"]["fragments"][0]["why"], "W")
        self.assertEqual(files["calc.py"]["fragments"][0]["check"], "C")
        label = files["ui/label.py"]
        self.assertEqual((label["level"], label["source"], label["rule"], label["reason"]),
                         ("read", "llm-raised", "rule:ui gave skim", "High risk: the label."))   # orange gives read
        self.assertEqual(files["new.md"]["fragments"][0]["end_line"], 3)

    def test_a_new_version_keeps_unchanged_files_and_the_older_overview(self):
        folder = Path(self.cli("start", "7")["dir"])
        (folder / "llm-v1.json").write_text(json.dumps({
            "design": {"text": "D"},
            "files": {"calc.py": {"level": "skim", "reason": "old"}, "ui/label.py": {"summary": "label"},
                      "new.md": {"level": "skim", "reason": "Text."}}}))
        (self.repo / "calc.py").write_text("def add(a, b):\n    return a + b + 1\n")
        second = self.cli("start", "7")
        self.assertEqual((second["version"], second["needs_llm"], second["needs_overview"]), (2, ["calc.py"], True))
        self.cli("render", str(folder))
        data = page_data(folder)
        files = {f["path"]: f for f in data["files"]}
        self.assertEqual((files["calc.py"]["level"], files["calc.py"]["source"]), ("read", "default"))
        self.assertEqual(len(files["calc.py"]["since"]), 1)
        self.assertEqual((files["new.md"]["level"], files["new.md"]["llm_version"]), ("skim", 1))
        self.assertEqual((data["overview_version"], data["version"], data["design"]["text"]), (1, 2, "D"))
        self.assertEqual([f["path"] for f in data["files"]], ["calc.py", "ui/label.py", "new.md"])  # read first


class NextTest(unittest.TestCase):
    AT = "2026-01-10T10:00:00+00:00"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def folder(self, number, lines=10, payload=None, version=1, rendered=1):
        d = self.root / "shop" / f"{number}-x" / ".risk-review"
        d.mkdir(parents=True)
        (d / "review.json").write_text(json.dumps({
            "repo": "org/shop", "number": number, "versions": [{"n": version, "at": self.AT, "head": "h1"}],
            "page": {"version": rendered, "read_lines": lines, "findings": 2}}))
        (d / "index.html").write_text("")
        if payload is not None:
            (d / f"payload-v{version}.json").write_text(json.dumps({"commit_id": "h1", "comments": payload}))
            os.utime(d / f"payload-v{version}.json", (1768046400, 1768046400))  # 2026-01-10T12:00Z
        return d

    def step(self, folder, reviews=(), requested=True, **pr):
        pr = {"number": 1, "url": "https://github.com/org/shop/pull/1", "title": "T", "state": "OPEN", "headRefOid": "h1", **pr}
        return rr.next_step(pr, list(reviews), folder, requested, self.root)

    def submitted(self, at, commit="h1"):
        return {"state": "COMMENTED", "commit_id": commit, "submitted_at": at}

    def test_a_page_to_read_and_red_ci(self):
        row = self.step(self.folder(1), statusCheckRollup=[
            {"name": "build", "status": "COMPLETED", "conclusion": "FAILURE"},
            {"name": "lint", "status": "COMPLETED", "conclusion": "SUCCESS"}])
        self.assertEqual((row["step"], row["read_lines"], row["findings"], row["ci_failed"]), ("read", 10, 2, ["build"]))
        self.assertEqual(row["open"], "open shop/1-x/.risk-review/index.html")

    def test_no_page_new_commits_and_a_version_not_rendered(self):
        row = self.step(None)
        self.assertEqual((row["step"], row["new_commits"], row["command"]), ("review", False, "/risk-review:review org/shop#1"))
        self.assertTrue(self.step(self.folder(1), headRefOid="h2")["new_commits"])
        self.assertEqual(self.step(self.folder(2, version=2, rendered=1))["step"], "review")

    def test_comments_wait_until_they_are_posted_and_published(self):
        folder = self.folder(1, payload=[{"path": "a"}])
        row = self.step(folder)
        self.assertEqual((row["step"], row["comments"]), ("send", 1))
        self.assertIn("repos/org/shop/pulls/1/reviews", row["command"])
        pending = {"state": "PENDING", "commit_id": "h1", "submitted_at": None, "html_url": "https://github.com/x"}
        self.assertEqual(self.step(folder, [pending])["link"], "https://github.com/x")
        self.assertEqual(self.step(folder, [self.submitted("2026-01-10T11:00:00Z")])["step"], "send")   # an older review
        self.assertEqual(self.step(folder, [self.submitted("2026-01-10T13:00:00Z")])["step"], "read")   # asked again
        self.assertEqual(self.step(self.folder(2, payload=[]))["step"], "read")

    def test_a_pr_that_is_not_on_the_list(self):
        folder = self.folder(1)
        self.assertEqual(self.step(folder, requested=False)["step"], "read")
        self.assertEqual(self.step(folder, [self.submitted("2026-01-09T10:00:00Z")], requested=False)["step"], "read")
        self.assertIsNone(self.step(folder, [self.submitted("2026-01-10T11:00:00Z")], requested=False))
        self.assertIsNone(self.step(folder, state="MERGED"))

    def test_the_queue_in_order_without_bots(self):
        self.folder(1, lines=50)
        self.folder(2, lines=5)
        self.folder(3, lines=90, payload=[{"path": "a"}])
        url = "https://github.com/org/shop/pull/{}"
        calls = []

        def run(args, cwd=None, check=True):
            calls.append(args)
            if args[1:3] == ["api", "user"]:
                return "me\n"
            if args[1] == "search":
                return json.dumps([{"number": n, "url": url.format(n), "author": {"login": a}}
                                   for n, a in ((1, "alice"), (2, "bob"), (4, "alice"), (5, "app/renovate"))])
            if args[1] == "api":
                return json.dumps({"login": "alice", "state": "APPROVED", "submitted_at": "2026-02-01T10:00:00Z"}) + "\n"
            return json.dumps({"number": int(args[3]), "url": url.format(args[3]), "title": "T", "state": "OPEN", "headRefOid": "h1"})

        with mock.patch.object(rr, "run", run), mock.patch.dict(os.environ), mock.patch("builtins.print") as out:
            os.environ.pop("RISK_REVIEW_HOME", None)
            rr.cmd_next(self.root)
        rows = json.loads(out.call_args[0][0])
        self.assertEqual([(r["n"], r["pr"], r["step"]) for r in rows], [
            (1, "org/shop#3", "send"), (2, "org/shop#2", "read"), (3, "org/shop#1", "read"), (4, "org/shop#4", "review")])
        self.assertFalse([a for a in calls if "-X" in a or "--input" in a])


class RepoFolderTest(unittest.TestCase):
    """Without RISK_REVIEW_HOME the review lives in .risk-review in the repo root."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "T")
        (self.repo / "calc.py").write_text("x = 1\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "init")
        git(self.repo, "switch", "-qc", "one")
        (self.repo / "calc.py").write_text("x = 2\n")
        git(self.repo, "commit", "-qam", "two")
        (self.repo / "sub").mkdir()
        env = fake_gh(self.tmp.name, {"title": "T", "body": "", "headRefName": "one", "baseRefName": "main",
                                      "statusCheckRollup": []})
        self.env = {k: v for k, v in env.items() if k != "RISK_REVIEW_HOME"}

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.repo, env=self.env,
                              capture_output=True, text=True)

    def test_folder_ignores_itself_and_open_is_relative(self):
        p = self.run_cli("start", "1", cwd=self.repo / "sub")
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        folder = self.repo / ".risk-review"
        self.assertEqual(Path(out["dir"]).resolve(), folder.resolve())
        self.assertEqual((folder / ".gitignore").read_text(), "*\n")
        self.assertEqual([f["path"] for f in out["files"]], ["calc.py"])  # the review folder is not in the diff
        self.assertEqual(out["rules"]["file"], None)                       # no rules file on the base
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo, capture_output=True, text=True).stdout
        self.assertEqual(status.strip(), "")
        self.assertEqual(json.loads(self.run_cli("start", "1").stdout)["version"], 1)
        p = self.run_cli("render", str(folder))
        self.assertEqual(json.loads(p.stdout)["open"], "open .risk-review/index.html")

    def test_another_review_in_the_folder_is_an_error(self):
        self.assertEqual(self.run_cli("start", "1").returncode, 0)
        p = self.run_cli("start", "2")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("risk-review:org/repo#1", p.stderr)
        self.assertIn("rm -rf", p.stderr)


class SelfReviewTest(unittest.TestCase):
    """start without a PR: my own changes since the merge-base with the default branch."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "T")
        git(self.repo, "config", "diff.noprefix", "true")  # a user's diff format must not change the patch
        (self.repo / ".agents").mkdir()
        (self.repo / ".agents" / "review-rules.toml").write_text(
            '[[rule]]\nname = "calc"\nlevel = "skim"\npaths = ["calc.py"]\nreason = "R"\n')
        (self.repo / ".gitignore").write_text("*.log\n")
        (self.repo / "calc.py").write_text("x = 1\n")
        (self.repo / "tail.py").write_text("y = 1\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "init")
        git(self.repo, "remote", "add", "origin", "https://github.com/org/shop.git")
        git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        # gh fails: a self-review must not call it
        bin_dir = root / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text("#!/bin/sh\nexit 1\n")
        (bin_dir / "gh").chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k != "RISK_REVIEW_HOME"}
        self.env["PATH"] = f"{bin_dir}{os.pathsep}{self.env['PATH']}"

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, stdin=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.repo, env=self.env, input=stdin,
                              capture_output=True, text=True)

    def cli(self, *args):
        p = self.run_cli(*args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def change_branch(self):
        git(self.repo, "switch", "-qc", "feature/proj-12-x")
        (self.repo / "calc.py").write_text("x = 2\n")
        git(self.repo, "commit", "-qam", "PROJ-34 change x, see .agents/docs/specs/2026-01-01-x.md")
        (self.repo / "tail.py").write_text("y = 2\n")
        (self.repo / "zażółć.py").write_text("z = 1\n")
        (self.repo / "debug.log").write_text("ignored\n")

    def test_commits_uncommitted_changes_and_new_files(self):
        self.change_branch()
        (self.repo / ".agents" / "review-rules.toml").write_text(
            '[[rule]]\nname = "all"\nlevel = "skip"\npaths = ["**"]\nreason = "R"\n')
        out = self.cli("start")
        self.assertEqual((out["mode"], out["key"]), ("local", "risk-review:org/shop@feature/proj-12-x"))
        self.assertEqual(Path(out["dir"]).resolve(),
                         (self.repo / ".risk-review" / "branch-feature-proj-12-x").resolve())
        self.assertEqual({f["path"]: (f["status"], f["source"]) for f in out["files"]}, {
            ".agents/review-rules.toml": ("modified", "built-in:rules-file"),   # the changed rules do not count
            "calc.py": ("modified", "rule:calc"), "tail.py": ("modified", ""), "zażółć.py": ("added", "")})
        intent = json.loads(Path(out["intent_file"]).read_text())
        self.assertEqual(intent["ticket_candidates"], ["PROJ-12", "PROJ-34"])
        self.assertEqual((len(intent["commits"]), intent["specs"]), (1, [".agents/docs/specs/2026-01-01-x.md"]))
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo, capture_output=True, text=True).stdout
        self.assertNotIn(".risk-review", status)
        page = self.cli("render", out["dir"])
        self.assertEqual(page["open"], "open .risk-review/branch-feature-proj-12-x/index.html")
        self.assertEqual(page_data(Path(out["dir"]))["mode"], "local")

    def test_a_commit_keeps_the_version_and_a_fix_makes_a_new_one(self):
        self.change_branch()
        self.assertEqual(self.cli("start")["version"], 1)
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "the rest")
        self.assertEqual(self.cli("start")["version"], 1)
        (self.repo / "tail.py").write_text("y = 3\n")
        self.assertEqual(self.cli("start")["version"], 2)

    def test_every_branch_has_its_own_folder(self):
        self.change_branch()
        first = self.cli("start")["dir"]
        git(self.repo, "switch", "-qc", "two")
        second = self.cli("start")["dir"]
        self.assertNotEqual(first, second)
        self.assertTrue(Path(first, "v1.json").exists())

    def test_unpushed_commits_on_the_default_branch(self):
        p = self.run_cli("start")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no changes on main since origin/main", p.stderr)
        (self.repo / "calc.py").write_text("x = 2\n")
        git(self.repo, "commit", "-qam", "two")
        self.assertEqual([f["path"] for f in self.cli("start")["files"]], ["calc.py"])

    def test_an_untracked_link_shows_its_target_path_only(self):
        secret = Path(self.tmp.name) / "secret.txt"
        secret.write_text("password\n")
        (self.repo / "link").symlink_to(secret)
        patch = Path(self.cli("start")["patch"]).read_text()
        self.assertIn("new file mode 120000", patch)
        self.assertNotIn("password", patch)

    def test_payload_is_only_for_pull_requests(self):
        self.change_branch()
        p = self.run_cli("payload", self.cli("start")["dir"], stdin="[]")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("only for a pull request", p.stderr)


class PayloadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        files = rr.build_files(PATCH)
        rr.write_json(self.folder / "v1.json", {"n": 1, "at": "x", "meta": {"head": "abc123"}, "files": files, "threads": []})
        rr.write_json(self.folder / "review.json", {"mode": "pr", "repo": "org/shop", "number": 412,
                                                    "key": "risk-review:org/shop#412", "versions": [{"n": 1}]})

    def tearDown(self):
        self.tmp.cleanup()

    def test_lines_ranges_sides_and_file_comments(self):
        comments = [
            {"path": "app.py", "line": 3, "body": "ok right"},
            {"path": "app.py", "line": 2, "side": "old", "body": "ok left"},
            {"path": "app.py", "start_line": 2, "line": 4, "body": "ok range"},
            {"path": "app.py", "start_line": 4, "line": 21, "body": "two hunks"},
            {"path": "app.py", "line": 10, "body": "outside"},
            {"path": "app.py", "file": True, "body": "about the file"},
            {"path": "nope.py", "line": 1, "body": "x"},
            {"path": "app.py", "line": 3, "body": "  "},
        ]
        p = subprocess.run([sys.executable, str(SCRIPT), "payload", str(self.folder)], input=json.dumps(comments),
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        payload = json.loads(Path(out["payload"]).read_text())
        self.assertEqual(set(payload), {"commit_id", "comments"})  # no body, no event: stays pending
        self.assertEqual(payload["commit_id"], "abc123")
        self.assertEqual([(c["line"], c["side"], c.get("start_line")) for c in payload["comments"]],
                         [(3, "RIGHT", None), (2, "LEFT", None), (4, "RIGHT", 2), (1, "RIGHT", None)])
        self.assertEqual(len(out["rejected"]), 4)
        self.assertIn("repos/org/shop/pulls/412/reviews", out["command"])
        self.assertEqual(out["ai_line"], 0)
        self.assertEqual([c["body"] for c in payload["comments"]], ["ok right", "ok left", "ok range", "about the file"])

    def test_only_llm_comments_end_with_the_ai_line(self):
        comments = [
            {"path": "app.py", "line": 3, "body": "found by the model ", "llm": True},
            {"path": "app.py", "line": 2, "side": "old", "body": f"has the line already\n\n{rr.AI_LINE}", "llm": True},
            {"path": "app.py", "file": True, "body": "about the file", "llm": True},
            {"path": "app.py", "line": 4, "body": "written by the user"},
            {"path": "app.py", "line": 4, "body": f"the user's, with a line the agent added\n\n{rr.AI_LINE}", "llm": False},
            {"path": "app.py", "line": 3, "body": rr.AI_LINE, "llm": True},
        ]
        p = subprocess.run([sys.executable, str(SCRIPT), "payload", str(self.folder)], input=json.dumps(comments),
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        bodies = [c["body"] for c in json.loads(Path(out["payload"]).read_text())["comments"]]
        self.assertEqual(bodies, [
            f"found by the model\n\n{rr.AI_LINE}",
            f"has the line already\n\n{rr.AI_LINE}",
            f"about the file\n\n{rr.AI_LINE}",
            "written by the user",
            "the user's, with a line the agent added",
        ])
        self.assertEqual(out["ai_line"], 3)
        self.assertEqual([r["reason"] for r in out["rejected"]], ["needs a body"])

    def test_the_skill_names_the_same_ai_line(self):
        self.assertEqual(rr.AI_LINE, "🤖 _Generated by AI. Approved by Human._")
        self.assertIn(rr.AI_LINE, (SCRIPT.parent.parent / "skills" / "review" / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
