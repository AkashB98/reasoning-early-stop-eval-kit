"""The blind early-stopping rule under test.

Rule: stop as soon as the intermediate answer has been unchanged for
``k`` consecutive steps; return that answer and the tokens spent up to
and including the stopping step. If the answer never stays unchanged
for ``k`` consecutive steps, run the whole trace (never stop).

BLINDNESS CONTRACT: this module's functions take only the stripped
rule view produced by ``traces.strip_for_rule`` -- a list of
``{answer, tokens}`` dicts. They receive no correctness marker, no
ground-truth answer, and no trace type, so there is nothing here that
could peek at correctness even by accident. Correctness is applied
afterwards, by the scorer in ``report.py``, to the answer the rule
returned.
"""
from __future__ import annotations

K_VALUES = (2, 3, 4, 5)


def validate_k(k):
    if not isinstance(k, int) or isinstance(k, bool) or k < 2:
        raise ValueError("k must be an integer >= 2")


def apply_rule(rule_view, k):
    """Apply the stability rule to one stripped trace.

    Returns {stopped, stop_step, answer, tokens_used}. ``stop_step`` is
    the 0-based index of the last step consumed, or None if the rule
    never fired (the whole trace was consumed).
    """
    validate_k(k)
    if not rule_view:
        raise ValueError("rule_view must be non-empty")
    run = 1
    tokens_used = 0
    for i, step in enumerate(rule_view):
        tokens_used += step["tokens"]
        if i > 0:
            run = run + 1 if step["answer"] == rule_view[i - 1]["answer"] else 1
        if run >= k:
            return {"stopped": True, "stop_step": i,
                    "answer": step["answer"], "tokens_used": tokens_used}
    return {"stopped": False, "stop_step": None,
            "answer": rule_view[-1]["answer"],
            "tokens_used": tokens_used}
