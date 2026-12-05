import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness.agent import run_claude

FAKE = str(Path(__file__).parent / "fake_claude.py")


class TestAgent(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.log = self.tmp / "log.jsonl"
        self.env = mock.patch.dict(os.environ, {"CLAUDE_BIN": FAKE, "FAKE_CLAUDE_LOG": str(self.log)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def argv(self):
        return json.loads(self.log.read_text().splitlines()[-1])

    def test_success_parses_cost_and_time(self):
        r = run_claude("fix it", self.tmp, "claude-sonnet-5-5", 1.0)
        self.assertTrue(r.ok)
        self.assertEqual(r.cost_usd, 0.01)
        self.assertEqual(r.duration_s, 0.05)
        self.assertEqual(r.exit_code, 0)

    def test_command_flags(self):
        run_claude("fix it", self.tmp, "claude-sonnet-5-5", 1.0)
        a = self.argv()
        self.assertEqual(a[a.index("-p") + 1], "fix it")
        for flag in ("--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(flag, a)
        self.assertEqual(a[a.index("--setting-sources") + 1], "project")
        self.assertNotIn("--bare", a)
        self.assertNotIn("--safe-mode", a)
        self.assertEqual(a[a.index("--model") + 1], "claude-sonnet-5-5")
        self.assertEqual(a[a.index("--max-budget-usd") + 1], "1.0")
        self.assertEqual(a[a.index("--permission-mode") + 1], "bypassPermissions")
        self.assertEqual(a[a.index("--output-format") + 1], "json")
        self.assertNotIn("--plugin-dir", a)

    def test_plugin_dir_passed_when_given(self):
        run_claude("x", self.tmp, "m", 5.0, plugin_dir=Path("/p"))
        a = self.argv()
        self.assertEqual(a[a.index("--plugin-dir") + 1], "/p")

    def test_runs_in_cwd(self):
        action = self.tmp / "act.py"
        action.write_text("open('touched', 'w').write(PROMPT)")
        work = self.tmp / "work"
        work.mkdir()
        with mock.patch.dict(os.environ, {"FAKE_CLAUDE_ACTION": str(action)}):
            run_claude("hello", work, "m", 1.0)
        self.assertEqual((work / "touched").read_text(), "hello")

    def test_failure_never_raises(self):
        with mock.patch.dict(os.environ, {"FAKE_CLAUDE_EXIT": "1"}):
            r = run_claude("x", self.tmp, "m", 1.0)
        self.assertFalse(r.ok)
        self.assertEqual(r.exit_code, 1)
        self.assertEqual(r.cost_usd, 0.0)
        self.assertIn("boom", r.output)


if __name__ == "__main__":
    unittest.main()
