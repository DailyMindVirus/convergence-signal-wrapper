"""Actor workers: per-actor-class arcs with attribution levels (docs/actor-arcs.md)."""
from collections import defaultdict
from .items import d
from .phases import status_weight, decay, saturate, arc, named_actor


def level_for(item):
    lvl = item.get("attribution", "A0")
    if item.get("actor_class") == "ai-framework" and lvl == "A0":
        lvl = {"verified": "A3", "claimed": "A2", "unverified": "A1"}.get(item["status"], "A0")
    return lvl


def assignments(params, items):
    """Return {item_id: {class: weight}}; weights always sum to 1 (mass conservation, G6)."""
    out = {}
    aw = params["attribution_weights"]
    for it in items:
        cls = it.get("actor_class", "unknown")
        if cls == "unknown" or cls not in params["actor_classes"]:
            out[it["id"]] = {"unknown": 1.0}
            continue
        a = aw.get(level_for(it), 0.0)
        out[it["id"]] = {cls: a, "unknown": round(1.0 - a, 6)} if a < 1.0 else {cls: 1.0}
    return out


def _arc_for(params, items, weights, asof, p3_strength=None):
    t = d(asof)
    E = {p: 0.0 for p in params["phases"]}
    for it in items:
        w = weights.get(it["id"], 0.0)
        if w <= 0:
            continue
        for p in it["phases"]:
            age = (t - d(it["known_date"])).days
            E[p] += w * status_weight(params, it["status"]) * decay(params, age, p, it["status"])
    for sig in (p3_strength or []):
        E["P3"] += sig["strength"] * sig["w"] * decay(params, (t - d(sig["date"])).days, "P3", sig["status"])
    S = {p: round(saturate(params, p, E[p]), 1) for p in E}
    return S


def actor_worker(params, cls, items, asof, clusters_, registry, assign):
    """Per-class arc. Per-actor arcs use the global k values unrescaled, so they read as lower bounds."""
    w_cls = {i["id"]: assign[i["id"]].get(cls, 0.0) for i in items}
    members = [i for i in items if w_cls[i["id"]] > 0]
    p3 = []
    for c in clusters_:
        if c["type"] == "actor" and c["hit"]:
            ws = [w_cls.get(eid, 0.0) for eid in c["events"]]
            if ws and sum(ws) > 0:
                bar = 75
                p3.append({"date": c["latest"], "strength": c["score"] / 100.0, "w": sum(ws) / len(ws),
                           "status": "verified" if c["score"] >= bar else "claimed"})
    S = _arc_for(params, members, w_cls, asof, p3)
    order = ["P1", "P2", "P3", "P4", "P5", "P6"]
    active = [p for p in order if S[p] >= params["phase_active_threshold"]]
    named = defaultdict(list)
    for it in members:
        k = named_actor(it, registry)
        if k:
            named[k].append(it)
    named_out = []
    for k, its in sorted(named.items()):
        s_k = _arc_for(params, its, w_cls, asof)
        named_out.append({"key": k, "arc": round(arc(params, s_k), 1)})
    newest = max((i["known_date"] for i in members), default=None)
    return {"worker": "actor", "class": cls, "spec_version": params["spec_version"], "as_of": asof,
            "assignments": [{"id": i["id"], "weight": round(w_cls[i["id"]], 3), "level": level_for(i),
                             "role": i.get("actor_role", "perpetrator")} for i in members],
            "S": S, "arc": round(arc(params, S), 1),
            "furthest_active_phase": active[-1] if active else "none",
            "phase_order_active": active, "newest_item_date": newest, "named_actors": named_out, "flags": []}
