"""Template tracks. Each track scores structural similarity of the current window to one reference
scenario. Tracks are isolated: this function sees only the clean items and phase scores, never another
track's output, the actor workers, the skeptic, or the arc.

SCOPE LIMIT: shape similarity only. No motive, foreknowledge or planning is inferred about anyone.
"""
from .items import d, domain
from .phases import status_weight, cyber_tags


def _window(params, items, asof):
    t, w = d(asof), params["template_scoring"]["window_days"]
    return [e for e in items if e["kind"] == "incident" and 0 <= (t - d(e["known_date"])).days <= w]


def _match(el, ev):
    if "match_tags" in el and set(el["match_tags"]) & set(ev["tags"]):
        return True
    if "match_sectors" in el and ev["sector"] in el["match_sectors"]:
        return True
    return False


def _coverage(params, elements, evs):
    detail, tot = {}, 0.0
    for el in elements:
        hits = [e for e in evs if _match(el, e)]
        best = max([status_weight(params, e["status"]) for e in hits] or [0.0])
        detail[el["id"]] = {"value": round(best, 2), "examples": [e["id"] for e in hits][:6]}
        tot += best
    return (tot / len(elements) if elements else 0.0), detail


def weekly_cadence(params, items, asof):
    """Computed feature: weeks (of the last 4) with at least one verified cyber incident, divided by 4."""
    t, weeks, cy = d(asof), 0, cyber_tags(params)
    for k in range(4):
        if any(e["kind"] == "incident" and e["status"] == "verified" and set(e["tags"]) & cy
               and 7 * k <= (t - d(e["known_date"])).days < 7 * (k + 1) for e in items):
            weeks += 1
    return weeks / 4.0


def score_track(params, tpl, items, asof, S):
    sc = params["template_scoring"]
    evs = _window(params, items, asof)
    sec, sec_d = _coverage(params, tpl["target_sectors"], evs)
    feats = [f for f in tpl["scenario_features"] if "computed" not in f]
    fval, f_d = _coverage(params, feats, evs)
    n, total = len(feats), fval * len(feats)
    for f in tpl["scenario_features"]:
        if "computed" in f:
            v = weekly_cadence(params, items, asof)
            f_d[f["id"]] = {"value": round(v, 2), "examples": []}
            total += v
            n += 1
    feat = total / n if n else 0.0
    seq_hits = [p for p in tpl["sequence"] if S.get(p, 0) >= params["phase_active_threshold"]]
    seq = len(seq_hits) / len(tpl["sequence"]) if tpl["sequence"] else 0.0
    act, act_d = _coverage(params, tpl["named_actor_roles"], evs)
    w = sc["weights"]
    raw = 100 * (w["sectors"] * sec + w["scenario_features"] * feat + w["sequence"] * seq + w["actor_roles"] * act)
    score = round(raw * (sc["scenario_floor"] + (1 - sc["scenario_floor"]) * feat), 1)
    if score >= sc["near_match"] and 100 * feat >= sc["scenario_gate"]:
        band = "near-match"
    elif score >= sc["partial_match"]:
        band = "partial"
    else:
        band = "low"
    shape_only = 100 * feat < sc["scenario_gate"] and raw >= sc["partial_match"]
    return {"worker": "template", "template": tpl["id"], "spec_version": params["spec_version"], "as_of": asof,
            "score": score, "raw": round(raw, 1), "band": band, "shape_only": shape_only,
            "breakdown": {"sectors": round(100 * sec, 1), "scenario_features": round(100 * feat, 1),
                          "sequence": round(100 * seq, 1), "actor_roles": round(100 * act, 1)},
            "confidence": track_confidence(params, tpl, evs),
            "window_incidents": len(evs), "timing_caveat": tpl.get("timing_caveat", ""),
            "scope_limit": "similarity only; no motive, foreknowledge or planning inferred",
            "detail": {"sectors": sec_d, "features": f_d, "sequence_active": seq_hits, "actor_roles": act_d}}


def track_confidence(params, tpl, evs):
    """Independent confidence in the track's INPUTS (not confidence that the scenario is happening):
    conf = 100 x (0.5 VS + 0.3 min(1, matched/6) + 0.2 SC)."""
    c = params["template_scoring"]["confidence"]
    elements = tpl["target_sectors"] + [f for f in tpl["scenario_features"] if "computed" not in f] + tpl["named_actor_roles"]
    matched = [e for e in evs if any(_match(el, e) for el in elements)]
    vs = sum(status_weight(params, e["status"]) for e in matched) / len(matched) if matched else 0.0
    ok = 0
    for el in elements:
        doms = {domain(e["source"]) for e in matched if _match(el, e)}
        if len(doms) >= 2:
            ok += 1
    scv = ok / len(elements) if elements else 0.0
    val = 100 * (c["w_vs"] * vs + c["w_items"] * min(1.0, len(matched) / c["items_cap"]) + c["w_sc"] * scv)
    label = "High" if val >= c["high"] else "Medium" if val >= c["medium"] else "Low"
    return {"value": round(val, 1), "label": label, "VS": round(vs, 3), "matched_items": len(matched), "SC": round(scv, 3)}


def run_tracks(params, templates, items, asof, S):
    return [score_track(params, t, items, asof, S) for t in templates]
