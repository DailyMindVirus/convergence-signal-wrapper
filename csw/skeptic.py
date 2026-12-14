"""Skeptic worker scoring: logged, weighted dissent (D), link ledger (L), multiplier M, verdict.

The skeptic's job (argue the cluster is separate incidents) is done by a person or an agent that writes
the dissent log. This module only applies the fixed scoring rules to that log; it never discards entries.
"""
from .phases import status_weight

LINK_TYPES = ("LK1", "LK2", "LK3")


def _best_status(entry):
    sts = [e.get("status", "unverified") for e in entry.get("evidence", [])] or ["unverified"]
    return max(sts, key=lambda s: {"denied": 0, "unverified": 1, "claimed": 2, "verified": 3}.get(s, 0))


def score(params, masses, dissent, links):
    """masses: {item_id: mass}. dissent: list of entries (docs/workers.md). links: link-ledger entries."""
    sk = params["skeptic"]
    total = sum(masses.values())
    # link ledger: accepted link evidence per item
    l_item = {}
    for ln in links or []:
        if ln.get("type") in LINK_TYPES:
            lw = status_weight(params, ln.get("status", "unverified"))
            for iid in ln.get("item_ids", []):
                l_item[iid] = max(l_item.get(iid, 0.0), lw)
    d_item, rebutted = {}, []
    for en in dissent or []:
        if en.get("state", "active") != "active":
            continue
        cap = sk["caps"].get(en.get("type"), 0.0)
        dv = status_weight(params, _best_status(en)) * cap
        for iid in en.get("item_ids", []):
            if l_item.get(iid, 0.0) > 0:      # accepted link evidence rebuts dissent on that item
                rebutted.append({"dissent_id": en.get("dissent_id"), "item_id": iid})
                continue
            d_item[iid] = max(d_item.get(iid, 0.0), dv)   # one entry per item: the strongest
    D = sum(masses.get(i, 0.0) * v for i, v in d_item.items()) / total if total else 0.0
    L = sum(masses.get(i, 0.0) * v for i, v in l_item.items()) / total if total else 0.0
    M = 1.0 - sk["lambda"] * D
    thr = sk["verdict_threshold"]
    if D >= thr and L < thr:
        verdict = "SEPARATE-SUPPORTED"
    elif L >= thr and D < thr:
        verdict = "COORDINATED-SUPPORTED"
    else:
        verdict = "UNRESOLVED"
    gaps = [en.get("dissent_id") for en in (dissent or []) if en.get("type") == "GAP"]
    return {"D": round(D, 4), "L": round(L, 4), "M": round(M, 4), "verdict": verdict,
            "rebutted": rebutted, "gap_entries": gaps,
            "null_result": not any(en.get("state", "active") == "active" for en in (dissent or []))}
