"""Golden evals for reasoning-early-stop-eval-kit.

Deterministic: eval_report.json is byte-identical across runs
(no timestamps, no temp paths). Run: python3 evals/run_evals.py
"""
from __future__ import annotations

import io
import json
import os
import sys
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cli import main as cli_main  # noqa: E402
from reasoning_early_stop.report import build_report  # noqa: E402
from reasoning_early_stop.rule import apply_rule  # noqa: E402
from reasoning_early_stop.traces import generate_traces, strip_for_rule  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = []


def check(name, passed, detail=""):
    RESULTS.append({"name": name, "passed": bool(passed), "detail": detail})
    print(f"  [{'PASS' if passed else 'FAIL'}] {name}"
          + (f" - {detail}" if detail else ""))
    return passed


def _run_cli(argv):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return cli_main(argv)


def main():
    print("== golden evals: reasoning-early-stop-eval-kit ==")
    report = build_report()
    base = report["baseline_never_stop"]
    by_k = report["by_k"]
    h = report["headline"]

    check("G1 never-stop baseline accuracy is exactly 0.5 with the "
          "planted per-type pattern (1/0/1/0)",
          base["accuracy"] == 0.5
          and base["per_type"]["early_correct_stable"]["accuracy"] == 1.0
          and base["per_type"]["correct_then_flipped"]["accuracy"] == 0.0
          and base["per_type"]["wrong_then_fixed"]["accuracy"] == 1.0
          and base["per_type"]["never_correct"]["accuracy"] == 0.0,
          f"baseline={base['accuracy']}")

    check("G2 rule view is blind: stripped steps carry only answer+tokens",
          all(set(s) == {"answer", "tokens"}
              for t in generate_traces(n_per_type=2)
              for s in strip_for_rule(t)),
          "strip_for_rule output keys checked on sample traces")

    plain = [{"answer": a, "tokens": 10} for a in ("a", "a", "b", "b")]
    marked = [dict(s, is_correct=False, correct_answer="a") for s in plain]
    check("G3 rule outcome is unchanged by correctness markers",
          apply_rule(plain, 2) == apply_rule(marked, 2),
          f"plain={apply_rule(plain, 2)}")

    k2 = by_k["2"]
    check("G4 at k=2 the rule saves >30% of tokens overall",
          k2["tokens_saved_pct"] > 30,
          f"saved={k2['tokens_saved_pct']}% tokens={k2['total_tokens']} "
          f"vs baseline {base['total_tokens']}")

    check("G5 wrong-then-fixed cost at k=2 is total: accuracy 1.0 -> 0.0",
          k2["per_type"]["wrong_then_fixed"]["accuracy"] == 0.0
          and k2["per_type"]["wrong_then_fixed"]["accuracy_delta"] == -1.0,
          f"delta={k2['per_type']['wrong_then_fixed']['accuracy_delta']}")

    check("G6 correct-then-flipped is rescued at k=2 and k=3, not at k=5",
          by_k["2"]["per_type"]["correct_then_flipped"]["accuracy"] == 1.0
          and by_k["3"]["per_type"]["correct_then_flipped"]["accuracy"] == 1.0
          and by_k["5"]["per_type"]["correct_then_flipped"]["accuracy"] == 0.0,
          "flip hold is 4 steps: k<=4 stops inside the correct run")

    check("G7 never_correct traces never trigger the rule at any k",
          all(by_k[str(k)]["per_type"]["never_correct"]["n_stopped"] == 0
              and by_k[str(k)]["per_type"]["never_correct"]["tokens_saved_pct"] == 0.0
              for k in (2, 3, 4, 5)),
          "answers change every step, so no stability run forms")

    check("G8 tokens saved decrease monotonically as k rises",
          [by_k[str(k)]["tokens_saved_pct"] for k in (2, 3, 4, 5)]
          == sorted([by_k[str(k)]["tokens_saved_pct"] for k in (2, 3, 4, 5)],
                    reverse=True),
          " ".join(f"k{k}={by_k[str(k)]['tokens_saved_pct']}%"
                   for k in (2, 3, 4, 5)))

    check("G9 best k loses no overall accuracy and saves the most tokens",
          h["best_k"] == 2 and h["accuracy_delta_at_best_k"] == 0.0
          and h["tokens_saved_pct_at_best_k"] == k2["tokens_saved_pct"]
          and report["method_passes"] is True,
          f"best_k={h['best_k']} saved={h['tokens_saved_pct_at_best_k']}% "
          f"delta={h['accuracy_delta_at_best_k']}")

    check("G10 early_correct_stable keeps full accuracy at every k",
          all(by_k[str(k)]["per_type"]["early_correct_stable"]["accuracy"] == 1.0
              for k in (2, 3, 4, 5)),
          "stopping inside a held correct answer cannot change it")

    codes = (_run_cli(["check"]),
             _run_cli(["check", "--input", "/tmp/no-such-early-stop-xyz.json"]))
    check("G11 CLI check exit codes 0 / 2 (pass / missing file)",
          codes == (0, 2), f"codes={codes}")

    again = build_report()
    check("G12 full report is deterministic (same seed -> same report)",
          json.dumps(report, sort_keys=True)
          == json.dumps(again, sort_keys=True),
          "two build_report() calls byte-identical as JSON")

    passed = sum(1 for r in RESULTS if r["passed"])
    payload = {"total": len(RESULTS), "passed": passed,
               "failed": len(RESULTS) - passed, "results": RESULTS,
               "headline": h,
               "baseline": {"accuracy": base["accuracy"],
                            "total_tokens": base["total_tokens"]},
               "by_k": {k: {"accuracy": v["accuracy"],
                            "accuracy_delta": v["accuracy_delta"],
                            "tokens_saved_pct": v["tokens_saved_pct"],
                            "total_tokens": v["total_tokens"]}
                        for k, v in sorted(by_k.items())}}
    with open(os.path.join(HERE, "eval_report.json"), "w",
              encoding="utf-8") as fh:
        fh.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"\n{passed}/{len(RESULTS)} golden evals passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
