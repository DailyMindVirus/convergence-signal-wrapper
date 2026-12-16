"""Theater-state walk over event cross-references.

Prototype only. Does not write the live composite, the frozen test,
or the recorded global escalation index.

A rung has no fixed point value in the shutdown-watch record, so a forced
rung is reported as rung_up and rungs_up. The numeric index is left as given.

Tree-line rule (aligned with the written spec on 16 Dec 2026, red-team fix 1)
---------------------------------------------------------------------------
Trees is a documented action in a third theater that turns contained pressure
into spreading. The rung goes up only on a DOCUMENTED THIRD-THEATER ACTION:

  1. The event carries a documented action type (DOCUMENTED_ACTION_TYPES), set in
     its action_type field or as a tag. Examples from the spec: a new military
     deployment, a sanctions escalation, an infrastructure takeover.
  2. The event passes the evidence gate itself: at least one linked source URL
     the domain registry classifies as S1-S5.
  3. It is tied to the spreading pattern by one of two routes:
       a. "chain": it is the third-theater event (the last link) of a gated
          enables chain across three distinct theaters; or
       b. "direct-links": it is linked, through evidence-backed enables or
          depends-on links, to gated earlier events in two other distinct
          theaters (the "two prior theaters" it joins).
     A linked event dated after the action does not count as prior.
  4. It is not marked denied or retracted.

A bare enables chain of three events in three theaters is a DETECTION SIGNAL.
It is reported (spreading_chains, chain_signal, review_flags) but does not by
itself set rung_up. The chain still touches the index through route 3a: when
the chain's third-theater event is a documented action, the chain is the
pattern that ties that action to spreading and is recorded as rung support.

Pre-push fixes (16 Dec 2026):
  * Relationship evidence. Every link in a route is reported with detection (the
    link passed the evidence gate) apart from its relationship status
    (ops/enables_links.relationship_status). rung_up needs a route whose links are
    all "established"; a classifiable URL alone never establishes a relationship.
  * Independent theaters. d (nuclear) and e (reserves) are thematic. A thematic
    event located in a geographic theater counts under that geography, so one event
    with a location and a thematic attribute is never two theaters.
  * Offsets. Offsets are recorded as mitigation and never overridden. The detected
    action (detected_actions), gross pressure, mitigation and the net judgment are
    reported separately. rung_up is a shadow flag that needs adjudication.

The blinded
historical shadow run (ops/calibration_track.py) runs alongside as calibration
only and never gates this rule.
"""
from ops.enables_links import relationship_summary
from ops.evidence_gate import classify_url, gate
from ops.normalize import GEOGRAPHIC_THEATERS, THEMATIC_THEATERS, normalize_items

LINK_TYPES = ("enables", "depends-on", "same-actor", "same-target")

DOCUMENTED_ACTION_TYPES = (
    "military-deployment",
    "sanctions-escalation",
    "infrastructure-takeover",
)

RUNG_RULE = "documented third-theater action"

CALIBRATION_TRACK = {
    "name": "blinded-historical-shadow",
    "role": "parallel calibration only",
    "gates_rung": False,
    "changes_scores": False,
}

_DENIED_STATUSES = ("denied", "retracted", "withdrawn")


def _ids(event):
    ids = []
    for key in ("id", "candidate_id"):
        value = event.get(key)
        if isinstance(value, str) and value.strip():
            ids.append(value.strip())
    return ids


def _first_id(event):
    return (_ids(event) or [None])[0]


def _index(events):
    by_id = {}
    for event in events:
        for ident in _ids(event):
            by_id[ident] = event
    return by_id


def _refs(event, link_type):
    refs = event.get("cross_references") or []
    out = []
    if not isinstance(refs, list):
        return out
    for ref in refs:
        if isinstance(ref, dict) and ref.get("link_type") == link_type and isinstance(ref.get("id"), str):
            out.append(ref["id"].strip())
    return out


def _enables(event):
    return _refs(event, "enables")


def _theater(event):
    value = event.get("theater")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _date(event):
    for key in ("event_date", "known_date", "published", "publication_date"):
        value = event.get(key)
        if isinstance(value, str) and len(value) >= 10:
            return value[:10]
    return None


def action_type(event):
    """Return the documented action type of an event, or None."""
    value = event.get("action_type")
    if isinstance(value, str) and value.strip().lower() in DOCUMENTED_ACTION_TYPES:
        return value.strip().lower()
    tags = event.get("tags") or []
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, str) and tag.strip().lower() in DOCUMENTED_ACTION_TYPES:
                return tag.strip().lower()
    return None


def _denied(event):
    status = str(event.get("status") or "").strip().lower()
    if status in _DENIED_STATUSES:
        return True
    tags = event.get("tags") or []
    return isinstance(tags, list) and "claim-denied" in tags


def _chain_events(start, by_id):
    """Walk enables links from start. Return chains of three events."""
    chains = []

    def walk(node, path, seen):
        if len(path) >= 3:
            chains.append(list(path))
            return
        for target in _enables(node):
            nxt = by_id.get(target)
            if nxt is None:
                continue
            marker = id(nxt)
            if marker in seen:
                continue
            walk(nxt, path + [nxt], seen | {marker})

    walk(start, [start], {id(start)})
    return chains


def _geo_key(event):
    """Theater key used to count INDEPENDENT theaters (16 Dec 2026, red-team section 10).

    A thematic event (d nuclear, e reserves) that sits in a geographic theater counts
    under that geography, so one event with a geographic location and a thematic
    attribute is never two theaters. A thematic event with no readable geography keeps
    its thematic key and is flagged when it appears in a chain.
    """
    theater = _theater(event)
    if theater in THEMATIC_THEATERS:
        geo = event.get("geographic_theater")
        if isinstance(geo, str) and geo in GEOGRAPHIC_THEATERS:
            return geo
    return theater


def _ref_to(source, target_id, link_type):
    for ref in source.get("cross_references") or []:
        if isinstance(ref, dict) and ref.get("link_type") == link_type and isinstance(ref.get("id"), str) \
                and ref["id"].strip() == target_id:
            return ref
    return None


def _ref_relationship(ref):
    """Relationship summary carried on a reference; a URL-only link is not established."""
    rel = ref.get("relationship") if isinstance(ref, dict) else None
    if isinstance(rel, dict) and "status" in rel:
        # Recompute from the evidence; a bare status label is not trusted.
        return relationship_summary(rel.get("evidence"))
    evidence = ref.get("relationship_evidence") if isinstance(ref, dict) else None
    return relationship_summary(evidence)


def _link_record(source, target, link_type):
    ref = _ref_to(source, _first_id(target), link_type) if target is not None else None
    rel = _ref_relationship(ref) if ref is not None else relationship_summary(None)
    return {
        "from": _first_id(source),
        "to": _first_id(target) if target is not None else None,
        "link_type": link_type,
        "detected": ref is not None,
        "evidence_url": ref.get("source") if ref else None,
        "evidence_classes": [k for k in [classify_url(ref.get("source"))] if k] if ref else [],
        "relationship_status": rel["status"],
        "relationship_fields": rel["fields"],
    }


def _spreading_and_collapsed(events):
    by_id = _index(events)
    found, collapsed = [], []
    seen = set()
    for event in events:
        for chain in _chain_events(event, by_id):
            chain = chain[:3]
            theaters = [_theater(item) for item in chain]
            if any(t is None for t in theaters):
                continue
            if len(set(theaters)) < 3:
                continue
            key = tuple(_ids(item)[0] if _ids(item) else str(id(item)) for item in chain)
            if key in seen:
                continue
            seen.add(key)
            geo = [_geo_key(item) for item in chain]
            if len(set(geo)) < 3:
                collapsed.append({
                    "ids": list(key),
                    "theaters": theaters,
                    "independent_theater_keys": geo,
                    "reason": "a thematic theater event sits in the same geography as another link; counted once, not as an independent theater",
                })
                continue
            found.append(chain)
    return found, collapsed


def find_spreading_chains(events):
    """Return enables chains whose three events sit in three independent theaters.

    Detection only. A chain found here does not by itself force a rung.
    Independence uses _geo_key: a thematic event located in a geographic theater
    already in the chain does not count as a third theater.
    Callers should pass normalized events; score_theater_state does.
    """
    return _spreading_and_collapsed(events)[0]


def _prior_links(event, events, by_id):
    """Events linked into this one, with the link: X enables event, or event depends-on X."""
    linked = []
    my_ids = set(_ids(event))
    for other in events:
        if other is event:
            continue
        if my_ids & set(_enables(other)):
            linked.append((other, _link_record(other, event, "enables")))
    for target in _refs(event, "depends-on"):
        other = by_id.get(target)
        if other is not None and other is not event and all(other is not o for o, _ in linked):
            linked.append((other, _link_record(event, other, "depends-on")))
    return linked


def _is_prior(linked, action):
    left, right = _date(linked), _date(action)
    if left and right:
        return left <= right
    return True


def _action_check(event):
    """Return (ok, reason) for the action-level conditions 1, 2 and 4."""
    kind = action_type(event)
    if kind is None:
        return False, "no documented action type"
    if _denied(event):
        return False, "action denied or retracted"
    if not gate(event)["allowed"]:
        return False, "action has no classifiable source"
    return True, None


def _chain_links(chain):
    return [_link_record(chain[i], chain[i + 1], "enables") for i in range(len(chain) - 1)]


def _new_action(event, theater):
    return {
        "id": _first_id(event),
        "theater": theater,
        "independent_theater_key": _geo_key(event),
        "action_type": action_type(event),
        "routes": [],
        "prior_theaters": [],
        "prior_ids": [],
        "chain_ids": [],
        "links": [],
        "classified_sources": gate(event)["classified_sources"],
    }


def find_documented_actions(events, qualified_chains=None):
    """Return detected documented third-theater actions in normalized events.

    Each action lists the links that tie it to spreading with their relationship
    status. relationships_established is True only when every link on at least one
    route is established; only those actions can support a rung-up proposal.
    """
    by_id = _index(events)
    if qualified_chains is None:
        qualified_chains = []
        for chain in find_spreading_chains(events):
            if all(gate(item)["allowed"] for item in chain):
                qualified_chains.append(chain)
    found = {}
    route_ok = {}

    for chain in qualified_chains:
        third = chain[-1]
        ok, _ = _action_check(third)
        if not ok:
            continue
        ident = _first_id(third)
        record = found.setdefault(ident, _new_action(third, _theater(third)))
        if "chain" not in record["routes"]:
            record["routes"].append("chain")
        record["chain_ids"].append([_first_id(item) for item in chain])
        links = _chain_links(chain)
        record["links"].extend(links)
        if all(l["relationship_status"] == "established" for l in links):
            route_ok[ident] = True
        for item in chain[:-1]:
            if _theater(item) not in record["prior_theaters"]:
                record["prior_theaters"].append(_theater(item))
            if _first_id(item) not in record["prior_ids"]:
                record["prior_ids"].append(_first_id(item))

    for event in events:
        ok, _ = _action_check(event)
        if not ok:
            continue
        mine = _theater(event)
        if mine is None:
            continue
        mine_key = _geo_key(event)
        priors = []
        for other, link in _prior_links(event, events, by_id):
            theater = _theater(other)
            if theater is None or _geo_key(other) == mine_key:
                continue
            if not _is_prior(other, event):
                continue
            if not gate(other)["allowed"]:
                continue
            priors.append((other, link))
        keys = sorted({_geo_key(item) for item, _ in priors})
        if len(keys) < 2:
            continue
        ident = _first_id(event)
        record = found.setdefault(ident, _new_action(event, mine))
        if "direct-links" not in record["routes"]:
            record["routes"].append("direct-links")
        established_keys = sorted({_geo_key(item) for item, link in priors if link["relationship_status"] == "established"})
        if len(established_keys) >= 2:
            route_ok[ident] = True
        for item, link in priors:
            record["links"].append(link)
            if _theater(item) not in record["prior_theaters"]:
                record["prior_theaters"].append(_theater(item))
            if _first_id(item) not in record["prior_ids"]:
                record["prior_ids"].append(_first_id(item))

    out = []
    for ident, record in found.items():
        record["relationships_established"] = bool(route_ok.get(ident))
        record["relationship_note"] = ("every link on a route has an established relationship" if record["relationships_established"]
                                       else "links detected, but no route has every relationship established; a classifiable URL alone is not proof")
        out.append(record)
    return out


def link_relationships(events):
    """Every enables or depends-on link kept after the evidence gate: detection apart from relationship status."""
    by_id = _index(events)
    out = []
    for event in events:
        for link_type in ("enables", "depends-on"):
            for target in _refs(event, link_type):
                other = by_id.get(target)
                rec = _link_record(event, other, link_type) if other is not None else {
                    "from": _first_id(event), "to": target, "link_type": link_type, "detected": True,
                    "evidence_url": (_ref_to(event, target, link_type) or {}).get("source"),
                    "evidence_classes": [k for k in [classify_url((_ref_to(event, target, link_type) or {}).get("source"))] if k],
                    "relationship_status": _ref_relationship(_ref_to(event, target, link_type))["status"],
                    "relationship_fields": _ref_relationship(_ref_to(event, target, link_type))["fields"],
                }
                rec["detected"] = True
                rec["target_in_run"] = other is not None
                rec["link_id"] = (_ref_to(event, target, link_type) or {}).get("link_id")
                out.append(rec)
    return out


def _net_judgment(actions, supported, offsets):
    if not actions:
        return {"status": "no escalatory action detected; no rung-up proposed", "automatic": False}
    if not supported:
        return {"status": "escalatory action detected; relationship evidence not established; no rung-up proposed",
                "automatic": False}
    if offsets:
        return {"status": "unresolved: escalatory action and offsets or mitigation both present; analyst adjudication required; offsets not overridden",
                "automatic": False}
    return {"status": "rung-up proposed as a shadow flag; no offsets recorded; analyst adjudication required before any index movement",
            "automatic": False}


def score_theater_state(events, index=63, offsets=None):
    """Compute theater state and whether a documented third-theater action is proposed as a rung-up.

    rung_up is a SHADOW FLAG. It follows a detected documented third-theater action
    whose supporting links have established relationships (see module docstring).
    Chains are detection signals. Offsets are recorded as mitigation and are never
    overridden automatically: the detected action, the offsets and the net judgment
    are reported separately and adjudication is required.
    A chain is blocked when any linked event lacks a classifiable S1-S5 source.
    """
    events = normalize_items(events)
    chains, collapsed = _spreading_and_collapsed(events)
    blocked = []
    qualified = []
    qualified_events = []
    for chain in chains:
        missing = []
        for item in chain:
            checked = gate(item)
            if not checked["allowed"]:
                missing.append(_first_id(item))
        record = {
            "ids": [_first_id(item) for item in chain],
            "theaters": [_theater(item) for item in chain],
            "independent_theater_keys": [_geo_key(item) for item in chain],
            "links": _chain_links(chain),
        }
        if missing:
            record["blocked_by"] = "evidence gate"
            record["unclassified_ids"] = missing
            blocked.append(record)
        else:
            qualified.append(record)
            qualified_events.append(chain)

    actions = find_documented_actions(events, qualified_events)
    supported = [a for a in actions if a["relationships_established"]]
    support_ids = {a["id"] for a in supported if "chain" in a["routes"]}
    detected_ids = {a["id"] for a in actions if "chain" in a["routes"]}
    review_flags = []
    for record, chain in zip(qualified, qualified_events):
        third_id = record["ids"][-1]
        if third_id in support_ids:
            record["role"] = "rung support"
            record["documented_action_id"] = third_id
        elif third_id in detected_ids:
            record["role"] = "detection only"
            record["documented_action_id"] = third_id
            record["missing"] = "relationship evidence not established on every link"
            review_flags.append(
                "three-theater chain " + " -> ".join(str(i) for i in record["ids"])
                + " ends in a documented action but its link relationships are not established; detection signal only, analyst review"
            )
        else:
            record["role"] = "detection only"
            record["documented_action_id"] = None
            ok, reason = _action_check(chain[-1])
            record["missing"] = reason or "not a documented third-theater action"
            review_flags.append(
                "three-theater chain " + " -> ".join(str(i) for i in record["ids"])
                + " detected without a documented third-theater action ("
                + record["missing"] + "); detection signal only, analyst review"
            )
        for item in chain:
            if _theater(item) in THEMATIC_THEATERS and _geo_key(item) in THEMATIC_THEATERS:
                review_flags.append("chain " + " -> ".join(str(i) for i in record["ids"]) + ": event " + str(_first_id(item))
                                    + " is thematic (" + str(_theater(item)) + ") with no readable geography; check it is not the same place as another link")
                break
    for record in collapsed:
        review_flags.append("chain " + " -> ".join(str(i) for i in record["ids"]) + " not counted as three theaters: " + record["reason"])
    for action in actions:
        if not action["relationships_established"]:
            review_flags.append("documented action " + str(action["id"]) + " detected; " + action["relationship_note"])

    rung_up = bool(supported)
    offsets = list(offsets) if offsets else []
    adjudication = []
    if rung_up:
        adjudication.append("rung_up is a shadow flag")
        if offsets:
            adjudication.append("offsets or mitigation present; not overridden")
    return {
        "index": index,
        "index_before": index,
        "rung_up": rung_up,
        "rung_up_role": "shadow flag; analyst adjudication required before any index movement",
        "rungs_up": 1 if rung_up else 0,
        "rung_rule": RUNG_RULE,
        "escalatory_action_detected": bool(actions),
        "detected_actions": actions,
        "rung_basis": supported,
        "numeric_rung_size": None,
        "gross_pressure": {"detected_actions": len(actions), "actions_with_established_relationships": len(supported),
                           "qualified_chains": len(qualified), "blocked_chains": len(blocked),
                           "note": "descriptive counts, not a score"},
        "offsets_present": bool(offsets),
        "offsets": offsets,
        "mitigation": offsets,
        "offsets_ignored": False,
        "offsets_overridden": False,
        "adjudication_required": bool(adjudication),
        "adjudication_reasons": adjudication,
        "net_escalation_judgment": _net_judgment(actions, supported, offsets),
        "chain_signal": bool(qualified),
        "spreading_chains": qualified,
        "blocked_chains": blocked,
        "collapsed_chains": collapsed,
        "link_relationships": link_relationships(events),
        "review_flags": review_flags,
        "cross_references_used": any(event.get("cross_references") for event in events),
        "calibration_track": dict(CALIBRATION_TRACK),
    }
