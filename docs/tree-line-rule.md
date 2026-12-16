# Tree-line rule in code (16 Dec 2026)

Red-team fix 1.

**Written spec.** Trees is a documented action in a third theater that turns contained pressure into spreading, for example a new military deployment, a sanctions escalation, or an infrastructure takeover that links two prior theaters. The index then moves up a rung even if offsets are present. The action needs at least one linked source URL classifiable as S1-S5.

**Code (ops/theater_score.py).** rung_up is set only by a documented third-theater action:

1. The event has a documented action type: `military-deployment`, `sanctions-escalation` or `infrastructure-takeover`, in its `action_type` field or tags.
2. The event passes the evidence gate itself (domain-classified S1-S5 URL).
3. It is tied to the spreading pattern by one of two routes:
   - **chain**: it is the third-theater (last) event of a gated enables chain across three distinct theaters;
   - **direct-links**: it is linked by evidence-backed enables or depends-on links to gated earlier events in two other distinct theaters. A linked event dated after the action does not count.
4. It is not denied or retracted.

**The bare chain.** Three linked events in three theaters with no documented action are a detection signal: `chain_signal` is true, the chain is listed with role "detection only", and a review flag is raised. rung_up stays false.

**How the chain still touches the index.** When a gated chain ends in a documented action, the chain is the evidence that ties that action to spreading. The action is reported in `rung_basis` with route "chain", the chain is marked "rung support", and rung_up is set. A chain alone raises the review flag in the index output but does not move the rung.

**Unchanged.** The numeric index is not changed, rung size stays null (`numeric_rung_size: None`), and the recorded index is not written. The blinded historical shadow run (calibration/blinded-historical-shadow/) runs alongside and never gates this rule; its dataset is not built.

## Pre-push fixes (16 Dec 2026)

These follow the red-team review sections 4, 6, 7, 8 and 10.

**Relationship evidence is separate from detection.** A link with a classifiable evidence URL is *detected*. Whether the relationship is *established* is judged from its `relationship_evidence` fields: temporal ordering, documented mechanism, causal direction, material effect and alternative explanations (`ops/enables_links.relationship_status`). Every run lists each link in `link_relationships` with `detected` and `relationship_status` side by side. rung_up needs a route whose links are all established. A documented action reached only through unestablished links appears in `detected_actions` with a review flag, and rung_up stays false. A bare `status` label on a link is not trusted; the status is recomputed from the evidence.

The one documented link, L33 -> L35, is kept. From the evidence already recorded for it: temporal ordering, mechanism (the EU's stated response, as reported) and causal direction are established; material effect is not established; alternative explanations were not assessed. Its status is *partly established*.

**Geography versus thematic theaters.** a, b, c and f are geographic (b also actor-based, c also economic); d (nuclear) and e (reserves) are thematic. Normalization adds run-time overlays `theater_kind`, `geographic_theater` and `thematic_attributes` to copies. Independent theaters are counted on the geographic key, so a thematic event located in a theater already in the chain does not count as another theater; such chains are listed in `collapsed_chains`. A thematic event with no readable geography still counts but raises a review flag. Stored records are not retagged.

**Offsets are not overridden.** The output keeps the detected escalatory action (`escalatory_action_detected`, `detected_actions`), gross pressure (descriptive counts), offsets as `mitigation`, and `net_escalation_judgment` separately. `offsets_ignored` and `offsets_overridden` are always false. rung_up is a shadow flag (`rung_up_role`) and `adjudication_required` is set whenever it is true, with offsets named as a reason when present. The net judgment is never automatic. This departs on purpose from the written spec's "even if offsets are present", following the red-team review.

**Competing hypotheses.** `ops/competing_hypotheses.py` records, for each detected documented action, the review's four hypotheses (spread, parallel, common cause, duplicate) with the review's illustrative ratings applied only to evidence rows the run actually shows, and lists the gaps. It never picks a leading hypothesis and never changes the index, the composite or rung_up. With no detected action it reports that there is no proposed trees classification.

**Action types.** `ops/reference/action-type-overlay.json` annotates records only where the record text or an already opened source documents the action. One annotation: L35, sanctions-escalation, from the Al Jazeera page already recorded for the L33 -> L35 link. It cannot raise the rung (one prior theater). All other records stay untagged; the run reports how many.

**Confidence.** Links and any proposed rung finding get their own High / Moderate / Low / Insufficient ratings (see docs/index-confidence.md). Not numeric; not the frozen alert axis.
