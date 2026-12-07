import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "html_review.py"
sys.path.insert(0, str(SCRIPT.parent))

import html_review as hr  # noqa: E402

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


class ParseTest(unittest.TestCase):
    def test_hunks_binary_rename_and_dash_lines(self):
        files = hr.parse_patch(PATCH)
        self.assertEqual([(f["path"], f["status"], f["binary"]) for f in files],
                         [("app.py", "modified", False), ("img.png", "added", True), ("b.txt", "renamed", False)])
        self.assertEqual(files[2]["old_path"], "a.txt")
        first, second = files[0]["hunks"]
        self.assertEqual([(ln["t"], ln["o"], ln["n"], ln["s"]) for ln in first["lines"]], [
            ("ctx", 1, 1, "import os"), ("del", 2, None, "x = compute(1)"), ("add", None, 2, "x = compute(2)"),
            ("add", None, 3, "--- not a header"), ("ctx", 3, 4, "print(x)"), ("ctx", 4, 5, "")])
        self.assertEqual(first["header"], "def main():")
        self.assertEqual([ln["t"] for ln in second["lines"]], ["del", "add", "ctx"])

    def test_side_rows_pair_deletions_with_additions_and_mark_changed_words(self):
        rows = hr.side_rows(hr.parse_patch(PATCH)[0]["hunks"][0])
        self.assertEqual([r["k"] for r in rows], ["ctx", "chg", "chg", "ctx", "ctx"])
        paired, lone = rows[1], rows[2]
        self.assertEqual((paired["l"]["n"], paired["r"]["n"]), (2, 2))
        self.assertIn(["1", True], paired["l"]["w"])
        self.assertIn(["2", True], paired["r"]["w"])
        self.assertIsNone(lone["l"])
        self.assertEqual(lone["r"]["n"], 3)

    def test_hash_ignores_line_numbers(self):
        a = hr.build_files(PATCH)[0]["hash"]
        b = hr.build_files(PATCH.replace("@@ -20,2 +21,2 @@", "@@ -30,2 +31,2 @@"))[0]["hash"]
        c = hr.build_files(PATCH.replace("+new = 1", "+new = 2"))[0]["hash"]
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)


class LocalReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo, self.home = root / "repo", root / "reviews"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "T")
        (self.repo / "calc.py").write_text("def add(a, b):\n    return a + b\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "init")
        git(self.repo, "switch", "-qc", "feature/x")
        (self.repo / "calc.py").write_text("def add(a, b):\n    return a + b + 0\n")
        git(self.repo, "commit", "-qam", "change")
        (self.repo / "new.md").write_text("<script>alert(1)</script>\n")
        self.env = {**os.environ, "HTML_REVIEW_HOME": str(self.home)}

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, stdin=None):
        p = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.repo, env=self.env, input=stdin,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_versions_llm_reuse_viewed_diff_and_escaping(self):
        first = self.cli("start")
        self.assertEqual((first["mode"], first["version"], first["key"]), ("local", 1, "html-review:local/repo@feature/x"))
        self.assertTrue(first["dir"].endswith("local/repo/branch-feature-x"))
        self.assertEqual([f["path"] for f in first["files"]], ["calc.py", "new.md"])  # committed and untracked
        self.assertEqual(self.cli("start")["version"], 1)  # nothing changed: same version
        folder = Path(first["dir"])
        (folder / "llm-v1.json").write_text(json.dumps({"summary": "S", "files": {
            "calc.py": {"summary": "calc", "findings": [{"line": 2, "kind": "nit", "text": "drop + 0"},
                                                        {"line": 99, "kind": "bug", "text": "outside"}]},
            "new.md": {"findings": [{"line": 1, "kind": "bug", "text": "<img src=x onerror=alert(1)>"}]}}}))
        (self.repo / "calc.py").write_text("def add(a, b):\n    return a + b\n\n")
        second = self.cli("start")
        self.assertEqual((second["version"], second["needs_llm"]), (2, ["calc.py"]))
        self.cli("render", str(folder))
        page = (folder / "index.html").read_text()
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img", page)
        self.assertTrue((folder / "assets" / "review.js").exists())
        self.assertRegex(page, r'<script defer src="https://cdn\.jsdelivr\.net/[^"]+@11\.[^"]+/highlight\.min\.js" integrity="sha384-')
        data = json.loads(page.split('id="review-data">')[1].split("</script>")[0])
        files = {f["path"]: f for f in data["files"]}
        self.assertEqual(files["calc.py"]["findings"], [])  # written for an older content of the file
        self.assertEqual(len(files["calc.py"]["since"]), 1)
        self.assertEqual(files["new.md"]["llm_version"], 1)
        self.assertEqual(files["new.md"]["findings"][0]["text"], "<img src=x onerror=alert(1)>")
        self.assertEqual(data["summary"], "S")

    def test_findings_outside_the_diff_become_file_comments(self):
        folder = Path(self.cli("start")["dir"])
        (folder / "llm-v1.json").write_text(json.dumps({"files": {"calc.py": {"findings": [
            {"line": 99, "kind": "weird", "text": "outside"}, {"line": 2, "start_line": 1, "text": "range"}]}}}))
        self.cli("render", str(folder))
        data = json.loads((folder / "index.html").read_text().split('id="review-data">')[1].split("</script>")[0])
        out = {f["path"]: f for f in data["files"]}["calc.py"]["findings"]
        self.assertEqual([(x["line"], x["start_line"], x["kind"]) for x in out], [(None, None, "note"), (2, 1, "note")])

    def test_payload_is_only_for_pull_requests(self):
        folder = self.cli("start")["dir"]
        p = subprocess.run([sys.executable, str(SCRIPT), "payload", folder], env=self.env, input="[]",
                           capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)


class RepoFolderTest(unittest.TestCase):
    """Without HTML_REVIEW_HOME the review lives in .html-review in the repo root."""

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
        (self.repo / "sub").mkdir()
        self.env = {k: v for k, v in os.environ.items() if k != "HTML_REVIEW_HOME"}

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.repo, env=self.env,
                              capture_output=True, text=True)

    def test_folder_ignores_itself_and_open_is_relative(self):
        p = self.run_cli("start", cwd=self.repo / "sub")
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        folder = self.repo / ".html-review"
        self.assertEqual(Path(out["dir"]).resolve(), folder.resolve())
        self.assertEqual((folder / ".gitignore").read_text(), "*\n")
        self.assertEqual([f["path"] for f in out["files"]], ["calc.py"])  # the review folder is not in the diff
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo, capture_output=True, text=True).stdout
        self.assertEqual(status.strip(), "M calc.py")
        self.assertEqual(json.loads(self.run_cli("start").stdout)["version"], 1)
        p = self.run_cli("render", str(folder))
        self.assertEqual(json.loads(p.stdout)["open"], "open .html-review/index.html")

    def test_another_review_in_the_folder_is_an_error(self):
        self.assertEqual(self.run_cli("start").returncode, 0)
        git(self.repo, "switch", "-qc", "two")
        p = self.run_cli("start")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("html-review:local/repo@one", p.stderr)
        self.assertIn("rm -rf", p.stderr)


class PayloadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        files = hr.build_files(PATCH)
        hr.write_json(self.folder / "v1.json", {"n": 1, "at": "x", "meta": {"head": "abc123"}, "files": files, "threads": []})
        hr.write_json(self.folder / "review.json", {"mode": "pr", "repo": "org/shop", "number": 412,
                                                    "key": "html-review:org/shop#412", "versions": [{"n": 1}]})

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


if __name__ == "__main__":
    unittest.main()
