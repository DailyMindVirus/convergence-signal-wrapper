# convergence-signal-wrapper

> **Status: v0.1 draft, not released, unvalidated.** No release, tag or announcement exists. Everything here may change.

A research framework for measuring how much separate public incidents overlap in time and in phase. It scores
public events across **cyber, kinetic, financial and diplomatic** signals with a phase-weighted model, runs a
**skeptic worker** that argues the events are unrelated, and compares the current window against reference
scenarios on **isolated template tracks**.

## Read these caveats first

1. **Draft and unvalidated.** The weights, half-lives, saturation constants and thresholds are judgment calls. They are **not fitted** to outcomes. The baseline this was built on contains no example of the highest phase (P6), so the upper threshold and its gate have never been tested against a real positive.
2. **Parallel streams are not one campaign.** The score adds up co-occurring streams (for example a cyber wave, a logistics disruption and a sanctions package). It measures **co-occurrence**, not a connected operation. The word "coordinated" may only be used when link evidence meets the same bar the skeptic must meet for "separate" (see docs/workers.md).
3. **Template matching is similarity only.** A template score says how much the *shape* of current events resembles a reference scenario. It never says anyone planned, knew about or caused anything.
4. **Public reporting lags events**, skews toward English-language and US-centered coverage unless fed globally, and the source-domain proxy for "independent" is crude.

### Warnings for the operations layer, review records and test results (added 16 Dec 2026)

5. **Scores reflect one analyst's judgment calls.** Every reviewed record, phase assignment, evidence class and score in this repository (including docs/review-structure/) comes from a single analyst's calls. Nobody else has checked them.
6. **The evidence gate checks source shape, not truth.** ops/evidence_gate.py looks at the kind of source (domain class, required fields, dates). A record can pass the gate and still be wrong.
7. **The composite is a severity dial, not a forecast.** It summarizes how much reviewed public evidence is stacked up right now. It does not predict what happens next.
8. **The 72-hour forecasting test found no predictive signal.** A frozen 72-hour test (12 to 15 Dec 2026) scored all 8 flags as hits only because one theater stayed labeled as tightening; no flag led a later escalation marker. See docs/forecast-test-72h-post-mortem.md.

## What it measures

- How many separate public incidents are active at once, how recent and how well confirmed they are (verified, claimed, unverified or denied), and how far a set of events has progressed through six phases (P1 to P6).
- Where several incidents share a named actor or method across countries (P3).
- How the same evidence looks per actor class (state-linked theater actor, AI-framework operators, other state actors, unknown) without summing classes into the overall score.
- How well the current window fits two reference templates, each scored on its own track with its own input-confidence value.
- How much a logged, weighted skeptic case reduces the headline number, and whether linkage evidence or separation evidence is stronger (or neither: the default).

## What it does NOT do

- It makes **no claims about motive, attribution or foreknowledge**.
- It is **not a forecast**. It describes the present state of public evidence. Required wording on every report: "Co-occurrence score of public events; not a forecast of intent, and not proof of one connected campaign."
- It does not publish, post, message or alert anyone. It writes a report file; release of any output is a separate human decision.
- It does not treat statements (warnings, predictions, rhetoric) as events. They are context and enter no phase.

## Layout

| Path | Contents |
|---|---|
| docs/phases.md | Phase definitions P1 to P6, decay and scoring rules with exact current values |
| docs/templates.md | The two template tracks and how they are scored |
| docs/workers.md | Worker layout, coordinator merge rules, guards, JSON output schemas |
| docs/actor-arcs.md | Per-actor arc logic: single-campaign stacking vs parallel unrelated incidents |
| data/baseline-format.md, data/sample-baseline.json | Baseline schema and a counts-only sample |
| templates/ | Template files (AI-misuse warning template, pandemic tabletop template) |
| config/params.json | Every scoring parameter, in one file |
| csw/ | Dependency-free Python reference implementation |
| examples/ | Synthetic items, dissent log, link ledger and registry that run end to end |
| CONTRIBUTING.md | How to run it on your own public sources and propose changes |
| ops/ | Local operations layer: feed collection, review queue, evidence gate, one-review-per-candidate guard, cross-reference (enables) links, calibration indicators (including the CEO-departure node), six shadow cross-domain queries with normalization, Western Hemisphere theater, and external JSON ingestion. See OPERATIONS.md |
| ops/reference/strategy-baseline/ | Calibration layer: NSS (Nov 2025), NDS (Jan 2026) and NMS 2018 description as text extracts, plus reference nodes. Reference only; never moves the index |
| tests/ | Unit tests (python3 -m unittest discover -s tests) |
| docs/forecast-test-72h-post-mortem.md | Post-mortem of the 72-hour forecasting test (no predictive signal) |
| docs/review-structure/ | Phase 1 review records and scores, with analyst notes generalized |
| examples/external-candidates-gpt.json | Four unverified external research drafts with provenance; not approved |

## Quick start

Python 3.9+, standard library only.

~~~
python3 -m csw run --items examples/synthetic-items.json --asof 2030-03-31 \
  --registry examples/synthetic-registry.json \
  --dissent examples/synthetic-dissent.jsonl --links examples/synthetic-links.json
python3 -m unittest discover -s tests
~~~

The example data is synthetic: placeholder countries, sources and actors. Add --json for the full report.

## Version

0.1.0-draft (2026-12-14). See CHANGELOG.md. Licensed under MIT.
