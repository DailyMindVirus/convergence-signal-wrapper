"""Skeptic worker scoring: logged, weighted dissent (D), link ledger (L), multiplier M, verdict.

The skeptic's job (argue the cluster is separate incidents) is done by a person or an agent that writes
the dissent log. This module only applies the fixed scoring rules to that log; it never discards entries.
"""
from urllib.parse import urlparse

from .phases import status_weight

LINK_TYPES = ("LK1", "LK2", "LK3")
DENIAL_WORDS = ("denies", "denied", "denial", "deny")


def _best_status(entry):
    sts = [e.get("status", "unverified") for e in entry.get("evidence", [])] or ["unverified"]
    return max(sts, key=lambda s: {"denied": 0, "unverified": 1, "claimed": 2, "verified": 3}.get(s, 0))


def dissent_type(entry):
    """Use the recorded type. A denial with no type is SEP, a documented separate cause."""
    kind = entry.get("type") or entry.get("dissent_type")
    if kind:
        return kind
    claim = (entry.get("claim") or "").lower()
    if any(word in claim for word in DENIAL_WORDS):
        return "SEP"
    return None


def _host(url):
    try:
        host = urlparse(url).hostname or ""
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def ledger_corroboration(links, masses):
    """Mass-weighted share of items whose ledger ties name at least two independent URL domains.

    Same-domain repeats count as one desk. Non-URL sources do not corroborate.
    Entries in the LK1/LK2/LK3 link-evidence format are not URL ties.
    """
    domains = {}
    for ln in links or []:
        if ln.get("type") in LINK_TYPES:
            continue
        iid = ln.get("item_id")
        if not iid:
            continue
        hosts = {_host(u) for u in (ln.get("source_urls") or []) if isinstance(u, str)}
        hosts.discard("")
        domains.setdefault(iid, set()).update(hosts)
    per_item = {iid: (1.0 if len(hosts) >= 2 else 0.0) for iid, hosts in domains.items()}
    total = sum(masses.values())
    C = sum(masses.get(i, 0.0) * v for i, v in per_item.items()) / total if total else 0.0
    corroborated = sorted(iid for iid, v in per_item.items() if v > 0)
    return round(C, 4), corroborated, {iid: sorted(hosts) for iid, hosts in domains.items() if len(hosts) >= 2}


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
        kind = dissent_type(en)
        cap = sk["caps"].get(kind, 0.0)
        if "weight" in en and kind in sk["caps"]:
            cap = min(float(en["weight"]), sk["caps"][kind])
        dv = status_weight(params, _best_status(en)) * cap
        for iid in en.get("item_ids", []):
            if l_item.get(iid, 0.0) > 0:      # accepted link evidence rebuts dissent on that item
                rebutted.append({"dissent_id": en.get("dissent_id"), "item_id": iid})
                continue
            d_item[iid] = max(d_item.get(iid, 0.0), dv)   # one entry per item: the strongest
    D = sum(masses.get(i, 0.0) * v for i, v in d_item.items()) / total if total else 0.0
    L = sum(masses.get(i, 0.0) * v for i, v in l_item.items()) / total if total else 0.0
    M = 1.0 - sk["lambda"] * D
    C, corroborated, corroborated_domains = ledger_corroboration(links, masses)
    thr = sk["verdict_threshold"]
    if D >= thr and L < thr:
        verdict = "SEPARATE-SUPPORTED"
    elif L >= thr and D < thr:
        verdict = "COORDINATED-SUPPORTED"
    else:
        verdict = "UNRESOLVED"
    gaps = [en.get("dissent_id") for en in (dissent or []) if dissent_type(en) == "GAP"]
    return {"D": round(D, 4), "L": round(L, 4), "M": round(M, 4), "verdict": verdict,
            "rebutted": rebutted, "gap_entries": gaps,
            "d_item": {i: round(v, 4) for i, v in d_item.items()},
            "ledger_corroboration": C,
            "corroborated_items": corroborated,
            "corroborated_domains": corroborated_domains,
            "null_result": not any(en.get("state", "active") == "active" for en in (dissent or []))}
