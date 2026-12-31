"""Scoring and the full report: tokens saved vs accuracy lost, per k.

The scorer is the ONLY place correctness is used: it compares the
answer the blind rule returned against each trace's planted correct
answer. The baseline is never-stop: run every trace to its final step,
take its final answer, pay its full token cost.
"""
from __future__ import annotations

from reasoning_early_stop.rule import K_VALUES, apply_rule
from reasoning_early_stop.traces import (TRACE_TYPES, TRACES_PER_TYPE,
                                         generate_traces, strip_for_rule)


def _score(traces, k=None):
    """Score the baseline (k=None) or the rule at one k, per type + all."""
    per_type = {}
    for trace_type in TRACE_TYPES:
        group = [t for t in traces if t["trace_type"] == trace_type]
        n_correct = 0
        tokens = 0
        n_stopped = 0
        for t in group:
            if k is None:
                answer, used, stopped = (t["final_answer"],
                                         t["total_tokens"], False)
            else:
                r = apply_rule(strip_for_rule(t), k)
                answer, used, stopped = (r["answer"], r["tokens_used"],
                                         r["stopped"])
            n_correct += 1 if answer == t["correct_answer"] else 0
            tokens += used
            n_stopped += 1 if stopped else 0
        per_type[trace_type] = {
            "n": len(group),
            "accuracy": round(n_correct / len(group), 6),
            "n_correct": n_correct,
            "total_tokens": tokens,
            "n_stopped": n_stopped,
        }
    total_n = sum(v["n"] for v in per_type.values())
    total_tokens = sum(v["total_tokens"] for v in per_type.values())
    total_correct = sum(v["n_correct"] for v in per_type.values())
    return {
        "accuracy": round(total_correct / total_n, 6),
        "n_correct": total_correct,
        "n": total_n,
        "total_tokens": total_tokens,
        "per_type": per_type,
    }


def build_report(seed=42, n_per_type=TRACES_PER_TYPE, k_values=K_VALUES):
    traces = generate_traces(n_per_type=n_per_type, seed=seed)
    baseline = _score(traces, k=None)
    by_k = {}
    for k in k_values:
        scored = _score(traces, k=k)
        per_type = {}
        for trace_type in TRACE_TYPES:
            row = dict(scored["per_type"][trace_type])
            base = baseline["per_type"][trace_type]
            row["accuracy_delta"] = round(row["accuracy"]
                                          - base["accuracy"], 6)
            row["tokens_saved_pct"] = round(
                100.0 * (1 - row["total_tokens"] / base["total_tokens"]), 6)
            per_type[trace_type] = row
        by_k[str(k)] = {
            "k": k,
            "accuracy": scored["accuracy"],
            "accuracy_delta": round(scored["accuracy"]
                                    - baseline["accuracy"], 6),
            "total_tokens": scored["total_tokens"],
            "tokens_saved_pct": round(
                100.0 * (1 - scored["total_tokens"]
                         / baseline["total_tokens"]), 6),
            "per_type": per_type,
        }
    # Best k: no accuracy lost vs baseline first, then most tokens saved.
    eligible = [r for r in by_k.values() if r["accuracy_delta"] >= 0]
    pool = eligible if eligible else list(by_k.values())
    best = max(pool, key=lambda r: (r["tokens_saved_pct"], -r["k"]))
    fixed = by_k[str(K_VALUES[0])]["per_type"]["wrong_then_fixed"]
    return {
        "seed": seed,
        "n_traces": len(traces),
        "traces_per_type": n_per_type,
        "k_values": list(k_values),
        "baseline_never_stop": baseline,
        "by_k": by_k,
        "best_k": best["k"],
        "headline": {
            "best_k": best["k"],
            "tokens_saved_pct_at_best_k": best["tokens_saved_pct"],
            "accuracy_delta_at_best_k": best["accuracy_delta"],
            "accuracy_at_best_k": best["accuracy"],
            "baseline_accuracy": baseline["accuracy"],
            # The must-have cost case, at the smallest k evaluated:
            "wrong_then_fixed_accuracy_at_k2":
                by_k[str(K_VALUES[0])]["per_type"]["wrong_then_fixed"]["accuracy"],
            "wrong_then_fixed_baseline_accuracy":
                baseline["per_type"]["wrong_then_fixed"]["accuracy"],
            "wrong_then_fixed_accuracy_delta_at_k2":
                fixed["accuracy_delta"],
        },
        # The rule passes planted-truth checks if some k saves tokens
        # without losing overall accuracy AND the cost case is visible.
        "method_passes": bool(
            best["tokens_saved_pct"] > 0
            and best["accuracy_delta"] >= 0
            and fixed["accuracy_delta"] < 0),
    }
