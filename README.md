# reasoning-early-stop-eval-kit

**When a reasoning trace stops changing its answer, can you stop the trace? This kit tests one blind stopping rule — "stop when the intermediate answer is unchanged for k consecutive steps" — inside synthetic traces with planted ground truth, and reports the trade per trace type: tokens saved, accuracy lost, and the one type where stopping early destroys the answer.**

A stability rule sounds free: if the answer has not moved in k steps, the remaining steps look like waste. Sometimes they are waste. Sometimes they are the steps that would have fixed a wrong answer — and a rule that cannot tell those situations apart will book the second as savings. The honest way to evaluate such a rule is not to run it on a real model and admire the token savings; it is to plant traces where you know exactly when the answer became correct, when it flipped, and when it was about to be fixed, then run the rule blind and score what it actually did. That is what this repo does, end to end, with seeded synthetic traces.

> **Differentiation:** reasoning-budget-eval-kit picks budgets from accuracy-vs-budget curves; this kit tests a blind early-stopping rule inside traces.

> **Synthetic data only.** The traces are seeded fixtures, not model output. No LLM, no real reasoning, no network, no API keys. **Every effect size in this README is a synthetic artifact of the planted trace structure** and says nothing about any real model.

Stdlib-only Python 3. Zero third-party imports.

## Motivation

Motivated by arXiv:2612.46268 (Dec 29, 2026), a survey of token-efficient reasoning — the observation that a large share of reasoning tokens are spent after the answer has effectively settled. This kit is an independent, synthetic methods artifact: it does **not** reproduce that survey's experiments or claim its figures; it tests whether one concrete blind stopping rule survives contact with planted cases built to break it.

## The rule under test — and why it is blind

**Rule:** stop as soon as the intermediate answer has been unchanged for `k` consecutive steps; return that answer and pay only the tokens up to the stopping step. If no run of `k` identical answers ever forms, run the whole trace.

**Blindness is structural, not a promise.** The rule receives only `strip_for_rule(trace)` — a list of `{answer, tokens}` dicts. Correctness markers (`is_correct` per step), the ground-truth answer, and the trace type are stripped before the rule runs and are used only afterwards, by the scorer. Golden evals G2–G3 pin this: the stripped view carries exactly two keys per step, and adding correctness markers to the rule's input does not change its output.

## The headline: at the best k, half the tokens, no overall accuracy lost — and a total loss hiding inside it

200 traces (50 per planted type, 12 steps each), baseline = never stop (run every trace to its final answer, pay full cost). Baseline accuracy is exactly **0.50** by construction (types a/c end correct, b/d end wrong).

| k | Tokens saved | Accuracy | Accuracy delta vs never-stop |
|---|---|---|---|
| **2 (best)** | **50.21%** | **0.50** | **0.00** |
| 3 | 43.95% | 0.50 | 0.00 |
| 4 | 37.64% | 0.50 | 0.00 |
| 5 | 23.05% | 0.25 | −0.25 |

Best k is defined before looking at per-type results: among k values with no overall accuracy lost, the one saving the most tokens. That is **k = 2: 50.21% of tokens saved (19,480 of 39,121), accuracy delta 0.00**.

Read the headline with the per-type table below before believing it. The zero overall delta at k = 2 is a *cancellation*, not a free lunch: the rule rescues every flipped trace (+1.00) and destroys every wrong-then-fixed trace (−1.00), in equal numbers. A deployment where the second type is more common than the first loses accuracy at exactly this k.

## Per planted type: where the savings come from, and what they cost

Accuracy at each k (baseline = never-stop accuracy), k = 2 detail:

| Planted type | Baseline acc | k=2 acc | k=2 delta | k=2 tokens saved | What happens |
|---|---|---|---|---|---|
| (a) early_correct_stable | 1.00 | 1.00 | 0.00 | 56.60% | Reaches the correct answer early and holds it; stopping is pure savings |
| (b) correct_then_flipped | 0.00 | 1.00 | **+1.00** | 60.93% | Holds correct for exactly 4 steps, then flips to wrong; k ≤ 4 stops inside the correct run and *rescues* the trace |
| (c) wrong_then_fixed | 1.00 | 0.00 | **−1.00** | 83.34% | Holds one wrong answer for 6–8 steps, then a later step fixes it; every k ≤ 5 stops on the stable wrong answer — **stopping early hurts, totally** |
| (d) never_correct | 0.00 | 0.00 | 0.00 | 0.00% | The answer changes at every step, so no stability run ever forms and the rule never fires |

The wrong-then-fixed cost, stated plainly: **at k = 2, accuracy on that type falls from 1.00 to 0.00 — all 50 traces that would have been fixed are stopped wrong**, and the 83.34% "saved" on that type is the most expensive saving in the kit. At k = 5 the picture inverts for type (b): the correct run is only 4 steps long, so k = 5 cannot fire inside it, fires instead inside the flipped wrong run, and the rescue disappears — overall accuracy drops to 0.25.

That asymmetry is the finding: a blind stability rule cannot distinguish "settled and correct" from "stuck and wrong", because from inside the trace they look identical — an answer that stopped changing. Any real early-stopping deployment needs something this rule does not have (a verifier, a confidence signal, a difficulty gate), and this kit measures how much that missing signal is worth on planted structure.

## An honest note on the method

The stability rule is **not new, and this repo does not present it as new**. It is the simplest possible answer-stability heuristic. The contribution is the discipline around it: planted trace types that isolate each effect (pure waste, active harm from continuing, active harm from stopping, and a never-stable control), a structural blindness guarantee, a pre-declared best-k definition, and per-type reporting that refuses to let a cancelling headline stand alone. A rule that had failed any planted case silently would have been reported failing; the evals are the contract, not decoration.

## Quickstart

```bash
python3 cli.py report     # tokens saved vs accuracy lost per k (JSON)
python3 cli.py check; echo $?   # 0 = best k saves with no overall loss, cost case visible
python3 demo.py           # end to end with asserts
python3 -m unittest discover -s tests   # 28 tests (also pytest-compatible)
python3 evals/run_evals.py              # 12 golden evals
```

`check` exit codes: **0** = some k saves tokens with no overall accuracy lost AND the wrong-then-fixed cost is measured (< 0); **1** = the rule fails that gate; **2** = bad input (e.g. k < 2, or a named input file that does not exist). `report` accepts `--k`, `--trace-type`, and `--seed`.

## How this maps to a customer POC

- **Blindness as a contract:** the stopping component is integration-tested against a stripped input view, so "the stopper cannot see the verifier's answer" is a tested property of the POC, not a slide claim.
- **Per-segment reporting:** savings are quoted per trace segment (settled / flipped / stuck / never-stable), never as one blended percentage — a blended number is exactly how a total loss on one segment hides.
- **The cost case is priced in:** the POC's headline pairs every savings figure with the accuracy lost on traces that would have self-corrected, so "stop earlier" is a trade with both sides on the page.
- **Pre-declared k selection:** the best-k rule is fixed before results are read, so the operating point is not cherry-picked after the fact.

## Architecture

| Module | Job |
|---|---|
| `reasoning_early_stop/traces.py` | Seeded synthetic traces: 4 planted types × 50, difficulty classes, per-step token costs, scoring-only correctness markers, and `strip_for_rule` (the blind view) |
| `reasoning_early_stop/rule.py` | The method under test: the blind k-stability stopping rule, operating only on `{answer, tokens}` steps |
| `reasoning_early_stop/report.py` | The scorer (the only place correctness is used): never-stop baseline, per-k and per-type tokens saved vs accuracy lost, pre-declared best k |
| `cli.py` | `demo` / `report` / `check` (exit 0/1/2) |
| `demo.py` | End to end with asserts: baseline, per-k table, headline, cost case, check gate |

## Evals

`python3 evals/run_evals.py` → **12/12 golden evals**, report committed at `evals/eval_report.json`:

- **G1** never-stop baseline accuracy is exactly 0.5 with the planted per-type pattern (1/0/1/0)
- **G2** rule view is blind: stripped steps carry only answer + tokens
- **G3** rule outcome is unchanged by correctness markers in its input
- **G4** at k=2 the rule saves >30% of tokens overall (actual: 50.21%)
- **G5** wrong-then-fixed cost at k=2 is total: accuracy 1.0 → 0.0
- **G6** correct-then-flipped is rescued at k=2 and k=3, not at k=5
- **G7** never_correct traces never trigger the rule at any k
- **G8** tokens saved decrease monotonically as k rises
- **G9** best k (=2) loses no overall accuracy and saves the most tokens
- **G10** early_correct_stable keeps full accuracy at every k
- **G11** CLI `check` exit codes 0 / 2 (pass / missing file)
- **G12** full report deterministic: same seed → identical report

Unit tests: `python3 -m unittest discover -s tests` → **28 tests**, covering hand-computed rule outcomes (stop step, token sums, k validation), planted-structure guarantees per type (including the generator guard that searching segments never form accidental stable runs), blindness of the stripped view, per-type report invariants, CLI exit codes, and a no-network guard (sockets blocked).

## Scope and honest limits

- **Synthetic, planted traces.** The trace types are built in with known transition points, so "the rule rescues / destroys this type" proves the machinery on this structure — clean holds, exact transition steps, no noise. Real reasoning traces are messier: answers drift, repeat non-consecutively, and partially change.
- **The traces are fixtures, not model output.** Nothing here reasons. Accuracy patterns, token costs, and every savings number are artifacts of the planted step counts, hold lengths, and token draws chosen for this kit.
- **The planted hold lengths drive the k results.** Type (b) holds correct for exactly 4 steps and type (c) holds wrong for 6–8; different hold distributions would move which k values rescue or destroy. The kit exposes the constants rather than hiding them.
- **Overall accuracy can cancel out.** With equal type counts, a +1.00 and a −1.00 cancel to a reassuring 0.00 delta. Real trace mixes are not equal, which is precisely why the per-type table — not the headline — is the deliverable.
- **This is a personal proof-of-concept** built to demonstrate eval discipline for early-stopping rules on public/synthetic data. It is not production training or production inference experience, and it does not claim results on any real model.

## Why this project

Forward-deployed AI work runs on other people's token budgets, and "stop when it looks done" is the most tempting default in the field. The fix is a method you have *validated*: plant the cases built to break it — especially the one where stopping early is exactly wrong — run it blind, and publish the per-type cost next to the savings. This repo shows that discipline end to end on a problem small enough to verify completely.

## License

MIT — see LICENSE.
