"""Documented enables links overlay (16 Dec 2026).

Loads ops/reference/enables-links.json and applies it to copies of events for a
scoring run. It never writes the queue, sqlite or reference lists. Each link must be
enables, carry its own evidence URL classifiable by the evidence gate, and join two
different theaters. Association links (same-actor, same-target) are refused.

Relationship evidence (16 Dec 2026, pre-push fixes). A classifiable evidence URL makes
a link DETECTABLE. It does not establish the relationship. Each link can carry a
relationship_evidence block with separate entries for temporal ordering, documented
mechanism, causal direction, material effect and alternative explanations (plus an
optional independence_of_events note). relationship_status() turns that block into
established / partly established / not established. A link with no block is
"not established". The status travels on the cross-reference as "relationship" so the
scoring walk can report it apart from detection.
"""
import copy
import json
import pathlib

from ops.evidence_gate import classify_url

LINKS_PATH = pathlib.Path(__file__).with_name("reference") / "enables-links.json"


CORE_FIELDS = ("temporal_ordering", "documented_mechanism", "causal_direction", "material_effect")
RELATIONSHIP_FIELDS = CORE_FIELDS + ("alternative_explanations",)
OPTIONAL_FIELDS = ("independence_of_events",)
FIELD_STATUSES = ("established", "partly established", "not established")
ALTERNATIVE_STATUSES = ("assessed: no credible alternative", "assessed: credible alternative",
                        "assessed: common cause documented", "not assessed")
NOT_ESTABLISHED = "not established"


def _field_status(evidence, name):
    entry = (evidence or {}).get(name)
    status = entry.get("status") if isinstance(entry, dict) else None
    allowed = ALTERNATIVE_STATUSES if name == "alternative_explanations" else FIELD_STATUSES
    if status in allowed:
        return status
    return "not assessed" if name == "alternative_explanations" else NOT_ESTABLISHED


def relationship_fields(evidence):
    """Return {field: status} for every relationship field. Missing fields are not established."""
    out = {name: _field_status(evidence, name) for name in RELATIONSHIP_FIELDS}
    for name in OPTIONAL_FIELDS:
        if isinstance((evidence or {}).get(name), dict):
            out[name] = _field_status(evidence, name)
    return out


def relationship_status(evidence):
    """established, partly established or not established. A URL alone is never enough.

    established: temporal ordering, mechanism, causal direction and material effect all
      established, and alternatives assessed with no credible alternative left.
    partly established: temporal ordering and causal direction established and the
      mechanism at least partly established.
    not established: anything less, including no relationship_evidence at all.
    """
    if not isinstance(evidence, dict) or not evidence:
        return NOT_ESTABLISHED
    f = relationship_fields(evidence)
    if all(f[n] == "established" for n in CORE_FIELDS) and f["alternative_explanations"] == "assessed: no credible alternative":
        return "established"
    if f["temporal_ordering"] == "established" and f["causal_direction"] == "established" and f["documented_mechanism"] != NOT_ESTABLISHED:
        return "partly established"
    return NOT_ESTABLISHED


def relationship_summary(evidence):
    return {"status": relationship_status(evidence), "fields": relationship_fields(evidence),
            "evidence": evidence if isinstance(evidence, dict) else None}


def load_links(path=None):
    return json.loads(pathlib.Path(path or LINKS_PATH).read_text())


def validate_link(link):
    problems = []
    if link.get("link_type") != "enables":
        problems.append("link_type must be enables")
    url = link.get("source")
    if not isinstance(url, str) or not url.strip():
        problems.append("missing evidence URL")
    elif classify_url(url) is None:
        problems.append("evidence URL not classifiable")
    if not link.get("from") or not link.get("to") or link.get("from") == link.get("to"):
        problems.append("needs distinct from and to ids")
    if not link.get("from_theater") or link.get("from_theater") == link.get("to_theater"):
        problems.append("must join two different theaters")
    if not link.get("evidence_quote") or not link.get("opened"):
        problems.append("needs evidence_quote and opened date")
    return problems


def apply_links(events, data=None):
    """Return (copies of events with documented links applied, report)."""
    data = data if data is not None else load_links()
    events = [copy.deepcopy(e) for e in events]
    by_id = {e.get("id"): e for e in events if e.get("id")}
    applied, skipped = [], []
    for link in data.get("links", []):
        problems = validate_link(link)
        if link["from"] not in by_id or link["to"] not in by_id:
            problems.append("from or to event not in this run")
        if problems:
            skipped.append({"id": link.get("id"), "problems": problems})
            continue
        for ident, overlay in (link.get("event_evidence_overlay") or {}).items():
            event = by_id.get(ident)
            if event is None:
                continue
            extra = [u for u in overlay.get("independent_sources", []) if isinstance(u, str)]
            current = event.get("independent_sources") or []
            if isinstance(current, str):
                current = [current]
            event["independent_sources"] = list(dict.fromkeys(list(current) + extra))
            if overlay.get("theater"):
                event["theater"] = overlay["theater"]
                event["theater_basis"] = "enables-links overlay: " + str(data.get("theater_assignment_note", ""))[:200]
        source = by_id[link["from"]]
        refs = source.get("cross_references")
        if not isinstance(refs, list):
            refs = []
        refs.append({
            "id": link["to"],
            "link_type": "enables",
            "source": link["source"],
            "source_class": link.get("source_class", "unknown"),
            "note": link.get("relation", "enables") + ": " + link.get("to_action", ""),
            "link_id": link.get("id"),
            "relationship": relationship_summary(link.get("relationship_evidence")),
        })
        source["cross_references"] = refs
        applied.append(link.get("id"))
    relationships = [
        {"id": link.get("id"), "detected": link.get("id") in applied,
         **{k: v for k, v in relationship_summary(link.get("relationship_evidence")).items() if k != "evidence"}}
        for link in data.get("links", [])
    ]
    return events, {"applied": applied, "skipped": skipped, "relationships": relationships,
                    "note": "detected = the link passed validation and was applied; relationship status is judged separately from the relationship_evidence fields"}
