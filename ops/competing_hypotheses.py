"""Competing hypotheses for a proposed trees / rung-up classification (16 Dec 2026).

Shadow record only. It never changes the index, the composite, rung_up or the
recorded index. Following the red-team review (section 7, analysis of competing
hypotheses), each proposed trees classification is compared against four
hypotheses:

  H1 spread       genuine spreading escalation across theaters
  H2 parallel     independent parallel actions
  H3 common cause a common external cause drives both
  H4 duplicate    duplicate reporting of one original event

Evidence rows and their consistency ratings are the review's illustrative table
(+2 strong support ... -2 strong contradiction). They are not probabilities or
validated scores. A row is rated only when the run's recorded evidence shows it;
otherwise it is listed as a gap (disconfirming evidence not yet sought). The
leading hypothesis is never chosen automatically; an analyst adjudicates.

A "proposed trees classification" is any detected documented third-theater action
(score["detected_actions"]), whether or not its relationships are established.
"""
from ops.evidence_gate import gate
from ops.semantic_dedupe import compare, features, match_basis

HYPOTHESES = {
    "H1": "genuine spreading escalation",
    "H2": "independent parallel actions",
    "H3": "common external cause",
    "H4": "duplicate reporting of one event",
}

# Illustrative ratings from the review, in H1..H4 order.
EVIDENCE_ROWS = {
    "documented_mechanism": (2, -2, -1, -2),
    "expected_sequence": (1, 0, 0, 0),
    "independent_corroboration": (1, 1, 1, -2),
    "common_outside_cause": (-1, 0, 2, 0),
    "one_original_event": (-2, -1, -1, 2),
    "material_consequences": (2, -1, 0, -1),
}


def _all(links, field, value="established"):
    return bool(links) and all((l.get("relationship_fields") or {}).get(field) == value for l in links)


def _primary(event):
    for key in ("source", "url"):
        v = event.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return None


def _domains(events):
    out = set()
    for e in events:
        for c in gate(e)["classified_sources"]:
            host = c["url"].split("/")[2] if "//" in c["url"] else c["url"]
            out.add(host.lower().removeprefix("www."))
    return out


def _evidence(action, by_id):
    links = action.get("links") or []
    involved = [by_id[i] for i in [action.get("id")] + list(action.get("prior_ids") or []) if i in by_id]
    present, gaps = {}, []

    if _all(links, "documented_mechanism"):
        present["documented_mechanism"] = "every supporting link records an established mechanism"
    else:
        gaps.append("documented_mechanism: not established on every link")

    if _all(links, "temporal_ordering"):
        present["expected_sequence"] = "every supporting link records established temporal ordering"
    else:
        gaps.append("expected_sequence: temporal ordering not established on every link")

    domains = _domains(involved)
    primaries = [_primary(e) for e in involved if _primary(e)]
    if len(domains) >= 2 and len(set(primaries)) == len(primaries):
        present["independent_corroboration"] = "classified sources from " + str(len(domains)) + " domains and no shared primary URL"
    else:
        gaps.append("independent_corroboration: fewer than two classified domains, or events share a primary URL")

    if any((l.get("relationship_fields") or {}).get("alternative_explanations") == "assessed: common cause documented" for l in links):
        present["common_outside_cause"] = "a link records a documented common cause"
    elif links and all((l.get("relationship_fields") or {}).get("alternative_explanations", "not assessed") != "not assessed" for l in links):
        gaps.append("common_outside_cause: alternatives assessed, no common cause documented")
    else:
        gaps.append("common_outside_cause: alternatives not assessed (disconfirming evidence not sought)")

    shared = len(set(primaries)) < len(primaries)
    semantic = []
    for i, left in enumerate(involved):
        for right in involved[i + 1:]:
            fl, fr = features(left), features(right)
            if match_basis(compare(fl, fr), fl, fr):
                semantic.append([left.get("id"), right.get("id")])
    if shared or semantic:
        present["one_original_event"] = "shared primary URL" if shared else "semantic possible duplicate: " + str(semantic)
    else:
        gaps.append("one_original_event: no shared primary URL or semantic duplicate among the involved records")

    if _all(links, "material_effect"):
        present["material_consequences"] = "every supporting link records an established material effect"
    else:
        gaps.append("material_consequences: not established on every link")
    return present, gaps


def assess_action(action, by_id):
    present, gaps = _evidence(action, by_id)
    matrix = {row: dict(zip(HYPOTHESES, EVIDENCE_ROWS[row])) for row in present}
    totals = {h: {"inconsistent_rows": sum(1 for r in matrix.values() if r[h] < 0),
                  "support_rows": sum(1 for r in matrix.values() if r[h] > 0)} for h in HYPOTHESES}
    return {
        "action_id": action.get("id"),
        "relationships_established": action.get("relationships_established"),
        "evidence_present": present,
        "matrix": matrix,
        "per_hypothesis": totals,
        "gaps": gaps,
        "leading_hypothesis": None,
        "adjudication_required": True,
        "note": "illustrative consistency ratings only; ACH weighs inconsistency, so the hypothesis with the fewest inconsistent rows is the one hardest to reject, not a finding",
    }


def assess_trees(score, events):
    """Return the competing-hypotheses shadow record for a scoring run."""
    actions = score.get("detected_actions") or []
    base = {
        "hypotheses": dict(HYPOTHESES),
        "role": "shadow record; never changes the index, the composite, rung_up or the recorded index",
        "changes_index": False,
        "changes_composite": False,
    }
    if not actions:
        return dict(base, proposed_trees_classification=False,
                    status="no proposed trees classification in this run", assessments=[])
    by_id = {}
    for e in events:
        for key in ("id", "candidate_id"):
            if isinstance(e.get(key), str):
                by_id.setdefault(e[key], e)
    return dict(base, proposed_trees_classification=True,
                status="proposed trees classification present; competing hypotheses recorded; analyst adjudication required",
                assessments=[assess_action(a, by_id) for a in actions])
