# Held-out expected results

Expected scores from the reference scorer, for days set aside from the earlier replay window.

Window scored: 2026-11-21 through 2026-12-15.
Earlier slice, not stored here: 2026-11-21 through 2026-12-07 (17 days).
Held-out slice: 2026-12-08 through 2026-12-15 (8 days).

The scoring rules are judgment calls and were not fitted to outcomes, so no day in this window was a tuning set. The held-out slice is the later part of the window, after 2026-12-07.

Each line in held-out-expected.jsonl is one as-of day. Compare phase_scores, arc_adj, band, gate_met, skeptic_disagreement, and both template scores.

Inputs used: the compiled 85-item baseline through 2026-12-14, filtered to items public on or before each as-of date. No dissent log, link ledger, or actor registry was recorded for these days, so skeptic disagreement D is 0 and the result is marked null.

The compiled items do not carry source_class, which the scorer requires. A placeholder was supplied. Changing that placeholder does not change the fields in these logs. P6 is 0 on every held-out day, and the P6 tripwire stayed false.

2026-12-15 is incomplete: the compiled baseline stops at 2026-12-14.

| as_of | P1 | P2 | P3 | P4 | P5 | P6 | arc_adj | band | gate | D | pandemic-tabletop | ai-misuse-warning | complete |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| 2026-12-08 | 66.5 | 90.4 | 21.7 | 87.8 | 0.0 | 0.0 | 33.2 | BASELINE | false | 0.0 | 29.0 | 64.9 | yes |
| 2026-12-09 | 72.5 | 91.9 | 21.2 | 86.3 | 0.0 | 0.0 | 33.3 | BASELINE | false | 0.0 | 29.0 | 64.9 | yes |
| 2026-12-10 | 74.2 | 92.7 | 21.4 | 84.6 | 0.0 | 0.0 | 33.1 | BASELINE | false | 0.0 | 29.0 | 64.9 | yes |
| 2026-12-11 | 78.3 | 95.4 | 59.3 | 82.9 | 39.3 | 0.0 | 46.8 | WATCH | false | 0.0 | 33.9 | 73.0 | yes |
| 2026-12-12 | 76.4 | 95.2 | 58.1 | 81.2 | 62.6 | 0.0 | 50.8 | WATCH | false | 0.0 | 33.9 | 73.0 | yes |
| 2026-12-13 | 75.5 | 96.0 | 58.1 | 79.4 | 76.6 | 0.0 | 53.3 | WATCH | false | 0.0 | 36.4 | 75.2 | yes |
| 2026-12-14 | 74.5 | 96.3 | 47.2 | 89.9 | 85.1 | 0.0 | 55.4 | WATCH | false | 0.0 | 36.4 | 75.2 | yes |
| 2026-12-15 | 72.4 | 95.8 | 46.4 | 88.6 | 84.2 | 0.0 | 54.7 | WATCH | false | 0.0 | 36.4 | 75.2 | no, baseline ends 2026-12-14 |

