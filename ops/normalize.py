"""Normalize ingested items before theater scoring.

Tags each item with a theater and with obvious cross-domain connections.
A cross-reference is kept only when the link itself carries a classifiable
S1-S5 source URL. Association is not turned into an enables link.
"""
import copy
import re
import json
from pathlib import Path

from ops.evidence_gate import gate

QUERIES_PATH = Path(__file__).with_name("cross-domain-queries.json")
LINK_TYPES = ("enables", "depends-on", "same-actor", "same-target")
THEATERS = ("a", "b", "c", "d", "e", "f")

THEATER_LABELS = {
    "a": "Iran / Hormuz / Gulf energy",
    "b": "Russia-NATO / Europe + Ukraine",
    "c": "China-Taiwan / Indo-Pacific + chips / minerals",
    "d": "Nuclear sites and signaling",
    "e": "Strategic stockpiling and reserves",
    "f": "Western Hemisphere",
}

# Theater f sub-regions, added 16 Dec 2026 to match the NSS / NDS Western Hemisphere
# priority. Coverage only: alignment with a strategy priority is not a documented
# action and no strategy document names an escalation indicator.
WESTERN_HEMISPHERE = "f"
WESTERN_HEMISPHERE_SUBREGIONS = {
    "north-america": "North America",
    "central-america-caribbean": "Central America / Caribbean",
    "south-america": "South America",
}

THEATER_RULES = (
    ("a", ("iran", "irgc", "hormuz", "kuwait", "qatar", "gulf", "bahrain")),
    ("b", ("ukraine", "russia", "nato", "europe", "north korea", "dprk", "pyongyang")),
    ("c", ("china", "taiwan", "chip", "semiconductor", "nvidia")),
    ("d", ("nuclear",)),
    ("e", ("stockpil", "reserve")),
)


# Place names per sub-region. Matched on whole words in the item text.
SUBREGION_PLACES = {
    "north-america": (
        "alaska", "minto", "united states", "u.s.", "usa", "canada", "canadian",
        "greenland", "mexico", "mexican", "puerto rico",
    ),
    "central-america-caribbean": (
        "haiti", "haïti", "haïtienne", "haitian", "port-au-prince", "carrefour",
        "dominican republic", "dominican rep.", "república dominicana", "dominicana",
        "jamaica", "caribbean", "cuba", "belize", "bahamas", "grenada", "dominica",
        "saint kitts", "trinidad and tobago", "barbados", "antigua", "saint lucia",
        "guatemala", "honduras", "el salvador", "nicaragua", "costa rica", "panama",
        "central america",
    ),
    "south-america": (
        "peru", "peruvian", "colombia", "brazil", "venezuela", "ecuador", "bolivia",
        "chile", "argentina", "uruguay", "paraguay", "guyana", "suriname",
        "south america", "latin america",
    ),
}

# Country field values (codes or names) used by local records.
COUNTRY_SUBREGION = {
    "us": "north-america", "usa": "north-america", "united states": "north-america",
    "canada": "north-america", "mexico": "north-america", "greenland": "north-america",
    "puerto rico": "north-america",
    "haiti": "central-america-caribbean", "dominican republic": "central-america-caribbean",
    "jamaica": "central-america-caribbean", "cuba": "central-america-caribbean",
    "guatemala": "central-america-caribbean", "honduras": "central-america-caribbean",
    "panama": "central-america-caribbean",
    "peru": "south-america", "colombia": "south-america", "brazil": "south-america",
    "venezuela": "south-america", "ecuador": "south-america", "bolivia": "south-america",
    "chile": "south-america", "argentina": "south-america",
}

# Humanitarian, disaster, and natural-hazard reporting is coverage, not a state action.
HUMANITARIAN_DISASTER_WORDS = (
    "displacement", "déplac", "deplac", "humanitarian", "refugee", "dengue", "epidem",
    "outbreak", "disaster", "wildfire", "flood", "hurricane", "cyclone", "earthquake",
    "preparedness", "reliefweb", "drought",
)

_USGS_PLACE = re.compile(r"\bm\s*\d+(?:\.\d+)?\s*-\s*(?:\d+\s*km\s+[nsew]{1,3}\s+of\s+)?(.+)$", re.I)
_LATLON = re.compile(r"location\s+(\d+(?:\.\d+)?)\s*°?\s*([ns])\s+(\d+(?:\.\d+)?)\s*°?\s*([ew])", re.I)


def _word_in(term, text):
    return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text) is not None


def _coord_subregion(item):
    """USGS-style coordinates. Only the Americas, roughly 170W-30W, map to a sub-region."""
    summary = item.get("summary")
    if not isinstance(summary, str):
        return None
    m = _LATLON.search(summary)
    if not m:
        return None
    lat = float(m.group(1)) * (1 if m.group(2).lower() == "n" else -1)
    lon = float(m.group(3)) * (-1 if m.group(4).lower() == "w" else 1)
    if not (-170.0 <= lon <= -30.0):
        return None
    if lat >= 13.0:
        return "north-america"
    if lat >= 7.0 or lon >= -62.0:
        # Central American isthmus, or the Caribbean island arc east of about 62W.
        return "central-america-caribbean"
    return "south-america"


def western_hemisphere_subregion(item):
    """Return the theater f sub-region code for an item, or None.

    Order: explicit sub-region field, country field, USGS coordinates and place,
    then place names in the title and other text fields.
    """
    explicit = item.get("subregion") or item.get("theater_subregion")
    if isinstance(explicit, str) and explicit.strip() in WESTERN_HEMISPHERE_SUBREGIONS:
        return explicit.strip()
    country = item.get("country")
    if isinstance(country, str) and country.strip().lower() in COUNTRY_SUBREGION:
        return COUNTRY_SUBREGION[country.strip().lower()]
    by_coord = _coord_subregion(item)
    if by_coord:
        return by_coord
    title = item.get("title")
    if isinstance(title, str) and isinstance(item.get("summary"), str) and "location" in item["summary"].lower():
        m = _USGS_PLACE.search(title.strip())
        if m:
            place = m.group(1).lower()
            for sub, places in SUBREGION_PLACES.items():
                if any(_word_in(w, place) for w in places):
                    return sub
            # A USGS place outside the listed Western Hemisphere names is not tagged f.
            if "," in place:
                return None
    text = _text(item)
    hits = [sub for sub, places in SUBREGION_PLACES.items() if any(_word_in(w, text) for w in places)]
    if len(hits) == 1:
        return hits[0]
    return None


def is_humanitarian_or_disaster(item):
    feed = item.get("feed")
    if isinstance(feed, str) and feed.strip().lower() == "usgs":
        return True
    text = _text(item)
    summary = item.get("summary")
    if isinstance(summary, str):
        text += " " + summary.lower()
    return any(word in text for word in HUMANITARIAN_DISASTER_WORDS)


def _cyber_dimension(text):
    if "infrastructure" in text and ("probe" in text or "cisa" in text or "vulnerabilit" in text):
        return not any(word in text for word in ("iran", "hormuz", "ukraine", "china", "taiwan"))
    return False


def load_queries(path=None):
    return json.loads(Path(path or QUERIES_PATH).read_text())


def _text(item):
    parts = []
    for key in ("title", "class", "kind", "actor", "country", "notes", "theater_note"):
        value = item.get(key)
        if isinstance(value, str):
            parts.append(value.lower())
    return " ".join(parts)


def tag_theater(item):
    current = item.get("theater")
    if isinstance(current, str) and current.strip() in THEATERS:
        return current.strip()
    text = _text(item)
    # US infrastructure probing is a cyber dimension, not one of the escalation theaters.
    if _cyber_dimension(text):
        return None
    hits = []
    for theater, words in THEATER_RULES:
        # Match at the start of a word so "nato" does not match inside
        # "coordinators". Suffixes still match, so "russian" and "european" count.
        if any(re.search(r"(?<!\w)" + re.escape(word), text) for word in words):
            hits.append(theater)
    if len(hits) == 1:
        base = hits[0]
    elif "b" in hits and any(word in text for word in ("ukraine", "north korea", "dprk")):
        base = "b"
    elif "a" in hits and any(word in text for word in ("hormuz", "iran", "irgc")):
        base = "a"
    elif "c" in hits and any(word in text for word in ("chip", "semiconductor", "nvidia")):
        base = "c"
    else:
        base = None
    if base is not None:
        return base
    # Theater f is assigned only when no existing theater a-e matched, so adding
    # the sixth theater cannot move an item out of a-e.
    if western_hemisphere_subregion(item):
        return WESTERN_HEMISPHERE
    return None


# Theater kinds (16 Dec 2026, red-team section 10). d and e are thematic dimensions;
# a, b, c and f are geographic (b also actor-based, c also economic). A single event
# that carries a thematic attribute and a geographic location is one event in one
# geography, never two independent theaters. These fields are run-time overlays on
# normalized copies; stored records and reference lists are not retagged.
THEATER_KINDS = {"a": "geographic", "b": "geographic", "c": "geographic",
                 "d": "thematic", "e": "thematic", "f": "geographic"}
GEOGRAPHIC_THEATERS = ("a", "b", "c", "f")
THEMATIC_THEATERS = ("d", "e")


def _rule_hits(text, theaters):
    hits = []
    for theater, words in THEATER_RULES:
        if theater in theaters and any(re.search(r"(?<!\w)" + re.escape(word), text) for word in words):
            hits.append(theater)
    return hits


def geographic_theater(item, theater=None):
    """Return the geographic theater (a, b, c or f) an item sits in, or None.

    An explicit geographic theater is kept as the analyst set it. For a thematic
    item (d or e) the geography is read from the same keyword rules restricted to
    a, b and c, then the Western Hemisphere place list; ambiguous text gives None.
    """
    theater = theater if theater is not None else item.get("theater")
    if theater in GEOGRAPHIC_THEATERS:
        return theater
    text = _text(item)
    hits = _rule_hits(text, ("a", "b", "c"))
    if len(hits) == 1:
        return hits[0]
    if "b" in hits and any(word in text for word in ("ukraine", "north korea", "dprk")):
        return "b"
    if "a" in hits and any(word in text for word in ("hormuz", "iran", "irgc")):
        return "a"
    if "c" in hits and any(word in text for word in ("chip", "semiconductor", "nvidia")):
        return "c"
    if not hits and western_hemisphere_subregion(item):
        return WESTERN_HEMISPHERE
    return None


def thematic_attributes(item, theater=None):
    """Return the thematic dimensions (d, e) an item carries, from its theater or text."""
    theater = theater if theater is not None else item.get("theater")
    found = set(_rule_hits(_text(item), THEMATIC_THEATERS))
    if theater in THEMATIC_THEATERS:
        found.add(theater)
    return sorted(found)


def _link_source_ok(ref):
    url = ref.get("source") or ref.get("basis_source") or ref.get("url")
    if not isinstance(url, str) or not url.strip():
        return False
    record = {
        "source": url.strip(),
        "url": url.strip(),
        "source_class": ref.get("source_class", "unknown"),
    }
    return gate(record)["allowed"]


def _ids(item):
    for key in ("id", "candidate_id"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _title_text(item):
    value = item.get("title")
    return value.lower() if isinstance(value, str) else ""


def _actor_key(item):
    # Use the title, not the query-class label. A class label can name an actor the item itself does not.
    text = _title_text(item)
    if "north korea" in text or "dprk" in text or "pyongyang" in text:
        return "north korea"
    if "irgc" in text or "iran" in text:
        return "iran"
    actor = item.get("actor")
    if isinstance(actor, str) and actor.strip() and actor.strip().lower() not in ("unattributed", "unknown"):
        return actor.strip().lower()
    return None


def _target_key(item):
    text = _title_text(item)
    if "nvidia" in text:
        return "nvidia"
    if "ukraine" in text:
        return "ukraine"
    return None


def _basis_url(item):
    for key in ("source", "url"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def obvious_links(items):
    """Propose same-actor and same-target links only. Never invent enables."""
    proposed = []
    for i, left in enumerate(items):
        for right in items[i + 1:]:
            left_id, right_id = _ids(left), _ids(right)
            if not left_id or not right_id:
                continue
            actor_l, actor_r = _actor_key(left), _actor_key(right)
            if actor_l and actor_l == actor_r:
                proposed.append((left, right_id, "same-actor", f"Both records concern {actor_l}."))
            target_l, target_r = _target_key(left), _target_key(right)
            if target_l and target_l == target_r and not (actor_l and actor_l == actor_r):
                proposed.append((left, right_id, "same-target", f"Both records concern {target_l}."))
    return proposed


def normalize_items(items):
    """Return copies tagged with theater and evidence-backed cross-references."""
    normalized = [copy.deepcopy(item) for item in items or []]
    for item in normalized:
        item["theater"] = tag_theater(item)
        item["theater_kind"] = THEATER_KINDS.get(item["theater"])
        item["geographic_theater"] = geographic_theater(item, item["theater"])
        item["thematic_attributes"] = thematic_attributes(item, item["theater"])
        if item["theater"] == WESTERN_HEMISPHERE:
            item["theater_subregion"] = western_hemisphere_subregion(item)
            item["humanitarian_or_disaster"] = is_humanitarian_or_disaster(item)
        existing = item.get("cross_references")
        if not isinstance(existing, list):
            existing = []
        kept = []
        dropped = []
        for ref in existing:
            if not isinstance(ref, dict):
                continue
            if ref.get("link_type") not in LINK_TYPES:
                dropped.append({"ref": ref, "reason": "unknown link type"})
                continue
            if not _link_source_ok(ref):
                dropped.append({"ref": ref, "reason": "link has no classifiable source URL"})
                continue
            kept.append(ref)
        item["cross_references"] = kept
        item["dropped_cross_references"] = dropped

    for left, right_id, link_type, note in obvious_links(normalized):
        url = _basis_url(left)
        ref = {
            "id": right_id,
            "link_type": link_type,
            "note": note,
            "source": url,
            "source_class": left.get("source_class", "unknown"),
        }
        already = any(
            isinstance(existing, dict) and existing.get("id") == right_id and existing.get("link_type") == link_type
            for existing in left["cross_references"]
        )
        if already:
            continue
        if _link_source_ok(ref):
            left["cross_references"].append(ref)
        else:
            left["dropped_cross_references"].append({"ref": ref, "reason": "link has no classifiable source URL"})
    return normalized
