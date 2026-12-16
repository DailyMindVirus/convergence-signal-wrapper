"""Phase workers: one scorer per phase. P3 is computed from clusters, never tagged by hand."""
import math
from collections import defaultdict
from .items import d, domain

GENERIC_ACTOR_WORDS = ("unattributed", "n/a", "suspected", "unnamed", "foreign adversary", "unknown")


def status_weight(params, status):
    return params["status_weights"].get(status, 0.0)


def decay(params, age_days, phase, status):
    hl = params["phases"][phase]["half_life_days"]
    h = hl["confirmed"] if status in params["confirmed_statuses"] else hl["unconfirmed"]
    return 0.5 ** (max(age_days, 0) / h)


def saturate(params, phase, E):
    return 100.0 * (1.0 - math.exp(-E / params["phases"][phase]["k"]))


def cyber_tags(params):
    return set(params["phases"]["P2"]["tags"])


# ---- P3: global-actor / method clusters -------------------------------------------------

def named_actor(item, registry):
    a = item["actor"]
    if any(w in a.lower() for w in GENERIC_ACTOR_WORDS):
        return None
    for s in registry:
        name = s.get("actor") or s.get("entity")
        if not name:
            continue
        for al in list(s.get("aliases", [])) + [name]:
            if al and al.lower() in a.lower():
                return name
    return a.split(" (")[0]


def event_score(params, item):
    """Same formula for every country: status weight x sector weight, scaled to 100."""
    w = params["watchlist"]
    sw = w["critical_sector_weight"] if item["sector"] in w["critical_sectors"] else w["other_sector_weight"]
    return round(100 * status_weight(params, item["status"]) * sw, 1)


def clusters(params, items, asof, registry):
    t, w, out = d(asof), params["watchlist"], []
    inc = [e for e in items if e["kind"] == "incident" and set(e["tags"]) & cyber_tags(params)]
    by_actor = defaultdict(list)
    for e in inc:
        a = named_actor(e, registry)
        if a and (t - d(e["known_date"])).days <= w["actor_match"]["window_days"]:
            by_actor[a].append(e)
    for a, evs in by_actor.items():
        countries = sorted({e["country"] for e in evs})
        if len(countries) >= w["actor_match"]["min_countries"]:
            mc = sum(status_weight(params, e["status"]) for e in evs) / len(evs)
            sc = 100 * min(1, 0.5 + 0.25 * (len(countries) - 1)) * mc
            out.append({"type": "actor", "key": a, "countries": countries, "events": [e["id"] for e in evs],
                        "score": round(sc, 1), "latest": max(e["known_date"] for e in evs),
                        "hit": sc >= w["hit_threshold"]})
    by_m = defaultdict(list)
    for e in inc:
        if (t - d(e["known_date"])).days <= w["method_match"]["window_days"]:
            for m in set(e["tags"]) & cyber_tags(params):
                by_m[m].append(e)
    for m, evs in by_m.items():
        countries = sorted({e["country"] for e in evs if e["country"] not in ("n/a", "not stated")})
        mm = w["method_match"]
        if len(countries) >= mm["min_countries"] and len(evs) >= mm["min_events"]:
            mc = sum(status_weight(params, e["status"]) for e in evs) / len(evs)
            sc = mm["cap"] * min(1, 0.4 + 0.2 * (len(countries) - 1)) * mc
            out.append({"type": "method", "key": m, "countries": countries, "events": [e["id"] for e in evs],
                        "score": round(sc, 1), "latest": max(e["known_date"] for e in evs),
                        "hit": sc >= w["hit_threshold"]})
    out.sort(key=lambda c: -c["score"])
    return out


def p3_signals(params, cl):
    """Each hit is one P3 signal: strength = score/100, dated at the cluster's latest event.
    Status is 'verified' only if the score is high enough that mean status weight was ~1."""
    sig = []
    mm_cap = params["watchlist"]["method_match"]["cap"]
    for c in cl:
        if c["hit"]:
            bar = 75 if c["type"] == "actor" else 0.6 * mm_cap
            sig.append({"id": "P3:%s:%s" % (c["type"], c["key"]), "date": c["latest"],
                        "strength": c["score"] / 100.0, "status": "verified" if c["score"] >= bar else "claimed"})
    return sig


# ---- phase workers ----------------------------------------------------------------------

def phase_worker(params, phase, items, asof, p3=None, vetoes=None):
    """Score one phase. Returns the phase-worker output schema (docs/workers.md)."""
    t = d(asof)
    vetoes = {(v["id"], v["phase"]): v["reason"] for v in (vetoes or [])}
    contribs, vetoed, E, newest, doms = [], [], 0.0, None, set()
    if phase == "P3":
        for s in (p3 or []):
            age = (t - d(s["date"])).days
            dec = decay(params, age, "P3", s["status"])
            e = s["strength"] * dec
            E += e
            contribs.append({"id": s["id"], "status": s["status"], "age_days": age, "decay": round(dec, 4), "e": round(e, 4)})
            newest = max(newest or s["date"], s["date"])
        doms = {"cluster"} if contribs else set()
        n_in = len(p3 or [])
    else:
        mine = [i for i in items if phase in i["phases"]]
        n_in = len(mine)
        for it in mine:
            if (it["id"], phase) in vetoes:
                vetoed.append({"id": it["id"], "reason": vetoes[(it["id"], phase)]})
                continue
            age = (t - d(it["known_date"])).days
            dec = decay(params, age, phase, it["status"])
            e = status_weight(params, it["status"]) * dec
            E += e
            contribs.append({"id": it["id"], "status": it["status"], "age_days": age, "decay": round(dec, 4), "e": round(e, 4)})
            newest = max(newest or it["known_date"], it["known_date"])
            doms |= {domain(it["source"])} | {domain(u) for u in it.get("independent_sources", [])}
    S = saturate(params, phase, E)
    return {"worker": "phase", "phase": phase, "spec_version": params["spec_version"], "as_of": asof,
            "items_in": n_in, "items_vetoed": vetoed, "E": round(E, 3), "S": round(S, 1),
            "contributions": contribs, "newest_item_date": newest,
            "distinct_source_domains": len({x for x in doms if x}), "flags": []}


def item_masses(params, items, asof, p3):
    """Mass of each item (and each P3 signal): sum over its phases of weight x status weight x decay."""
    t, out = d(asof), {}
    for it in items:
        m = 0.0
        for p in it["phases"]:
            age = (t - d(it["known_date"])).days
            m += params["phases"][p]["weight"] * status_weight(params, it["status"]) * decay(params, age, p, it["status"])
        if m > 0:
            out[it["id"]] = m
    for s in p3:
        age = (t - d(s["date"])).days
        out[s["id"]] = params["phases"]["P3"]["weight"] * s["strength"] * decay(params, age, "P3", s["status"])
    return out


def arc(params, S):
    return sum(params["phases"][p]["weight"] * S[p] for p in S)
