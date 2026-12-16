"""Coordinator: deterministic merge. Judgment never settles a disagreement; formulas do."""
from .params import load_params, params_sha256, load_templates
from .items import point_in_time, dedupe, link_duplicates, integrity_scan, domain, d
from .phases import phase_worker, clusters, p3_signals, item_masses, arc as arc_fn
from .actors import assignments, actor_worker
from .skeptic import score as skeptic_score
from .templates import run_tracks
from .precursor import score_p6a, phase_counts, ceiling_without_p6

PHASES = ["P1", "P2", "P3", "P4", "P5", "P6"]


# Independence weight by source class. S1 is a primary official source; S5 is social or an aggregator.
# Unknown is treated like an unverified source (0.3), not like S1.
SOURCE_CLASS_INDEPENDENCE = {"S1": 1.0, "S2": 0.8, "S3": 0.7, "S4": 0.3, "S5": 0.15, "unknown": 0.3}


def _desk(item):
    host = domain(item.get("source", ""))
    if host:
        return host
    source = item.get("source") or ""
    return source or "unknown"


def source_class_independence(items, phase):
    """Independence multiplier for one phase.

    Sources from the same desk count once, at the strongest class on that desk.
    Two desks are the old threshold for full independence, so desk weights are divided by 2 and capped at 1.
    """
    desks = {}
    for it in items:
        if phase not in it.get("phases", []):
            continue
        desk = _desk(it)
        weight = SOURCE_CLASS_INDEPENDENCE.get(it.get("source_class", "unknown"), SOURCE_CLASS_INDEPENDENCE["unknown"])
        desks[desk] = max(desks.get(desk, 0.0), weight)
        for url in it.get("independent_sources", []) or []:
            other = domain(url) or url
            desks[other] = max(desks.get(other, 0.0), weight)
    effective = sum(desks.values())
    return min(1.0, effective / 2.0), len(desks), round(effective, 4)


def apply_dissent_to_phases(params, items, asof, S, d_item):
    """Pull each phase down by the dissent on its own items, including P6.

    S_after = S * (1 - lambda * D_phase). D_phase is mass-weighted dissent on items in that phase.
    A phase with no dissented items is unchanged. P3 comes from clusters, so item dissent does not pull it.
    """
    from .phases import status_weight, decay
    lam = params["skeptic"]["lambda"]
    t = d(asof)
    adjusted = dict(S)
    detail = {}
    for phase in PHASES:
        if phase == "P3":
            detail[phase] = {"D_phase": 0.0, "S_before": S[phase], "S_after": S[phase]}
            continue
        num = den = 0.0
        for it in items:
            if phase not in it.get("phases", []):
                continue
            age = (t - d(it["known_date"])).days
            mass = params["phases"][phase]["weight"] * status_weight(params, it["status"]) * decay(params, age, phase, it["status"])
            den += mass
            num += mass * d_item.get(it["id"], 0.0)
        Dp = num / den if den else 0.0
        adjusted[phase] = round(S[phase] * (1.0 - lam * Dp), 1)
        detail[phase] = {"D_phase": round(Dp, 4), "S_before": S[phase], "S_after": adjusted[phase]}
    return adjusted, detail


def evidence_confidence(params, items, masses, S, D, workers, ledger_C=0.0):
    c = params["evidence_confidence"]
    total = sum(masses.values()) or 1.0
    ver = sum(m for i, m in masses.items() if (next((x for x in items if x["id"] == i), {"status": "verified"}))["status"] == "verified")
    V = ver / total
    active = [p for p in PHASES if S[p] >= params["phase_active_threshold"]]
    phase_ind = {}
    ind_vals = []
    for p in active:
        if p == "P3":
            phase_ind[p] = 1.0
            ind_vals.append(1.0)
        else:
            mult, desks, effective = source_class_independence(items, p)
            phase_ind[p] = round(mult, 4)
            ind_vals.append(mult)
    Ind = sum(ind_vals) / len(ind_vals) if ind_vals else 0.0
    val = 100 * (c["w_verified"] * V + c["w_undissented"] * (1 - D) + c["w_independent"] * Ind)
    # Ledger corroboration can raise confidence toward 100. It never lowers it and never changes the arc.
    adjusted = min(100.0, val + (100.0 - val) * ledger_C)
    label = "High" if adjusted >= c["high"] else "Medium" if adjusted >= c["medium"] else "Low"
    return {"value": round(adjusted, 1), "label": label, "V": round(V, 3), "Ind": round(Ind, 3),
            "value_before_ledger": round(val, 1), "ledger_corroboration": round(ledger_C, 4),
            "phase_independence": phase_ind}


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
    dup = link_duplicates(clean)
    inc = [i for i in clean if i["kind"] == "incident"]
    cl = clusters(params, inc, asof, registry)
    p3 = p3_signals(params, cl)
    workers = {p: phase_worker(params, p, inc, asof, p3=p3, vetoes=vetoes) for p in PHASES}
    S = {p: workers[p]["S"] for p in PHASES}
    arc_raw = arc_fn(params, S)
    masses = item_masses(params, inc, asof, p3)
    # No hindsight: a dissent or ledger tie recorded after the as-of date is not used.
    dissent = [en for en in (dissent or []) if (en.get("as_of") or en.get("recorded_date") or "") <= asof]
    links = [ln for ln in (links or []) if (ln.get("known_date") or ln.get("as_of") or "") <= asof]
    sk = skeptic_score(params, masses, dissent, links)
    S_before_dissent = dict(S)
    S, dissent_phase_detail = apply_dissent_to_phases(params, inc, asof, S, sk.get("d_item") or {})
    arc_after_dissent = arc_fn(params, S)
    arc_adj = arc_after_dissent * sk["M"]
    b, gate = band(params, arc_adj, S)
    # P6 tripwire: a verified item from a primary official source in P6, whatever the arc
    tripwire = any("P6" in i["phases"] and i["status"] == "verified" and i["source_class"] == "S1" for i in inc)
    conf = evidence_confidence(params, inc, masses, S_before_dissent, sk["D"], workers, sk.get("ledger_corroboration", 0.0))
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
            "merges": merges, "duplicate_links": dup["links"], "item_roles": dup["roles"], "arc_drivers": dup["arc_drivers"], "context_items": dup["context"], "phase_scores": S, "phase_scores_before_dissent": S_before_dissent, "dissent_phase_detail": dissent_phase_detail, "arc_raw": round(arc_raw, 1), "arc_after_phase_dissent": round(arc_after_dissent, 1), "D": sk["D"], "L": sk["L"], "M": sk["M"],
            "arc_adj": round(arc_adj, 1), "band": b, "gate_met": gate, "p6_tripwire": tripwire,
            "furthest_active_phase": active[-1] if active else "none", "verdict": sk["verdict"],
            "evidence_confidence": conf, "actor_arcs": {a["class"]: a["arc"] for a in actors},
            "templates": [{"template": t["template"], "score": t["score"], "band": t["band"], "shape_only": t["shape_only"],
                           "confidence": t["confidence"]} for t in tracks],
            "falsifiers": falsifiers, "flags": flags, "wording": params["wording"],
            "skeptic": sk, "workers": {"phase": workers, "actor": actors, "template": tracks},
            "p6a": score_p6a(clean, asof), "phase_counts": phase_counts(inc),
            "arc_ceiling_without_p6": ceiling_without_p6(params)}
