"""CLI: demo / report / check.

SYNTHETIC DATA ONLY -- traces are seeded synthetic fixtures; no LLM,
no network, no real reasoning data.

Exit codes:
  check : 0 = the blind rule saves tokens at the best k with no overall
          accuracy lost AND the wrong-then-fixed cost case is visible,
          1 = it does not, 2 = bad input
  others: 0 = success, 2 = usage / IO error
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reasoning_early_stop.report import build_report  # noqa: E402
from reasoning_early_stop.rule import K_VALUES  # noqa: E402
from reasoning_early_stop.traces import TRACE_TYPES  # noqa: E402

EXIT_OK, EXIT_FAIL, EXIT_ERROR = 0, 1, 2


def _dump(obj):
    print(json.dumps(obj, indent=2, sort_keys=True))


def _validate(args):
    if getattr(args, "k", None) is not None and args.k < 2:
        raise ValueError("k must be >= 2")
    if getattr(args, "trace_type", None) and args.trace_type not in TRACE_TYPES:
        raise ValueError(f"unknown trace type: {args.trace_type}")


def cmd_report(args):
    _validate(args)
    report = build_report(seed=args.seed)
    if args.k is not None:
        report = {"k": args.k, "result": report["by_k"][str(args.k)],
                  "baseline_accuracy":
                      report["baseline_never_stop"]["accuracy"]}
    if args.trace_type:
        report = {"trace_type": args.trace_type,
                  "baseline": report["baseline_never_stop"]["per_type"][args.trace_type],
                  "by_k": {k: v["per_type"][args.trace_type]
                           for k, v in report["by_k"].items()}} \
            if args.k is None else report
    _dump(report)
    return EXIT_OK


def cmd_check(args):
    if getattr(args, "input", None) and not os.path.exists(args.input):
        print(f"error: input not found: {args.input}", file=sys.stderr)
        return EXIT_ERROR
    _validate(args)
    report = build_report(seed=args.seed)
    h = report["headline"]
    for k in K_VALUES:
        row = report["by_k"][str(k)]
        print(f"k={k}: tokens_saved_pct={row['tokens_saved_pct']} "
              f"accuracy={row['accuracy']} "
              f"accuracy_delta={row['accuracy_delta']}")
    print(f"best_k={h['best_k']} "
          f"wrong_then_fixed_delta_at_k2="
          f"{h['wrong_then_fixed_accuracy_delta_at_k2']}")
    if report["method_passes"]:
        print("check PASS: blind rule saves tokens at the best k with no "
              "overall accuracy lost, and the wrong-then-fixed cost is "
              "measured, not hidden")
        return EXIT_OK
    print("check FAIL: rule does not clear the planted-truth gate")
    return EXIT_FAIL


def cmd_demo(args):
    import demo as demo_mod
    try:
        return demo_mod.run()
    except AssertionError as exc:
        print(f"demo FAILED: {exc}", file=sys.stderr)
        return EXIT_FAIL


def build_parser():
    p = argparse.ArgumentParser(
        prog="cli.py",
        description="Reasoning early-stop eval kit (synthetic data only).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn, helptext in (
            ("report", cmd_report, "tokens saved vs accuracy lost per k"),
            ("check", cmd_check, "CI gate: 0 passes / 1 fails / 2 error")):
        sp = sub.add_parser(name, help=helptext)
        sp.add_argument("--seed", type=int, default=42)
        sp.add_argument("--k", type=int, default=None, choices=list(K_VALUES))
        sp.add_argument("--trace-type", default=None,
                        choices=sorted(TRACE_TYPES))
        sp.add_argument("--input", default=None)
        sp.set_defaults(func=fn)
    sub.add_parser("demo", help="run the end-to-end demo").set_defaults(func=cmd_demo)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
