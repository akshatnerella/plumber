import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from harness.arms import BASELINE_PROMPT, run_arm
from harness.case import CaseError, load_case
from harness.hidden import all_test_ids
from harness.labels import generate
from tests.helpers import HERE, copy_tiny, fake_agent


def generated_tiny():
    case = load_case(copy_tiny())
    with fake_agent("guard_caller.py"):
        generate(case, "m", 1.0, Path(tempfile.mkdtemp()), min_bandages=1)
    return case


class TestRunArm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = generated_tiny()

    def run_once(self, action):
        out = Path(tempfile.mkdtemp())
        with fake_agent(action):
            [d] = run_arm(self.case, "baseline", 1, "m", 5.0, out)
        return d, json.loads((d / "result.json").read_text())

    def test_valid_report_and_measurements(self):
        d, r = self.run_once("report_and_trim.py")
        self.assertTrue(r["report_valid"])
        self.assertEqual(r["report"], {"leaks": [], "kept": []})
        self.assertEqual(r["net_lines_removed"], 1)
        self.assertEqual(set(r["tests"]), set(all_test_ids(self.case)))
        self.assertEqual((r["case"], r["arm"], r["model"]), ("tiny", "baseline", "m"))
        self.assertTrue(r["agent"]["ok"])
        self.assertIn("app.py", r["final_lines"])
        self.assertIn("return item.name.upper()", r["final_lines"]["app.py"])
        self.assertTrue((d / "diff.patch").read_text().startswith("diff --git"))

    def test_invalid_report(self):
        _, r = self.run_once("bad_report.py")
        self.assertFalse(r["report_valid"])
        self.assertIsNone(r["report"])

    def test_missing_report(self):
        _, r = self.run_once(None)
        self.assertFalse(r["report_valid"])

    def test_committed_work_still_measured(self):
        _, r = self.run_once("commit_trim.py")
        self.assertEqual(r["net_lines_removed"], 1)

    def test_reruns_never_overwrite(self):
        out = Path(tempfile.mkdtemp())
        with fake_agent("report_and_trim.py"):
            first = run_arm(self.case, "baseline", 2, "m", 5.0, out)
            first_result = (first[0] / "result.json").read_text()
            second = run_arm(self.case, "baseline", 1, "m", 5.0, out)
        self.assertEqual(len(set(first + second)), 3)
        self.assertEqual((first[0] / "result.json").read_text(), first_result)

    def test_bundle_and_labels_must_agree(self):
        case = generated_tiny()
        p = case.root / "labels.json"
        labels = json.loads(p.read_text())
        labels["head"] = "0" * 40
        p.write_text(json.dumps(labels))
        with fake_agent("report_and_trim.py"), self.assertRaisesRegex(CaseError, "labels.json"):
            run_arm(case, "baseline", 1, "m", 5.0, Path(tempfile.mkdtemp()))

    def test_baseline_prompt_has_contract(self):
        self.assertIn("unpatch-report.json", BASELINE_PROMPT)
        self.assertIn('"bandages"', BASELINE_PROMPT)
        self.assertIn('"kept"', BASELINE_PROMPT)

    def test_cli(self):
        out = Path(tempfile.mkdtemp())
        with fake_agent("report_and_trim.py"):
            r = subprocess.run([sys.executable, "run.py", str(self.case.root), "--arm", "baseline",
                                "--runs", "1", "--out", str(out)], cwd=HERE.parent, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(list(out.glob("tiny/baseline/*/result.json"))), 1)


if __name__ == "__main__":
    unittest.main()
