"""End-to-end demo: traces -> blind rule per k -> scored report.

SYNTHETIC DATA ONLY. Every stage asserts against planted ground truth.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cli import EXIT_OK, main as cli_main  # noqa: E402
from reasoning_early_stop.report import build_report  # noqa: E402
from reasoning_early_stop.rule import K_VALUES  # noqa: E402


def run():
    print("== reasoning-early-stop-eval-kit demo ==")
    report = build_report()
    base = report["baseline_never_stop"]

    print("\n== 1. never-stop baseline ==")
    print(f"   accuracy={base['accuracy']} total_tokens={base['total_tokens']}")
    for name, row in sorted(base["per_type"].items()):
        print(f"   {name}: accuracy={row['accuracy']} "
              f"tokens={row['total_tokens']}")
    assert base["accuracy"] == 0.5
    assert base["per_type"]["wrong_then_fixed"]["accuracy"] == 1.0
    assert base["per_type"]["correct_then_flipped"]["accuracy"] == 0.0

    print("\n== 2. blind stability rule, per k ==")
    for k in K_VALUES:
        row = report["by_k"][str(k)]
        print(f"   k={k}: tokens_saved={row['tokens_saved_pct']}% "
              f"accuracy={row['accuracy']} delta={row['accuracy_delta']}")
        for name, trow in sorted(row["per_type"].items()):
            print(f"      {name}: acc={trow['accuracy']} "
                  f"delta={trow['accuracy_delta']} "
                  f"saved={trow['tokens_saved_pct']}% "
                  f"stopped={trow['n_stopped']}/{trow['n']}")

    h = report["headline"]
    print("\n== 3. headline and the cost case ==")
    print(f"   best_k={h['best_k']} tokens_saved="
          f"{h['tokens_saved_pct_at_best_k']}% accuracy_delta="
          f"{h['accuracy_delta_at_best_k']}")
    print(f"   wrong_then_fixed: baseline acc="
          f"{h['wrong_then_fixed_baseline_accuracy']} -> k=2 acc="
          f"{h['wrong_then_fixed_accuracy_at_k2']} (stopping early hurts)")
    assert h["accuracy_delta_at_best_k"] >= 0
    assert h["tokens_saved_pct_at_best_k"] > 0
    assert h["wrong_then_fixed_accuracy_delta_at_k2"] == -1.0

    print("\n== 4. CLI check gate ==")
    code = cli_main(["check"])
    print(f"   check exit={code}")
    assert code == EXIT_OK
    print("\nDemo OK: tokens saved at the best k with no overall accuracy "
          "lost, per-type costs measured, check gate green.")
    return 0


if __name__ == "__main__":
    sys.exit(run())
