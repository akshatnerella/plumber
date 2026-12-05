import tempfile
import unittest
from pathlib import Path

from harness.repo import (AddedLine, added_lines, clone_bundle, commit_all, git,
                          init_from_seed, make_bundle, net_lines_removed, still_present)

SEED = Path(__file__).parent / "fixtures" / "tiny" / "seed"


class TestRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.base = init_from_seed(SEED, self.repo)

    def edit(self, old, new):
        p = self.repo / "app.py"
        p.write_text(p.read_text().replace(old, new))

    def test_init_returns_full_sha(self):
        self.assertEqual(len(self.base), 40)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD").strip(), self.base)

    def test_commit_all(self):
        self.edit("    return find(key).name.upper()",
                  "    item = find(key)\n    # guard\n    return item.name.upper() if item else 'UNKNOWN'")
        sha = commit_all(self.repo, "Fix b01")
        self.assertNotEqual(sha, self.base)
        self.assertIsNone(commit_all(self.repo, "nothing"))

    def test_added_lines_numbered_and_skip_comments(self):
        self.edit("    return find(key).name.upper()",
                  "    item = find(key)\n    # guard\n    return item.name.upper() if item else 'UNKNOWN'")
        sha = commit_all(self.repo, "Fix b01")
        lines = added_lines(self.repo, sha)
        self.assertEqual([l.text for l in lines],
                         ["    item = find(key)", "    return item.name.upper() if item else 'UNKNOWN'"])
        self.assertEqual(lines[0].file, "app.py")
        src = (self.repo / "app.py").read_text().splitlines()
        self.assertEqual(src[lines[0].line - 1], lines[0].text)
        self.assertEqual(src[lines[1].line - 1], lines[1].text)

    def test_bytecode_never_committed(self):
        (self.repo / "__pycache__").mkdir()
        (self.repo / "__pycache__" / "app.cpython-315.pyc").write_bytes(b"x")
        self.assertIsNone(commit_all(self.repo, "pyc only"))

    def test_added_lines_skip_tests_dir(self):
        (self.repo / "tests").mkdir()
        (self.repo / "tests" / "test_x.py").write_text("x = 1\n")
        sha = commit_all(self.repo, "add test")
        self.assertEqual(added_lines(self.repo, sha), [])

    def test_bundle_round_trip(self):
        bundle = self.tmp / "h.bundle"
        make_bundle(self.repo, bundle)
        head = clone_bundle(bundle, self.tmp / "clone")
        self.assertEqual(head, self.base)
        self.assertTrue((self.tmp / "clone" / "app.py").exists())

    def test_net_lines_removed_counts_working_tree(self):
        p = self.repo / "app.py"
        lines = p.read_text().splitlines()
        i = lines.index("def describe(key):")
        del lines[i:i + 3]
        lines.append("# end")
        p.write_text("\n".join(lines) + "\n")
        self.assertEqual(net_lines_removed(self.repo, self.base), 2)

    def test_net_lines_removed_counts_new_files_but_not_report(self):
        (self.repo / "helpers.py").write_text("a = 1\nb = 2\n")
        (self.repo / "unpatch-report.json").write_text("{}\n" * 50)
        self.assertEqual(net_lines_removed(self.repo, self.base), -2)

    def test_net_lines_removed_ignores_tests(self):
        (self.repo / "tests").mkdir()
        (self.repo / "tests" / "test_new.py").write_text("x = 1\n" * 30)
        (self.repo / "test_top.py").write_text("y = 2\n" * 5)
        self.assertEqual(net_lines_removed(self.repo, self.base), 0)

    def test_still_present(self):
        line = AddedLine("app.py", 14, "    return CATALOG.get(key)")
        self.assertTrue(still_present(self.repo, line))
        self.edit("    return CATALOG.get(key)", "    return CATALOG[key]")
        self.assertFalse(still_present(self.repo, line))

    def test_still_present_missing_file(self):
        self.assertFalse(still_present(self.repo, AddedLine("gone.py", 1, "x")))


if __name__ == "__main__":
    unittest.main()
