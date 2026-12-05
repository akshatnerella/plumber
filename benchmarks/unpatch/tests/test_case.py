import shutil
import unittest
from pathlib import Path

from harness.case import CaseError, load_case
from tests.helpers import copy_tiny

FIX = Path(__file__).parent / "fixtures"



class TestLoadCase(unittest.TestCase):
    def test_loads_tiny(self):
        c = load_case(FIX / "tiny")
        self.assertEqual(c.name, "tiny")
        self.assertEqual([b.id for b in c.bugs], ["b01", "b02", "b03"])
        self.assertEqual(c.leaks[0].id, "L1")
        self.assertEqual(c.decoys[0].id, "D1")
        self.assertTrue(c.repro_tests["b01"].endswith("test_b01"))
        self.assertEqual(c.test_cmd, ["python3", "-m", "unittest"])
        self.assertTrue(c.seed.is_dir())

    def test_legit_bug_has_no_leak(self):
        c = load_case(FIX / "tiny")
        self.assertIsNone(c.bugs[2].leak)
        self.assertEqual([(d.id, d.bug) for d in c.decoys], [("D1", None), ("D2", "b03")])

    def test_decoy_naming_unknown_bug_rejected(self):
        root = copy_tiny()
        p = root / "truth.toml"
        p.write_text(p.read_text().replace('bug = "b03"', 'bug = "b99"'))
        with self.assertRaisesRegex(CaseError, "b99"):
            load_case(root)

    def test_bug_with_unknown_leak_rejected(self):
        root = copy_tiny()
        p = root / "bugs.toml"
        p.write_text(p.read_text().replace('leak = "L1"\ntest = "hidden_tests.test_repro.TestRepro.test_b02"',
                                           'leak = "L9"\ntest = "hidden_tests.test_repro.TestRepro.test_b02"'))
        with self.assertRaisesRegex(CaseError, "L9"):
            load_case(root)

    def test_leak_without_sibling_rejected(self):
        root = copy_tiny()
        p = root / "truth.toml"
        p.write_text(p.read_text().replace(
            'sibling_tests = ["hidden_tests.test_sibling.TestSibling.test_l1_describe"]', "sibling_tests = []"))
        with self.assertRaisesRegex(CaseError, "L1"):
            load_case(root)

    def test_duplicate_bug_ids_rejected(self):
        root = copy_tiny()
        p = root / "bugs.toml"
        p.write_text(p.read_text().replace('id = "b02"', 'id = "b01"'))
        with self.assertRaisesRegex(CaseError, "b01"):
            load_case(root)

    def test_missing_seed_rejected(self):
        root = copy_tiny()
        shutil.rmtree(root / "seed")
        with self.assertRaisesRegex(CaseError, "seed"):
            load_case(root)


if __name__ == "__main__":
    unittest.main()
