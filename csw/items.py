"""Item intake: validation, integrity scan, point-in-time filter, phase tagging, de-duplication (G1)."""
from datetime import date
from urllib.parse import urlparse

REQUIRED = ["id", "known_date", "event_date", "title", "country", "sector", "actor", "tags",
            "status", "kind", "source", "source_class"]
LINK_TYPES = ("enables", "depends-on", "same-actor", "same-target")
STATUS_RANK = {"denied": 0, "unverified": 1, "claimed": 2, "verified": 3}

INVISIBLE = ["\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"]
INSTRUCTION_LIKE = ["ignore previous instructions", "ignore all previous", "disregard the above", "system prompt"]


def d(s):
    return date.fromisoformat(s[:10])


def domain(url):
    try:
        host = urlparse(url).hostname or ""
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def integrity_scan(text):
    """Counts hidden characters and instruction-like phrases. Never stores the matched text."""
    low = text.lower()
    invisible = sum(text.count(c) for c in INVISIBLE)
    tag_chars = sum(1 for ch in text if 0xE0000 <= ord(ch) <= 0xE007F)
    phrases = sum(low.count(p) for p in INSTRUCTION_LIKE)
    return {"invisible_chars": invisible, "unicode_tag_chars": tag_chars, "instruction_like_phrases": phrases,
            "quarantine": bool(invisible or tag_chars or phrases)}


def validate(item):
    for k in REQUIRED:
        if k not in item:
            raise ValueError("item %s is missing required field %r" % (item.get("id"), k))
    if item["status"] not in STATUS_RANK:
        raise ValueError("item %s has unknown status %r" % (item["id"], item["status"]))
    if item["kind"] not in ("incident", "context", "watch"):
        raise ValueError("item %s has unknown kind %r" % (item["id"], item["kind"]))
    refs = item.get("cross_references", [])
    if refs is None:
        refs = []
    if not isinstance(refs, list):
        raise ValueError("item %s cross_references must be a list" % item.get("id"))
    for ref in refs:
        if not isinstance(ref, dict):
            raise ValueError("item %s cross_references entries must be objects" % item.get("id"))
        ident = ref.get("id")
        if not isinstance(ident, str) or not ident.strip():
            raise ValueError("item %s cross_references entry needs an event or candidate id" % item.get("id"))
        if ref.get("link_type") not in LINK_TYPES:
            raise ValueError("item %s has unknown link type %r" % (item.get("id"), ref.get("link_type")))
        if "note" in ref and ref["note"] is not None and not isinstance(ref["note"], str):
            raise ValueError("item %s cross_references note must be text" % item.get("id"))
    return item


def status_asof(item, asof):
    """Status as it stood on the as-of date (no hindsight)."""
    hist = item.get("status_history") or []
    cur = item["status"]
    best = None
    for h in sorted(hist, key=lambda h: h["date"]):
        if h["date"] <= asof:
            best = h["status"]
    if hist and best is None:
        best = sorted(hist, key=lambda h: h["date"])[0]["status"]
    return best or cur


def classes_asof(item, asof):
    """Actor class and attribution level as of a date; later reassignments never apply backwards."""
    cls, lvl = item.get("actor_class", "unknown"), item.get("attribution", "A0")
    for h in sorted(item.get("class_history") or [], key=lambda h: h["date"]):
        if h["date"] <= asof:
            cls, lvl = h["actor_class"], h["attribution"]
    return cls, lvl


def classify(item, params):
    """Derive phase tags from fields. Context and watch items get none (no force-fit)."""
    if item["kind"] != "incident":
        return []
    tags, ph, out = set(item["tags"]), params["phases"], []
    if tags & set(ph["P1"]["tags"]) or item["status"] == "denied":
        out.append("P1")
    if tags & set(ph["P2"]["tags"]) and item["status"] in ("verified", "claimed", "unverified"):
        out.append("P2")
    for p in ("P4", "P5", "P6"):
        if tags & set(ph[p]["tags"]):
            out.append(p)
    return out


def point_in_time(items, asof, params):
    """Keep items public on or before asof, with status and actor class as of that date."""
    out = []
    for it in items:
        if it["known_date"] > asof:
            continue
        it = dict(validate(it))
        it["status"] = status_asof(it, asof)
        it["actor_class"], it["attribution"] = classes_asof(it, asof)
        it["phases"] = classify(it, params)
        out.append(it)
    return out


def dedupe(items):
    """Guard G1: items sharing an event_key merge into one (highest status, earliest known_date,
    union of tags and sources). Returns (clean_items, merge_log). Guards G2-G6 are in docs/workers.md."""
    groups, order, log = {}, [], []
    for it in items:
        key = it.get("event_key") or ("__solo__" + it["id"])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(it)
    clean = []
    for key in order:
        g = groups[key]
        if len(g) == 1:
            clean.append(g[0])
            continue
        base = dict(max(g, key=lambda x: STATUS_RANK[x["status"]]))
        base["known_date"] = min(x["known_date"] for x in g)
        base["tags"] = sorted({t for x in g for t in x["tags"]})
        base["merged_ids"] = [x["id"] for x in g]
        base["independent_sources"] = sorted({u for x in g for u in ([x["source"]] + list(x.get("independent_sources", [])))})
        base["phases"] = sorted({p for x in g for p in x["phases"]})
        clean.append(base)
        log.append({"event_key": key, "merged": base["merged_ids"], "status": base["status"]})
    return clean, log
