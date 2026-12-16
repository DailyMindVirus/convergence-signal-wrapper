# convergence-signal-wrapper

> **Status: v0.2.0-draft, pre-expert-review snapshot (16 Dec 2026). Not released, unvalidated.** This snapshot is prepared for outside expert review. Everything here may change.

A research framework for measuring how much separate public incidents overlap in time and in phase. It scores
public events across **cyber, kinetic, financial and diplomatic** signals with a phase-weighted model, runs a
**skeptic worker** that argues the events are unrelated, and compares the current window against reference
scenarios on **isolated template tracks**. An operations layer (ops/) collects candidates, holds them for
analyst review, and runs a set of **shadow layers** that report on cross-theater escalation without moving the score.

## Read these caveats first

1. **Draft and unvalidated.** The weights, half-lives, saturation constants and thresholds are judgment calls. They are **not fitted** to outcomes. The baseline this was built on contains no example of the highest phase (P6), so the upper threshold and its gate have never been tested against a real positive.
2. **Parallel streams are not one campaign.** The score adds up co-occurring streams (for example a cyber wave, a logistics disruption and a sanctions package). It measures **co-occurrence**, not a connected operation. The word "coordinated" may only be used when link evidence meets the same bar the skeptic must meet for "separate" (see docs/workers.md).
3. **Template matching is similarity only.** A template score says how much the *shape* of current events resembles a reference scenario. It never says anyone planned, knew about or caused anything.
4. **Public reporting lags events**, skews toward English-language and US-centered coverage unless fed globally, and the source-domain proxy for "independent" is crude.
5. **Scores reflect one analyst's judgment calls.** Every reviewed record, phase assignment, evidence class, action-type annotation, link rating and score in this repository (including docs/review-structure/) comes from a single analyst's calls. Nobody else has checked them yet; that is the purpose of this snapshot.
6. **The evidence gate checks source shape, not truth.** ops/evidence_gate.py looks at the kind of source (domain class, required fields, dates). A record can pass the gate and still be wrong. Gate results carry `claim_verification: false` unless a reviewer's claim check is attached.
7. **The composite is a severity dial, not a forecast.** It summarizes how much reviewed public evidence is stacked up right now. It does not predict what happens next.
8. **The 72-hour forecasting test found no predictive signal.** A frozen 72-hour test (12 to 15 Dec 2026) scored all 8 flags as hits only because one theater stayed labeled as tightening; no flag led a later escalation marker. See docs/forecast-test-72h-post-mortem.md.

## What the index measures

**Core score (csw/).**

- How many separate public incidents are active at once, how recent and how well confirmed they are (verified, claimed, unverified or denied), and how far a set of events has progressed through six phases (P1 to P6). See docs/phases.md.
- Where several incidents share a named actor or method across countries (P3).
- How the same evidence looks per actor class (state-linked theater actor, AI-framework operators, other state actors, unknown) without summing classes into the overall score (docs/actor-arcs.md).
- How well the current window fits two reference templates, each scored on its own track with its own input-confidence value (docs/templates.md).
- How much a logged, weighted skeptic case reduces the headline number, and whether linkage evidence or separation evidence is stronger (or neither: the default).

**Operations index (ops/).** A theater-level reading over reviewed records (the 85-item baseline and the 90-record list in ops/reference/). Events are grouped into theaters (a, b, c, f geographic; d nuclear and e reserves thematic). The recorded index value is passed in and echoed; the scorer reports theater state beside it and never writes it back. Confidence is a separate qualitative rating (High, Moderate, Low, Insufficient; docs/index-confidence.md), stored beside the index and never inside it.

## What it does NOT do

- It makes **no claims about motive, attribution or foreknowledge**.
- It is **not a forecast**. It describes the present state of public evidence. Required wording on every report: "Co-occurrence score of public events; not a forecast of intent, and not proof of one connected campaign."
- It does not publish, post, message or alert anyone. It writes a report file; release of any output is a separate human decision.
- It does not treat statements (warnings, predictions, rhetoric) as events. They are context and enter no phase.
- It does not verify or attribute incidents automatically.

## What the shadow layers do

Shadow layers run beside the score. They report, flag and suggest. None of them changes config/params.json, the core score, the composite or the recorded index.

| Layer | Code | What it does |
|---|---|---|
| Approval guard | ops/workflow.py, ops/__main__.py | One review per candidate. Interactive, batch and direct approval refuse a second review of the same queue candidate, under another event key or the same one, and refuse the same candidate twice in one batch. |
| Enables-link schema | ops/enables_links.py, ops/reference/enables-links.json | Cross-theater "enables" links, applied to copies at run time. A link with a classifiable evidence URL is *detected*; whether the relationship is *established* is recorded field by field (temporal ordering, documented mechanism, causal direction, material effect, alternative explanations, independence). Association links (same actor, same target) are refused. One link is recorded (L33 to L35), rated partly established. |
| Tree-line rule | ops/theater_score.py, docs/tree-line-rule.md | `rung_up` is proposed only for a documented third-theater action (military deployment, sanctions escalation or infrastructure takeover) with a gated source, tied to two other theaters by established links. A bare three-theater chain is a detection signal (`chain_signal`) and a review flag only. |
| Theater and offset changes | ops/normalize.py, ops/theater_score.py | Independent theaters are counted on the geographic key, so a thematic event inside a theater already in the chain does not count twice (`collapsed_chains`). Offsets are never overridden: output keeps detected actions, gross pressure, mitigation and a `net_escalation_judgment` that is never automatic. `rung_up` is a shadow flag with `adjudication_required`; numeric rung size stays null. |
| Competing-hypotheses check | ops/competing_hypotheses.py | For each detected documented action, records four hypotheses (spread, parallel, common cause, duplicate reporting) with illustrative ratings where the run shows the evidence. It does not pick a leading hypothesis. |
| Action-type overlay | ops/action_types.py, ops/reference/action-type-overlay.json | Annotates records with a documented action type only from an opened source, with the evidence attached. No keyword tagging. 174 of 175 reference records carry no action type. |
| Duplicate handling | csw/items.py (link_duplicates), ops/semantic_dedupe.py | Duplicates and near-duplicates are never merged or dropped. Each item is scored on its own and cross-linked (`duplicate_links`, `item_roles`, `arc_drivers`, `context_items`). The originating action drives the arc; a response or confirmation (for example sanctions that confirm an attribution) is scored separately and linked; context items in a different geography or a time window more than 90 days away stay unscored. Semantic duplicate suggestions are never hard matches. |
| Shadow queries | ops/cross-domain-queries.json | Six cross-domain query classes and Western Hemisphere sources, held as shadow outlets. Not in ops/feeds.json and not in the composite. |
| Calibration layers | ops/reference/strategy-baseline/, ops/calibration_indicators.py, ops/calibration_track.py | Strategy documents (NSS 2025, NDS 2026, NMS 2018 description) as reference nodes; calibration indicators; a blinded historical shadow track whose dataset is **not built** (no cases invented). Reference only. |

## Where the human adjudication gate sits

Nothing reaches the score without a person, and nothing a shadow layer proposes moves the index without a person.

1. **Queue to record.** Collected and externally ingested candidates sit in the review queue. Ingestion strips any decision, review or "verified" field it is given. A candidate becomes a scored record only after an analyst records a queue decision with a reason (`python -m ops queue --decide`) and then promotes it with a review record (reviewer, review basis, event key and, for verified records, a verification basis). The evidence gate applies at promotion, and the approval guard allows one review per candidate.
2. **Shadow flag to index movement.** `rung_up`, `chain_signal`, offset judgments, competing hypotheses and duplicate suggestions are outputs for review. When a run proposes a rung finding or sees offsets, it sets `adjudication_required` with reasons. The index value is only echoed; changing it is an analyst decision made outside the code.
3. **Report to release.** Reports are files. Publishing, posting or alerting on any output is a separate human decision and is not implemented here.

## Decisions open for expert review

1. **Weights and thresholds.** All values in config/params.json are unfitted judgment calls; P6 and its gate have no real positive in the baseline.
2. **Phase and evidence-class assignments** in the reviewed records (docs/review-structure/, ops/reference/) are one analyst's calls.
3. **Theater taxonomy.** Whether d (nuclear) and e (reserves) should stay thematic, and whether counting independence on the geographic key is the right rule.
4. **Tree-line rule.** Whether the three documented action types are the right set, and what numeric rung size, if any, a confirmed finding should carry (currently null).
5. **Offsets versus escalation.** How to reach a net escalation judgment when escalatory actions and mitigation are both present. The code refuses to decide.
6. **Link evidence bar.** What makes an enables relationship established, and whether L33 to L35 (material effect not established, alternatives not assessed) should count.
7. **Competing-hypotheses ratings.** The illustrative ratings are not calibrated; how to score them and whether any hypothesis should be preferred.
8. **Duplicate handling.** Scoring both reports of the same event can count that event twice: in the synthetic example, no longer merging two same-event items moved the raw arc from 29.8 to 27.5, P2 from 65.8 to 67.3 and P3 from 16.7 to 0. Whether same-event duplicates should be down-weighted is open.
9. **Index confidence scale.** Whether the qualitative scale and its factors (information base, analytical rigour, complexity and volatility) are adequate. The last recorded run rates it Low.
10. **Calibration data.** How to build the blinded historical case set (case selection, sealed outcomes) without hindsight.
11. **Source coverage and the evidence-gate domain map.** Which domains count as which source class, and how to widen non-English coverage.
12. **External drafts.** examples/external-candidates-gpt.json holds four unverified external research drafts. None is approved.

## Layout

| Path | Contents |
|---|---|
| docs/phases.md | Phase definitions P1 to P6, decay and scoring rules with exact current values |
| docs/templates.md | The two template tracks and how they are scored |
| docs/workers.md | Worker layout, coordinator merge rules, guards (including the duplicate-handling rule), JSON output schemas |
| docs/actor-arcs.md | Per-actor arc logic: single-campaign stacking vs parallel unrelated incidents |
| docs/tree-line-rule.md | The rung rule, relationship evidence, theaters, offsets, competing hypotheses and action types |
| docs/index-confidence.md | Qualitative index confidence |
| docs/forecast-test-72h-post-mortem.md | Post-mortem of the 72-hour forecasting test (no predictive signal) |
| docs/review-structure/ | Phase 1 review records and scores, with analyst notes generalized |
| data/baseline-format.md, data/sample-baseline.json | Baseline schema and a counts-only sample |
| templates/ | Template files (AI-misuse warning template, pandemic tabletop template) |
| config/params.json | Every scoring parameter, in one file |
| csw/ | Dependency-free Python reference implementation |
| ops/ | Operations layer and shadow layers. See OPERATIONS.md |
| ops/reference/ | Reference record lists, enables links, action-type overlay, strategy baseline (text extracts and nodes; original PDFs not stored) |
| calibration/blinded-historical-shadow/ | Calibration track manifest and build rules (dataset not built) |
| examples/ | Synthetic items, dissent log, link ledger and registry that run end to end; the UK / FSB Centre 16 three-item fixture; external-draft fixtures |
| source-library/, warnings/ | Source registry, precursor notes and public-warning context |
| tests/ | Unit tests (213) |
| CONTRIBUTING.md | How to run it on your own public sources and propose changes |

## Quick start

Python 3.9+, standard library only.

~~~
python3 -m csw run --items examples/synthetic-items.json --asof 2030-03-31 \
  --registry examples/synthetic-registry.json \
  --dissent examples/synthetic-dissent.jsonl --links examples/synthetic-links.json
python3 -m ops.index_run
python3 -m unittest discover -s tests
~~~

The csw example data is synthetic: placeholder countries, sources and actors. Add --json for the full report.
The UK / FSB Centre 16 fixture (examples/uk-fsb-centre16-items-2026-12-16.json) uses real public sources; its event
days are placeholders because the source gives months only.

## Version

0.2.0-draft (2026-12-16), pre-expert-review snapshot. See CHANGELOG.md. Licensed under MIT.
