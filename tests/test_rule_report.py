import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reasoning_early_stop.report import build_report
from reasoning_early_stop.rule import apply_rule


def view(answers, tokens=10):
    return [{"answer": a, "tokens": tokens} for a in answers]


class TestRule(unittest.TestCase):
    def test_stops_after_k_unchanged(self):
        r = apply_rule(view(["a", "b", "b", "b", "c"]), 2)
        self.assertTrue(r["stopped"])
        self.assertEqual(r["stop_step"], 2)
        self.assertEqual(r["answer"], "b")
        self.assertEqual(r["tokens_used"], 30)

    def test_k3_needs_three_in_a_row(self):
        r = apply_rule(view(["a", "b", "b", "b", "c"]), 3)
        self.assertEqual(r["stop_step"], 3)
        self.assertEqual(r["tokens_used"], 40)

    def test_never_stable_never_stops(self):
        r = apply_rule(view(["a", "b", "c", "d"]), 2)
        self.assertFalse(r["stopped"])
        self.assertIsNone(r["stop_step"])
        self.assertEqual(r["answer"], "d")
        self.assertEqual(r["tokens_used"], 40)

    def test_tokens_are_summed_not_assumed(self):
        v = [{"answer": "x", "tokens": 5}, {"answer": "x", "tokens": 7},
             {"answer": "y", "tokens": 100}]
        r = apply_rule(v, 2)
        self.assertEqual(r["tokens_used"], 12)

    def test_rule_is_blind_to_extra_scoring_fields(self):
        # Even if a caller handed the rule steps carrying correctness
        # markers, the outcome depends only on answers and tokens.
        plain = view(["a", "a", "b"])
        marked = [dict(s, is_correct=True, correct_answer="zzz")
                  for s in plain]
        self.assertEqual(apply_rule(plain, 2), apply_rule(marked, 2))

    def test_bad_k_rejected(self):
        for bad in (0, 1, -1, 2.5, "2", True):
            with self.assertRaises(ValueError):
                apply_rule(view(["a", "a"]), bad)

    def test_empty_view_rejected(self):
        with self.assertRaises(ValueError):
            apply_rule([], 2)


class TestReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_report()

    def test_baseline_accuracy_is_exactly_half(self):
        base = self.report["baseline_never_stop"]
        self.assertEqual(base["accuracy"], 0.5)
        self.assertEqual(base["per_type"]["early_correct_stable"]["accuracy"], 1.0)
        self.assertEqual(base["per_type"]["correct_then_flipped"]["accuracy"], 0.0)
        self.assertEqual(base["per_type"]["wrong_then_fixed"]["accuracy"], 1.0)
        self.assertEqual(base["per_type"]["never_correct"]["accuracy"], 0.0)

    def test_k2_wrong_then_fixed_cost_is_total(self):
        row = self.report["by_k"]["2"]["per_type"]["wrong_then_fixed"]
        self.assertEqual(row["accuracy"], 0.0)
        self.assertEqual(row["accuracy_delta"], -1.0)

    def test_k2_flipped_traces_are_rescued(self):
        row = self.report["by_k"]["2"]["per_type"]["correct_then_flipped"]
        self.assertEqual(row["accuracy"], 1.0)
        self.assertEqual(row["accuracy_delta"], 1.0)

    def test_never_correct_never_stops_at_any_k(self):
        for k in ("2", "3", "4", "5"):
            row = self.report["by_k"][k]["per_type"]["never_correct"]
            self.assertEqual(row["n_stopped"], 0)
            self.assertEqual(row["tokens_saved_pct"], 0.0)
            self.assertEqual(row["accuracy"], 0.0)

    def test_savings_fall_as_k_rises(self):
        saved = [self.report["by_k"][k]["tokens_saved_pct"]
                 for k in ("2", "3", "4", "5")]
        self.assertEqual(saved, sorted(saved, reverse=True))
        self.assertGreater(saved[0], 0)

    def test_best_k_loses_no_accuracy_and_saves_tokens(self):
        h = self.report["headline"]
        self.assertEqual(h["best_k"], 2)
        self.assertGreaterEqual(h["accuracy_delta_at_best_k"], 0)
        self.assertGreater(h["tokens_saved_pct_at_best_k"], 0)
        self.assertTrue(self.report["method_passes"])

    def test_report_deterministic(self):
        self.assertEqual(build_report(), self.report)


if __name__ == "__main__":
    unittest.main()
