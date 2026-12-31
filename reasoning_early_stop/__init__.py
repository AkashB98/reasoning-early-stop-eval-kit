"""reasoning-early-stop-eval-kit: a blind early-stopping rule, scored
against planted ground truth in synthetic reasoning traces.

Synthetic data only. Stdlib only. No network.
"""
from reasoning_early_stop.report import build_report
from reasoning_early_stop.rule import K_VALUES, apply_rule
from reasoning_early_stop.traces import (TRACE_TYPES, generate_traces,
                                         strip_for_rule)

__all__ = ["K_VALUES", "TRACE_TYPES", "apply_rule", "build_report",
           "generate_traces", "strip_for_rule"]
__version__ = "0.1.0"
