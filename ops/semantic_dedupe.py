"""Semantic possible-duplicate screen (red-team fix 3, 16 Dec 2026).

Exact URL, title or id matching misses the same event reported under a different
URL and title. This module compares five dimensions and returns a SUGGESTION:

  actor   named actor keys from the actor or target_actor field, and named actor
          terms found in the title or summary (unattributed / unknown / n/a never match)
  target  the sector or explicit target field (queue items: matched_sectors)
  place   country or place, with aliases (UK = United Kingdom); region "Global",
          "International" and n/a never match
  date    event dates in the same calendar month or within 7 days of each other,
          or report dates (known_date, publication_date, published) within 7 days
  type    event-type families from tags and title or summary words
          (cyber intrusion, sanctions, attribution, outage, military, maritime)

A record is a semantic possible duplicate when one of these holds:
  - a specific named actor matches (for example FSB Centre 16, IRGC, Volt Typhoon)
    and place plus at least 1 more of target, date, type also match (place is
    required so the same actor's operation in another country is not suggested);
  - only a country-level actor matches (Russia, Iran, China, North Korea) and at
    least 3 of target, place, date, type also match;
  - no actor matches, and target, place and type all match with event dates
    (not report dates) within 3 days.
The no-actor path is strict on purpose: in the local reference lists most records
are unattributed US intrusions, and a looser rule flagged unrelated incidents.

Semantic matches are always "possible duplicate". They never become hard
duplicates; the existing title and id rules alone decide hard duplicates.

Consequences (16 Dec 2026, pre-push fixes). The red-team review also names
consequences as a dimension. No record in the baseline-85 or live-90 lists and no
queue item has a consequences field (checked 16 Dec 2026), so the dimension is not
added; consequences_available() reports whether any record carries one.

Queue items (16 Dec 2026). RSS queue items have no actor, country or sector fields,
so queue-to-queue matching in ops/__main__.py stays URL-only. queue_hints() derives
actor and place SUGGESTIONS from a queue item's own title and summary (named actor
terms and whole-word place names only), and queue_semantic_suggestions() lists
queue pairs that would match on those suggestions. Nothing is written, merged or
deleted, and the suggestions never feed duplicate flags.
"""
import datetime as dt
import re

MATCH_DIMENSIONS = ("actor", "target", "place", "date", "type")
DATE_WINDOW_DAYS = 7
NO_ACTOR_EVENT_WINDOW_DAYS = 3
COUNTRY_LEVEL_ACTORS = ("russia", "iran", "china", "north korea")

_NO_VALUE = ("", "unattributed", "unknown", "n/a", "none", "not stated", "not stated in log",
             "international", "global", "multiple", "various")

# Named actor terms. Each term maps to the actor keys it implies.
ACTOR_TERMS = {
    "fsb centre 16": ("russia", "fsb centre 16"),
    "fsb center 16": ("russia", "fsb centre 16"),
    "centre 16": ("russia", "fsb centre 16"),
    "center 16": ("russia", "fsb centre 16"),
    "fsb": ("russia", "fsb"),
    "gru": ("russia", "gru"),
    "svr": ("russia", "svr"),
    "sandworm": ("russia", "sandworm"),
    "apt28": ("russia", "apt28"),
    "apt29": ("russia", "apt29"),
    "russia": ("russia",),
    "russian": ("russia",),
    "irgc": ("iran", "irgc"),
    "iran": ("iran",),
    "iranian": ("iran",),
    "china": ("china",),
    "chinese": ("china",),
    "prc": ("china",),
    "volt typhoon": ("china", "volt typhoon"),
    "salt typhoon": ("china", "salt typhoon"),
    "north korea": ("north korea",),
    "dprk": ("north korea",),
    "lazarus": ("north korea", "lazarus"),
}

PLACE_ALIASES = {
    "uk": "uk", "united kingdom": "uk", "britain": "uk", "great britain": "uk", "england": "uk",
    "us": "us", "u.s.": "us", "usa": "us", "united states": "us", "united states of america": "us",
    "eu": "eu", "european union": "eu",
    "south korea": "south korea", "republic of korea": "south korea", "korea": "south korea",
}

TYPE_TAGS = {
    "cyber": ("intrusion", "data-theft", "credential-theft", "ics-ot-sabotage", "malware", "ddos",
              "data-extortion", "ai-assisted-intrusion", "autonomous-exploitation", "third-party-compromise",
              "long-dwell"),
    "outage": ("service-disruption", "precautionary-offline", "precursor-partial-local-stops"),
    "sanctions": ("sanctions-escalation",),
    "military": ("military-deployment",),
    "infrastructure": ("infrastructure-takeover",),
}

TYPE_WORDS = {
    "cyber": ("cyberattack", "cyber-attack", "cyber attack", "cyber-attacks", "cyberattacks", "breach",
              "hack", "hacked", "intrusion", "ransomware", "malware", "ddos", "energy attack"),
    "sanctions": ("sanction", "sanctions", "sanctioned"),
    "attribution": ("attribute", "attributes", "attributed", "attribution"),
    "outage": ("outage", "offline", "disruption", "shutdown"),
    "military": ("deployment", "deploys", "deployed", "troops", "missile", "airstrike", "strike on"),
    "maritime": ("blockade", "tanker", "shipping", "strait"),
}


def _clean(value):
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def _has_value(value):
    v = _clean(value)
    return bool(v) and not any(v == n or v.startswith(n + " (") for n in _NO_VALUE)


def _contains(term, text):
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None


def _text(record):
    parts = []
    for key in ("title", "summary"):
        value = record.get(key)
        if isinstance(value, str):
            parts.append(value)
    return _clean(" ".join(parts))


def actor_keys(record):
    keys = set()
    for field in ("actor", "target_actor"):
        value = record.get(field)
        if _has_value(value):
            v = _clean(value)
            matched = False
            for term, implied in ACTOR_TERMS.items():
                if _contains(term, v):
                    keys.update(implied)
                    matched = True
            if not matched:
                keys.add(re.sub(r"\s*\(.*\)$", "", v))
    text = _text(record)
    for term, implied in ACTOR_TERMS.items():
        if _contains(term, text):
            keys.update(implied)
    # Specific named actors are stronger than country-level keys; keep both.
    return keys


def target_keys(record):
    keys = set()
    for field in ("target", "sector"):
        value = record.get(field)
        if _has_value(value):
            keys.add(_clean(value))
    values = record.get("matched_sectors") or []
    if isinstance(values, list):
        keys.update(_clean(v) for v in values if _has_value(v))
    return keys


def place_keys(record):
    keys = set()
    for field in ("place", "country", "region"):
        value = record.get(field)
        if not _has_value(value):
            continue
        for part in re.split(r"[/,;()]| incl\. | and ", _clean(value)):
            part = part.strip()
            if not _has_value(part) or re.match(r"^\d", part):
                continue
            keys.add(PLACE_ALIASES.get(part, part))
    return keys


def _parse_day(value):
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _month(value):
    if isinstance(value, str) and re.match(r"^\d{4}-\d{2}", value.strip()):
        return value.strip()[:7]
    return None


def date_keys(record):
    event_days, event_months, report_days = [], set(), []
    day = _parse_day(record.get("event_date"))
    if day:
        event_days.append(day)
        event_months.add(day.isoformat()[:7])
    period = _month(record.get("event_period"))
    if period:
        event_months.add(period)
    for field in ("known_date", "publication_date", "published"):
        day = _parse_day(record.get(field))
        if day:
            report_days.append(day)
    return event_days, event_months, report_days


def _dates_match(left, right):
    ld, lm, lr = left
    rd, rm, rr = right
    if lm & rm:
        return True
    for a in ld:
        for b in rd:
            if abs((a - b).days) <= DATE_WINDOW_DAYS:
                return True
    for a in lr:
        for b in rr:
            if abs((a - b).days) <= DATE_WINDOW_DAYS:
                return True
    return False


def type_keys(record):
    keys = set()
    tags = record.get("tags") or []
    if isinstance(tags, list):
        lowered = {_clean(t) for t in tags if isinstance(t, str)}
        for family, names in TYPE_TAGS.items():
            if lowered & set(names):
                keys.add(family)
    action = _clean(record.get("action_type"))
    for family, names in TYPE_TAGS.items():
        if action in names:
            keys.add(family)
    text = _text(record)
    for family, words in TYPE_WORDS.items():
        if any(_contains(w, text) for w in words):
            keys.add(family)
    return keys


def features(record):
    return {
        "actor": actor_keys(record),
        "target": target_keys(record),
        "place": place_keys(record),
        "date": date_keys(record),
        "type": type_keys(record),
    }


def compare(left, right):
    """Return the list of matching dimensions between two feature sets."""
    out = []
    for dim in ("actor", "target", "place", "type"):
        if left[dim] & right[dim]:
            out.append(dim)
    if _dates_match(left["date"], right["date"]):
        out.insert(3 if "type" in out else len(out), "date")
    return [d for d in MATCH_DIMENSIONS if d in out]


def _event_days_close(left, right, window):
    for a in left[0]:
        for b in right[0]:
            if abs((a - b).days) <= window:
                return True
    return False


def match_basis(dims, left=None, right=None):
    """Return the rule that makes this a suggestion, or None."""
    others = [d for d in dims if d != "actor"]
    if "actor" in dims and left is not None and right is not None:
        shared = left["actor"] & right["actor"]
        if shared - set(COUNTRY_LEVEL_ACTORS) and "place" in others and len(others) >= 2:
            return "specific actor + " + str(len(others)) + " dimensions"
        if len(others) >= 3:
            return "country-level actor + " + str(len(others)) + " dimensions"
        return None
    if "actor" in dims and left is None:
        return "actor + dimensions" if len(others) >= 3 else None
    if {"target", "place", "type"} <= set(dims) and left is not None and right is not None:
        if _event_days_close(left["date"], right["date"], NO_ACTOR_EVENT_WINDOW_DAYS):
            return "no actor; target, place, type and event date within 3 days"
    return None


def is_semantic_match(dims, left=None, right=None):
    return match_basis(dims, left, right) is not None


def semantic_matches(candidate, references):
    """Return possible-duplicate suggestions against (label, record) references."""
    mine = features(candidate)
    out = []
    for label, item in references:
        if item is candidate:
            continue
        theirs = features(item)
        dims = compare(mine, theirs)
        basis = match_basis(dims, mine, theirs)
        if basis:
            out.append({
                "list": label,
                "id": item.get("id"),
                "matched_on": ["semantic"],
                "semantic_matched_on": dims,
                "match": "possible duplicate",
                "semantic_rule": basis,
                "basis": "semantic suggestion; analyst review",
            })
            rel = action_response_relationship(candidate, item)
            if rel:
                out[-1].update(rel)
    return out


def action_response_relationship(left, right):
    """16 Dec 2026 duplicate-handling rule: an attack and the response to it (for example
    sanctions that confirm an attribution) are related, not duplicates. When csw.items finds an
    action/response or action/confirmation relation in either direction, the suggestion is
    labelled so the pair is kept separate, both are scored, and they are cross-linked."""
    from csw.items import response_relation
    for action, other in ((left, right), (right, left)):
        try:
            rel = response_relation(action, other)
        except (KeyError, TypeError, ValueError):
            rel = None
        if rel:
            return {"relationship": "%s to %s" % (rel[0], action.get("id")),
                    "originating_action": action.get("id"), "response_item": other.get("id"),
                    "keep_separate": True,
                    "handling": "not a duplicate: keep both, score both, cross-link (originating action drives the arc)"}
    return None


CONSEQUENCE_FIELDS = ("consequences", "consequence", "impact", "effects")


def consequences_available(records):
    """Count records that carry a usable consequences field."""
    have = [r.get("id") for r in records if any(_has_value(r.get(f)) for f in CONSEQUENCE_FIELDS)]
    return {"records": len(records), "with_consequences": len(have), "ids": have[:20],
            "dimension_added": False if not have else "not yet; field present on some records",
            "note": "consequences are not a match dimension because records lack the field"}


# Whole-word place names read from queue text. "us" is left out on purpose (pronoun).
_QUEUE_PLACES = (
    "united kingdom", "britain", "uk", "united states", "u.s.", "usa", "european union",
    "france", "germany", "poland", "ukraine", "russia", "belarus", "iran", "iraq", "israel", "lebanon",
    "syria", "yemen", "qatar", "kuwait", "bahrain", "saudi arabia", "united arab emirates", "uae",
    "china", "taiwan", "japan", "south korea", "north korea", "philippines", "india", "pakistan",
    "canada", "mexico", "alaska", "greenland", "cuba", "haiti", "jamaica", "dominican republic",
    "venezuela", "colombia", "brazil", "argentina", "chile", "peru", "ecuador", "panama", "barbados",
    "guatemala", "honduras", "el salvador", "nicaragua", "costa rica", "trinidad and tobago",
)


def queue_hints(item):
    """Actor and place suggestions from a queue item's own title and summary. Suggestions only."""
    text = _text(item)
    actors = sorted({k for term, implied in ACTOR_TERMS.items() if _contains(term, text) for k in implied})
    places = sorted({PLACE_ALIASES.get(p, p) for p in _QUEUE_PLACES if _contains(p, text)})
    return {"actor_suggested": actors, "place_suggested": places,
            "basis": "derived from the item's own title and summary; suggestion only, not written to the queue"}


def queue_semantic_suggestions(rows):
    """Queue-to-queue possible duplicates on derived actor/place hints. Never written or merged."""
    enriched = []
    for row in rows:
        hints = queue_hints(row)
        copy_ = dict(row)
        if hints["place_suggested"] and not _has_value(copy_.get("place")):
            copy_["place"] = "; ".join(hints["place_suggested"])
        enriched.append((row, copy_, hints))
    out = []
    for i, (left, lcopy, lh) in enumerate(enriched):
        fl = features(lcopy)
        for right, rcopy, rh in enriched[i + 1:]:
            fr = features(rcopy)
            dims = compare(fl, fr)
            basis = match_basis(dims, fl, fr)
            # Queue text often names a vendor's home country (for example ICS advisories),
            # so a country-level actor match is too weak for queue-only hints.
            if basis and basis.startswith("country-level actor"):
                basis = None
            if basis:
                out.append({"ids": [left.get("id"), right.get("id")], "semantic_matched_on": dims,
                            "semantic_rule": basis, "match": "possible duplicate (suggestion only)",
                            "hints": [lh, rh]})
    return out
