# Changelog

## 0.2.0-draft (2026-12-16) - pre-expert-review snapshot

Public update that brings the repository level with the local prototype before outside expert review. Scoring parameters (config/params.json) unchanged.

- Publishes the shadow layers added since 0.1.7: approval guard (one review per candidate on interactive, batch and direct approval), enables-link relationship-evidence schema, competing-hypotheses check, geographic versus thematic theaters, offsets kept separate from detected actions, documented action-type overlay, qualitative index confidence, semantic duplicate screening, the blinded historical calibration track (dataset not built), widened shadow cross-domain queries and the duplicate-handling rule. Entries 0.1.8 to 0.1.11 below give the detail.
- Strategy-baseline nodes now map the NSS Western Hemisphere priority (nss-r1) to theater f, with nds-loe1 and nds-t1, as a reference annotation only.
- Adds examples/uk-fsb-centre16-items-2026-12-16.json, a three-item fixture for the duplicate-handling tests. The source release gives the attack month (June 2026) and the Poland operation month (December 2025) without a day; the day values in the fixture are placeholders.
- Test suite: 213 tests.
- README rewritten for expert review: what the index measures, what the shadow layers do, where the human adjudication gate sits, and the decisions open for review. Earlier warnings kept.
- Not published: the runtime SQLite database, the live candidate queue, runtime index runs and reports, original strategy PDFs and the third-party NMS page.
- Approver: requested by the project owner, 16 Dec 2026.

## 0.1.11-draft (2026-12-16)

Duplicate-handling rule.
- G1 de-duplication (csw/items.py dedupe) no longer merges items that share an event_key; it returns every item unchanged and merges is always []. New link_duplicates() cross-links duplicates (same event_key), near-duplicates (same named actor and country, event dates within 3 days, shared tag) and action/response pairs (response-to, confirms) without changing any score.
- Roles: originating-action (listed in arc_drivers), response, confirmation, duplicate-report, context. A response or confirmation can never be the originating action. Context and watch items stay unscored and are listed in context_items with the reason (different geography, different time window over 90 days).
- csw/coordinator.py report adds duplicate_links, item_roles, arc_drivers, context_items. ops/semantic_dedupe.py semantic suggestions now carry keep_separate, originating_action and response_item when the pair is an action and its response; the suggestion itself is unchanged.
- UK/FSB Centre 16 rerun (2026-12-16): scores identical to the supplied score file (arc 8.6 BASELINE UNRESOLVED, P2 11.0, P5 37.4); sanctions linked response-to the June energy attack; Poland stays context.
- Synthetic example changes because SYN21/SYN22 are no longer merged: arc_adj 29.8 to 27.5, P2 65.8 to 67.3, P3 16.7 to 0.0, evidence confidence 95.0 to 94.1.
- Tests: tests/test_duplicate_links.py added (16 tests); test_basic dedup test rewritten. Fixture examples/uk-fsb-centre16-items-2026-12-16.json.
- Approver: requested by the project owner, 16 Dec 2026.

## 0.1.10-draft (2026-12-16)

Pre-push fixes from the red-team review.

- One review per candidate (ops/workflow.py, ops/__main__.py _approve): batch promotion and direct approval now refuse a second review of a queue candidate under any event key, including the same one, and refuse the same candidate twice in one batch. The interactive guard is unchanged. Tests cover interactive, batch and direct paths. tests/test_ops_soft_workflow.py updated: a directly approved candidate can no longer be promoted again.
- Enables-link relationship evidence (ops/enables_links.py, ops/reference/enables-links.json, ops/theater_score.py): each link can record temporal ordering, documented mechanism, causal direction, material effect, alternative explanations and independence separately from its URL. Detection and relationship status are reported side by side (link_relationships). rung_up needs a route whose links are all established; a URL alone or a bare status label never establishes one. L33 -> L35 kept, filled only from evidence already recorded: ordering, mechanism and direction established; material effect not established; alternatives not assessed; status partly established.
- Competing hypotheses (ops/competing_hypotheses.py): shadow ACH record over spread, parallel, common cause and duplicate reporting for each detected documented action, using the review's illustrative ratings only where the run shows the evidence. No leading hypothesis is chosen. Never changes the index, the composite or rung_up. Current run: no proposed trees classification.
- Geography vs thematic theaters (ops/normalize.py, ops/theater_score.py): d and e are thematic. Run-time overlays theater_kind, geographic_theater, thematic_attributes on copies; independent theaters counted on the geographic key, so a thematic event in a geography already in the chain is not a separate theater (collapsed_chains). Stored records not retagged.
- Offsets (ops/theater_score.py): never overridden. Output separates escalatory_action_detected / detected_actions, gross_pressure (counts), mitigation, and net_escalation_judgment (never automatic). offsets_ignored is always false; rung_up is a shadow flag with adjudication_required. Tests that expected offsets_ignored true updated. Numeric rung size still null.
- Action types (ops/action_types.py, ops/reference/action-type-overlay.json): scoring-time overlay with evidence. One annotation, L35 sanctions-escalation, from the already opened Al Jazeera page. LIVE06 considered and left for a reviewer. 174 of 175 reference records have no action type. No keyword tagging.
- Confidence (ops/index_confidence.py, docs/index-confidence.md): qualitative ratings added for each enables link and for a proposed rung finding (capped by weakest link and by unresolved offsets). L33 -> L35 rated Moderate. Not numeric; not the frozen alert axis.
- Duplicate screening (ops/semantic_dedupe.py): no record or queue item has a consequences field, so that dimension is not added. Added queue_hints and queue_semantic_suggestions (actor and place suggestions from queue text only; country-level actor matches excluded; nothing written or merged). Current queue: 0 suggestions.
- Calibration: blinded historical dataset left not built; no cases invented.
- Package hygiene: removed a local filesystem path from ops/index_confidence.py and docs/index-confidence.md. docs/tree-line-rule.md updated.
- Scoring run (python3 -m ops.index_run --write): index 63, rung_up false, index confidence Low (unchanged).
- Tests: added tests/test_pre_push_fixes.py. 197 tests pass.
- Approver: requested by the project owner, 16 Dec 2026.

## 0.1.9-draft (2026-12-16)

Four remaining open items.

- Index confidence (ops/index_confidence.py, ops/index_run.py, docs/index-confidence.md): qualitative High / Moderate / Low / Insufficient on the PHIA factors (information base, analytical rigour, complexity and volatility), overall = lowest factor, plus a separate rating for any rung-up finding. Stored as index_confidence beside the score in each run; never inside the index, the composite or the frozen alert axis. python3 -m ops.index_run [--write] populates it per run; --write saves to runtime/index-runs/.
- Enables links (ops/reference/enables-links.json, ops/enables_links.py): one documented link, L33 -> L35 (IRGC Shahid Kaveh sabotage in France forced the 14 Dec EU sanctions), evidence https://www.aljazeera.com/news/2026/12/14/eu-imposes-new-sanctions-on-iran-citing-supermarket-hacks (opened 16 Dec), corroborated by The Record. Applied as an overlay at run time; queue, sqlite and reference lists unchanged. Theater assignment (L33 a, L35 b) is an analyst judgment recorded in the file. Rejected pairs and reasons are listed. The link does not form a chain or move the rung.
- Shadow queries (ops/cross-domain-queries.json): six class queries widened (old text kept as query_before_2026_12_16); 22 new shadow outlets, at least 4 per class. All shadow, not in ops/feeds.json, the composite or the frozen test.
- Western Hemisphere (ops/cross-domain-queries.json western_hemisphere_sources): 9 Latin America and Caribbean security and political sources added as shadow; both WH Latin America queries widened with political-event terms.
- Tests: added tests/test_remaining_items.py. 171 tests pass.
- Approver: requested by the project owner, 16 Dec 2026.

## 0.1.8-draft (2026-12-16)

Red-team review fixes.

- Tree-line rule (ops/theater_score.py, docs/tree-line-rule.md): rung_up now needs a documented third-theater action: an event with action_type or tag military-deployment, sanctions-escalation or infrastructure-takeover, a domain-classified S1-S5 source, not denied, and tied to spreading either as the third-theater end of a gated three-theater enables chain or by evidence-backed links from gated earlier events in two other theaters. A bare three-theater chain is a detection signal only (chain_signal, role "detection only", review flag). Numeric index unchanged, rung size null, offsets recorded, recorded index not written.
- Evidence gate (ops/evidence_gate.py): removed the fallback that let a record's own source_class make its own URL classifiable. Eligibility comes from DOMAIN_CLASSES only. Gate results now carry claim_verification (checked false unless a reviewer's claim_check block is present), gate_scope, claimed_source_class and label_mismatch_urls. The gate does not verify claim truth. Domains added as obvious omissions: committees.parliament.uk (S1), defense.gov (S1), jcs.mil (S1), challengergray.com (S3). Effect on reference lists: baseline-85 eligible 19 -> 13, live-90 eligible 87 -> 14, queue unchanged at 42.
- Duplicate screening (ops/semantic_dedupe.py, ops/__main__.py duplicate_matches): added semantic possible-duplicate suggestions on actor, target, place, date and type. URL possible-duplicate and title/id hard-duplicate rules unchanged; semantic matches are never hard. The UK FSB Centre 16 external draft now gets suggestions against LIVE06 and LIVE07.
- Calibration track (ops/calibration_track.py, calibration/blinded-historical-shadow/): parallel blinded historical shadow run, calibration only. It does not gate the chain or the rung rule and does not change scores, the composite or the recorded index. Dataset marked not built; no cases invented.
- Tests: added tests/test_red_team_fixes.py; updated fixtures that relied on the own-label fallback or on a bare chain forcing the rung. 156 tests pass.
- Scoring parameters unchanged. Frozen 72-hour test files unchanged. Live queue and sqlite unchanged.
- Approver: requested by the project owner, 16 Dec 2026.

## 0.1.7-draft (2026-12-16)

Public update: operations layer, tests, calibration layer, review records and test post-mortem. No scoring change.

- Publishes the operations layer under ops/: schema cross-references with enables links, scorer and theater scoring, evidence gate, one-review-per-candidate guard, CEO-departure calibration node, six shadow cross-domain queries with normalization, Western Hemisphere theater (f) with subregions, and external JSON ingestion. OPERATIONS.md describes it.
- Publishes the test suite (135 tests). tests/fixtures/queue-western-hemisphere.json holds the five queue records the subregion test needs, so the live queue is not published.
- Adds the calibration layer in ops/reference/strategy-baseline/: text extracts of the 2025 NSS, the 2026 NDS (OCR for image-only pages) and the 2018 NMS description, beside the reference nodes. Original PDFs are not stored in the repository; the nodes give their source URLs and SHA-256 digests.
- Adds docs/forecast-test-72h-post-mortem.md. The frozen 72-hour test found no predictive signal.
- Adds examples/external-candidates-gpt.json: four unverified external research drafts with provenance, collected while RSS was unavailable. Not approved.
- Adds docs/review-structure/: Phase 1 queue decision, review records and scores, with analyst notes generalized to the review pattern.
- The external-ingest payload-marker guard stores marker digests instead of marker text; CSW_BLOCKED_MARKERS adds local markers.
- README adds four warnings: one analyst's judgment calls, the evidence gate checks source shape not truth, the composite is a severity dial not a forecast, and the 72-hour test found no predictive signal.
- Not published: the runtime SQLite database, the live candidate queue and runtime reports beyond the Phase 1 copies above.
- Scoring parameters unchanged (params SHA-256 5e640e2e...eb760c).
- Approver: requested by the project owner, 16 Dec 2026.

## 0.1.6-draft (2026-12-16)

External JSON candidate ingestion (side door). Review queue only.

- Added ops/external_ingest.py and the commands ingest-external (with --dry-run) and external-queue.
- External candidates enter the candidate queue marked collection_source external, with a provenance block: source URL, collector, collection method, collected_at, ingested_at, batch id, input SHA-256, original id, publication date and event date kept separately, the collector's claimed class and status, label, theater, country, warnings, guards fired, and the duplicate screen at ingest.
- Ingestion never writes a queue decision, a review or a feed-health row. A claimed verified status, a decision, a promotion flag, reviewer, review basis, event key, verification basis or duplicate override is stripped and logged as a guard. A collector's source-class label is kept as a claim only; the queued class is the evidence gate's domain class or unknown.
- Records with quarantined text or blocked payload markers are rejected and their text is not stored.
- Promotion still needs a queue approve decision, ops.workflow.promote and approve. For external candidates promote() re-copies provenance from the queue record and applies the evidence gate at promotion.
- Reports add an external_collection section, apart from native RSS feed health. It never counts toward fresh_success.
- Scoring parameters unchanged (params SHA-256 5e640e2e...eb760c). Precursor logic and the accumulation warning unchanged.
- Approver: requested by the project owner, 16 Dec 2026.


## 0.1.5-draft (2026-12-15)

P6a accumulation warning. Review only.

- When one precursor type appears on 5 or more items inside the 10-day window, the engine sets an accumulation warning for review.
- The warning does not change P6a points, P6a detection, the arc, the band, or escalation.


## 0.1.4-draft (2026-12-15)

P6a safeguards after the independent v0.1.3 test. Checklist point values are unchanged.

- Evidence older than 10 days before the as-of date no longer counts, except the earlier-waves precursor.
- Denied records no longer count.
- Context and other non-incident records no longer count.
- Detection now also requires at least two distinct records, and at least one verified record.
- Precursor points are still not added to the arc.


## 0.1.3-draft (2026-12-15)

P6a checklist wired into the engine as a separate score.

- Added csw/precursor.py. Eight precursors, 13 points total. Abnormal money or market flows is 1 point, down from 3.
- P6a is detected when the checklist totals 6 or more and at least two different precursors are present.
- The engine now reports the P6a score, the phase item counts, and the arc ceiling without P6.
- Precursor points are not added to the arc. Phase counts do not treat P6a as P6. Without P6, the arc ceiling stays 70, below the escalation threshold of 75. The gate still requires P5 and P6 each at least 50.
- Approver: wiring requested on 15 Dec 2026. The frozen test, live composite, and alert axis were not changed.


Scored changes (weights, half-lives, k, thresholds, lambda, dissent caps, attribution weights, confidence formulas, tag vocabulary, template contents, new templates or classes) bump the MINOR version and need an entry with old value, new value, reason and approver, plus a full replay of the stored baseline before and after. Wording-only changes bump PATCH. Pipeline or band-meaning changes bump MAJOR.

## 0.1.2-draft (2026-12-15)

Scoring changes requested for the draft.

- Dissent entries can carry a type and a weight. A denial with no type is scored as SEP. The two CENTCOM denials are now SEP with weight 1.0. Dissent on a phase's items pulls that phase score down, including phase 6: S_after = S * (1 - lambda * D_phase). The adjusted arc is then multiplied by M as before.
- The link ledger's URL ties now feed corroboration. An item corroborated by at least two different URL domains raises evidence confidence toward 100. It does not change the arc. LK1/LK2/LK3 link evidence is unchanged.
- Source class now drives the independence multiplier. Same-desk sources count once. Class weights: S1 1.0, S2 0.8, S3 0.7, S4 0.3, S5 0.15, unknown 0.3.
- The actor registry field "entity" is accepted where the scorer expected "actor".
- Dissent and ledger rows dated after the as-of date are ignored.
- Approver: implementation requested on 15 Dec 2026.

## 0.1.1-draft (2026-12-15)

Wording and context metadata only. No scoring value changed.

- Added two public warnings as context on the AI-misuse warning template: the 10 Dec 2026 Fortune interview warning of a possible cyber disruption of water, food, or the grid within 60 days, and the 11 Dec 2026 Axios report of a Senate briefing on AI-enabled cyberattacks against banks and technology companies.
- Old value: template sources listed only the Bill Gates statements from 29 Nov to 11 Dec 2026.
- New value: those sources plus the two warnings above, marked context only and never used in scoring.
- Reason: the warnings were public and high-profile and had not been recorded on the template.
- Approver: local fix under the instruction to make fixes automatically. Not pushed to the public repository.
- Added data/public-warnings-context.md, a context list shown beside the template and never folded into a score.


## 0.1.0-draft (2026-12-14)

Status: draft, not released, unvalidated.

- Initial scaffold: six-phase model (P1 to P6) with decaying multipliers and saturation, parameters in config/params.json.
- Worker layout: six phase workers, four actor-class workers, a skeptic with logged and weighted dissent, two isolated template tracks, a deterministic coordinator.
- Double-count guards G1 to G6 and claimed-versus-verified weighting.
- Templates: AI-misuse warning template and pandemic tabletop template, each with independent input confidence.
- Counts-only sample baseline and baseline format.
- Dependency-free reference implementation and synthetic example data.
- New values introduced in this version, all judgment calls: skeptic lambda 0.5, dissent caps 1.0 / 0.75 / 0.5, verdict threshold 0.5, attribution weights 1.0 / 0.6 / 0.3 / 0, evidence-confidence weights 0.4 / 0.3 / 0.3, template-confidence weights 0.5 / 0.3 / 0.2.
