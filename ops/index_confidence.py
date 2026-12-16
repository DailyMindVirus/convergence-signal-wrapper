"""Index confidence: a qualitative rating kept apart from the index score (16 Dec 2026).

Scale (the PHIA Analytical Confidence Rating, as summarized in the project's
research notes on intelligence analytic methods, plus Insufficient from the
red-team review): High, Moderate, Low, Insufficient. No numeric confidence.

It is never added to, multiplied with, or stored inside the index value or the
composite, and it is not the frozen alert confidence axis. It rates how much the
run's judgment can be trusted, on the three PHIA factors:

  information_base        quality of the gated evidence behind the run
  analytical_rigour       whether claims and links were actually checked
  complexity_volatility   contested claims, blocked chains, review flags, offsets

Overall confidence is the lowest of the three (weakest link). A rung-up finding gets
its own rating from the sources of the documented action behind it.

16 Dec 2026 (pre-push fixes): the same qualitative scale is also applied, separately,
to each enables link (link_confidence, from its relationship fields and evidence
class) and to a proposed rung finding, which is capped by the confidence of its
supporting links and by unresolved offsets. None of these ratings are numeric and
none feed the index, the composite or the frozen alert confidence axis.
"""
from ops.evidence_gate import gate

SCALE = ("High", "Moderate", "Low", "Insufficient")
_RANK = {name: i for i, name in enumerate(SCALE)}
STRONG_CLASSES = ("S1", "S2", "S3")


def lowest(*ratings):
    return max(ratings, key=lambda r: _RANK[r])


def _best_class(checked):
    classes = sorted(c["source_class"] for c in checked["classified_sources"])
    return classes[0] if classes else None


def _contested(event):
    status = str(event.get("status") or "").lower()
    tags = event.get("tags") or []
    claimed = str(event.get("claimed_vs_verified") or "").lower()
    return status in ("denied", "retracted", "claimed") or "claim-denied" in tags or claimed.startswith("claim")


def information_base(events):
    gated = [(e, gate(e)) for e in events]
    gated = [(e, g) for e, g in gated if g["allowed"]]
    strong = [e for e, g in gated if _best_class(g) in STRONG_CLASSES]
    multi = [e for e, g in gated if len({c["url"] for c in g["classified_sources"]}) >= 2]
    if not gated:
        rating = "Insufficient"
    elif len(strong) >= 5 and len(multi) >= 2:
        rating = "High"
    elif len(strong) >= 3:
        rating = "Moderate"
    else:
        rating = "Low"
    return rating, {"events": len(events), "gated": len(gated), "strong_s1_s3": len(strong), "two_or_more_classified_sources": len(multi)}


def analytical_rigour(events, score):
    gated = [e for e in events if gate(e)["allowed"]]
    checked = [e for e in gated if gate(e)["claim_verification"]["checked"]]
    links = [r for e in events for r in (e.get("cross_references") or []) if isinstance(r, dict) and r.get("link_type") == "enables"]
    sourced_links = [r for r in links if r.get("source")]
    if not gated:
        rating = "Insufficient"
    elif checked and len(checked) * 2 >= len(gated):
        rating = "High"
    elif checked:
        rating = "Moderate"
    else:
        rating = "Low"
    if score.get("rung_up") and rating == "High" and not sourced_links:
        rating = "Moderate"
    return rating, {"gated": len(gated), "claim_checks_recorded": len(checked), "enables_links": len(links), "enables_links_with_own_evidence": len(sourced_links),
                    "note": "the evidence gate checks source shape, not claim truth; only reviewer claim_check blocks count as checks"}


def complexity_volatility(events, score):
    gated = [e for e in events if gate(e)["allowed"]]
    contested = [e.get("id") for e in gated if _contested(e)]
    issues = []
    if contested:
        issues.append("contested or claim-only records: " + str(len(contested)))
    if score.get("blocked_chains"):
        issues.append("blocked chains: " + str(len(score["blocked_chains"])))
    if score.get("review_flags"):
        issues.append("review flags: " + str(len(score["review_flags"])))
    if score.get("offsets_present"):
        issues.append("offsets present")
    heavy = gated and len(contested) * 4 >= len(gated)
    if not gated:
        rating = "Insufficient"
    elif heavy or len(issues) >= 3:
        rating = "Low"
    elif issues:
        rating = "Moderate"
    else:
        rating = "High"
    return rating, {"issues": issues, "contested_ids": contested[:20]}


def link_confidence(link):
    """Qualitative confidence in one link's relationship (not in the events it joins).

    High: every relationship field established, alternatives assessed with none
      credible, and evidence of class S1-S2 or two or more classified URLs.
    Moderate: temporal ordering, mechanism and causal direction established; material
      effect or alternatives still open.
    Low: temporal ordering or causal direction established, little else.
    Insufficient: no relationship evidence beyond a URL.
    """
    f = link.get("relationship_fields") or {}
    core = ("temporal_ordering", "documented_mechanism", "causal_direction")
    urls = link.get("evidence_urls") or ([link["evidence_url"]] if link.get("evidence_url") else [])
    classes = sorted({c for c in (link.get("evidence_classes") or []) if c})
    strong = (classes and classes[0] in ("S1", "S2")) or len(set(urls)) >= 2
    if all(f.get(k) == "established" for k in core + ("material_effect",)) and             f.get("alternative_explanations") == "assessed: no credible alternative":
        rating = "High" if strong else "Moderate"
    elif all(f.get(k) == "established" for k in core):
        rating = "Moderate"
    elif f.get("temporal_ordering") == "established" or f.get("causal_direction") == "established":
        rating = "Low"
    else:
        rating = "Insufficient"
    open_fields = [k for k, v in f.items() if v not in ("established", "assessed: no credible alternative")]
    return {"from": link.get("from"), "to": link.get("to"), "link_id": link.get("link_id"),
            "relationship_status": link.get("relationship_status"), "confidence": rating,
            "open_fields": open_fields, "numeric": False}


def links_confidence(score):
    return [link_confidence(l) for l in score.get("link_relationships") or [] if l.get("link_type") == "enables"]


def rung_confidence(score):
    if not score.get("rung_up"):
        return None
    out = []
    for action in score.get("rung_basis") or []:
        classes = sorted({c["source_class"] for c in action.get("classified_sources", [])})
        urls = {c["url"] for c in action.get("classified_sources", [])}
        if not classes:
            rating = "Insufficient"
        elif classes[0] in ("S1", "S2") or (classes[0] == "S3" and len(urls) >= 2):
            rating = "Moderate" if len(action.get("routes", [])) < 2 else "High"
        elif classes[0] == "S3":
            rating = "Low"
        else:
            rating = "Low"
        source_rating = rating
        link_ratings = [link_confidence(l)["confidence"] for l in action.get("links") or []]
        if link_ratings:
            rating = lowest(rating, *link_ratings)
        caps = []
        if score.get("offsets_present"):
            if _RANK[rating] < _RANK["Low"]:
                rating = "Low"
            caps.append("unresolved offsets or mitigation cap the finding at Low until adjudicated")
        out.append({"id": action.get("id"), "confidence": rating, "source_confidence": source_rating,
                    "link_confidence": link_ratings, "caps": caps,
                    "source_classes": classes, "routes": action.get("routes"), "numeric": False})
    return out


def assess(events, score):
    """Rate confidence for a scoring run. events should be the normalized run events."""
    ib, ib_d = information_base(events)
    ar, ar_d = analytical_rigour(events, score)
    cv, cv_d = complexity_volatility(events, score)
    return {
        "scale": list(SCALE),
        "confidence": lowest(ib, ar, cv),
        "factors": {
            "information_base": {"rating": ib, **ib_d},
            "analytical_rigour": {"rating": ar, **ar_d},
            "complexity_volatility": {"rating": cv, **cv_d},
        },
        "rung_finding": rung_confidence(score),
        "rung_finding_status": "proposed rung finding rated" if score.get("rung_up") else "no proposed rung finding in this run",
        "enables_links": links_confidence(score),
        "applies_to": "prototype index judgment for this run",
        "kept_separate_from": ["index score", "composite", "frozen alert confidence axis"],
        "numeric": False,
    }
