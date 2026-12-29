import datetime as dt
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import tomllib
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from wl import collector, core, github, inbox, knowledge, plan, plan3, summarizer, views  # noqa: E402

FAKE_CLAUDE = textwrap.dedent(
    """\
    #!/usr/bin/env python3
    import json, os, sys
    data = json.load(sys.stdin)
    log = os.environ.get("FAKE_CLAUDE_LOG")
    if log:
        with open(log, "a") as fh:
            fh.write(json.dumps({"argv": sys.argv[1:], "data": data}) + "\\n")
    if os.environ.get("FAKE_CLAUDE_FAIL"):
        sys.exit(3)
    prompts = [p for c in data["checkpoints"] for p in c.get("prompts", [])]
    entry = {
        "summary": "Worked on " + (prompts[0] if prompts else "stuff"),
        "status": "in_progress",
        "accomplished": ["Implemented validation"],
        "decisions": ["Chose batch processing"],
        "problems_solved": [],
        "blockers": [],
        "next_steps": ["Finish tests"],
        "tags": ["backend"],
        "jira": "",
    }
    print(json.dumps({"type": "result", "is_error": False, "result": json.dumps(entry), "structured_output": entry}))
    """
)


def sh(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


class WorklogTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = self.root / "worklog"
        fake = self.root / "claude"
        fake.write_text(FAKE_CLAUDE)
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.claude_log = self.root / "claude.log"
        self.env = mock.patch.dict(
            os.environ,
            {
                "WORKLOG_HOME": str(self.home),
                "WORKLOG_CLAUDE_BIN": str(fake),
                "FAKE_CLAUDE_LOG": str(self.claude_log),
                "TZ": "CET-1CEST,M3.5.0,M10.5.0/3",
            },
        )
        self.env.start()
        time.tzset()
        os.environ.pop("WORKLOG_DISABLE", None)
        core.reset_config_cache()

    def tearDown(self):
        self.env.stop()
        time.tzset()
        core.reset_config_cache()
        self.tmp.cleanup()

    def make_repo(self):
        """A repo with origin 'proj' and a linked worktree 'proj-1234', like ai mounts it."""
        main = self.root / "src" / "proj"
        main.mkdir(parents=True)
        sh("git", "init", "-q", "-b", "main", cwd=main)
        sh("git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init", cwd=main)
        sh("git", "remote", "add", "origin", "git@github.com:org/proj.git", cwd=main)
        wt = self.root / "workspace"
        sh("git", "worktree", "add", "-q", "-b", "feature/proj-1234", str(wt), cwd=main)
        (wt / "a.txt").write_text("x\n")
        return main, wt

    def transcript(self, rows):
        path = self.root / "transcript.jsonl"
        with open(path, "a") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
        return path

    def hook(self, event, **payload):
        payload.setdefault("session_id", "s1")
        return collector.handle_hook(event, json.dumps(payload))


class ConfigTest(WorklogTestCase):
    def test_example_config_parses(self):
        parsed = tomllib.loads((core.PLUGIN_ROOT / "config.example.toml").read_text())
        self.assertTrue(parsed["notion"]["view_top"].startswith("view://"))
        self.assertEqual(parsed["notion"]["reading_list"], "")
        self.assertEqual(parsed["knowledge"]["dir"], "knowledge")

    def test_jira_key_respects_project_keys(self):
        core.ensure_home()
        (self.home / "config.toml").write_text('[worklog]\njira_project_keys = ["PROJ"]\n')
        core.reset_config_cache()
        self.assertEqual(core.find_jira_key("feature/proj-1234"), "PROJ-1234")
        self.assertIsNone(core.find_jira_key("fix/utf-8-encoding"))

    def test_last_workday_skips_weekend(self):
        self.assertEqual(core.last_workday(dt.date(2026, 11, 23)), dt.date(2026, 11, 20))
        self.assertEqual(core.last_workday(dt.date(2026, 11, 24)), dt.date(2026, 11, 23))

    def test_posix_tz_is_used(self):
        self.assertEqual(core.now().utcoffset(), dt.timedelta(hours=1))


class CollectorTest(WorklogTestCase):
    def test_git_meta_in_worktree(self):
        _, wt = self.make_repo()
        meta = collector.git_meta(str(wt))
        self.assertEqual(meta["repo"], "proj")
        self.assertEqual(meta["worktree"], "workspace")
        self.assertEqual(meta["branch"], "feature/proj-1234")
        self.assertEqual(meta["git"]["dirty_files"], 1)

    def test_git_meta_outside_git(self):
        meta = collector.git_meta(str(self.root))
        self.assertIsNone(meta["repo"])

    def test_stop_records_prompts_reply_and_cursor(self):
        _, wt = self.make_repo()
        tr = self.transcript([
            {"type": "user", "message": {"role": "user", "content": "add event validation"}},
            {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "x"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Added it."}]}},
        ])
        self.hook("Stop", cwd=str(wt), transcript_path=str(tr), last_assistant_message="Done, validation added.")
        state = collector.load_state("s1")
        cps = summarizer.load_checkpoints("s1", 0)
        self.assertEqual(len(cps), 1)
        cp = cps[0]
        self.assertEqual(cp["prompts"], ["add event validation"])
        self.assertEqual(cp["reply"], "Done, validation added.")
        self.assertEqual(cp["jira"], "PROJ-1234")
        self.assertEqual(cp["transcript"]["to"], tr.stat().st_size)
        self.assertEqual(state["transcript_offset"], tr.stat().st_size)

        self.transcript([{"type": "user", "message": {"role": "user", "content": "now the tests"}}])
        self.hook("Stop", cwd=str(wt), transcript_path=str(tr))
        second = summarizer.load_checkpoints("s1", 1)[0]
        self.assertEqual(second["prompts"], ["now the tests"])
        self.assertEqual(second["seq"], 2)

    def test_post_tool_use_signals(self):
        self.hook("PostToolUse", cwd=str(self.root), tool_name="Bash", tool_input={"command": "ls -la"})
        self.assertEqual(summarizer.load_checkpoints("s1", 0), [])
        self.hook("PostToolUse", cwd=str(self.root), tool_name="Bash",
                  tool_input={"command": "./gradlew test && git commit -m x && gh pr create --fill"})
        self.hook("PostToolUse", cwd=str(self.root),
                  tool_name="mcp__claude_ai_Atlassian_MCP__transitionJiraIssue",
                  tool_input={"issueIdOrKey": "PROJ-1"})
        cps = summarizer.load_checkpoints("s1", 0)
        self.assertEqual(cps[0]["signals"], ["git_commit", "pr_created", "tests_run"])
        self.assertEqual(cps[1]["signals"], ["jira_transition"])
        self.assertIn("PROJ-1", cps[1]["detail"])

    def test_disabled_inside_summarizer(self):
        with mock.patch.dict(os.environ, {"WORKLOG_DISABLE": "1"}):
            self.hook("SessionStart", cwd=str(self.root), source="startup")
        self.assertFalse(core.state_dir().exists() and any(core.state_dir().iterdir()))

    def test_broken_input_never_fails(self):
        self.assertEqual(collector.handle_hook("Stop", "not json"), 0)
        self.assertEqual(collector.handle_hook("Stop", "{}"), 0)

    def test_session_end_does_not_spawn_summary(self):
        with mock.patch.object(collector, "spawn_summarizer") as spawn:
            self.hook("SessionEnd", cwd=str(self.root), reason="prompt_input_exit")
            spawn.assert_not_called()
            self.hook("PreCompact", cwd=str(self.root), trigger="auto")
            spawn.assert_called_once_with("s1")
        self.assertTrue(collector.load_state("s1").get("ended_at"))

    def test_stop_spawns_summary_after_threshold(self):
        with mock.patch.object(collector, "spawn_summarizer") as spawn:
            self.hook("SessionStart", cwd=str(self.root), source="startup")
            self.hook("Stop", cwd=str(self.root))
            spawn.assert_not_called()
            state = collector.load_state("s1")
            state["started_at"] = (core.now() - dt.timedelta(minutes=16)).isoformat()
            collector.save_state(state)
            self.hook("Stop", cwd=str(self.root))
            spawn.assert_called_once_with("s1")


class SummarizerTest(WorklogTestCase):
    def record_turn(self, wt, prompt):
        tr = self.transcript([{"type": "user", "message": {"role": "user", "content": prompt}}])
        self.hook("Stop", cwd=str(wt), transcript_path=str(tr), last_assistant_message="ok")

    def test_summary_entry_cursor_day_and_git(self):
        _, wt = self.make_repo()
        with mock.patch.object(collector, "spawn_summarizer"):
            self.record_turn(wt, "add event validation")
            self.record_turn(wt, "write tests")
        created = summarizer.summarize_session("s1")
        self.assertEqual(len(created), 1)
        entry = created[0]
        self.assertEqual(entry["id"], "s1:1-2")
        self.assertEqual(entry["repo"], "proj")
        self.assertEqual(entry["jira"], "PROJ-1234")
        self.assertIn("proj", entry["tags"])
        month_file = core.entries_dir() / entry["date"][:7] / "s1.jsonl"
        self.assertTrue(month_file.exists())
        self.assertEqual(collector.load_cursor("s1")["last_summarized_seq"], 2)
        day_md = (core.days_dir() / f"{entry['date']}.md").read_text()
        self.assertIn("Worked on add event validation", day_md)
        self.assertIn("PROJ-1234", day_md)
        log = core.git(self.home, "log", "--oneline")
        self.assertIn("worklog:", log)

        call = json.loads(self.claude_log.read_text().splitlines()[0])
        argv = call["argv"]
        self.assertIn("--strict-mcp-config", argv)
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertIn("disableAllHooks", argv[argv.index("--settings") + 1])

        self.assertEqual(summarizer.summarize_session("s1"), [])

    def test_failure_keeps_cursor(self):
        _, wt = self.make_repo()
        with mock.patch.object(collector, "spawn_summarizer"):
            self.record_turn(wt, "something")
        with mock.patch.dict(os.environ, {"FAKE_CLAUDE_FAIL": "1"}):
            self.assertEqual(summarizer.summarize_session("s1"), [])
        self.assertEqual(collector.load_cursor("s1")["last_summarized_seq"], 0)
        self.assertEqual(len(summarizer.summarize_session("s1")), 1)

    def test_empty_checkpoints_skip_llm(self):
        self.hook("SessionStart", cwd=str(self.root), source="startup")
        self.hook("SessionEnd", cwd=str(self.root), reason="other")
        self.assertEqual(summarizer.summarize_session("s1"), [])
        self.assertFalse(self.claude_log.exists())
        self.assertEqual(collector.load_cursor("s1")["last_summarized_seq"], 2)

    def test_catch_up_all_sessions(self):
        _, wt = self.make_repo()
        with mock.patch.object(collector, "spawn_summarizer"):
            for sid in ("a", "b"):
                tr = self.transcript([{"type": "user", "message": {"role": "user", "content": f"task {sid}"}}])
                collector.handle_hook("Stop", json.dumps({"session_id": sid, "cwd": str(wt), "transcript_path": str(tr)}))
        self.assertEqual(sorted(summarizer.pending_sessions()), ["a", "b"])
        created = summarizer.summarize_all()
        self.assertEqual(sorted(e["session_id"] for e in created), ["a", "b"])
        self.assertEqual(summarizer.pending_sessions(), [])
        ctx = views.context(core.now().date())
        self.assertEqual(len(ctx["entries"]), 2)
        self.assertEqual(len(ctx["open_threads"]), 2)


class CliTest(WorklogTestCase):
    def run_cli(self, *args, stdin=""):
        env = dict(os.environ)
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "worklog.py"), *args],
            input=stdin, capture_output=True, text=True, env=env, check=False,
        )

    def test_hook_flush_and_queries_via_cli(self):
        _, wt = self.make_repo()
        tr = self.transcript([{"type": "user", "message": {"role": "user", "content": "refactor retries"}}])
        self.assertEqual(self.run_cli("hook", "SessionStart",
                                      stdin=json.dumps({"session_id": "s9", "cwd": str(wt), "transcript_path": str(tr)})).returncode, 0)
        out = self.run_cli("flush", "--session", "${CLAUDE_SESSION_ID}")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Worked on refactor retries", out.stdout)
        entries = json.loads(self.run_cli("entries", "--since", core.now().date().isoformat()).stdout)
        self.assertEqual(entries[0]["session_id"], "s9")
        dates = json.loads(self.run_cli("dates").stdout)
        self.assertIn("last_workday", dates)
        status = json.loads(self.run_cli("status").stdout)
        self.assertEqual(status["sessions"][0]["pending_checkpoints"], 0)

    def test_meetings_lists_transcripts_for_the_day(self):
        core.ensure_home()
        day = core.now().date().isoformat()
        (core.meetings_dir() / f"{day}-daily.txt").write_text("Alice: blocked on API")
        (core.meetings_dir() / "2020-01-01-daily.txt").write_text("old")
        found = json.loads(self.run_cli("meetings").stdout)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0]["path"].endswith(f"{day}-daily.txt"))


class PlanTest(WorklogTestCase):
    def test_render_escapes_and_filters_links(self):
        core.ensure_home()
        data = {
            "date": "2026-11-23", "mode": "work", "stage": "morning",
            "headline": "<script>alert(1)</script>",
            "day_class": "normal",
            "timeline": [{"range": "9 – 11", "note": "Daily"}],
            "priorities": [{"title": "Task", "kind": "deep", "url": "javascript:alert(1)"},
                           {"title": "Note", "kind": "heavy", "estimate": "2 x 🍅", "why": "Promised."},
                           {"title": "Call", "kind": "light", "estimate": "0.75 x 🍅"}],
            "outside_limit": [{"title": "Report", "kind": "recurring", "note": "weekly"}],
            "my_prs": [{"title": "Retry", "url": "https://github.com/org/shop/pull/7", "state": "changes-requested"},
                       {"title": "Cursor", "url": "https://github.com/org/shop/pull/8", "state": "approved"}],
            "needs_attention": [{"title": "Reply", "text": "<b>x</b>", "source": {"label": "in #proj", "url": "https://slack.com/x"}}],
            "deep_work": {"status": "proposed", "task": "PROJ-1", "start": "11:00", "end": "13:00", "note": "after daily"},
            "missing_sources": [{"source": "Gmail", "reason": "not signed in"}],
        }
        path = core.plans_dir() / "2026-11-23.json"
        path.write_text(json.dumps(data))
        html_path = plan.render_file(path)
        page = html_path.read_text()
        self.assertNotIn("<script>alert", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("javascript:", page)
        self.assertIn('href="https://slack.com/x"', page)
        # What the plan is stands under the headline as plain text, then the calendar of the day. The acts of older
        # plans (`timeline`) are not shown.
        self.assertIn('<header class="rail"><h1>&lt;script&gt;alert(1)&lt;/script&gt;</h1>'
                      '<p class="info">Mon 23 Nov, work plan, normal day</p>'
                      '<plan-calendar date="2026-11-23" from="540" to="1080" style="--total:540">', page)
        self.assertNotIn("9 – 11", page)
        self.assertNotIn('class="act', page)
        # The labels that stay are plain words in the line under the title: deep and the states.
        self.assertIn('<span class="strong">proposed, created after the daily</span> · after daily', page)
        self.assertIn('<div class="ct"><span class="t">Task</span><span class="e">~4</span></div>'
                      '<div class="m"><span class="txt"><span class="strong">deep</span></span></div>', page)
        self.assertIn('<span class="over">changes requested</span>', page)
        self.assertIn('<span class="strong">approved</span>', page)
        for gone in ("heavy", "light", "recurring"):
            self.assertNotIn(f">{gone}<", page)
        # An estimate is a bare number; the unit stands once, at the sum of Today's tasks. A deep focus task without
        # an estimate counts as one Deep Work block.
        self.assertIn('<h2>Today&#x27;s tasks<span class="sum">6.75 🍅</span></h2>', page)
        self.assertIn('<span class="t">Note</span><span class="e">2</span></div>'
                      '<div class="m"><span class="txt">Promised.</span></div>', page)
        self.assertIn('<span class="t">Call</span><span class="e">0.75</span>', page)
        self.assertEqual(page.count("🍅"), 1)
        self.assertIn('<span class="t">Report</span></div><div class="m"><span class="txt">weekly</span></div>', page)
        self.assertNotIn("briefing", page)
        for old in ("eyebrow", 'class="k', 'class="hint"'):
            self.assertNotIn(old, page)
        self.assertIn("Missing sources", page)
        self.assertNotIn("Resolved", page)


class PlanChecksTest(WorklogTestCase):
    run_cli = CliTest.run_cli

    def plan_data(self):
        return {
            "date": "2026-11-26", "mode": "work",
            "priorities": [{"title": "Task A", "url": "https://www.notion.so/a"},
                           {"title": "Task \"B\" <x>", "source": {"label": "Jira", "url": "https://jira.test/PROJ-1"}}],
            "deep_work": {"status": "scheduled", "task": "PROJ-1", "start": "11:00", "end": "13:00",
                          "event_url": "https://calendar.google.com/e"},
            "code_review": [{"title": "Batch", "repo": "org/shop", "number": 412, "url": "https://github.com/org/shop/pull/412"}],
            "meetings": [{"start": "15:00", "end": "15:30", "title": "1:1 Alice", "agenda": ["Promotion plan"]}],
            "daily_update": {"today": ["Ship it"]},
            "resolved": [{"title": "Outage <1>", "text": "Closed.", "source": {"label": "in #alerts", "url": "https://slack.com/r"}}],
            "notion_changes": [{"card": "Card", "change": "Reminder today", "status": "applied", "url": ""}],
        }

    def write_plan(self, data):
        core.ensure_home()
        path = core.plans_dir() / "2026-11-26.json"
        path.write_text(json.dumps(data))
        return path

    def test_every_item_has_a_checkbox_with_a_stable_key(self):
        path = self.write_plan(self.plan_data())
        page = plan.render_file(path, "plans/2026-11-26.json").read_text()
        for key in ("priorities|https://www.notion.so/a", "priorities|https://jira.test/PROJ-1",
                    "deep_work|https://calendar.google.com/e", "code_review|https://github.com/org/shop/pull/412",
                    "meetings|15:00 1:1 Alice", "agenda|15:00 1:1 Alice|Promotion plan", "daily_update.today|Ship it"):
            self.assertIn(f'<plan-item key="{key}"', page)
        self.assertEqual(page.count("<plan-item "), 7)
        self.assertIn('label="Task &quot;B&quot; &lt;x&gt;"', page)
        self.assertIn('<plan-page file="plans/2026-11-26.json">', page)
        self.assertIn('<plan-section name="deep_work"><h2>Deep Work</h2>', page)
        # The meetings are on the calendar: the meeting takes a note for AI but no tick, an agenda point a tick only.
        self.assertNotIn('<plan-section name="meetings"', page)
        self.assertIn('<plan-item key="meetings|15:00 1:1 Alice" label="15:00 1:1 Alice" no-check>', page)
        self.assertIn('<plan-item key="agenda|15:00 1:1 Alice|Promotion plan" label="Promotion plan" no-note>', page)
        self.assertEqual((page.count(" no-check>"), page.count(" no-note>")), (1, 1))
        self.assertIn('<plan-section name="priorities" sortable><h2>', page)
        self.assertIn('<plan-section name="code_review" sortable><h2>', page)
        self.assertEqual(page.count(" sortable>"), 2)
        self.assertIn('<plan-section name="ai_notes" class="general"><h2>Notes for AI</h2>', page)
        self.assertNotIn('class="reqs"', page)
        self.assertNotIn("<style", page)
        for name in plan.ASSETS:
            self.assertEqual((core.plans_dir() / "assets" / name).read_bytes(), (plan.ASSETS_DIR / name).read_bytes())

    def test_resolved_and_notion_changes_are_plain_lists(self):
        path = self.write_plan(self.plan_data())
        page = plan.render_file(path, "plans/2026-11-26.json").read_text()
        self.assertIn('<plan-section name="resolved"><h2>Resolved</h2><ul class="plain"><li>'
                      '<div class="ct"><span class="t">Outage &lt;1&gt;</span></div>'
                      '<div class="m"><span class="txt">Closed. · <a href="https://slack.com/r">in #alerts</a></span></div>', page)
        self.assertIn('<plan-section name="notion_changes"><h2>Notion changes</h2><ul class="plain"><li>'
                      '<div class="ct"><span class="t">Card</span></div><div class="m"><span class="txt">'
                      '<span class="strong">applied</span> · Reminder today</span></div></li></ul>', page)
        self.assertNotIn('key="resolved|', page)
        self.assertNotIn('key="notion_changes|', page)
        self.assertEqual(page.count('<ul class="plain">'), 2)

    def links_data(self):
        pr = "https://github.com/org/shop/pull/"
        two = [{"label": "#412", "url": pr + "412"}, {"label": "#415", "url": pr + "415"}]
        return {
            "date": "2026-11-26", "mode": "work",
            "code_review": [{"title": "Renovate", "repo": "org/shop", "author": "renovate", "waiting": "20-60 h",
                             "reason": "Bot PRs.",
                             "links": [{"label": "#420 TypeScript v7", "url": pr + "420"},
                                       {"label": "#418 recharts <v3>", "url": pr + "418", "note": "CI failing"},
                                       {"label": "lib#7 geoip2", "url": "https://github.com/org/lib/pull/7"},
                                       {"label": "#417 unsafe", "url": "javascript:alert(1)"}, "junk", {}]}],
            "outside_limit": [{"title": "Code review", "kind": "recurring",
                               "url": "https://github.com/pulls/review-requested", "links": two}],
            "resolved": [{"title": "Merged today", "text": "All green.", "links": two}],
            "meetings": [{"start": "15:00", "end": "15:30", "title": "1:1 Alice",
                          "agenda": ["Promotion plan", {"text": "Import PRs", "links": two}]}],
            "daily_update": {"yesterday": [{"text": "Reviewed the import PRs", "links": two}], "today": ["Ship it"]},
        }

    def test_every_pr_an_item_names_is_a_separate_link(self):
        path = self.write_plan(self.links_data())
        page = plan.render_file(path, "plans/2026-11-26.json").read_text()
        pr = "https://github.com/org/shop/pull/"
        two = f'<span class="links">: <a href="{pr}412">#412</a> · <a href="{pr}415">#415</a></span>'
        # A group of bot PRs: the heading is plain text, every PR its own link, one item for the whole group.
        self.assertIn('<plan-item key="code_review|org/shop Renovate" label="org/shop Renovate">', page)
        self.assertIn(
            '<span class="t">org/shop Renovate<span class="links">: '
            f'<a href="{pr}420">#420 TypeScript v7</a> · '
            f'<a href="{pr}418">#418 recharts &lt;v3&gt;</a> <span class="note">(CI failing)</span> · '
            '<a href="https://github.com/org/lib/pull/7">lib#7 geoip2</a> · #417 unsafe</span></span></div>'
            '<div class="m"><span class="txt">renovate · waiting 20-60 h · Bot PRs.</span></div>', page)
        self.assertNotIn("javascript:", page)
        self.assertNotIn("junk", page)
        # The links follow the title; an item's own URL still links its title.
        self.assertIn('<span class="t"><a href="https://github.com/pulls/review-requested">Code review</a>' + two + "</span>", page)
        self.assertIn('<span class="t">Merged today' + two + '</span></div><div class="m"><span class="txt">All green.</span>', page)
        # Points of plain lists can be objects with the same key as the string form.
        self.assertIn('<plan-item key="daily_update.yesterday|Reviewed the import PRs" label="Reviewed the import PRs">'
                      '<div class="cbody"><div class="ct"><span class="t">Reviewed the import PRs' + two, page)
        self.assertIn('<plan-item key="agenda|15:00 1:1 Alice|Import PRs" label="Import PRs" no-note>'
                      '<div class="cbody"><div class="ct"><span class="t">Import PRs' + two, page)
        self.assertIn('<plan-item key="agenda|15:00 1:1 Alice|Promotion plan"', page)
        self.assertEqual(page.count('<span class="links">'), 5)

    def test_ticks_on_a_group_and_on_points_with_links(self):
        data = self.links_data()
        data["done_items"] = ["daily_update.today|Ship it"]
        data["daily_update"]["today"] = [{"text": "Ship it", "links": data["resolved"][0]["links"]}]
        path = self.write_plan(data)
        lines = "\n".join([
            json.dumps({"key": "code_review|org/shop Renovate", "label": "org/shop Renovate", "done": True}),
            json.dumps({"key": "daily_update.yesterday|Reviewed the import PRs", "label": "Reviewed", "done": True}),
        ])
        out = self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=lines)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual([d["key"] for d in result["done"]],
                         ["code_review|org/shop Renovate", "daily_update.yesterday|Reviewed the import PRs"])
        self.assertEqual(result["unknown"], [])
        stored = json.loads(path.read_text())
        self.assertTrue(stored["code_review"][0]["done"])
        self.assertTrue(stored["daily_update"]["yesterday"][0]["done"])
        self.assertEqual(stored["done_items"], ["daily_update.today|Ship it"])
        page = path.with_suffix(".html").read_text()
        self.assertIn('<plan-item key="code_review|org/shop Renovate" label="org/shop Renovate" done>', page)
        self.assertIn('<plan-item key="daily_update.yesterday|Reviewed the import PRs" label="Reviewed the import PRs" done>', page)
        # A point ticked as a string stays ticked after it became an object with links.
        self.assertIn('<plan-item key="daily_update.today|Ship it" label="Ship it" done>', page)

    def test_plan_apply_marks_items_and_rerenders(self):
        path = self.write_plan(self.plan_data())
        lines = "\n".join([
            "/daily-workflow:plan-day apply plans/2026-11-26.json",
            json.dumps({"key": "priorities|https://www.notion.so/a", "label": "Task A", "done": True}),
            json.dumps({"key": "agenda|15:00 1:1 Alice|Promotion plan", "label": "Promotion plan", "done": True}),
            json.dumps({"key": "resolved|https://slack.com/r", "label": "Outage <1>", "done": True}),
            json.dumps({"key": "priorities|https://jira.test/PROJ-1", "label": "Not ticked"}),
        ])
        out = self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=lines)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual(result["done"][0], {"key": "priorities|https://www.notion.so/a", "label": "Task A",
                                             "url": "https://www.notion.so/a", "notion_url": "https://www.notion.so/a"})
        self.assertEqual(result["done"][1]["url"], "")
        self.assertEqual(result["unknown"], ["resolved|https://slack.com/r"])
        self.assertTrue(result["open"].startswith("open ") and result["open"].endswith("2026-11-26.html"))
        data = json.loads(path.read_text())
        self.assertTrue(data["priorities"][0]["done"])
        self.assertNotIn("done", data["priorities"][1])
        self.assertEqual(data["done_items"], ["agenda|15:00 1:1 Alice|Promotion plan"])
        self.assertEqual(result["notes"], [])
        self.assertNotIn("ai_notes", data)
        page = path.with_suffix(".html").read_text()
        self.assertIn('key="priorities|https://www.notion.so/a" label="Task A" url="https://www.notion.so/a" done>', page)
        self.assertIn('key="agenda|15:00 1:1 Alice|Promotion plan" label="Promotion plan" no-note done>', page)
        self.assertIn('<span class="et">1:1 Alice<span class="ec">1/1</span></span>', page)

    def test_review_card_links_the_pr_and_ticks_with_its_code_review_item(self):
        pr = "https://github.com/org/shop/pull/412"
        card = "https://www.notion.so/card"
        data = {"date": "2026-11-26", "mode": "work",
                "priorities": [{"title": "Review Alice's batch import (shop#412)", "url": pr,
                                "source": {"label": "Notion", "url": card}}],
                "code_review": [{"title": "Batch import", "repo": "org/shop", "number": 412, "url": pr, "author": "alice"}]}
        path = self.write_plan(data)
        page = plan.render_file(path).read_text()
        self.assertIn(f'<a href="{pr}">Review Alice', page)
        self.assertIn(f'href="{card}"', page)
        self.assertEqual(page.count(f'pr="{pr}"'), 2)
        lines = "\n".join([
            "/daily-workflow:plan-day apply plans/2026-11-26.json",
            json.dumps({"key": f"priorities|{pr}", "label": "Review", "done": True}),
            json.dumps({"key": f"code_review|{pr}", "label": "org/shop#412 Batch import", "done": True}),
        ])
        result = json.loads(self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=lines).stdout)
        self.assertEqual([(d["url"], d["notion_url"]) for d in result["done"]], [(pr, card), (pr, "")])
        stored = json.loads(path.read_text())
        self.assertTrue(stored["priorities"][0]["done"] and stored["code_review"][0]["done"])

    def test_plan_apply_moves_cards_on_the_board_and_a_tick_clears_the_move(self):
        a, b = "https://www.notion.so/a", "https://jira.test/PROJ-1"
        data = {"date": "2026-11-26", "mode": "work",
                "priorities": [{"title": "Task A", "url": a}, {"title": "Task B", "url": b, "progress": "in_progress"}],
                "meetings": [{"start": "10:00", "title": "Sync", "agenda": ["Point"]}]}
        path = self.write_plan(data)
        lines = "\n".join([
            "/daily-workflow:plan-day apply plans/2026-11-26.json",
            json.dumps({"key": f"priorities|{a}", "label": "Task A", "progress": "waiting", "waiting_for": " agent run "}),
            json.dumps({"key": f"priorities|{b}", "label": "Task B", "done": True}),
            json.dumps({"key": "agenda|10:00 Sync|Point", "label": "Point", "progress": "waiting"}),
        ])
        result = json.loads(self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=lines).stdout)
        self.assertEqual(result["progress"], [{"key": f"priorities|{a}", "label": "Task A", "progress": "waiting",
                                               "waiting_for": "agent run"}])
        stored = json.loads(path.read_text())
        self.assertEqual((stored["priorities"][0]["progress"], stored["priorities"][0]["waiting_for"]), ("waiting", "agent run"))
        self.assertTrue(stored["priorities"][1]["done"])
        self.assertNotIn("progress", stored["priorities"][1])
        page = path.with_suffix(".html").read_text()
        self.assertIn(f'key="priorities|{a}" label="Task A" url="{a}" progress="waiting" waiting-for="agent run">', page)
        back = "\n".join(["/daily-workflow:plan-day apply plans/2026-11-26.json",
                          json.dumps({"key": f"priorities|{a}", "label": "Task A", "progress": ""})])
        self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=back)
        stored = json.loads(path.read_text())
        self.assertNotIn("progress", stored["priorities"][0])
        self.assertNotIn("waiting_for", stored["priorities"][0])

    def test_plan_apply_stores_notes_and_plan_result_stores_what_became_of_them(self):
        path = self.write_plan(self.plan_data())
        lines = "\n".join([
            "/daily-workflow:plan-day apply plans/2026-11-26.json",
            json.dumps({"key": "priorities|https://www.notion.so/a", "label": "ignored <label>", "done": True,
                        "note": " set the reminder to 1 Dec "}),
            json.dumps({"key": "agenda|15:00 1:1 Alice|Promotion plan", "label": "Promotion plan", "note": "move to <next> week"}),
            json.dumps({"key": "plan", "label": "Whole plan", "note": "move everything unfinished to tomorrow"}),
            json.dumps({"key": "follow_ups|gone", "label": "Old follow-up", "note": "trash it"}),
        ])
        out = self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=lines)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual([d["key"] for d in result["done"]], ["priorities|https://www.notion.so/a"])
        self.assertEqual(result["notes"], [
            {"id": 1, "key": "priorities|https://www.notion.so/a", "label": "Task A",
             "text": "set the reminder to 1 Dec", "url": "https://www.notion.so/a", "known": True},
            {"id": 2, "key": "agenda|15:00 1:1 Alice|Promotion plan", "label": "Promotion plan",
             "text": "move to <next> week", "url": "", "known": True},
            {"id": 3, "key": "plan", "label": "Whole plan", "text": "move everything unfinished to tomorrow",
             "url": "", "known": True},
            {"id": 4, "key": "follow_ups|gone", "label": "Old follow-up", "text": "trash it", "url": "", "known": False},
        ])
        data = json.loads(path.read_text())
        self.assertEqual([(n["id"], n["result"]) for n in data["ai_notes"]], [(1, ""), (2, ""), (3, ""), (4, "")])
        self.assertTrue(data["ai_notes"][0]["at"])
        self.assertNotIn("note", data["priorities"][0])
        page = path.with_suffix(".html").read_text()
        self.assertIn('url="https://www.notion.so/a" done><div class="cbody">', page)
        self.assertIn('<div class="reqs" data-key="priorities|https://www.notion.so/a">'
                      '<div class="req" data-text="set the reminder to 1 Dec">', page)
        self.assertIn('data-text="move to &lt;next&gt; week"', page)
        self.assertIn('<div class="reqs" data-key="plan">', page)
        self.assertIn('data-text="trash it">Sent (Old follow-up): trash it · not carried out yet</div>', page)
        self.assertEqual(page.count("not carried out yet"), 4)

        # The same prompt pasted again adds nothing; the notes are still to do.
        again = json.loads(self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=lines).stdout)
        self.assertEqual([n["id"] for n in again["notes"]], [1, 2, 3, 4])
        self.assertEqual(len(json.loads(path.read_text())["ai_notes"]), 4)

        results = "\n".join([
            json.dumps({"id": 1, "result": "applied: Reminder 2026-12-01"}),
            json.dumps({"id": 4, "result": "skipped: the card is gone"}),
            json.dumps({"id": 9, "result": "applied: nothing"}),
        ])
        out = self.run_cli("plan-result", "plans/2026-11-26.json", stdin=results)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual((result["updated"], result["unknown"]), ([1, 4], [9]))
        self.assertTrue(result["open"].endswith("2026-11-26.html"))
        page = path.with_suffix(".html").read_text()
        self.assertIn('Sent: set the reminder to 1 Dec · <span class="strong">applied: Reminder 2026-12-01</span>', page)
        self.assertIn('<span class="over">skipped: the card is gone</span>', page)
        self.assertEqual(page.count(" · not carried out yet</div>"), 2)

        # A note that was carried out is not handed out again; a new text for the same item is a new note.
        more = "\n".join([lines, json.dumps({"key": "priorities|https://www.notion.so/a", "note": "and estimate 2"})])
        third = json.loads(self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=more).stdout)
        self.assertEqual([(n["id"], n["text"]) for n in third["notes"]],
                         [(2, "move to <next> week"), (3, "move everything unfinished to tomorrow"), (5, "and estimate 2")])

    def test_plan_apply_reorders_sortable_lists_and_remembers_them(self):
        data = self.plan_data()
        data["priorities"].append({"title": "Task C"})
        data["meetings"].append({"start": "16:00", "end": "16:30", "title": "Sync"})
        path = self.write_plan(data)
        lines = "\n".join([
            "/daily-workflow:plan-day apply plans/2026-11-26.json",
            json.dumps({"key": "priorities|Task C", "label": "Task C", "done": True}),
            json.dumps({"order": "priorities", "keys": ["priorities|Task C", "priorities|gone",
                                                        "priorities|https://www.notion.so/a"]}),
            json.dumps({"order": "meetings", "keys": ["meetings|16:00 Sync", "meetings|15:00 1:1 Alice"]}),
            json.dumps({"order": "no_such_list", "keys": ["x"]}),
        ])
        out = self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=lines)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual(result["reordered"], ["priorities"])
        self.assertEqual([d["key"] for d in result["done"]], ["priorities|Task C"])
        data = json.loads(path.read_text())
        # Listed items first in the given order, the unlisted one keeps its place after them.
        self.assertEqual([r["title"] for r in data["priorities"]], ["Task C", "Task A", 'Task "B" <x>'])
        self.assertEqual([m["title"] for m in data["meetings"]], ["1:1 Alice", "Sync"])
        self.assertEqual(data["manual_order"], ["priorities"])
        page = path.with_suffix(".html").read_text()
        self.assertLess(page.index('key="priorities|Task C"'), page.index('key="priorities|https://www.notion.so/a"'))

        # A second list is added to manual_order; the first one stays.
        more = json.dumps({"order": "code_review", "keys": ["code_review|https://github.com/org/shop/pull/412"]})
        result = json.loads(self.run_cli("plan-apply", "plans/2026-11-26.json", stdin=more).stdout)
        self.assertEqual(result["reordered"], ["code_review"])
        self.assertEqual(json.loads(path.read_text())["manual_order"], ["priorities", "code_review"])

    def test_render_refreshes_every_plan_in_the_folder(self):
        path = self.write_plan(self.plan_data())
        old = core.plans_dir() / "2026-11-25.json"
        old.write_text(json.dumps({"date": "2026-11-25", "priorities": [{"title": "Old task"}]}))
        old.with_suffix(".html").write_text('<li class="chk" data-key="x">old markup</li>')
        (core.plans_dir() / "2026-11-24.json").write_text("not json")
        plan.render_file(path, "plans/2026-11-26.json")
        page = old.with_suffix(".html").read_text()
        self.assertIn('<plan-page file="plans/2026-11-25.json">', page)
        self.assertIn('key="priorities|Old task"', page)
        self.assertFalse((core.plans_dir() / "2026-11-24.html").exists())

    def test_keys_survive_reordering(self):
        data = self.plan_data()
        data["priorities"].reverse()
        keys = [k for k, _ in plan.all_items(data)]
        self.assertIn("priorities|https://www.notion.so/a", keys)
        self.assertEqual(len(keys), len(set(keys)))


class PlanCalendarTest(WorklogTestCase):
    def calendar(self, data):
        core.ensure_home()
        page = plan.render({"date": "2026-11-23", **data}, "plans/2026-11-23.json")
        return page[page.index("<plan-calendar"):page.index("</plan-calendar>")]

    def blocks(self, cal):
        """(classes, start, end, at, length, column, columns, title) of every block."""
        found = re.findall(r'<div class="(ev [^"]*)" data-start="(\d+)" data-end="(\d+)" '
                           r'style="--at:(\d+);--len:(\d+);--col:(\d+);--cols:(\d+)"[^>]*><span class="et">([^<]*)', cal)
        return [(c, *map(int, n), t) for c, *n, t in found]

    def test_the_grid_is_the_workday_widened_to_the_events_in_whole_hours(self):
        empty = self.calendar({})
        self.assertIn('<plan-calendar date="2026-11-23" from="540" to="1080" style="--total:540">', empty)
        self.assertEqual(re.findall(r'<div class="hr" style="--at:(\d+)"><span>(\d+)</span>', empty),
                         [(str(60 * i), str(9 + i)) for i in range(10)])
        # An empty day has the same grid as a full one, with the whole workday free.
        self.assertIn('<div class="free" style="--at:0;--len:510">8 h 30 min free</div>', empty)
        self.assertEqual(self.blocks(empty), [])
        wide = self.calendar({"meetings": [{"start": "07:30", "end": "08:00", "title": "Early"},
                                           {"start": "18:00", "end": "18:20", "title": "Late"}]})
        self.assertIn(' from="420" to="1140" style="--total:720">', wide)
        self.assertEqual(self.blocks(wide), [("ev tall", 450, 480, 30, 30, 0, 1, "Early"),
                                             ("ev short", 1080, 1100, 660, 20, 0, 1, "Late")])
        (self.home / "config.toml").write_text('[workday]\nstart = "08:15"\nend = "16:00"\n')
        core.reset_config_cache()
        self.assertIn(' from="480" to="960" style="--total:480">', self.calendar({}))

    def test_free_windows_are_the_gaps_of_the_workday_from_30_minutes(self):
        cal = self.calendar({"meetings": [{"start": "09:10", "end": "09:25", "title": "Daily"},
                                          {"start": "09:50", "end": "11:00", "title": "Review"},
                                          {"start": "12:30", "end": "17:10", "title": "Workshop"},
                                          {"start": "19:00", "end": "20:00", "title": "Dinner"}]})
        # 09:00-09:10, 09:25-09:50 and 17:10-17:30 are shorter than 30 minutes; nothing is named after the workday.
        self.assertEqual(re.findall(r'<div class="free" style="--at:(\d+);--len:(\d+)">([^<]*)</div>', cal),
                         [("120", "90", "1 h 30 min free")])

    def test_odd_hours_of_an_event(self):
        cal = self.calendar({"meetings": [
            {"start": "10:00", "end": "10:00", "title": "No length", "response": "needsAction"},
            {"start": "12:00", "end": "25:00", "title": "Bad end"},
            {"start": "23:00", "end": "00:30", "title": "Past midnight"},
            {"start": "24:00", "end": "24:30", "title": "Tomorrow"}, {"start": "9", "title": "No minutes"},
            {"start": "08:75", "title": "Bad start"}]})
        # Without a usable end an event is 30 minutes long; one that runs past midnight is cut at the end of the day.
        self.assertEqual([(c, start, end, t) for c, start, end, *_, t in self.blocks(cal)],
                         [("ev maybe tall", 600, 630, "No length ?"), ("ev tall", 720, 750, "Bad end"),
                          ("ev tall", 1380, 1440, "Past midnight")])
        self.assertIn(' from="540" to="1440" style="--total:900">', cal)

    def test_events_that_overlap_stand_side_by_side(self):
        cal = self.calendar({"meetings": [{"start": "10:00", "end": "11:00", "title": "A"},
                                          {"start": "10:30", "end": "11:30", "title": "B"},
                                          {"start": "11:00", "end": "11:15", "title": "C"},
                                          {"start": "11:30", "end": "12:00", "title": "D"}]})
        self.assertEqual([(t, col, cols) for _, _, _, _, _, col, cols, t in self.blocks(cal)],
                         [("A", 0, 2), ("B", 1, 2), ("C", 0, 2), ("D", 0, 1)])

    def test_the_deep_work_block_is_drawn_once_from_deep_work(self):
        url = "https://calendar.google.com/dw"
        dw = {"status": "scheduled", "task": "PROJ-1 <x>", "start": "11:30", "end": "14:00", "event_url": url,
              "note": "Tests left."}
        for row in ({"start": "11:30", "end": "14:00", "title": "Deep Work: PROJ-1"},
                    {"start": "11:00", "end": "14:00", "title": "Moved since", "event_url": url},
                    {"start": "11:00", "end": "13:00", "title": "Marked", "deep_work": True}):
            cal = self.calendar({"deep_work": dw, "meetings": [row, {"start": "15:00", "end": "15:30", "title": "Sync"}]})
            self.assertEqual([(c, t) for c, *_, t in self.blocks(cal)],
                             [("ev deep scheduled tall", "Deep Work: PROJ-1 &lt;x&gt;"), ("ev tall", "Sync")], row)
        # Its popover holds text and the link to the event, nothing to tick or note.
        self.assertIn('<div class="pop" role="dialog" aria-label="Deep Work: PROJ-1 &lt;x&gt;"><div class="cbody">'
                      '<div class="ct"><span class="t">Deep Work: PROJ-1 &lt;x&gt;</span>'
                      f'<a class="btn" href="{url}">Open in Calendar</a></div>'
                      '<div class="m"><span class="txt">Mon 23 Nov · 11:30–14:00 · 2 h 30 min · '
                      '<span class="strong">scheduled in the calendar</span></span></div>'
                      '<p class="pn">Tests left.</p></div></div>', cal)
        # A proposed block is not in the calendar yet: no link. Without a window there is no block.
        proposed = self.calendar({"deep_work": {**dw, "status": "proposed", "event_url": ""}})
        self.assertEqual([c for c, *_ in self.blocks(proposed)], ["ev deep proposed tall"])
        self.assertNotIn("Open in Calendar", proposed)
        self.assertIn("proposed, created after the daily", proposed)
        self.assertEqual(self.blocks(self.calendar({"deep_work": {**dw, "status": "none"}})), [])
        # A meeting at the hours of a block that is not drawn is a meeting.
        cal = self.calendar({"deep_work": {**dw, "status": "none"}, "meetings": [{"start": "11:30", "end": "14:00", "title": "Offsite"}]})
        self.assertEqual([(c, t) for c, *_, t in self.blocks(cal)], [("ev tall", "Offsite")])

    def test_a_meeting_block_and_its_popover(self):
        url = "https://calendar.google.com/m?a=1&b=2"
        cal = self.calendar({
            "meetings": [
                {"start": "15:00", "end": "16:00", "title": "Sync <b>", "note": "Bring <notes>", "event_url": url,
                 "agenda": ["Cursor format", "Retry policy", ""], "done": True},
                {"start": "16:00", "end": "16:30", "title": "Demo", "response": "needs_action", "event_url": "javascript:x"},
                {"start": "16:30", "title": "Prep", "response": "Tentative"},
                {"start": "17:00", "end": "17:30", "title": "Declined", "response": "declined"},
                {"end": "12:00", "title": "No start"}, {"start": "all day", "title": "All day"}, "junk",
            ],
            "done_items": ["agenda|15:00 Sync <b>|Cursor format"],
            "ai_notes": [{"id": 1, "key": f"meetings|{url}", "text": "move it", "result": "applied: moved"},
                         {"id": 2, "key": "agenda|15:00 Sync <b>|Retry policy", "text": "old note", "result": ""}],
        })
        # Not answered: "?" after the title; without an end the event is 30 minutes long; declined, without a start
        # time or all day: not drawn.
        self.assertEqual([(c, start, end, t) for c, start, end, *_, t in self.blocks(cal)],
                         [("ev tall", 900, 960, "Sync &lt;b&gt;"), ("ev maybe tall", 960, 990, "Demo ?"),
                          ("ev maybe tall", 990, 1020, "Prep ?")])
        for gone in ("Declined", "No start", "All day", "junk", "javascript:"):
            self.assertNotIn(gone, cal)
        # The block: the counter of the agenda (ticked/all) after the title, the hours under it.
        self.assertIn('title="Sync &lt;b&gt; 15:00–16:00"><span class="et">Sync &lt;b&gt;<span class="ec">1/2</span></span>'
                      '<span class="eh">15:00–16:00</span></div>', cal)
        # The popover: the meeting is an item with a note for AI and no checkbox (`done` on a meeting is not used),
        # with the link to the event right of the title, its note, the notes already sent and the agenda.
        href = "https://calendar.google.com/m?a=1&amp;b=2"
        self.assertIn(
            '<div class="pop" role="dialog" aria-label="Sync &lt;b&gt;">'
            f'<plan-item key="meetings|{href}" label="15:00 Sync &lt;b&gt;" url="{href}" no-check><div class="cbody">'
            f'<div class="ct"><span class="t">Sync &lt;b&gt;</span><a class="btn" href="{href}">Open in Calendar</a></div>'
            '<div class="m"><span class="txt">Mon 23 Nov · 15:00–16:00 · 1 h</span></div>'
            '<p class="pn">Bring &lt;notes&gt;</p></div>'
            f'<div class="reqs" data-key="meetings|{href}"><div class="req" data-text="move it">Sent: move it · '
            '<span class="strong">applied: moved</span></div></div>'
            '<div class="sub"><h3>Agenda</h3><div class="items">'
            '<plan-item key="agenda|15:00 Sync &lt;b&gt;|Cursor format" label="Cursor format" no-note done>', cal)
        # A note an older page stored for an agenda point still stands under the point.
        self.assertIn('label="Retry policy" no-note><div class="cbody"><div class="ct"><span class="t">Retry policy</span>'
                      '</div></div><div class="reqs" data-key="agenda|15:00 Sync &lt;b&gt;|Retry policy">', cal)
        self.assertIn('<span class="txt">Mon 23 Nov · 16:00–16:30 · 30 min · <span class="strong">not answered</span></span>', cal)
        self.assertIn('<span class="txt">Mon 23 Nov · 16:30–17:00 · 30 min · <span class="strong">answered maybe</span></span>', cal)
        self.assertEqual((cal.count("Open in Calendar"), cal.count('class="pop"'), cal.count("<h3>Agenda</h3>")), (1, 3, 1))

    def test_home_mode_draws_work_events_as_busy_time(self):
        cal = self.calendar({"mode": "home", "meetings": [
            {"start": "07:30", "end": "08:00", "title": "School run"},
            {"start": "09:10", "end": "09:25", "busy": True},
            {"start": "09:30", "end": "17:00", "busy": True, "title": "Work title", "agenda": ["Work point"]},
            {"start": "20:00", "end": "20:30", "title": "Call", "agenda": ["Leak"]}]})
        self.assertEqual([(c, t) for c, *_, t in self.blocks(cal)],
                         [("ev tall", "School run"), ("ev busy short", "Busy"), ("ev busy tall", "Busy"), ("ev tall", "Call")])
        # A busy block has no title of its own and no popover.
        for gone in ("Work title", "Work point"):
            self.assertNotIn(gone, cal)
        self.assertEqual(cal.count('class="pop"'), 2)
        # Free windows are named in all the shown hours, not only in the workday.
        self.assertEqual(re.findall(r'<div class="free"[^>]*>([^<]*)</div>', cal),
                         ["30 min free", "1 h 10 min free", "3 h free", "30 min free"])


class Plan3Test(WorklogTestCase):
    run_cli = CliTest.run_cli

    def data(self):
        card = lambda i, **kw: {"id": f"c{i}", "url": f"https://www.notion.so/c{i}", "title": f"Card {i}",
                                "category": ["Work"], "estimate": "1 x 🍅", "status": "Next Actions", **kw}
        return {
            "date": "2026-12-14", "generated_at": "2026-12-14T18:40:00+01:00",
            "days": [
                {"date": "2026-12-15", "meetings": [
                    {"start": "09:10", "end": "09:30", "title": "Daily"},
                    {"start": "09:20", "end": "10:30", "title": "Planning"},
                    {"start": "10:30", "end": "14:30", "title": "Deep Work", "deep_work": True},
                    {"start": "17:00", "end": "18:30", "title": "Late call"}]},
                {"date": "2026-12-16", "note": "office day"},
                {"date": "2026-12-17", "free_minutes": 45},
            ],
            "next_day": "2026-12-18",
            "cards": [
                card(1, title="PROJ-1 <b>deep</b>", estimate="None", deep=True, priority="P1", reminder="2026-12-16",
                     due="2026-12-17"),
                card(2, estimate="2 x 🍅", status="Today", reminder="2026-12-17"),
                card(3, status="In progress", category=["Home"], pr=True),
                card(4, estimate="0.5 x 🍅", reminder="2026-12-17T10:00:00+01:00", category=["Work", "Home"]),
                card(5, reminder="2026-12-10", status="Today candidates", url="javascript:alert(1)"),
                card(6, highlight="on the train", project="Import"),
                card(7, status="Today", pr=True, resolved="PR merged"),
            ],
            "deep_work": {"note": "A block stands on Tue.", "windows": [
                {"id": "w1", "date": "2026-12-16", "start": "10:30", "end": "13:00", "recommended": True},
                {"id": "w2", "date": "2026-12-17", "start": "11:15", "end": "15:00", "note": "after the talk"}]},
            "missing_sources": [{"source": "Google Calendar", "reason": "not signed in"}],
        }

    def write(self, data):
        core.ensure_home()
        path = plan3.plans_dir() / "2026-12-15.json"
        path.write_text(json.dumps(data))
        return path

    def test_free_time_is_the_workday_without_meetings_and_a_deep_work_block_is_free(self):
        days = self.data()["days"]
        workday = {"start": "09:00", "end": "17:30"}
        # 510 min minus Daily and Planning merged (09:10-10:30) and the part of the late call inside the workday.
        self.assertEqual(plan3.free_minutes(days[0], workday), 510 - 80 - 30)
        self.assertEqual(plan3.free_minutes(days[1], workday), 510)
        self.assertEqual(plan3.free_minutes(days[2], workday), 45)

    def test_cards_start_in_done_on_the_first_day_on_their_reminder_day_or_in_the_backlog(self):
        data = self.data()
        days = plan3.day_dates(data)
        places = [plan3.start_place(c, days) for c in data["cards"]]
        self.assertEqual(places[0], {"at": "2026-12-16", "zone": "heavy"})   # Reminder on the second day, deep focus
        self.assertEqual(places[1], {"at": "2026-12-15", "zone": "heavy"})   # Today wins over the Reminder
        self.assertEqual(places[2], {"at": "2026-12-15", "zone": "light"})   # In progress
        self.assertEqual(places[3], {"at": "2026-12-17", "zone": "light"})   # Reminder with a time
        self.assertEqual(places[4], {"at": "backlog", "zone": "light"})      # Reminder before the plan
        self.assertEqual(places[5], {"at": "backlog", "zone": "light"})
        self.assertEqual(places[6], {"at": "done", "zone": "light"})         # resolved wins over Today

    def test_page_title_names_the_month_of_the_first_day_only_when_it_differs(self):
        self.assertEqual(plan3.page_title(["2026-12-15", "2026-12-16", "2026-12-17"]), "3-day plan, Tue 15 to Thu 17 Dec")
        self.assertEqual(plan3.page_title(["2026-12-30", "2026-12-31", "2027-01-04"]), "3-day plan, Wed 30 Dec to Mon 4 Jan")
        self.assertEqual(plan3.page_title(["2026-12-15"]), "1-day plan, Tue 15 Dec")

    def test_render_board_markup_escapes_and_drops_unsafe_links(self):
        path = self.write(self.data())
        out = self.run_cli("render-plan-3-days", "plan-3-days/2026-12-15.json")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(out.stdout.startswith("open ") and out.stdout.strip().endswith("plan-3-days/2026-12-15.html"))
        page = path.with_suffix(".html").read_text()
        self.assertIn('<meta name="daily-workflow-plan-3-days" content="3">', page)
        self.assertIn("<title>3-day plan, Tue 15 to Thu 17 Dec</title>", page)
        self.assertIn('<plan3-board file="plan-3-days/2026-12-15.json" date="2026-12-14" '
                      'generated-at="2026-12-14T18:40:00+01:00" next-day="2026-12-18" next-day-label="Fri 18 Dec">', page)
        # The free time of a day is whole 🍅; the unit and the text around it belong to the page.
        self.assertIn('<plan3-day date="2026-12-15" name="Tue" label="15 Dec" free="13">'
                      'Daily 9:10–9:30, Planning 9:20–10:30, Deep Work 10:30–14:30, Late call 17:00–18:30</plan3-day>', page)
        self.assertIn('<plan3-day date="2026-12-16" name="Wed" label="16 Dec" free="17">office day', page)
        self.assertIn('<plan3-day date="2026-12-17" name="Thu" label="17 Dec" free="1">', page)
        # A deep focus card without an estimate counts as one Deep Work block (120 min in the example config).
        self.assertIn('<plan3-card card-id="c1" href="https://www.notion.so/c1" est="4" assumed category="Work" priority="P1" '
                      'deep due="2026-12-17" due-label="Thu 17 Dec" at="2026-12-16" zone="heavy">PROJ-1 &lt;b&gt;deep&lt;/b&gt;',
                      page)
        self.assertIn('card-id="c2" href="https://www.notion.so/c2" est="2" category="Work" at="2026-12-15" zone="heavy"', page)
        self.assertIn('card-id="c3" href="https://www.notion.so/c3" est="1" category="Home" pr at="2026-12-15" zone="light"',
                      page)
        self.assertIn('card-id="c4" href="https://www.notion.so/c4" est="0.5" category="Work+Home" at="2026-12-17"', page)
        self.assertIn('<plan3-card card-id="c5" est="1" category="Work" at="backlog" zone="light">', page)
        self.assertIn('est="1" category="Work" highlight="on the train" at="backlog"', page)
        # A resolved card starts in Done and carries the reason.
        self.assertIn('card-id="c7" href="https://www.notion.so/c7" est="1" category="Work" pr resolved="PR merged" '
                      'at="done" zone="light"', page)
        # The card shows neither the project nor the Status.
        self.assertNotIn("project=", page)
        self.assertNotIn("status=", page)
        self.assertNotIn("javascript:", page)
        self.assertNotIn("<plan3-note", page)
        self.assertIn('<plan3-window window-id="w1" label="Wed 16 Dec 10:30–13:00" chosen></plan3-window>', page)
        self.assertIn('<plan3-window window-id="w2" label="Thu 17 Dec 11:15–15:00">after the talk</plan3-window>', page)
        self.assertIn("<plan3-deep-note>A block stands on Tue.</plan3-deep-note>", page)
        self.assertIn('<plan3-missing source="Google Calendar">not signed in</plan3-missing>', page)
        for name in plan3.ASSETS:
            self.assertEqual((path.parent / "assets" / name).read_bytes(), (plan.ASSETS_DIR / name).read_bytes())
        # The day plans are not touched: a 3-day plan lives in its own folder.
        self.assertEqual(list(core.plans_dir().glob("*")), [])

    def test_render_needs_days(self):
        self.write({"date": "2026-12-14", "cards": []})
        out = self.run_cli("render-plan-3-days", "plan-3-days/2026-12-15.json")
        self.assertEqual(out.returncode, 1)
        self.assertIn("needs `days`", out.stderr)

    def apply(self, *lines):
        text = "\n".join(["/daily-workflow:plan-3-days apply plan-3-days/2026-12-15.json"] + [json.dumps(x) for x in lines])
        out = self.run_cli("plan-3-days-apply", "plan-3-days/2026-12-15.json", stdin=text)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_apply_returns_only_the_status_and_reminder_that_differ(self):
        path = self.write(self.data())
        result = self.apply(
            {"id": "c1", "title": "x", "at": "2026-12-15", "zone": "heavy"},   # first day: Today and a Reminder
            {"id": "c2", "title": "x", "at": "2026-12-16", "zone": "light"},   # Today, planned later: Next Actions
            {"id": "c3", "title": "x", "at": "2026-12-15", "zone": "light"},   # In progress keeps its Status
            {"id": "c4", "title": "x", "at": "2026-12-17", "zone": "light"},   # already there: nothing
            {"id": "c5", "title": "x", "at": "later"},                         # Later: no Reminder, Next Actions
            {"id": "c6", "title": "x", "at": "done"},
            {"id": "c7", "title": "x", "at": "done"},                          # resolved and left in Done
            {"id": "gone", "title": "x", "at": "backlog"},
            {"id": "c4", "title": "x", "at": "2099-01-01", "zone": "light"},   # not a day of the plan
            {"later": "clear"}, {"deep_work": ["w2", "nope"]}, {"note": " keep Thursday free "},
        )
        self.assertEqual(result["changes"], [
            {"id": "c1", "title": "PROJ-1 <b>deep</b>", "url": "https://www.notion.so/c1", "status": "Today",
             "reminder": "2026-12-15"},
            {"id": "c2", "title": "Card 2", "url": "https://www.notion.so/c2", "status": "Next Actions", "reminder": "2026-12-16"},
            {"id": "c3", "title": "Card 3", "url": "https://www.notion.so/c3", "reminder": "2026-12-15"},
            {"id": "c5", "title": "Card 5", "url": "", "status": "Next Actions", "reminder": ""},
            {"id": "c6", "title": "Card 6", "url": "https://www.notion.so/c6", "status": "Done"},
            {"id": "c7", "title": "Card 7", "url": "https://www.notion.so/c7", "status": "Done"},
        ])
        self.assertEqual(result["unchanged"], 1)
        self.assertEqual(result["unknown"], ["gone", "c4"])
        self.assertEqual(result["days"], [{"date": "2026-12-15", "heavy": 1, "light": 1},
                                          {"date": "2026-12-16", "heavy": 0, "light": 1},
                                          {"date": "2026-12-17", "heavy": 0, "light": 1}])
        self.assertEqual((result["backlog"], result["later"], result["done"], result["later_rule"]), (0, 1, 2, "clear"))
        self.assertEqual(result["deep_work"], [{"id": "w2", "date": "2026-12-17", "start": "11:15", "end": "15:00", "cards": [
            {"title": "PROJ-1 <b>deep</b>", "url": "https://www.notion.so/c1", "day": "2026-12-15"}]}])
        self.assertEqual((result["note"], result["notes"]), ("keep Thursday free", []))
        self.assertTrue(result["open"].endswith("plan-3-days/2026-12-15.html"))
        data = json.loads(path.read_text())
        self.assertEqual(data["placed"]["c2"], {"at": "2026-12-16", "zone": "light"})
        self.assertEqual(data["cards"][0]["status"], "Today")
        self.assertEqual(data["deep_work"]["chosen"], ["w2"])
        self.assertEqual(data["later"], "clear")
        self.assertNotIn("notes", data)
        page = path.with_suffix(".html").read_text()
        self.assertIn('later="clear" applied-at=', page)
        self.assertIn('note="keep Thursday free"', page)
        self.assertIn('card-id="c2" href="https://www.notion.so/c2" est="2" category="Work" at="2026-12-16" zone="light"', page)
        self.assertIn('<plan3-window window-id="w1" label="Wed 16 Dec 10:30–13:00"></plan3-window>', page)
        self.assertIn('<plan3-window window-id="w2" label="Thu 17 Dec 11:15–15:00" chosen>', page)
        # The same prompt again changes nothing, and the note is not carried out twice.
        again = self.apply({"id": "c1", "title": "x", "at": "2026-12-15", "zone": "heavy"}, {"note": "keep Thursday free"})
        self.assertEqual((again["changes"], again["unchanged"], again["note"], again["deep_work"]), ([], 7, "", []))
        # A card moved back gets its old values again.
        back = self.apply({"id": "c2", "title": "x", "at": "2026-12-15", "zone": "heavy"})
        self.assertEqual(back["changes"], [{"id": "c2", "title": "Card 2", "url": "https://www.notion.so/c2", "status": "Today",
                                            "reminder": "2026-12-15"}])

    def test_a_resolved_card_taken_out_of_done_is_planned_like_any_other(self):
        path = self.write(self.data())
        result = self.apply({"id": "c7", "title": "x", "at": "2026-12-16", "zone": "light"})
        self.assertIn({"id": "c7", "title": "Card 7", "url": "https://www.notion.so/c7", "status": "Next Actions",
                       "reminder": "2026-12-16"}, result["changes"])
        self.assertEqual(result["done"], 0)
        # The page keeps the card where the user put it and still says why it was in Done.
        self.assertIn('pr resolved="PR merged" at="2026-12-16" zone="light"', path.with_suffix(".html").read_text())

    def test_card_notes_are_stored_returned_once_and_get_a_result(self):
        path = self.write(self.data())
        c1 = {"id": "c1", "title": "x", "at": "2026-12-16", "zone": "heavy", "note": " split it <now> "}
        c3 = {"id": "c3", "title": "x", "at": "2026-12-15", "zone": "light", "note": "  "}
        result = self.apply(c1, c3, {"id": "gone", "title": "x", "at": "backlog", "note": "lost"}, {"note": "for the plan"})
        self.assertEqual(result["notes"], [{"id": 1, "card": "c1", "title": "PROJ-1 <b>deep</b>",
                                            "url": "https://www.notion.so/c1", "text": "split it <now>"}])
        # The note of a card is not the note for the whole plan.
        self.assertEqual(result["note"], "for the plan")
        data = json.loads(path.read_text())
        self.assertEqual([(n["id"], n["card"], n["text"], n["result"]) for n in data["notes"]],
                         [(1, "c1", "split it <now>", "")])
        self.assertEqual(data["note"], "for the plan")
        page = path.with_suffix(".html").read_text()
        self.assertIn('<plan3-note card-id="c1">split it &lt;now&gt;</plan3-note>', page)
        # The same prompt again carries no note out twice; a card line alone never sets the note for the plan.
        again = self.apply(c1, c3)
        self.assertEqual((again["notes"], again["note"]), ([], ""))
        self.assertEqual(json.loads(path.read_text())["note"], "for the plan")

        out = self.run_cli("plan-3-days-result", "plan-3-days/2026-12-15.json",
                           stdin='{"id": 1, "result": "applied: Status Waiting for"}\n{"id": 9, "result": "x"}\nnot json\n')
        self.assertEqual(out.returncode, 0, out.stderr)
        stored = json.loads(out.stdout)
        self.assertEqual((stored["updated"], stored["unknown"]), ([1], [9]))
        self.assertTrue(stored["open"].endswith("plan-3-days/2026-12-15.html"))
        self.assertIn('<plan3-note card-id="c1" result="applied: Status Waiting for">split it &lt;now&gt;</plan3-note>',
                      path.with_suffix(".html").read_text())
        # Another note on the same card is a new one; the first note after it is new again as well.
        more = self.apply({**c1, "note": "and add tests"})
        self.assertEqual([(n["id"], n["text"]) for n in more["notes"]], [(2, "and add tests")])
        self.assertEqual([n["id"] for n in self.apply(c1)["notes"]], [3])
        self.assertEqual(len(json.loads(path.read_text())["notes"]), 3)

    def test_a_card_added_on_the_page_is_returned_to_create_and_becomes_a_card_once_created(self):
        path = self.write(self.data())
        first = {"new": "new-a", "title": "  call   the dentist ", "estimate": "2 x 🍅", "category": "Home",
                 "priority": "P2", "at": "2026-12-15", "zone": "light", "note": " project Health "}
        later = {"new": "new-b", "title": "Write <the> report", "estimate": "7 x 🍅", "category": "Other",
                 "priority": "P9", "at": "2026-12-16"}
        left = {"new": "new-c", "title": "Read the guide", "at": "backlog"}
        ready = {"new": "new-d", "title": "Already done", "at": "done"}
        result = self.apply(first, later, left, ready, {"new": "new-e", "title": "  ", "at": "backlog"},
                            {"new": "new-f", "title": "x", "at": "2099-01-01"},
                            {"new": "new-g", "title": "Try the tool", "at": "later"}, {"later": "keep"})
        # The Status and Reminder of the place, like every card; a card in the Backlog or in Later has nothing to
        # keep, so it is Next Actions. Anything the form does not offer falls back to its default.
        self.assertEqual(result["create"], [
            {"new": "new-a", "title": "call the dentist", "category": ["Home"], "estimate": "2 x 🍅", "priority": "P2",
             "status": "Today", "reminder": "2026-12-15"},
            {"new": "new-b", "title": "Write <the> report", "category": ["Work"], "estimate": "None", "priority": "",
             "status": "Next Actions", "reminder": "2026-12-16"},
            {"new": "new-c", "title": "Read the guide", "category": ["Work"], "estimate": "None", "priority": "",
             "status": "Next Actions", "reminder": ""},
            {"new": "new-d", "title": "Already done", "category": ["Work"], "estimate": "None", "priority": "",
             "status": "Done", "reminder": ""},
            {"new": "new-g", "title": "Try the tool", "category": ["Work"], "estimate": "None", "priority": "",
             "status": "Next Actions", "reminder": ""},
        ])
        self.assertEqual(result["unknown"], ["new-e", "new-f"])
        self.assertEqual([c["id"] for c in result["changes"]], ["c2", "c3", "c7"])   # only cards that are in Notion
        self.assertEqual(result["notes"], [{"id": 1, "card": "new-a", "title": "call the dentist", "url": "",
                                            "text": "project Health"}])
        # The cards not created yet are counted where they stand: the zone of the line, or the one of the estimate.
        self.assertEqual(result["days"][0], {"date": "2026-12-15", "heavy": 1, "light": 2})
        self.assertEqual(result["days"][1], {"date": "2026-12-16", "heavy": 1, "light": 1})
        self.assertEqual((result["backlog"], result["later"], result["done"]), (3, 1, 2))
        data = json.loads(path.read_text())
        self.assertEqual([n["new"] for n in data["new_cards"]], ["new-a", "new-b", "new-c", "new-d", "new-g"])
        self.assertEqual(len(data["cards"]), 7)
        page = path.with_suffix(".html").read_text()
        self.assertNotIn("new-a", page)   # the page keeps its own copy until the card is created

        # Pasted again before the cards are created: they are returned again, and so is the note, which could not
        # be carried out on a card that is not in Notion.
        again = self.apply(first, later, left, ready)
        self.assertEqual([c["new"] for c in again["create"]], ["new-a", "new-b", "new-c", "new-d"])
        self.assertEqual([(n["id"], n["card"], n["text"]) for n in again["notes"]], [(2, "new-a", "project Health")])
        self.assertEqual(len(json.loads(path.read_text())["notes"]), 1)

        out = self.run_cli("plan-3-days-result", "plan-3-days/2026-12-15.json", stdin="\n".join(json.dumps(r) for r in [
            {"new": "new-a", "id": "n1", "url": "https://www.notion.so/n1", "title": "Call the dentist about <Friday>"},
            {"new": "new-b", "result": "failed: Notion said no"},
            {"new": "new-c", "id": "c1"},            # the page of a card the board already has
            {"new": "new-d", "id": "n4", "url": "javascript:alert(1)"},
            {"new": "gone", "id": "n9"},
            {"id": 2, "result": "applied: Project Health"},
        ]))
        self.assertEqual(out.returncode, 0, out.stderr)
        stored = json.loads(out.stdout)
        self.assertEqual((stored["created"], stored["failed"], stored["updated"], stored["unknown"]),
                         (["n1", "n4"], ["new-b"], [2], ["new-c", "gone"]))
        data = json.loads(path.read_text())
        self.assertEqual(data["cards"][-2], {
            "id": "n1", "url": "https://www.notion.so/n1", "title": "Call the dentist about <Friday>", "category": ["Home"],
            "estimate": "2 x 🍅", "priority": "P2", "status": "Today", "reminder": "2026-12-15", "new": "new-a"})
        self.assertEqual((data["cards"][-1]["title"], data["cards"][-1]["url"]), ("Already done", ""))
        self.assertEqual(data["placed"]["n1"], {"at": "2026-12-15", "zone": "light"})
        self.assertEqual(data["placed"]["n4"]["at"], "done")
        self.assertEqual([(n["new"], n["result"]) for n in data["new_cards"]],
                         [("new-b", "failed: Notion said no"), ("new-c", "")])
        self.assertEqual([(n["card"], n["result"]) for n in data["notes"]], [("n1", "applied: Project Health")])
        page = path.with_suffix(".html").read_text()
        self.assertIn('<plan3-card card-id="n1" href="https://www.notion.so/n1" est="2" category="Home" priority="P2" '
                      'new-id="new-a" at="2026-12-15" zone="light">Call the dentist about &lt;Friday&gt;</plan3-card>', page)
        self.assertIn('<plan3-note card-id="n1" result="applied: Project Health">project Health</plan3-note>', page)
        self.assertIn('<plan3-new new-id="new-b">failed: Notion said no</plan3-new>', page)
        self.assertNotIn('new-id="new-c"', page)

        # The same prompt once more: a created card is a card like any other (its line moves it, nothing is created
        # and its note is not carried out twice), the failed one is returned again and the one the page no longer
        # has is dropped.
        last = self.apply({**first, "at": "2026-12-17", "zone": "heavy"}, later, ready)
        self.assertEqual(last["create"], [{"new": "new-b", "title": "Write <the> report", "category": ["Work"],
                                           "estimate": "None", "priority": "", "status": "Next Actions",
                                           "reminder": "2026-12-16"}])
        self.assertEqual(last["notes"], [])
        self.assertEqual(last["changes"], [{"id": "n1", "title": "Call the dentist about <Friday>",
                                            "url": "https://www.notion.so/n1", "status": "Next Actions",
                                            "reminder": "2026-12-17"}])
        data = json.loads(path.read_text())
        self.assertEqual([n["new"] for n in data["new_cards"]], ["new-b"])
        self.assertEqual(data["new_cards"][0]["result"], "failed: Notion said no")
        self.assertEqual(data["placed"]["n1"], {"at": "2026-12-17", "zone": "heavy"})
        self.assertEqual(len(data["cards"]), 9)

    def test_later_rules_and_in_progress_cards_put_off(self):
        path = self.write(self.data())
        lines = [{"id": f"c{i}", "title": "x", "at": "later"} for i in range(1, 8)]
        result = self.apply(*lines, {"later": "next_day"})
        self.assertEqual((result["later_rule"], result["later"], result["backlog"], result["done"]), ("next_day", 7, 0, 0))
        changed = {c["id"]: c for c in result["changes"]}
        self.assertEqual(changed["c2"], {"id": "c2", "title": "Card 2", "url": "https://www.notion.so/c2",
                                         "status": "Next Actions", "reminder": "2026-12-18"})
        self.assertEqual(changed["c6"]["reminder"], "2026-12-18")
        self.assertNotIn("status", changed["c6"])
        # An In progress card is no longer in progress and gets no Reminder, whatever the rule.
        self.assertEqual(changed["c3"], {"id": "c3", "title": "Card 3", "url": "https://www.notion.so/c3", "status": "Next Actions"})
        # Without a rule in the prompt, the rule of the last apply holds; the same prompt changes nothing.
        again = self.apply(*lines)
        self.assertEqual((again["later_rule"], again["changes"]), ("next_day", []))
        self.assertIn('later="next_day"', path.with_suffix(".html").read_text())
        # Planned for a day and put off again, it is a card like any other.
        self.apply({"id": "c3", "title": "x", "at": "2026-12-16", "zone": "light"})
        self.assertEqual(self.apply(lines[2])["changes"][0]["reminder"], "2026-12-18")
        data = self.data()
        data.pop("next_day")
        self.write(data)
        result = self.apply(*lines, {"later": "next_day"})   # no next day in the plan: the default rule
        self.assertEqual(result["later_rule"], "clear")
        self.write(self.data())
        result = self.apply(*lines, {"later": "keep"})
        self.assertEqual([(c["id"], c["status"]) for c in result["changes"]], [("c3", "Next Actions")])

    def test_cards_left_in_the_backlog_do_not_change(self):
        for rule in ("clear", "next_day", "keep"):
            path = self.write(self.data())
            result = self.apply(*[{"id": f"c{i}", "title": "x", "at": "backlog"} for i in range(1, 8)], {"later": rule})
            self.assertEqual((result["changes"], result["unchanged"], result["backlog"]), ([], 7, 7))
            self.assertEqual(json.loads(path.read_text())["cards"][1]["reminder"], "2026-12-17")


class GithubEstimateTest(unittest.TestCase):
    def test_estimate_by_changed_files(self):
        cases = {1: "0.25 x 🍅", 3: "0.25 x 🍅", 4: "0.5 x 🍅", 9: "0.5 x 🍅", 10: "1 x 🍅", 19: "1 x 🍅",
                 20: "2 x 🍅", 39: "2 x 🍅", 40: "3 x 🍅", 400: "3 x 🍅"}
        for files, expected in cases.items():
            self.assertEqual(github.estimate(files), expected, files)
        self.assertIsNone(github.estimate(None))

    def test_small_is_under_ten_files(self):
        self.assertTrue(github.is_small(9))
        self.assertFalse(github.is_small(10))
        self.assertFalse(github.is_small(None))

    def test_slim_carries_size_estimate(self):
        pr = {"url": "https://github.com/org/shop/pull/412", "number": 412, "title": "T", "changedFiles": 7,
              "additions": 120, "deletions": 30, "author": {"login": "alice"}}
        self.assertEqual(github.slim(pr, "me")["size"],
                         {"additions": 120, "deletions": 30, "files": 7, "estimate": "0.5 x 🍅", "small": True})


class GithubStateTest(unittest.TestCase):
    URL = "https://github.com/org/shop/pull/412"

    def pr(self, **over):
        pr = {"url": self.URL, "number": 412, "title": "Batch processing", "author": {"login": "alice"},
              "state": "OPEN", "isDraft": False, "createdAt": "2026-11-20T09:00:00Z", "changedFiles": 12,
              "additions": 200, "deletions": 10, "reviews": [], "reviewRequests": [{"login": "me"}]}
        pr.update(over)
        return pr

    def review(self, login, state, at):
        return {"author": {"login": login}, "state": state, "submittedAt": at}

    def test_pr_key_keeps_only_the_pull_request(self):
        self.assertEqual(github.pr_key(self.URL + "/files#diff-1"), self.URL)
        self.assertEqual(github.pr_key(" " + self.URL + "?w=1"), self.URL)
        self.assertIsNone(github.pr_key("https://github.com/org/shop/issues/412"))
        self.assertIsNone(github.pr_key("https://example.com/org/shop/pull/412"))
        self.assertIsNone(github.pr_key(None))

    def test_open_pr_without_reviews_has_no_marks(self):
        state = github.review_state(self.pr(), "me")
        self.assertEqual((state["state"], state["approved_by"], state["trash"], state["marks"]), ("open", [], "", []))
        self.assertEqual(state["slack_phrase"], "shop/pull/412")
        self.assertEqual(state["created_epoch"], 1795165200)
        self.assertEqual(state["size"]["estimate"], "1 x 🍅")

    def test_merged_and_closed_propose_trash_also_for_my_own_pr(self):
        merged = github.review_state(self.pr(state="MERGED", mergedAt="2026-11-22T10:00:00Z"), "me")
        self.assertEqual((merged["trash"], merged["marks"]), ("PR merged", [{"kind": "merged", "text": "Merged"}]))
        closed = github.review_state(self.pr(state="CLOSED", author={"login": "me"}), "me")
        self.assertEqual((closed["mine"], closed["trash"], closed["marks"]),
                         (True, "PR closed", [{"kind": "closed", "text": "Closed"}]))

    def test_an_approval_by_someone_else_counts_and_a_later_comment_keeps_it(self):
        reviews = [self.review("bob", "APPROVED", "2026-11-21T10:00:00Z"),
                   self.review("bob", "COMMENTED", "2026-11-21T12:00:00Z"),
                   self.review("carol", "COMMENTED", "2026-11-21T13:00:00Z")]
        state = github.review_state(self.pr(reviews=reviews), "me")
        self.assertEqual(state["approved_by"], ["bob"])
        self.assertEqual(state["marks"], [{"kind": "approved", "text": "Approved by bob"}])
        self.assertEqual(state["trash"], "")

    def test_a_dismissed_or_replaced_approval_does_not_count(self):
        reviews = [self.review("bob", "APPROVED", "2026-11-21T10:00:00Z"),
                   self.review("bob", "DISMISSED", "2026-11-21T12:00:00Z"),
                   self.review("carol", "APPROVED", "2026-11-21T10:00:00Z"),
                   self.review("carol", "CHANGES_REQUESTED", "2026-11-21T14:00:00Z")]
        self.assertEqual(github.review_state(self.pr(reviews=reviews), "me")["approved_by"], [])

    def test_my_own_approval_is_not_someone_else(self):
        reviews = [self.review("me", "APPROVED", "2026-11-21T10:00:00Z")]
        state = github.review_state(self.pr(reviews=reviews, reviewRequests=[]), "me")
        self.assertEqual(state["approved_by"], [])
        self.assertEqual((state["reviewed_by_me"], state["trash"], state["my_review_at"]),
                         (True, "already reviewed by you", "2026-11-21T10:00:00Z"))
        self.assertEqual(state["marks"], [{"kind": "reviewed", "text": "Reviewed by you"}])

    def test_a_new_request_or_only_a_comment_keeps_the_review_open(self):
        mine = [self.review("me", "CHANGES_REQUESTED", "2026-11-21T10:00:00Z")]
        asked_again = github.review_state(self.pr(reviews=mine), "me")
        self.assertEqual((asked_again["reviewed_by_me"], asked_again["trash"]), (False, ""))
        comment = [self.review("me", "COMMENTED", "2026-11-21T10:00:00Z")]
        only_comment = github.review_state(self.pr(reviews=comment, reviewRequests=[]), "me")
        self.assertEqual((only_comment["reviewed_by_me"], only_comment["my_review"]), (False, None))

    def test_my_own_open_pr_gets_no_approval_mark(self):
        reviews = [self.review("bob", "APPROVED", "2026-11-21T10:00:00Z")]
        state = github.review_state(self.pr(author={"login": "me"}, reviews=reviews, reviewRequests=[]), "me")
        self.assertEqual((state["mine"], state["approved_by"], state["marks"], state["trash"]), (True, [], [], ""))

    def test_states_reads_each_pr_once_and_ignores_other_urls(self):
        calls = []

        def fake(*args, **kwargs):
            calls.append(args)
            return {"login": "me"} if args[:2] == ("api", "user") else self.pr(state="MERGED")

        with mock.patch.object(github, "gh_json", side_effect=fake):
            result = github.states([self.URL, self.URL + "/files", "https://example.com/x", ""])
        self.assertEqual([p["url"] for p in result["prs"]], [self.URL])
        self.assertEqual(len([c for c in calls if c[:2] == ("pr", "view")]), 1)
        with mock.patch.object(github, "gh_json", side_effect=AssertionError("no call without a PR")):
            self.assertEqual(github.states(["https://example.com/x"])["prs"], [])

    def test_states_reports_a_pr_that_cannot_be_read(self):
        def fake(*args, **kwargs):
            if args[:2] == ("api", "user"):
                return {"login": "me"}
            raise github.GhError("gh pr view: not found")

        with mock.patch.object(github, "gh_json", side_effect=fake):
            result = github.states([self.URL])
        self.assertEqual((result["prs"], result["errors"]), ([], ["gh pr view: not found"]))


class InboxTest(WorklogTestCase):
    run_cli = CliTest.run_cli

    def test_first_window_starts_at_last_workday(self):
        win = json.loads(self.run_cli("inbox", "start").stdout)
        self.assertTrue(win["first_run"])
        expected = core.last_workday(core.now().date()).isoformat()
        self.assertEqual(win["since_date"], expected)
        self.assertTrue(win["since"].startswith(expected + "T00:00:00"))

    def test_record_moves_cursor_and_filters_duplicates(self):
        urls = ["https://team.slack.com/archives/C1/p1?thread_ts=1.2", "https://github.com/org/shop/pull/412/"]
        out = self.run_cli("inbox", "record", "--cursor", "2026-11-23T09:30:00+01:00", stdin=json.dumps(urls))
        self.assertEqual(out.returncode, 0, out.stderr)
        win = json.loads(self.run_cli("inbox", "start").stdout)
        self.assertFalse(win["first_run"])
        self.assertEqual(win["since"], "2026-11-23T09:30:00+01:00")
        checked = json.loads(self.run_cli("inbox", "check", stdin=json.dumps([
            "https://github.com/org/shop/pull/412",
            "https://team.slack.com/archives/C1/p1?thread_ts=9.9",
            "https://mail.google.com/mail/u/0/#all/abc",
        ])).stdout)
        self.assertEqual(checked["known"], ["https://github.com/org/shop/pull/412",
                                            "https://team.slack.com/archives/C1/p1?thread_ts=9.9"])
        self.assertEqual(checked["new"], ["https://mail.google.com/mail/u/0/#all/abc"])

    def test_slack_permalinks_are_keyed_without_the_query(self):
        self.assertEqual(core.normalize_url("https://Team.slack.com/archives/C1/p17/?thread_ts=1.2&cid=C1"),
                         "https://team.slack.com/archives/C1/p17")
        self.assertEqual(core.normalize_url("https://mail.google.com/mail/u/0/#all/abc"),
                         "https://mail.google.com/mail/u/0#all/abc")
        self.assertEqual(core.normalize_url("https://example.com/a?x=1"), "https://example.com/a?x=1")

    def test_keys_stored_with_thread_ts_still_match(self):
        core.ensure_home()
        stamp = core.now().isoformat(timespec="seconds")
        inbox.state_path().parent.mkdir(parents=True, exist_ok=True)
        inbox.state_path().write_text(json.dumps(
            {"cursor": "", "seen": {"https://team.slack.com/archives/C1/p5?thread_ts=4.0": stamp}}))
        knowledge.state_path().parent.mkdir(parents=True, exist_ok=True)
        knowledge.state_path().write_text(json.dumps({"sources": {
            "https://team.slack.com/archives/C1/p6?thread_ts=4.0": {"file": "a.md", "kind": "knowledge", "at": stamp}}}))
        checked = inbox.check(["https://team.slack.com/archives/C1/p5", "https://team.slack.com/archives/C1/p6"])
        self.assertEqual(checked["known"], ["https://team.slack.com/archives/C1/p5"])
        self.assertEqual(checked["knowledge"], ["https://team.slack.com/archives/C1/p6"])
        self.assertEqual(knowledge.check(["https://team.slack.com/archives/C1/p6"])["known"],
                         ["https://team.slack.com/archives/C1/p6"])

    def test_record_without_cursor_keeps_window(self):
        self.run_cli("inbox", "record", "--cursor", "2026-11-23T09:30:00+01:00", stdin="[]")
        self.run_cli("inbox", "record", "https://mail.google.com/mail/u/0/#all/abc")
        state = json.loads(inbox.state_path().read_text())
        self.assertEqual(state["cursor"], "2026-11-23T09:30:00+01:00")
        self.assertEqual(len(state["seen"]), 1)
        checked = json.loads(self.run_cli("inbox", "check", "https://mail.google.com/mail/u/0/#all/abc",
                                          "https://mail.google.com/mail/u/0/#all/xyz").stdout)
        self.assertEqual(checked["known"], ["https://mail.google.com/mail/u/0/#all/abc"])

    def test_registry_prunes_after_30_days(self):
        old = (core.now() - dt.timedelta(days=31)).isoformat(timespec="seconds")
        core.write_json_atomic(inbox.state_path(), {"cursor": "", "seen": {"https://x.test/old": old}})
        self.assertEqual(inbox.check(["https://x.test/old"])["new"], ["https://x.test/old"])
        inbox.record(["https://x.test/new"], None)
        self.assertEqual(list(json.loads(inbox.state_path().read_text())["seen"]), ["https://x.test/new"])

    def test_order_blocking_then_due_then_oldest(self):
        entries = [
            {"id": "old", "created_at": "2026-11-20T10:00:00+01:00", "cards": [{}]},
            {"id": "newer", "created_at": "2026-11-22T10:00:00+01:00", "cards": [{}]},
            {"id": "due", "created_at": "2026-11-22T11:00:00+01:00", "cards": [{"due": "2026-11-25"}]},
            {"id": "blocking", "created_at": "2026-11-22T12:00:00+01:00", "waiting_on_me": True, "cards": [{}]},
            {"title": "no id"},
        ]
        self.assertEqual([x["id"] for x in inbox.order(entries)], ["blocking", "due", "old", "newer"])

    def test_order_puts_two_minute_entries_first(self):
        entries = [
            {"id": "blocking", "created_at": "2026-11-22T12:00:00+01:00", "waiting_on_me": True, "cards": [{}]},
            {"id": "quick-old", "created_at": "2026-11-20T10:00:00+01:00", "two_minute": "Reply yes", "cards": [{}]},
            {"id": "quick-blocking", "created_at": "2026-11-22T10:00:00+01:00", "two_minute": "Approve",
             "waiting_on_me": True, "cards": [{}]},
            {"id": "old", "created_at": "2026-11-19T10:00:00+01:00", "cards": [{}]},
        ]
        self.assertEqual([x["id"] for x in inbox.order(entries)], ["quick-blocking", "quick-old", "blocking", "old"])

    def test_render_two_minute_action(self):
        data = self.page_data(entries=[{
            "id": "q1", "title": "Reply to Alice", "created_at": "2026-11-22T10:00:00+01:00",
            "two_minute": "Reply <yes> in the DM", "cards": [{"outcome": "done", "title": "Confirm field to Alice"}],
        }, {"id": "n1", "title": "Other", "created_at": "2026-11-21T10:00:00+01:00", "cards": [{"outcome": "next", "title": "Other"}]}])
        _, html_path = self.render_page(data)
        page = html_path.read_text()
        self.assertIn("<inbox-two-minute>Reply &lt;yes&gt; in the DM</inbox-two-minute>", page)
        self.assertEqual(page.count("<inbox-two-minute>"), 1)

    def test_render_keeps_calendar_and_today_outcomes(self):
        data = self.page_data(entries=[
            {"id": f"o{i}", "title": f"Entry {i}", "created_at": f"2026-11-2{i}T10:00:00+01:00",
             "cards": [{"outcome": o, "title": f"Card {i}", "reminder": "2026-12-03"}]}
            for i, o in enumerate(("calendar", "today", "today_candidates", "bogus"))
        ])
        _, html_path = self.render_page(data)
        page = html_path.read_text()
        for o in ("calendar", "today", "today_candidates", "keep"):
            self.assertIn(f'outcome="{o}"', page)
        self.assertNotIn('outcome="bogus"', page)

    def page_data(self, **extra):
        data = {
            "date": "2026-11-23", "generated_at": "2026-11-23T09:31:04+01:00",
            "captured": {"created": 1, "skipped": 2},
            "agenda_cards": [{"id": "a1", "name": "Alice"}],
            "entries": [{
                "id": "p1", "url": "javascript:alert(1)", "title": "<img src=x onerror=alert(1)>",
                "source": {"label": "PR org/shop#412 by alice", "url": "https://github.com/org/shop/pull/412"},
                "age": "4 d", "created_at": "2026-11-19T10:00:00+01:00", "waiting_on_me": True,
                "why": "</inbox-why><script>alert(2)</script>",
                "cards": [{"outcome": "next", "title": "Review Alice's batch processing (shop#412)", "category": ["Work"],
                           "estimate": "1 x 🍅", "priority": "P1", "reminder": "2026-11-23", "due": "", "project": "Hiring"}],
            }, {
                "id": "p2", "url": "https://www.notion.so/p2", "title": "Zmiany na stronie", "source": None, "age": "2 d",
                "why": "Two independent changes.",
                "cards": [
                    {"outcome": "next", "title": "Dodać zdjęcie sali", "category": ["Home"], "estimate": "0.5 x 🍅"},
                    {"outcome": "bogus", "title": "Dodać przerywniki", "category": ["Work", "Home"]},
                ],
            }],
            "missing_sources": [{"source": "Gmail", "reason": "not signed in"}],
        }
        data.update(extra)
        return data

    def render_page(self, data, name="2026-11-23-0931.json"):
        core.ensure_home()
        path = inbox.inbox_dir() / name
        path.write_text(json.dumps(data))
        out = self.run_cli("render-inbox", f"inbox/{name}")
        return out, path.with_suffix(".html")

    def test_render_single_and_split_entries_as_markup(self):
        out, html_path = self.render_page(self.page_data())
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("2026-11-23-0931.html", out.stdout)
        page = html_path.read_text()
        self.assertIn('<meta name="daily-workflow-inbox" content="1">', page)
        self.assertIn('<inbox-app file="inbox/2026-11-23-0931.json" date="2026-11-23"', page)
        self.assertIn('captured="1" skipped="2"', page)
        self.assertIn('<inbox-agenda name="Alice"></inbox-agenda>', page)
        self.assertIn('<inbox-missing source="Gmail">not signed in</inbox-missing>', page)
        self.assertIn('<inbox-entry entry-id="p1" age="4 d" waiting>', page)
        self.assertIn('<inbox-original href="https://github.com/org/shop/pull/412" label="PR org/shop#412 by alice">', page)
        self.assertIn('<inbox-card outcome="next" category="Work" estimate="1 x 🍅" priority="P1" reminder="2026-11-23" '
                      'project="Hiring">Review Alice&#x27;s batch processing (shop#412)</inbox-card>', page)
        self.assertIn('<inbox-entry entry-id="p2" age="2 d" page-url="https://www.notion.so/p2">', page)
        self.assertIn('<inbox-original>Zmiany na stronie</inbox-original>', page)
        self.assertIn('<inbox-card outcome="next" category="Home" estimate="0.5 x 🍅">Dodać zdjęcie sali</inbox-card>', page)
        self.assertIn('<inbox-card outcome="keep" category="Work+Home">Dodać przerywniki</inbox-card>', page)
        self.assertLess(page.index('entry-id="p1"'), page.index('entry-id="p2"'))
        for name in inbox.ASSETS:
            self.assertEqual((inbox.inbox_dir() / "assets" / name).read_bytes(), (inbox.ASSETS_DIR / name).read_bytes())
            if name != plan.BASE_STYLE:
                self.assertIn(f'assets/{name}', page)
        self.assertNotIn("<style", page)

    def test_render_fills_empty_first_card_title_with_original(self):
        data = self.page_data(entries=[{
            "id": "t1", "title": "Review shop#250: Add release notes endpoint", "created_at": "2026-11-22T10:00:00+01:00",
            "cards": [{"outcome": "trash", "title": ""}, {"outcome": "next", "title": ""}],
        }])
        _, html_path = self.render_page(data)
        page = html_path.read_text()
        self.assertIn('<inbox-card outcome="trash" category="Work">Review shop#250: Add release notes endpoint</inbox-card>', page)
        self.assertIn('<inbox-card outcome="next" category="Work"></inbox-card>', page)

    def test_render_escapes_content_and_drops_unsafe_links(self):
        _, html_path = self.render_page(self.page_data())
        page = html_path.read_text()
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", page)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("</inbox-why><script>", page)
        self.assertNotIn("javascript:", page)

    def test_render_overwrites_stale_assets(self):
        stale = inbox.inbox_dir() / "assets" / "inbox.css"
        stale.parent.mkdir(parents=True, exist_ok=True)
        stale.write_text("old")
        self.render_page(self.page_data())
        self.assertEqual(stale.read_bytes(), (inbox.ASSETS_DIR / "inbox.css").read_bytes())

    def test_render_rejects_old_format_and_entries_without_cards(self):
        out, _ = self.render_page({"date": "2026-11-23", "cards": [{"id": "p1", "proposal": {}}]})
        self.assertEqual(out.returncode, 1)
        self.assertIn("old page JSON format", out.stderr)
        out, _ = self.render_page({"date": "2026-11-23", "entries": [{"id": "p1", "title": "x"}]})
        self.assertEqual(out.returncode, 1)
        self.assertIn("has no cards", out.stderr)

    def test_start_gives_the_day_filter_for_slack_todos(self):
        win = json.loads(self.run_cli("inbox", "start").stdout)
        today = core.now().date()
        self.assertEqual(win["todos_after"], (today - dt.timedelta(days=31)).isoformat())

    def test_check_separates_urls_stored_as_knowledge(self):
        core.ensure_home()
        knowledge.add([
            {"file": "event-pipeline.md", "title": "Retry policy", "summary": "Three retries.",
             "url": "https://team.slack.com/archives/C1/p1"},
            {"kind": "request", "summary": "Asks for a review.", "url": "https://team.slack.com/archives/D1/p2"},
        ])
        inbox.record(["https://team.slack.com/archives/C1/p3"], None)
        checked = json.loads(self.run_cli("inbox", "check", stdin=json.dumps([
            "https://team.slack.com/archives/C1/p1", "https://team.slack.com/archives/D1/p2",
            "https://team.slack.com/archives/C1/p3", "https://team.slack.com/archives/C1/p4",
        ])).stdout)
        self.assertEqual(checked["knowledge"], ["https://team.slack.com/archives/C1/p1"])
        self.assertEqual(checked["known"], ["https://team.slack.com/archives/C1/p3"])
        self.assertEqual(checked["new"], ["https://team.slack.com/archives/D1/p2", "https://team.slack.com/archives/C1/p4"])

    def test_render_reading_and_reference_with_the_knowledge_files(self):
        data = self.page_data(
            knowledge_files=[{"file": "event-pipeline.md", "title": "Event <pipeline>"}, {"file": "../x.md", "title": "bad"}],
            entries=[
                {"id": "r1", "title": "Article", "cards": [{"outcome": "reading", "title": "Retry patterns"}]},
                {"id": "r2", "title": "Note", "cards": [{"outcome": "reference", "title": "Deploy freeze", "file": "event-pipeline.md"}]},
                {"id": "r3", "title": "Other", "cards": [{"outcome": "reference", "title": "Bad file", "file": "../../etc/passwd"}]},
            ])
        _, html_path = self.render_page(data)
        page = html_path.read_text()
        self.assertIn('<inbox-knowledge file="event-pipeline.md">Event &lt;pipeline&gt;</inbox-knowledge>', page)
        self.assertEqual(page.count("<inbox-knowledge"), 1)
        self.assertIn('<inbox-card outcome="reading" category="Work">Retry patterns</inbox-card>', page)
        self.assertIn('<inbox-card outcome="reference" category="Work" file="event-pipeline.md">Deploy freeze</inbox-card>', page)
        self.assertIn('<inbox-card outcome="reference" category="Work">Bad file</inbox-card>', page)
        self.assertNotIn("passwd", page)

    def test_render_marks_under_the_original(self):
        data = self.page_data(entries=[{
            "id": "m1", "title": "Review org/shop#412", "cards": [{"outcome": "next", "title": "Review"}],
            "marks": [{"kind": "approved", "text": "Approved by <bob>"},
                      {"kind": "asked", "text": "Asked on Slack by Alice", "url": "https://example.slack.com/archives/C1/p1"},
                      {"kind": "bogus", "text": "Other", "url": "javascript:alert(1)"},
                      {"kind": "merged", "text": " "}, "not a mark"],
        }])
        _, html_path = self.render_page(data)
        page = html_path.read_text()
        self.assertIn('<inbox-mark kind="approved">Approved by &lt;bob&gt;</inbox-mark>', page)
        self.assertIn('<inbox-mark kind="asked" href="https://example.slack.com/archives/C1/p1">'
                      'Asked on Slack by Alice</inbox-mark>', page)
        self.assertIn("<inbox-mark>Other</inbox-mark>", page)
        self.assertEqual(page.count("<inbox-mark"), 3)
        self.assertNotIn("javascript:", page)
        self.assertLess(page.index("<inbox-original"), page.index("<inbox-mark"))
        self.assertLess(page.index("<inbox-mark"), page.index("<inbox-card"))

    def test_render_projects_and_drops_a_proposed_project_that_does_not_exist(self):
        entries = [
            {"id": "p1", "title": "One", "cards": [{"outcome": "next", "title": "One", "project": "Hiring"}]},
            {"id": "p2", "title": "Two", "cards": [{"outcome": "next", "title": "Two", "project": "Invented"}]},
        ]
        _, html_path = self.render_page(self.page_data(projects=["Hiring", "Plat<form>", "Hiring", "", 7], entries=entries))
        page = html_path.read_text()
        self.assertEqual(page.count("<inbox-project"), 2)
        self.assertIn('<inbox-project name="Hiring"></inbox-project>', page)
        self.assertIn('<inbox-project name="Plat&lt;form&gt;"></inbox-project>', page)
        self.assertIn('<inbox-card outcome="next" category="Work" project="Hiring">One</inbox-card>', page)
        self.assertIn('<inbox-card outcome="next" category="Work">Two</inbox-card>', page)
        # Without the list (a page JSON written before it existed) the project stays as it is.
        _, html_path = self.render_page(self.page_data(entries=entries))
        self.assertIn('project="Invented"', html_path.read_text())

    def test_render_empty_inbox(self):
        core.ensure_home()
        path = inbox.inbox_dir() / "2026-11-23-1000.json"
        path.write_text(json.dumps({"date": "2026-11-23", "entries": []}))
        page = inbox.render_file(path, "inbox/2026-11-23-1000.json").read_text()
        self.assertIn('<inbox-app file="inbox/2026-11-23-1000.json" date="2026-11-23">\n</inbox-app>', page)


class KnowledgeTest(WorklogTestCase):
    run_cli = CliTest.run_cli
    THREAD = "https://team.slack.com/archives/C1/p1700000000000100"

    def setUp(self):
        super().setUp()
        core.ensure_home()
        (self.home / "config.toml").write_text('[slack]\nchannels = ["#team-proj", "#proj-alerts"]\n')
        core.reset_config_cache()

    def lines(self, *rows):
        return "/daily-workflow header\n" + "\n".join(json.dumps(r) for r in rows)

    def test_first_start_reads_thirty_days_of_every_followed_channel(self):
        start = json.loads(self.run_cli("knowledge", "start").stdout)
        self.assertTrue(start["first_run"])
        self.assertEqual(start["files"], [])
        self.assertEqual(start["dir"], str(self.home / "knowledge"))
        day = (core.now().date() - dt.timedelta(days=30)).isoformat()
        self.assertEqual([(c["channel"], c["since"][:19], c["first_run"]) for c in start["channels"]],
                         [("#team-proj", f"{day}T00:00:00", True), ("#proj-alerts", f"{day}T00:00:00", True)])
        week = json.loads(self.run_cli("knowledge", "start", "--days", "7").stdout)
        self.assertTrue(week["channels"][0]["since"].startswith((core.now().date() - dt.timedelta(days=7)).isoformat()))
        self.assertEqual(week["channels"][0]["since_epoch"], int(core.parse_ts(week["channels"][0]["since"]).timestamp()))

    def test_messages_of_a_dm_are_kept_verbatim(self):
        content = [{"author": "Bob", "at": "2026-11-21 10:42", "text": "Could you check <b>this</b>?\n\n# not a heading"},
                   {"author": "you", "at": "2026-11-21 10:50", "text": "Yes, after lunch."}]
        out = knowledge.add([
            {"file": "event-pipeline.md", "title": "Retry policy", "summary": "Three retries.",
             "url": "https://team.slack.com/archives/D1/p1", "content": content},
            {"kind": "request", "summary": "Asks for a check.", "url": "https://team.slack.com/archives/D1/p2",
             "source": "DM, Bob", "content": content},
            {"kind": "request", "summary": "Asks for a review.", "url": "https://team.slack.com/archives/D1/p3"},
        ])
        self.assertEqual((out["added"], out["requests"]), (1, 2))
        topic = (self.home / "knowledge" / "event-pipeline.md").read_text()
        self.assertIn("Messages:\n\n> **Bob, 2026-11-21 10:42**\n> Could you check &lt;b>this&lt;/b>?\n>\n"
                      "> # not a heading\n>\n> **you, 2026-11-21 10:50**\n> Yes, after lunch.\n", topic)
        requests = (self.home / "knowledge" / "requests.md").read_text()
        self.assertIn("- DM, Bob: Asks for a check. [thread](https://team.slack.com/archives/D1/p2)\n"
                      "  > **Bob, 2026-11-21 10:42**\n", requests)
        self.assertIn("  > Yes, after lunch.\n- Asks for a review.", requests)
        listed = {f["file"]: f["entries"] for f in knowledge.files()}
        self.assertEqual(listed, {"event-pipeline.md": 1, "requests.md": 2})

    def test_record_moves_only_the_channels_that_were_read(self):
        out = self.run_cli("knowledge", "record", "--cursor", "2026-11-27T09:00:00+01:00", "#team-proj")
        self.assertEqual(out.returncode, 0, out.stderr)
        channels = {c["channel"]: c for c in json.loads(self.run_cli("knowledge", "start", "--days", "90").stdout)["channels"]}
        self.assertEqual(channels["#team-proj"]["since"], "2026-11-27T09:00:00+01:00")
        self.assertFalse(channels["#team-proj"]["first_run"])
        self.assertTrue(channels["#proj-alerts"]["first_run"])
        self.assertEqual(self.run_cli("knowledge", "record", "#team-proj").returncode, 2)

    def test_whole_saved_list_is_due_once_a_week(self):
        def saved():
            return json.loads(self.run_cli("knowledge", "start").stdout)["saved"]

        self.assertEqual((saved()["last_full"], saved()["full_due"]), ("", True))
        self.assertTrue(saved()["since"].startswith((core.now().date() - dt.timedelta(days=30)).isoformat()))
        self.assertEqual(saved()["since_epoch"], int(core.parse_ts(saved()["since"]).timestamp()))
        for days, due in ((6, False), (7, True)):
            cursor = (core.now() - dt.timedelta(days=days)).isoformat(timespec="seconds")
            out = self.run_cli("knowledge", "record", "--cursor", cursor, "--saved-full", "#team-proj")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual((saved()["last_full"], saved()["full_due"]), (cursor, due))
        self.run_cli("knowledge", "record", "--cursor", core.now_iso(), "#team-proj")
        self.assertEqual(saved()["last_full"], cursor)
        knowledge.add([{"file": "notes.md", "title": "A note", "summary": "x"}])
        self.assertEqual(saved()["last_full"], cursor)

    def test_add_writes_topic_files_the_requests_list_and_the_index(self):
        out = self.run_cli("knowledge", "add", stdin=self.lines(
            {"file": "event-pipeline.md", "title": "Event pipeline", "about": "How events are consumed and retried."},
            {"file": "event-pipeline.md", "date": "2026-11-20", "title": "Retry policy of the consumer",
             "summary": "The consumer retries three times, then parks the event.",
             "quote": "we retry 3 times\nthen it goes to the parking topic", "source": "#team-proj, Alice",
             "url": self.THREAD,
             "links": [{"url": "https://example.com/retries", "label": "Retry patterns", "summary": "Compares backoff strategies."},
                       {"url": "https://example.atlassian.net/browse/PROJ-1234", "label": "PROJ-1234"}]},
            {"file": "event-pipeline.md", "date": "2026-11-02", "title": "Schema registry", "summary": "Schemas live in one repo."},
            {"kind": "request", "date": "2026-11-21", "source": "DM, Bob", "summary": "Asks for a review of the retry PR.",
             "url": "https://team.slack.com/archives/D1/p1700000000000200"},
        ))
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual((result["added"], result["requests"], result["created"]), (2, 1, ["event-pipeline.md", "requests.md"]))
        self.assertEqual([(f["file"], f["entries"], f["kind"]) for f in result["files"]],
                         [("event-pipeline.md", 2, "topic"), ("requests.md", 1, "requests")])
        self.assertTrue(result["open"].startswith("open "))
        topic = (self.home / "knowledge" / "event-pipeline.md").read_text()
        self.assertTrue(topic.startswith("# Event pipeline\n\nHow events are consumed and retried.\n\n## 2026-11-02 · Schema registry\n"))
        self.assertIn("## 2026-11-20 · Retry policy of the consumer\n\nThe consumer retries three times, then parks the event.\n\n"
                      "> we retry 3 times\n> then it goes to the parking topic\n\n"
                      f"- Source: #team-proj, Alice · [thread]({self.THREAD})\n"
                      "- [Retry patterns](https://example.com/retries): Compares backoff strategies.\n"
                      "- [PROJ-1234](https://example.atlassian.net/browse/PROJ-1234)\n", topic)
        requests = (self.home / "knowledge" / "requests.md").read_text()
        self.assertTrue(requests.startswith("# Requests and tasks\n"))
        self.assertTrue(requests.endswith(
            "- 2026-11-21 · DM, Bob: Asks for a review of the retry PR. [thread](https://team.slack.com/archives/D1/p1700000000000200)\n"))
        index = (self.home / "knowledge" / "README.md").read_text()
        self.assertIn("| [event-pipeline.md](event-pipeline.md) | Event pipeline | How events are consumed and retried. | 2 |", index)
        self.assertTrue(json.loads(self.run_cli("knowledge", "start").stdout)["first_run"])  # no run recorded yet
        knowledge.record(core.now_iso(), ["#team-proj"])
        start = json.loads(self.run_cli("knowledge", "start").stdout)
        self.assertFalse(start["first_run"])
        self.assertEqual(start["files"][0]["about"], "How events are consumed and retried.")

    def test_add_appends_and_skips_sources_already_in_the_base(self):
        knowledge.add([{"file": "event-pipeline.md", "date": "2026-11-20", "title": "Retry policy", "summary": "Three retries.",
                        "url": self.THREAD},
                       {"kind": "request", "date": "2026-11-21", "summary": "First request."}])
        result = knowledge.add([
            {"file": "event-pipeline.md", "date": "2026-11-20", "title": "Same thread again", "summary": "x", "url": self.THREAD + "/"},
            {"file": "event-pipeline.md", "date": "2026-11-25", "title": "Parking topic owner", "summary": "Carol owns it."},
            {"kind": "request", "date": "2026-11-26", "summary": "Second request."},
        ])
        self.assertEqual((result["added"], result["requests"], result["created"]), (1, 1, []))
        self.assertEqual(result["skipped"], [{"url": self.THREAD + "/", "reason": "already in the base", "file": "event-pipeline.md"}])
        topic = (self.home / "knowledge" / "event-pipeline.md").read_text()
        self.assertEqual(topic.count("## "), 2)
        self.assertNotIn("Same thread again", topic)
        self.assertTrue(topic.endswith("## 2026-11-25 · Parking topic owner\n\nCarol owns it.\n"))
        requests = (self.home / "knowledge" / "requests.md").read_text()
        self.assertTrue(requests.endswith("- 2026-11-21: First request.\n- 2026-11-26: Second request.\n"))
        checked = json.loads(self.run_cli("knowledge", "check", self.THREAD, "https://team.slack.com/archives/C9/p9").stdout)
        self.assertEqual((checked["known"], checked["new"]), ([self.THREAD], ["https://team.slack.com/archives/C9/p9"]))

    def test_add_treats_content_as_data(self):
        result = knowledge.add([
            {"file": "../evil.md", "title": "Outside the folder", "summary": "x"},
            {"file": "README.md", "title": "The index", "summary": "x"},
            {"file": "requests.md", "title": "Knowledge in the requests file", "summary": "x"},
            {"file": "notes.md", "kind": "bogus", "summary": "x"},
            {"file": "notes.md"},
            {"file": "notes.md", "title": "Title\nwith a break", "summary": "# not a heading <script>alert(1)</script>",
             "quote": "<img src=x onerror=alert(1)>", "url": "javascript:alert(1)",
             "links": [{"url": "javascript:alert(2)", "label": "bad"}, {"url": "https://example.com/a (b)", "label": "[x]"}, "junk"]},
        ])
        self.assertEqual(len(result["rejected"]), 5)
        self.assertEqual(result["added"], 1)
        self.assertEqual(sorted(p.name for p in (self.home / "knowledge").iterdir()), [".state.json", "README.md", "notes.md"])
        self.assertFalse((self.home / "evil.md").exists())
        text = (self.home / "knowledge" / "notes.md").read_text()
        self.assertTrue(text.startswith("# Notes\n\n## Title with a break\n\n\\# not a heading &lt;script>alert(1)&lt;/script>\n"))
        self.assertIn("> &lt;img src=x onerror=alert(1)>\n", text)
        self.assertIn("- [(x)](https://example.com/a%20%28b%29)\n", text)
        self.assertNotIn("javascript:", text)
        self.assertEqual(knowledge.load_state()["sources"], {})

    def test_folder_comes_from_the_config(self):
        (self.home / "config.toml").write_text(f'[knowledge]\ndir = "{self.root / "kb"}"\n')
        core.reset_config_cache()
        knowledge.add([{"file": "notes.md", "title": "A note", "summary": "x"}])
        self.assertTrue((self.root / "kb" / "notes.md").exists())
        self.assertEqual(json.loads(self.run_cli("knowledge", "files").stdout)["dir"], str(self.root / "kb"))


class SharedStyleTest(unittest.TestCase):
    """The look the three pages share lives in base.css; a page style file imports it and adds layout only."""

    PAGES = ((plan, "plan.css"), (plan3, "plan3.css"), (inbox, "inbox.css"))

    def test_every_page_copies_and_imports_the_shared_style(self):
        for module, name in self.PAGES:
            self.assertEqual(module.ASSETS[0], plan.BASE_STYLE)
            self.assertIn(name, module.ASSETS)
            text = (plan.ASSETS_DIR / name).read_text(encoding="utf-8")
            code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            self.assertTrue(code.lstrip().startswith('@import url("base.css");'), name)
            # Colours, typefaces, fields and buttons are not defined a second time.
            for rule in (":root", "font-family"):
                self.assertNotIn(rule, code, f"{rule} in {name}")
            self.assertEqual(re.findall(r"^\.(?:btn|btn\.primary|field|link) \{", code, flags=re.M), [], name)

    def test_no_mono_typeface_no_uppercase_and_no_small_or_light_gray_text(self):
        for name in (plan.BASE_STYLE,) + tuple(name for _, name in self.PAGES):
            code = re.sub(r"/\*.*?\*/", "", (plan.ASSETS_DIR / name).read_text(encoding="utf-8"), flags=re.S)
            for banned in ("mono", "uppercase", "letter-spacing: .0", "#87867F", "--gray-500"):
                self.assertNotIn(banned, code, f"{banned} in {name}")
            sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", code)]
            self.assertTrue(all(size >= 12.5 for size in sizes), f"{name}: {sorted(sizes)[:3]}")


class PageLogicTest(unittest.TestCase):
    """Runs the node tests of the page logic (assets/inbox-logic.js, assets/plan.js, assets/plan3-logic.js); skipped
    without node."""

    def run_node(self, name):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        test_file = Path(__file__).resolve().parent / name
        out = subprocess.run([node, "--test", str(test_file)], capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_inbox_logic(self):
        self.run_node("inbox_logic.test.js")

    def test_plan_logic(self):
        self.run_node("plan_logic.test.js")

    def test_plan3_logic(self):
        self.run_node("plan3_logic.test.js")


if __name__ == "__main__":
    unittest.main()
