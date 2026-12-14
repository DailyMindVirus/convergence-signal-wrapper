"""Coordinator: deterministic merge. Judgment never settles a disagreement; formulas do."""
from .params import load_params, params_sha256, load_templates
from .items import point_in_time, dedupe, integrity_scan
from .phases import phase_worker, clusters, p3_signals, item_masses, arc as arc_fn
from .actors import assignments, actor_worker
from .skeptic import score as skeptic_score
from .templates import run_tracks

PHASES = ["P1", "P2", "P3", "P4", "P5", "P6"]


def evidence_confidence(params, items, masses, S, D, workers):
    c = params["evidence_confidence"]
    total = sum(masses.values()) or 1.0
    ver = sum(m for i, m in masses.items() if (next((x for x in items if x["id"] == i), {"status": "verified"}))["status"] == "verified")
    V = ver / total
    active = [p for p in PHASES if S[p] >= params["phase_active_threshold"]]
    ind = sum(1 for p in active if p == "P3" or workers[p]["distinct_source_domains"] >= 2)
    Ind = ind / len(active) if active else 0.0
    val = 100 * (c["w_verified"] * V + c["w_undissented"] * (1 - D) + c["w_independent"] * Ind)
    label = "High" if val >= c["high"] else "Medium" if val >= c["medium"] else "Low"
    return {"value": round(val, 1), "label": label, "V": round(V, 3), "Ind": round(Ind, 3)}


def band(params, arc_adj, S):
    b = params["bands"]
    gate = S["P5"] >= b["gate"]["S_P5_min"] and S["P6"] >= b["gate"]["S_P6_min"]
    if arc_adj >= b["escalation_threshold"] and gate:
        return "ESCALATION-THRESHOLD", gate
    if arc_adj >= b["watch_line"]:
        return "WATCH", gate
    return "BASELINE", gate


def evaluate(raw_items, asof, params=None, templates=None, registry=None, dissent=None, links=None, vetoes=None):
    params = params or load_params()
    templates = templates if templates is not None else load_templates()
    registry = registry or []
    known = point_in_time(raw_items, asof, params)
    clean, merges = dedupe(known)
    inc = [i for i in clean if i["kind"] == "incident"]
    cl = clusters(params, inc, asof, registry)
    p3 = p3_signals(params, cl)
    workers = {p: phase_worker(params, p, inc, asof, p3=p3, vetoes=vetoes) for p in PHASES}
    S = {p: workers[p]["S"] for p in PHASES}
    arc_raw = arc_fn(params, S)
    masses = item_masses(params, inc, asof, p3)
    sk = skeptic_score(params, masses, dissent, links)
    arc_adj = arc_raw * sk["M"]
    b, gate = band(params, arc_adj, S)
    # P6 tripwire: a verified item from a primary official source in P6, whatever the arc
    tripwire = any("P6" in i["phases"] and i["status"] == "verified" and i["source_class"] == "S1" for i in inc)
    conf = evidence_confidence(params, inc, masses, S, sk["D"], workers)
    # shaping-risk flag: most P5/P6 mass comes from actor claims or social/aggregator sources, or none from actions
    p56 = [i for i in inc if set(i["phases"]) & {"P5", "P6"}]
    weak = sum(1 for i in p56 if i["source_class"] in ("S4", "S5"))
    shaping_risk = bool(p56) and weak / len(p56) > 0.5
    assign = assignments(params, inc)
    actors = [actor_worker(params, c, inc, asof, cl, registry, assign) for c in params["actor_classes"]]
    tracks = run_tracks(params, templates, inc, asof, S)
    active = [p for p in PHASES if S[p] >= params["phase_active_threshold"]]
    flags = []
    if shaping_risk:
        flags.append("shaping-risk: most P5/P6 items rest on S4/S5 sources")
    if any(chk["quarantine"] for chk in [integrity_scan(i.get("title", "") + " " + i.get("notes", "")) for i in raw_items]):
        flags.append("integrity: at least one item contains hidden characters or instruction-like text; review before use")
    falsifiers = []
    if b != "BASELINE":
        falsifiers.append("no new verified P4/P5/P6 item for 14 days and arc_raw below %s" % params["bands"]["watch_line"])
    return {"spec_version": params["spec_version"], "params_sha256": params_sha256(params), "as_of": asof,
            "items_in": len(raw_items), "items_after_point_in_time": len(known), "items_after_dedup": len(clean),
            "merges": merges, "phase_scores": S, "arc_raw": round(arc_raw, 1), "D": sk["D"], "L": sk["L"], "M": sk["M"],
            "arc_adj": round(arc_adj, 1), "band": b, "gate_met": gate, "p6_tripwire": tripwire,
            "furthest_active_phase": active[-1] if active else "none", "verdict": sk["verdict"],
            "evidence_confidence": conf, "actor_arcs": {a["class"]: a["arc"] for a in actors},
            "templates": [{"template": t["template"], "score": t["score"], "band": t["band"], "shape_only": t["shape_only"],
                           "confidence": t["confidence"]} for t in tracks],
            "falsifiers": falsifiers, "flags": flags, "wording": params["wording"],
            "skeptic": sk, "workers": {"phase": workers, "actor": actors, "template": tracks}}
