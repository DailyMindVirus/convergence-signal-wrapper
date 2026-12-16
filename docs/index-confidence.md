# Index confidence (16 Dec 2026)

Local prototype note. Scale: High, Moderate, Low, Insufficient. Not numeric.

Source: the project research notes on intelligence analytic methods ("Attach confidence separately from level"; PHIA Analytical Confidence Rating judged on Information Base, Analytical Rigour, Complexity & Volatility; ICD 203 keeps likelihood and confidence apart). Insufficient comes from the red-team review.

Rules (ops/index_confidence.py):
- Information base: Insufficient if no gated events; High if at least 5 gated events with an S1-S3 source and at least 2 events with two or more classified sources; Moderate if at least 3 with S1-S3; else Low.
- Analytical rigour: Insufficient if no gated events; High if reviewer claim checks cover at least half the gated events; Moderate if any; else Low. The evidence gate's source check does not count as a claim check.
- Complexity and volatility: Low if contested or claim-only records are at least a quarter of gated events, or three or more issues (contested records, blocked chains, review flags, offsets); Moderate if any issue; else High.
- Overall = lowest of the three. A rung-up finding gets its own rating from its action's sources and routes.

Separation: stored as index_confidence beside the score in each run (ops/index_run.py), never inside the score, the composite, or the frozen alert confidence axis. Runs saved with --write go to runtime/index-runs/.

Known sensitivity: the contested-share threshold is a quarter of gated events, so a small change in gated count can move complexity between Moderate and Low.

## Links and rung findings (16 Dec 2026, pre-push fixes)

The same four-level scale is applied separately, never numerically:

- Enables links (index_confidence.enables_links): High only when temporal ordering, mechanism, causal direction and material effect are all established, alternatives were assessed with none credible, and the evidence is S1-S2 or two or more classified URLs. Moderate when ordering, mechanism and direction are established but material effect or alternatives are still open. Low when only ordering or direction is established. Insufficient when the link has nothing beyond a URL.
- Rung finding (index_confidence.rung_finding): the action's source rating, lowered to the weakest supporting link, and capped at Low while offsets or mitigation are unresolved. When no rung-up is proposed, rung_finding is null and rung_finding_status says so.

These ratings sit beside the score in each run. They do not feed the index, the composite or the frozen alert confidence axis.
