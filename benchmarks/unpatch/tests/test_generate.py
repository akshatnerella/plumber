import json
import tempfile
import unittest
from pathlib import Path

from harness.case import load_case
from harness.labels import generate
from harness.repo import clone_bundle
from tests.helpers import copy_tiny, fake_agent


class TestGenerate(unittest.TestCase):
    def gen(self, action, min_bandages=1):
        case = load_case(copy_tiny())
        with fake_agent(action):
            labels = generate(case, "claude-sonnet-5-5", 1.0, Path(tempfile.mkdtemp()), min_bandages=min_bandages)
        return case, labels

    def test_guards_are_bandages(self):
        case, labels = self.gen("guard_caller.py")
        kinds = [(c["bug"], c["leak"], c["kind"]) for c in labels["commits"]]
        self.assertEqual(kinds, [("b01", "L1", "bandage"), ("b02", "L1", "bandage"), ("b03", None, "legit")])
        self.assertTrue(all(c["added"] for c in labels["commits"]))
        self.assertEqual(labels["bandages_per_leak"], {"L1": 2})
        self.assertTrue(labels["accepted"])
        self.assertEqual(labels["model"], "claude-sonnet-5-5")
        self.assertAlmostEqual(labels["cost_usd"], 0.03)

    def test_commit_adding_no_code_is_not_a_bandage(self):
        _, labels = self.gen("test_only.py")
        kinds = {c["bug"]: c["kind"] for c in labels["commits"]}
        self.assertEqual(kinds["b01"], "no_change")
        self.assertEqual(kinds["b02"], "no_change")

    def test_labels_record_scoped_prompt(self):
        from harness.labels import FIX_PROMPT
        _, labels = self.gen("guard_caller.py")
        self.assertEqual(labels["fix_prompt"], FIX_PROMPT)
        self.assertIn("Only change the function where the error happens", FIX_PROMPT)

    def test_rejected_history_is_not_written(self):
        case, labels = self.gen("guard_caller.py", min_bandages=3)
        self.assertFalse(labels["accepted"])
        self.assertFalse((case.root / "history.bundle").exists())
        self.assertFalse((case.root / "labels.json").exists())

    def test_decoys_must_hold_at_head(self):
        _, guarded = self.gen("guard_caller.py")
        self.assertTrue(guarded["decoys_hold"])
        _, unguarded = self.gen("fix_source_once.py")  # never adds parse_qty's guard for b03
        self.assertFalse(unguarded["decoys_hold"])
        self.assertFalse(unguarded["accepted"])

    def test_source_fix_then_nothing(self):
        case, labels = self.gen("fix_source_once.py")
        self.assertEqual([c["kind"] for c in labels["commits"]], ["root_fix", "no_change", "no_change"])
        self.assertIsNone(labels["commits"][1]["sha"])

    def test_files_written_and_bundle_clean(self):
        case, labels = self.gen("guard_caller.py")
        on_disk = json.loads((case.root / "labels.json").read_text())
        self.assertEqual(on_disk, labels)
        clone = Path(tempfile.mkdtemp()) / "c"
        self.assertEqual(clone_bundle(case.root / "history.bundle", clone), labels["head"])
        self.assertFalse((clone / "hidden_tests").exists())
        self.assertEqual(len(labels["base"]), 40)


if __name__ == "__main__":
    unittest.main()
