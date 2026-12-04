# EXP-2 — Does curation rescue the library?

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL.**

**20,000 task-runs. Two seeds. A clean negative: usage-count curation does not recover the frozen library, and does not beat double compute.**

## Question

EXP-1 found that continuous uncurated growth **loses** to a frozen library under a fixed budget. Does curating the library to the most-used K macros fix it?

## Design

Same domain and task stream as EXP-1: Z_32, 6 primitives, 12 verified chunks, curriculum generation 0, two-chunk recombinations in generations 1–3, 500 tasks per generation, 400 candidate evaluations (800 for COLD_2X), seeds 101 and 202.

| Arm | Policy |
|---|---|
| FROZEN | the 12 curriculum chunks, never changed |
| GROW_ALL | mine every verified 2-primitive window, no cap |
| TOP12 | grow, then keep the 12 most-used macros |
| TOP24 | grow, then keep the 24 most-used macros |
| COLD_2X | primitives only, double budget |

## Result (pooled, generation 3)

| FROZEN | GROW_ALL | TOP12 | TOP24 | COLD_2X |
|---:|---:|---:|---:|---:|
| **1.000** | 0.531 | 0.556 | 0.538 | 0.700 |

- **H1 SUPPORTED:** growth hurts (0.531 < 1.000 − 0.02).
- **H2 NOT SUPPORTED:** TOP12 is 0.444 below FROZEN, not within 0.02.
- **H3 SUPPORTED:** TOP24 lies between TOP12 and GROW_ALL.
- **H4 NOT SUPPORTED:** TOP12 (0.556) is below COLD_2X (0.700) − 0.02.

## What this means

The **initial verified chunk library is special**. It is the only library that solved every recombination at this budget. Adding more verified macros — even curated by usage — increases the search frontier faster than it adds useful hits. Usage count is a weak signal: it favours macros that were useful on the tasks already solved, not the ones the next task needs.

This is a **retention/plasticity** result, not a capability result. It says the hard problem in this loop is not generating verified content; it is **deciding what not to keep**.

## What this does not show

Constructed domain; one fixed heuristic (usage count); study-signed, not OMEGA-sealed; 0 external review. It does not test a learned retention policy, a larger budget, or an external benchmark.

## Reproduce

```bash
python3 run.py --seed 101 --tasks 500 --out rows_seed101.jsonl
python3 run.py --seed 202 --tasks 500 --out rows_seed202.jsonl
python3 build_bundle.py
python3 verify_offline.py
```

## Next

EXP-3 should test **retention policies that preserve a canonical base and admit new content only on a measured gain** — not usage, but a held-out check before admission. That is the experiment the two negatives point at.
