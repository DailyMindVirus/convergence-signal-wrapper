"""Item intake: validation, integrity scan, point-in-time filter, phase tagging, de-duplication (G1)."""
import re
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
    """Guard G1 (revised 16 Dec 2026, duplicate-handling rule): duplicates and
    near-duplicates are NEVER merged or dropped. Every item stays in the set and is scored on
    its own; link_duplicates() cross-links them and labels roles. Returns (clean_items, merge_log);
    merge_log is always empty and is kept only so older callers and reports keep their shape.
    Before this revision, items sharing an event_key were merged into one record."""
    return list(items), []


# ---- duplicate cross-links and roles (16 Dec 2026) ------------------------------------------
# Roles: originating-action (drives the arc), response or confirmation (scored on its own,
# linked to the action it answers, never treated as the originating action), duplicate-report
# (a second report of the same event, scored on its own and linked) and context (kind context
# or watch; never scored, never promoted).
ROLE_ACTION, ROLE_RESPONSE, ROLE_CONFIRMATION = "originating-action", "response", "confirmation"
ROLE_DUPLICATE, ROLE_CONTEXT = "duplicate-report", "context"
RESPONSE_ROLES = (ROLE_RESPONSE, ROLE_CONFIRMATION)
RESPONSE_TERMS = ("sanction", "indict", "expel", "expulsion", "designat", "retaliat", "countermeasure",
                  "charges against", "charged", "condemn", "reward for")
CONFIRMATION_TERMS = ("confirm", "attribut", "advisory", "joint statement")
NEAR_DUP_EVENT_DAYS = 3
CONTEXT_WINDOW_DAYS = 90
_NO_ACTOR = ("", "unattributed", "unknown", "n/a", "none", "not stated", "multiple", "various")
_COUNTRY_ALIASES = {"uk": "united kingdom", "britain": "united kingdom", "great britain": "united kingdom",
                    "us": "united states", "usa": "united states", "u s": "united states"}


def _norm(text):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split())


def _actor_core(actor):
    core = _norm((actor or "").split(" (")[0])
    return "" if core in _NO_ACTOR else core


def _place(country):
    n = _norm(country)
    return _COUNTRY_ALIASES.get(n, n)


def _has_term(text, terms):
    return any(t in text for t in terms)


def response_relation(action, other):
    """Return (role, basis) if 'other' answers or confirms 'action', else None.
    Explicit fields win: other['responds_to'] == action id, with other['role'] response or
    confirmation (default response). Otherwise all of these must hold: the action has a named
    actor; the other item has a different actor; the other item's title or notes name the action's
    actor; the other item's actor is the action's country or both sit in the same country; the
    other item's event date is later than the action's; and the other item's own text carries a
    response term (sanctions, indictment, expulsion ...) or a confirmation term (attribution,
    confirms, advisory). Response terms win over confirmation terms."""
    if action.get("id") and other.get("responds_to") == action.get("id"):
        role = other.get("role") if other.get("role") in RESPONSE_ROLES else ROLE_RESPONSE
        return role, "explicit responds_to"
    if other.get("responds_to") or other.get("role") == ROLE_ACTION:
        return None
    a_actor, o_actor = _actor_core(action.get("actor")), _actor_core(other.get("actor"))
    if not a_actor or a_actor == o_actor:
        return None
    text = _norm(other.get("title", "") + " " + (other.get("notes") or ""))
    if (" " + a_actor + " ") not in (" " + text + " "):
        return None
    same_place = _place(other.get("country")) == _place(action.get("country"))
    victim_state = o_actor and _place(o_actor) == _place(action.get("country"))
    if not (same_place or victim_state):
        return None
    if not other.get("event_date", "") > action.get("event_date", ""):
        return None
    if _has_term(text, RESPONSE_TERMS):
        return ROLE_RESPONSE, "names the action's actor, same country or victim state, later event date, response wording"
    if _has_term(text, CONFIRMATION_TERMS):
        return ROLE_CONFIRMATION, "names the action's actor, same country or victim state, later event date, confirmation wording"
    return None


def near_duplicate(a, b):
    """Same named actor, same country, event dates within NEAR_DUP_EVENT_DAYS and a shared tag."""
    actor = _actor_core(a.get("actor"))
    if not actor or actor != _actor_core(b.get("actor")):
        return False
    if _place(a.get("country")) != _place(b.get("country")):
        return False
    try:
        gap = abs((d(a["event_date"]) - d(b["event_date"])).days)
    except (KeyError, ValueError):
        return False
    return gap <= NEAR_DUP_EVENT_DAYS and bool(set(a.get("tags") or []) & set(b.get("tags") or []))


def _report_order(it):
    return (it["known_date"], -STATUS_RANK[it["status"]], it["id"])


def link_duplicates(items):
    """Cross-link duplicates, near-duplicates and action/response pairs WITHOUT merging, dropping
    or rescoring anything. Returns {"links", "roles", "arc_drivers", "context"}.
    links: one entry per pair: {"from", "to", "link_type", "basis"} where link_type is
      "duplicate" (same event_key), "near-duplicate", or "response-to" / "confirms"
      (from = the response or confirmation, to = the originating action).
    roles: item id -> role for every item that takes part in a link, plus context items.
    arc_drivers: ids whose role is originating-action. A response or confirmation is never one."""
    scored = [i for i in items if i["kind"] == "incident"]
    links, roles = [], {}
    responders = set()
    for a in scored:
        for b in scored:
            if a is b:
                continue
            rel = response_relation(a, b)
            if rel:
                role, basis = rel
                links.append({"from": b["id"], "to": a["id"],
                              "link_type": "response-to" if role == ROLE_RESPONSE else "confirms", "basis": basis})
                roles[b["id"]] = role
                responders.add(b["id"])
    linked_resp = {(l["from"], l["to"]) for l in links} | {(l["to"], l["from"]) for l in links}
    for x, a in enumerate(scored):
        for b in scored[x + 1:]:
            if (a["id"], b["id"]) in linked_resp:
                continue
            same_key = a.get("event_key") and a.get("event_key") == b.get("event_key")
            if same_key or near_duplicate(a, b):
                first, second = sorted((a, b), key=_report_order)
                links.append({"from": second["id"], "to": first["id"],
                              "link_type": "duplicate" if same_key else "near-duplicate",
                              "basis": ("same event_key %s" % a["event_key"]) if same_key else
                              "same named actor and country, event dates within %d days, shared tag" % NEAR_DUP_EVENT_DAYS})
    # roles for duplicate links: the earliest report of an event is the originating action
    for l in links:
        if l["link_type"] in ("duplicate", "near-duplicate"):
            if l["from"] not in responders:
                roles.setdefault(l["from"], ROLE_DUPLICATE)
    for l in links:
        if l["to"] not in responders:
            if l["link_type"] in ("response-to", "confirms") or roles.get(l["to"]) != ROLE_DUPLICATE:
                roles[l["to"]] = ROLE_ACTION
    # an item that answers another is never the originating action, whatever else links to it
    for l in links:
        if l["link_type"] in ("response-to", "confirms"):
            roles[l["from"]] = ROLE_RESPONSE if l["link_type"] == "response-to" else ROLE_CONFIRMATION
    context = []
    for c in items:
        if c["kind"] == "incident":
            continue
        roles[c["id"]] = ROLE_CONTEXT
        actor = _actor_core(c.get("actor"))
        related = []
        for s in scored:
            if not actor:
                continue
            if actor == _actor_core(s.get("actor")) or (" " + actor + " ") in (" " + _norm(s.get("title", "")) + " "):
                why = []
                if _place(c.get("country")) != _place(s.get("country")):
                    why.append("different geography")
                try:
                    if abs((d(c["event_date"]) - d(s["event_date"])).days) > CONTEXT_WINDOW_DAYS:
                        why.append("different time window (>%d days)" % CONTEXT_WINDOW_DAYS)
                except (KeyError, ValueError):
                    pass
                related.append({"id": s["id"], "why_context": why or ["kind %s" % c["kind"]]})
        context.append({"id": c["id"], "kind": c["kind"], "scored": False, "related": related,
                        "basis": "context and watch items are never scored or promoted"})
    for it in items:
        xl = [{"id": l["to"] if l["from"] == it["id"] else l["from"], "link_type": l["link_type"],
               "direction": "out" if l["from"] == it["id"] else "in"} for l in links if it["id"] in (l["from"], l["to"])]
        if xl:
            it["duplicate_links"] = xl
        if it["id"] in roles:
            it["duplicate_role"] = roles[it["id"]]
    drivers = sorted(i for i, r in roles.items() if r == ROLE_ACTION)
    return {"links": links, "roles": dict(sorted(roles.items())), "arc_drivers": drivers, "context": context}
