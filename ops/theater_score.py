"""Theater-state walk over event cross-references.

Local prototype only. Does not write the live composite, the frozen test,
or the recorded global escalation index.

A rung has no fixed point value in the shutdown-watch record, so a forced
rung is reported as rung_up and rungs_up. The numeric index is left as given.
"""
from ops.evidence_gate import gate
from ops.normalize import normalize_items

LINK_TYPES = ("enables", "depends-on", "same-actor", "same-target")


def _ids(event):
    ids = []
    for key in ("id", "candidate_id"):
        value = event.get(key)
        if isinstance(value, str) and value.strip():
            ids.append(value.strip())
    return ids


def _index(events):
    by_id = {}
    for event in events:
        for ident in _ids(event):
            by_id[ident] = event
    return by_id


def _enables(event):
    refs = event.get("cross_references") or []
    out = []
    if not isinstance(refs, list):
        return out
    for ref in refs:
        if isinstance(ref, dict) and ref.get("link_type") == "enables" and isinstance(ref.get("id"), str):
            out.append(ref["id"].strip())
    return out


def _theater(event):
    value = event.get("theater")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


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


def find_spreading_chains(events):
    """Return enables chains whose three events sit in three distinct theaters."""
    by_id = _index(events)
    found = []
    seen = set()
    for event in events:
        for chain in _chain_events(event, by_id):
            theaters = [_theater(item) for item in chain[:3]]
            if any(t is None for t in theaters):
                continue
            if len(set(theaters)) < 3:
                continue
            key = tuple(_ids(item)[0] if _ids(item) else str(id(item)) for item in chain[:3])
            if key in seen:
                continue
            seen.add(key)
            found.append(chain[:3])
    return found


def score_theater_state(events, index=63, offsets=None):
    """Compute theater state and whether a three-theater enables chain forces a rung.

    offsets are recorded and ignored when a qualifying chain is present.
    A chain is blocked when any linked event lacks a classifiable S1-S5 source.
    """
    events = normalize_items(events)
    chains = find_spreading_chains(events)
    blocked = []
    qualified = []
    for chain in chains:
        missing = []
        for item in chain:
            checked = gate(item)
            if not checked["allowed"]:
                missing.append((_ids(item) or [None])[0])
        record = {
            "ids": [(_ids(item) or [None])[0] for item in chain],
            "theaters": [_theater(item) for item in chain],
        }
        if missing:
            record["blocked_by"] = "evidence gate"
            record["unclassified_ids"] = missing
            blocked.append(record)
        else:
            qualified.append(record)

    rung_up = bool(qualified)
    return {
        "index": index,
        "index_before": index,
        "rung_up": rung_up,
        "rungs_up": 1 if rung_up else 0,
        "numeric_rung_size": None,
        "offsets_present": bool(offsets),
        "offsets_ignored": bool(rung_up and offsets),
        "spreading_chains": qualified,
        "blocked_chains": blocked,
        "cross_references_used": any(event.get("cross_references") for event in events),
    }
