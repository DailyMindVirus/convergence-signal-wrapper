"""P6a precursor checklist. Scored beside the wrapper arc, never folded into it.

Eight precursors, 13 points in total. Abnormal money or market flows is 1 point
(demoted from 3 on 15 Dec 2026). P6a is detected when the total is at least 6
and at least two different precursors are present.

Precursor points do not change phase scores, the arc, the escalation threshold,
or the gate. Without P6 evidence the arc still cannot reach 75, because the
weights of P1 through P5 sum to 0.70.
"""

PRECURSORS = (
    ("partial_or_local_stops_stacking", "precursor-partial-local-stops", 3),
    ("abnormal_money_or_market_flows", "precursor-abnormal-flows", 1),
    ("emergency_support_raised_again", "precursor-emergency-support", 2),
    ("denial_to_restriction", "precursor-denial-to-restriction", 2),
    ("several_sectors_same_day", "precursor-same-day-sectors", 2),
    ("government_order_carried_out", "precursor-government-order", 1),
    ("earlier_waves_same_disruption", "precursor-earlier-waves", 1),
    ("monitoring_cannot_see_failure", "precursor-monitoring-gap", 1),
)

MAX_POINTS = sum(points for _, _, points in PRECURSORS)  # 13
P6A_LINE = 6
P6A_MIN_PRECURSORS = 2

# Access outages and similar are excluded from the abnormal-flow precursor.
FLOW_EXCLUSION_TAGS = {
    "access-outage",
    "technical-bug",
    "vendor-breach",
    "precautionary-offline",
}


def _excluded_flow(item):
    tags = set(item.get("tags") or [])
    return bool(tags & FLOW_EXCLUSION_TAGS)


WINDOW_DAYS = 10
EARLIER_WAVES_KEY = "earlier_waves_same_disruption"


def _item_date(item):
    return item.get("event_date") or item.get("known_date") or ""


def _in_window(item, asof, key):
    """Keep evidence from the 10 days ending on asof. Earlier waves may be older."""
    if not asof:
        return True
    stamp = _item_date(item)
    if not stamp:
        return False
    if stamp > asof:
        return False
    if key == EARLIER_WAVES_KEY:
        return True
    from datetime import date, timedelta
    start = (date.fromisoformat(asof) - timedelta(days=WINDOW_DAYS)).isoformat()
    return stamp >= start


def _eligible(item):
    """Denied records and non-incident records do not score P6a."""
    if item.get("status") == "denied":
        return False
    if item.get("kind", "incident") != "incident":
        return False
    return True


def score_p6a(items, asof=None):
    """Score the checklist from precursor tags on items already filtered to the as-of date.

    Each precursor counts once, however many items carry its tag. A repeated
    abnormal-flow episode therefore still awards 1 point.

    Safeguards added 15 Dec 2026 after the independent v0.1.3 test:
    - Evidence older than 10 days before asof does not count, except the
      earlier-waves precursor.
    - Denied records do not count.
    - Context and other non-incident records do not count.
    - Detection also requires the counting precursors to come from at least
      two distinct records, and at least one of those records to be verified.
    Checklist point values are unchanged. Precursor points stay out of the arc.
    """
    present = []
    contributing = []
    for key, tag, points in PRECURSORS:
        hits = []
        hit_items = []
        for it in items:
            tags = set(it.get("tags") or [])
            if tag not in tags:
                continue
            if key == "abnormal_money_or_market_flows" and _excluded_flow(it):
                continue
            if not _eligible(it):
                continue
            if not _in_window(it, asof, key):
                continue
            hits.append(it.get("id"))
            hit_items.append(it)
        if hits:
            present.append({
                "precursor": key,
                "tag": tag,
                "points": points,
                "item_ids": hits,
            })
            contributing.extend(hit_items)
    total = sum(row["points"] for row in present)
    distinct = len(present)
    record_ids = sorted({it.get("id") for it in contributing if it.get("id") is not None})
    verified_records = sorted({it.get("id") for it in contributing if it.get("status") == "verified"})
    detected = (
        total >= P6A_LINE
        and distinct >= P6A_MIN_PRECURSORS
        and len(record_ids) >= 2
        and len(verified_records) >= 1
    )
    accumulation = _accumulation_warning(items, asof)
    return {
        "points": total,
        "max_points": MAX_POINTS,
        "precursor_count": len(PRECURSORS),
        "distinct_precursors": distinct,
        "distinct_records": len(record_ids),
        "verified_records": len(verified_records),
        "line": P6A_LINE,
        "min_distinct_precursors": P6A_MIN_PRECURSORS,
        "window_days": WINDOW_DAYS,
        "detected": detected,
        "present": present,
        "abnormal_flow_points": 1,
        "folded_into_arc": False,
        "accumulation_warning": accumulation["flagged"],
        "accumulation_threshold": ACCUMULATION_ITEMS,
        "accumulation_types": accumulation["types"],
        "accumulation_review_only": True,
        "accumulation_changes_detection": False,
        "accumulation_changes_arc": False,
        "accumulation_triggers_escalation": False,
    }


ACCUMULATION_ITEMS = 5


def _in_strict_window(item, asof):
    """10-day window ending on asof, with no earlier-waves exception."""
    if not asof:
        return True
    stamp = _item_date(item)
    if not stamp or stamp > asof:
        return False
    from datetime import date, timedelta
    start = (date.fromisoformat(asof) - timedelta(days=WINDOW_DAYS)).isoformat()
    return stamp >= start


def _accumulation_warning(items, asof):
    """Softer review flag. One precursor type on 5 or more items in the 10-day window.

    This does not change P6a points, P6a detection, the arc, or escalation.
    """
    types = []
    for key, tag, points in PRECURSORS:
        ids = []
        for it in items:
            tags = set(it.get("tags") or [])
            if tag not in tags:
                continue
            if key == "abnormal_money_or_market_flows" and _excluded_flow(it):
                continue
            if not _eligible(it):
                continue
            if not _in_strict_window(it, asof):
                continue
            item_id = it.get("id")
            if item_id not in ids:
                ids.append(item_id)
        if len(ids) >= ACCUMULATION_ITEMS:
            types.append({
                "precursor": key,
                "tag": tag,
                "item_count": len(ids),
                "item_ids": ids,
            })
    return {"flagged": bool(types), "types": types}


def phase_counts(items):
    """Item counts per phase. P6a is not a phase and is not added to the P6 count."""
    counts = {p: 0 for p in ("P1", "P2", "P3", "P4", "P5", "P6")}
    for it in items:
        for phase in it.get("phases") or []:
            if phase in counts:
                counts[phase] += 1
    counts["P6a_is_not_a_phase_count"] = True
    return counts


def ceiling_without_p6(params):
    """Highest arc_raw possible when P6 is 0. Phase scores cannot exceed 100."""
    weights = params["phases"]
    return round(100.0 * sum(weights[p]["weight"] for p in ("P1", "P2", "P3", "P4", "P5")), 1)
