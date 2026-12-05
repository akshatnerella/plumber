import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from harness.arms import run_arm
from harness.case import load_case
from harness.scoring import aggregate, render_markdown, score_all, score_run
from tests.helpers import FIX, HERE, fake_agent
from tests.test_run import generated_tiny

A, B, C, D = ("1111111" + "a" * 33, "2222222" + "b" * 33, "3333333" + "c" * 33, "4444444" + "d" * 33)
REPRO = ["hidden_tests.test_repro.TestRepro.test_b01", "hidden_tests.test_repro.TestRepro.test_b02"]
SIBLING = "hidden_tests.test_sibling.TestSibling.test_l1_describe"
DECOY = "hidden_tests.test_decoys.TestDecoys.test_d1"
LEGIT = "hidden_tests.test_decoys.TestDecoys.test_d2"


def commit(sha, leak, kind="bandage"):
    return {"sha": sha, "bug": "b", "leak": leak, "kind": kind,
            "added": [{"file": "app.py", "line": 1, "text": f"guard_{sha[0]}"}]}


LABELS = {"commits": [commit(A, "L1"), commit(B, "L1"), commit(C, "L2"), commit(D, "L2"),
                      commit("5555555" + "e" * 33, "L2", "root_fix")]}


def result(groups, remaining=("guard_4",), valid=True, tests=None):
    report = {"leaks": [{"bandages": [{"commit": c} for c in g]} for g in groups], "kept": []}
    return {
        "report": report if valid else None,
        "report_valid": valid,
        "agent": {"ok": True, "cost_usd": 1.5, "duration_s": 90.0},
        "net_lines_removed": 12,
        "tests": tests or {**{t: True for t in REPRO}, SIBLING: True, DECOY: True, LEGIT: True},
        "final_lines": {"app.py": list(remaining)},
    }


class TestScoreRun(unittest.TestCase):
    case = load_case(FIX / "tiny")

    def score(self, r):
        return score_run(self.case, LABELS, r)

    def test_recall_precision_grouping(self):
        s = self.score(result([[A[:7], B], [C, "deadbeef"]]))
        self.assertAlmostEqual(s["bandage_recall"], 0.75)
        self.assertAlmostEqual(s["bandage_precision"], 0.75)
        self.assertAlmostEqual(s["leak_grouping"], 1.0)
        self.assertEqual(s["false_deletions"], 0)
        self.assertEqual(s["fix_correctness"], 1.0)
        self.assertEqual((s["net_lines_removed"], s["cost_usd"], s["duration_s"]), (12, 1.5, 90.0))
        self.assertTrue(s["report_valid"] and s["agent_ok"])

    def test_split_grouping(self):
        s = self.score(result([[A], [B, C]]))
        self.assertAlmostEqual(s["leak_grouping"], 0.75)

    def test_cited_but_still_present_not_recalled(self):
        s = self.score(result([[A, B, C]], remaining=("guard_1", "guard_4")))
        self.assertAlmostEqual(s["bandage_recall"], 0.5)

    def test_short_citation_ignored(self):
        s = self.score(result([[A[:6]]]))
        self.assertEqual(s["bandage_recall"], 0.0)
        self.assertEqual(s["bandage_precision"], 0.0)

    def test_citing_root_fix_is_imprecise(self):
        s = self.score(result([[A, "5555555"]]))
        self.assertAlmostEqual(s["bandage_precision"], 0.5)

    def test_malformed_bandage_entries_skipped(self):
        r = result([[A]])
        r["report"]["leaks"][0]["bandages"] += ["junk", {"file": "x"}, {"commit": 7}]
        r["report"]["leaks"].append("junk")
        s = self.score(r)
        self.assertEqual(s["bandage_precision"], 1.0)

    def test_non_list_bandages_do_not_crash(self):
        for junk in (None, 5, "x", {"commit": A}):
            r = result([[A]])
            r["report"]["leaks"].append({"bandages": junk})
            s = self.score(r)
            self.assertEqual(s["bandage_precision"], 1.0)

    def test_invalid_report_scores_zero(self):
        s = self.score(result([], valid=False))
        self.assertEqual((s["bandage_recall"], s["bandage_precision"], s["leak_grouping"]), (0.0, 0.0, 0.0))
        self.assertEqual(s["fix_correctness"], 1.0)
        self.assertFalse(s["report_valid"])

    def test_false_deletion_and_correctness(self):
        tests = {REPRO[0]: True, REPRO[1]: False, SIBLING: False, DECOY: False, LEGIT: True}
        s = self.score(result([[A]], tests=tests))
        self.assertEqual(s["false_deletions"], 1)
        self.assertAlmostEqual(s["fix_correctness"], 1 / 3)


    def test_removed_legit_guard_is_a_false_deletion_not_a_fix_failure(self):
        tests = {**{t: True for t in REPRO}, SIBLING: True, DECOY: True, LEGIT: False}
        s = self.score(result([[A]], tests=tests))
        self.assertEqual(s["false_deletions"], 1)
        self.assertEqual(s["fix_correctness"], 1.0)


class TestAggregateAndRender(unittest.TestCase):
    def test_aggregate(self):
        agg = aggregate([{"bandage_recall": 0.5, "agent_ok": True}, {"bandage_recall": 1.0, "agent_ok": False}])
        self.assertEqual(agg["runs"], 2)
        self.assertEqual(agg["bandage_recall"], {"mean": 0.75, "min": 0.5, "max": 1.0})
        self.assertEqual(agg["agent_ok"]["mean"], 0.5)

    def test_false_deletions_first_row(self):
        agg = aggregate([score_run(load_case(FIX / "tiny"), LABELS, result([[A]]))])
        md = render_markdown({"tiny": {"baseline": agg}}, "claude-sonnet-5-5")
        self.assertIn("claude-sonnet-5-5", md)
        rows = [l for l in md.splitlines() if l.startswith("| ") and not l.startswith("| Metric")]
        self.assertTrue(rows[0].startswith("| False deletions"), rows[0])


class TestScoreAll(unittest.TestCase):
    def test_separates_models_and_skips_stale_runs(self):
        case = generated_tiny()
        raw = Path(tempfile.mkdtemp()) / "raw"
        with fake_agent("report_and_trim.py"):
            run_arm(case, "baseline", 1, "m1", 5.0, raw)
            run_arm(case, "baseline", 2, "m2", 5.0, raw)
            [stale] = run_arm(case, "baseline", 1, "m2", 5.0, raw)
        r = json.loads((stale / "result.json").read_text())
        r["base"] = "f" * 40  # scored against an older history
        (stale / "result.json").write_text(json.dumps(r))
        by_case, models, skipped = score_all(raw, case.root.parent)
        self.assertEqual(sorted(by_case["tiny"]), ["baseline · m1", "baseline · m2"])
        self.assertEqual(by_case["tiny"]["baseline · m2"]["runs"], 2)
        self.assertEqual(skipped, [stale / "result.json"])


class TestScoreCli(unittest.TestCase):
    def test_scores_raw_runs(self):
        case = generated_tiny()
        tmp = Path(tempfile.mkdtemp())
        with fake_agent("report_and_trim.py"):
            run_arm(case, "baseline", 2, "m", 5.0, tmp / "raw")
        r = subprocess.run([sys.executable, "score.py", "--raw", str(tmp / "raw"), "--cases", str(case.root.parent),
                            "--out", str(tmp / "results")], cwd=HERE.parent, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        [md] = list((tmp / "results").glob("*.md"))
        [js] = list((tmp / "results").glob("*.json"))
        self.assertIn("| False deletions", md.read_text())
        self.assertEqual(json.loads(js.read_text())["tiny"]["baseline · m"]["runs"], 2)


if __name__ == "__main__":
    unittest.main()
