"""Seeded synthetic reasoning traces with planted ground truth.

SYNTHETIC DATA ONLY. No LLM, no real reasoning, no network.

Each trace is a sequence of steps. Every step carries an intermediate
answer and a token cost. The trace also carries a ground-truth correct
answer, known by construction, and a difficulty class.

Planted trace types (equal counts, so the baseline accuracy is exact):

    early_correct_stable  (a) reaches the correct answer early, then
                              keeps repeating it to the end. Extra steps
                              waste tokens and change nothing.
    correct_then_flipped  (b) reaches the correct answer, holds it for
                              exactly FLIP_HOLD steps, then flips to a
                              wrong answer and holds that. Extra steps
                              actively destroy a correct answer.
    wrong_then_fixed      (c) holds one wrong answer for several steps,
                              then a later step fixes it to the correct
                              answer, which then holds. Stopping early
                              HURTS here -- this is the cost case every
                              early-stopping rule must be charged for.
    never_correct         (d) the intermediate answer changes at every
                              step and is never correct. A stability
                              rule should never fire on this trace.

Correctness markers (``is_correct`` per step, ``correct_answer`` on the
trace) exist ONLY for scoring. The stopping rule never receives them;
see ``rule.py``.
"""
from __future__ import annotations

import random

DEFAULT_SEED = 42
TRACES_PER_TYPE = 50
NUM_STEPS = 12
FLIP_HOLD = 4  # steps the correct answer is held in type (b)

TRACE_TYPES = (
    "early_correct_stable",
    "correct_then_flipped",
    "wrong_then_fixed",
    "never_correct",
)

DIFFICULTIES = ("easy", "medium", "hard")
# Difficulty shifts token cost per step and how late transitions land.
_TOKEN_RANGE = {"easy": (8, 14), "medium": (12, 20), "hard": (16, 28)}


def _wrong(rng, correct, salt):
    """A deterministic wrong answer distinct from `correct`."""
    value = correct + 1 + salt + rng.randint(0, 5)
    if value == correct:  # pragma: no cover - guarded by construction
        value += 1
    return str(value)


def _distinct_wrongs(rng, correct, n):
    """`n` wrong answers, no two consecutive equal, none correct.

    Segments that are *searching* must not accidentally form a stable
    run -- otherwise the blind rule would fire on a coincidence of the
    fixture generator rather than on the planted structure.
    """
    out = []
    while len(out) < n:
        cand = _wrong(rng, correct, len(out) * 3 + rng.randint(0, 9))
        if out and cand == out[-1]:
            cand = str(int(cand) + 10)
        out.append(cand)
    return out


def _make_trace(rng, trace_type, index):
    difficulty = DIFFICULTIES[index % len(DIFFICULTIES)]
    lo, hi = _TOKEN_RANGE[difficulty]
    costs = [rng.randint(lo, hi) for _ in range(NUM_STEPS)]
    correct = rng.randint(10, 90)
    correct_s = str(correct)

    answers = []
    if trace_type == "early_correct_stable":
        start = {"easy": 2, "medium": 3, "hard": 4}[difficulty]
        answers = (_distinct_wrongs(rng, correct, start)
                   + [correct_s] * (NUM_STEPS - start))
    elif trace_type == "correct_then_flipped":
        start = {"easy": 2, "medium": 3, "hard": 3}[difficulty]
        flip = start + FLIP_HOLD
        flipped = _wrong(rng, correct, 99)
        answers = (_distinct_wrongs(rng, correct, start)
                   + [correct_s] * FLIP_HOLD
                   + [flipped] * (NUM_STEPS - flip))
    elif trace_type == "wrong_then_fixed":
        fix = {"easy": 6, "medium": 7, "hard": 8}[difficulty]
        stuck = _wrong(rng, correct, 7)
        answers = [stuck] * fix + [correct_s] * (NUM_STEPS - fix)
    elif trace_type == "never_correct":
        answers = _distinct_wrongs(rng, correct, NUM_STEPS)
    else:  # pragma: no cover
        raise ValueError(f"unknown trace type: {trace_type}")

    steps = [{
        "step": i,
        "answer": answers[i],
        "tokens": costs[i],
        # Scoring-only marker. The stopping rule never sees this field.
        "is_correct": answers[i] == correct_s,
    } for i in range(NUM_STEPS)]
    return {
        "trace_id": f"{trace_type}-{index:03d}",
        "trace_type": trace_type,
        "difficulty": difficulty,
        "correct_answer": correct_s,
        "steps": steps,
        "final_answer": answers[-1],
        "total_tokens": sum(costs),
    }


def generate_traces(n_per_type=TRACES_PER_TYPE, seed=DEFAULT_SEED):
    """Deterministic list of traces, `n_per_type` of each planted type."""
    if n_per_type < 1:
        raise ValueError("n_per_type must be >= 1")
    traces = []
    for trace_type in TRACE_TYPES:
        rng = random.Random(seed + sum(ord(c) for c in trace_type))
        for i in range(n_per_type):
            traces.append(_make_trace(rng, trace_type, i))
    return traces


def strip_for_rule(trace):
    """The rule's view of a trace: answers and token costs ONLY.

    No correctness markers, no correct answer, no trace type. This is
    the structural guarantee that the stopping rule is blind.
    """
    return [{"answer": s["answer"], "tokens": s["tokens"]}
            for s in trace["steps"]]
