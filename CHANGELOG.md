# Changelog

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
