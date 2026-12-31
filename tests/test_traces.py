import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reasoning_early_stop.traces import (NUM_STEPS, TRACE_TYPES,
                                         generate_traces, strip_for_rule)


class TestTraces(unittest.TestCase):
    def setUp(self):
        self.traces = generate_traces()

    def test_counts_per_type(self):
        self.assertEqual(len(self.traces), 200)
        for t in TRACE_TYPES:
            group = [x for x in self.traces if x["trace_type"] == t]
            self.assertEqual(len(group), 50, t)

    def test_every_trace_shape(self):
        for t in self.traces:
            self.assertEqual(len(t["steps"]), NUM_STEPS)
            self.assertEqual(t["final_answer"], t["steps"][-1]["answer"])
            self.assertEqual(t["total_tokens"],
                             sum(s["tokens"] for s in t["steps"]))
            self.assertIn(t["difficulty"], ("easy", "medium", "hard"))
            for s in t["steps"]:
                self.assertGreater(s["tokens"], 0)
                self.assertEqual(s["is_correct"],
                                 s["answer"] == t["correct_answer"])

    def test_generation_deterministic(self):
        self.assertEqual(generate_traces(), generate_traces())
        self.assertNotEqual(generate_traces(seed=1), generate_traces(seed=2))

    def test_planted_early_correct_stable(self):
        for t in self.traces:
            if t["trace_type"] != "early_correct_stable":
                continue
            self.assertEqual(t["final_answer"], t["correct_answer"])
            self.assertTrue(t["steps"][-1]["is_correct"])
            # Reaches correct strictly before the final step.
            first = next(i for i, s in enumerate(t["steps"])
                         if s["is_correct"])
            self.assertLess(first, NUM_STEPS - 1)

    def test_planted_correct_then_flipped(self):
        for t in self.traces:
            if t["trace_type"] != "correct_then_flipped":
                continue
            self.assertNotEqual(t["final_answer"], t["correct_answer"])
            self.assertTrue(any(s["is_correct"] for s in t["steps"]))
            self.assertFalse(t["steps"][-1]["is_correct"])

    def test_planted_wrong_then_fixed(self):
        for t in self.traces:
            if t["trace_type"] != "wrong_then_fixed":
                continue
            self.assertEqual(t["final_answer"], t["correct_answer"])
            self.assertFalse(t["steps"][0]["is_correct"])
            # The pre-fix wrong answer is held stable (that is what
            # makes a stability rule stop too early on this type).
            self.assertEqual(t["steps"][0]["answer"], t["steps"][1]["answer"])

    def test_planted_never_correct(self):
        for t in self.traces:
            if t["trace_type"] != "never_correct":
                continue
            self.assertFalse(any(s["is_correct"] for s in t["steps"]))
            answers = [s["answer"] for s in t["steps"]]
            for a, b in zip(answers, answers[1:]):
                self.assertNotEqual(a, b)

    def test_strip_for_rule_removes_all_markers(self):
        for t in self.traces:
            view = strip_for_rule(t)
            for step in view:
                self.assertEqual(set(step), {"answer", "tokens"})

    def test_bad_n_rejected(self):
        with self.assertRaises(ValueError):
            generate_traces(n_per_type=0)


if __name__ == "__main__":
    unittest.main()
