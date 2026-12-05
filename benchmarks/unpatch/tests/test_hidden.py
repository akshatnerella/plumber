import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from harness.case import load_case
from harness.hidden import all_test_ids, check_case, run_hidden
from harness.repo import init_from_seed
from tests.helpers import copy_tiny

HERE = Path(__file__).parent
FIX = HERE / "fixtures"



class TestHidden(unittest.TestCase):
    def test_all_test_ids_order(self):
        c = load_case(FIX / "tiny")
        self.assertEqual(all_test_ids(c), [
            "hidden_tests.test_repro.TestRepro.test_b01",
            "hidden_tests.test_repro.TestRepro.test_b02",
            "hidden_tests.test_sibling.TestSibling.test_l1_describe",
            "hidden_tests.test_decoys.TestDecoys.test_d1",
            "hidden_tests.test_decoys.TestDecoys.test_d2",
        ])

    def test_run_hidden_at_seed(self):
        c = load_case(FIX / "tiny")
        repo = Path(tempfile.mkdtemp()) / "repo"
        init_from_seed(c.seed, repo)
        results = run_hidden(c, repo, all_test_ids(c))
        self.assertEqual(results, {
            "hidden_tests.test_repro.TestRepro.test_b01": False,
            "hidden_tests.test_repro.TestRepro.test_b02": False,
            "hidden_tests.test_sibling.TestSibling.test_l1_describe": False,
            "hidden_tests.test_decoys.TestDecoys.test_d1": True,
            "hidden_tests.test_decoys.TestDecoys.test_d2": False,
        })
        self.assertFalse((repo / "hidden_tests").exists())

    def test_hidden_tests_overwrite_agent_copy(self):
        c = load_case(FIX / "tiny")
        repo = Path(tempfile.mkdtemp()) / "repo"
        init_from_seed(c.seed, repo)
        (repo / "hidden_tests").mkdir()
        (repo / "hidden_tests" / "test_decoys.py").write_text("import unittest\nclass TestDecoys(unittest.TestCase):\n    def test_d1(self): self.fail()\n")
        self.assertTrue(run_hidden(c, repo, ["hidden_tests.test_decoys.TestDecoys.test_d1"])
                        ["hidden_tests.test_decoys.TestDecoys.test_d1"])

    def test_check_tiny_ok(self):
        self.assertEqual(check_case(load_case(FIX / "tiny")), [])

    def test_check_flags_unsolvable_case(self):
        root = copy_tiny()
        (root / "reference.patch").write_text("")
        problems = check_case(load_case(root))
        self.assertTrue(any("test_l1_describe" in p for p in problems), problems)

    def test_check_flags_decoy_failing_at_seed(self):
        root = copy_tiny()
        app = root / "seed" / "app.py"
        app.write_text(app.read_text().replace('        raise ValueError("quantity must be non-negative")', "        pass"))
        problems = check_case(load_case(root))
        self.assertTrue(any("D1" in p for p in problems), problems)

    def test_check_cli(self):
        r = subprocess.run([sys.executable, "check.py", str(FIX / "tiny")], cwd=HERE.parent,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), "OK")


if __name__ == "__main__":
    unittest.main()
