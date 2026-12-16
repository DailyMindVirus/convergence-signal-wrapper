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


def score_p6a(items):
    """Score the checklist from precursor tags on items already filtered to the as-of date.

    Each precursor counts once, however many items carry its tag. A repeated
    abnormal-flow episode therefore still awards 1 point.
    """
    present = []
    for key, tag, points in PRECURSORS:
        hits = []
        for it in items:
            tags = set(it.get("tags") or [])
            if tag not in tags:
                continue
            if key == "abnormal_money_or_market_flows" and _excluded_flow(it):
                continue
            hits.append(it.get("id"))
        if hits:
            present.append({
                "precursor": key,
                "tag": tag,
                "points": points,
                "item_ids": hits,
            })
    total = sum(row["points"] for row in present)
    distinct = len(present)
    detected = total >= P6A_LINE and distinct >= P6A_MIN_PRECURSORS
    return {
        "points": total,
        "max_points": MAX_POINTS,
        "precursor_count": len(PRECURSORS),
        "distinct_precursors": distinct,
        "line": P6A_LINE,
        "min_distinct_precursors": P6A_MIN_PRECURSORS,
        "detected": detected,
        "present": present,
        "abnormal_flow_points": 1,
        "folded_into_arc": False,
    }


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
