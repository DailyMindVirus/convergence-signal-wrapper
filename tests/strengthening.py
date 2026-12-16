"""Shared checks for source independence, weight sensitivity, and quiet-period base rate.

These checks read scores. They do not change config/params.json.
"""
import copy
import json
from pathlib import Path

from csw.coordinator import evaluate
from csw.items import domain
from csw.params import load_params

ROOT = Path(__file__).resolve().parent.parent
PHASES = ("P1", "P2", "P3", "P4", "P5", "P6")
SHIFT = 0.05


def load_example():
    raw = json.loads((ROOT / "examples" / "synthetic-items.json").read_text())
    items = raw["items"] if isinstance(raw, dict) else raw
    dissent = [json.loads(line) for line in (ROOT / "examples" / "synthetic-dissent.jsonl").read_text().splitlines() if line.strip()]
    links = json.loads((ROOT / "examples" / "synthetic-links.json").read_text())
    registry = json.loads((ROOT / "examples" / "synthetic-registry.json").read_text())
    return items, dissent, links, registry


def outlet(item):
    host = domain(item.get("source", ""))
    if host:
        return host
    source = item.get("source") or ""
    if source.startswith("log:") or source.startswith("/"):
        return "internal-log"
    return source or "unknown"


def source_independence(items, asof, dissent=None, links=None, registry=None, params=None):
    params = params or load_params()
    base = evaluate(items, asof, params=params, registry=registry, dissent=dissent, links=links)
    outlets = sorted({outlet(item) for item in items})
    alone_reproduces = []
    removal_zeros = []
    leave_one_out = []
    for name in outlets:
        only = [item for item in items if outlet(item) == name]
        kept = [item for item in items if outlet(item) != name]
        only_rep = evaluate(only, asof, params=params, registry=registry, dissent=[], links=[])
        kept_rep = evaluate(kept, asof, params=params, registry=registry, dissent=dissent, links=links)
        row = {"outlet": name, "items": len(only), "phase_drop_when_removed": {}, "phase_score_from_outlet_alone": {}}
        for phase in PHASES:
            full = base["phase_scores"][phase]
            alone = only_rep["phase_scores"][phase]
            without = kept_rep["phase_scores"][phase]
            row["phase_score_from_outlet_alone"][phase] = alone
            row["phase_drop_when_removed"][phase] = round(full - without, 1)
            if full > 0 and abs(alone - full) < 0.05:
                alone_reproduces.append({"outlet": name, "phase": phase, "score": full})
            if full > 0 and without == 0:
                removal_zeros.append({"outlet": name, "phase": phase, "full_score": full})
        leave_one_out.append(row)
    return {
        "as_of": asof,
        "outlets": len(outlets),
        "phase_scores": base["phase_scores"],
        "arc_adj": base["arc_adj"],
        "band": base["band"],
        "no_single_outlet_reproduces_a_phase": alone_reproduces == [],
        "alone_reproduces": alone_reproduces,
        "removal_zeros_a_phase": removal_zeros,
        "leave_one_out": leave_one_out,
        "note": "P3 is computed from cross-country clusters, so one outlet can be necessary for a P3 cluster without reproducing that phase by itself.",
    }


def shifted_params(params, phase, delta):
    params = copy.deepcopy(params)
    weights = {p: params["phases"][p]["weight"] for p in PHASES}
    new = min(1.0, max(0.0, weights[phase] + delta))
    params["phases"][phase]["weight"] = new
    others = [p for p in PHASES if p != phase]
    rest_old = sum(weights[p] for p in others)
    rest_new = 1.0 - new
    for other in others:
        params["phases"][other]["weight"] = weights[other] * rest_new / rest_old if rest_old else 0.0
    return params


def weight_sensitivity(items, asof, dissent=None, links=None, registry=None, params=None):
    params = params or load_params()
    base = evaluate(items, asof, params=params, registry=registry, dissent=dissent, links=links)
    rows = []
    for phase in PHASES:
        for delta in (-SHIFT, SHIFT):
            changed = shifted_params(params, phase, delta)
            rep = evaluate(items, asof, params=changed, registry=registry, dissent=dissent, links=links)
            rows.append({
                "weight": phase,
                "shift": delta,
                "arc_adj": rep["arc_adj"],
                "arc_adj_change": round(rep["arc_adj"] - base["arc_adj"], 1),
                "band": rep["band"],
                "band_changed": rep["band"] != base["band"],
            })
    moves = [abs(row["arc_adj_change"]) for row in rows]
    return {
        "as_of": asof,
        "score": "adjusted arc score",
        "shift": SHIFT,
        "renormalized": True,
        "baseline_arc_adj": base["arc_adj"],
        "baseline_band": base["band"],
        "largest_absolute_change": max(moves) if moves else 0.0,
        "rows": rows,
    }


def base_rate(cases, params=None):
    params = params or load_params()
    rows = []
    pattern_hits = 0
    for case in cases:
        rep = evaluate(case["items"], case["as_of"], params=params)
        incidents = [item for item in case["items"] if item.get("kind") == "incident" and item.get("known_date", "") <= case["as_of"]]
        pattern = rep["band"] != "BASELINE" or rep["gate_met"] or rep["arc_adj"] >= params["bands"]["watch_line"]
        if pattern:
            pattern_hits += 1
        rows.append({
            "case": case["case"],
            "as_of": case["as_of"],
            "incidents_known": len(incidents),
            "phase_scores": rep["phase_scores"],
            "arc_adj": rep["arc_adj"],
            "band": rep["band"],
            "gate_met": rep["gate_met"],
            "pattern_appeared": pattern,
        })
    return {
        "pattern": "band above BASELINE, gate met, or adjusted arc at or above the watch line of 40",
        "quiet_cases": len(rows),
        "pattern_hits": pattern_hits,
        "pattern_rate": (pattern_hits / len(rows)) if rows else None,
        "rows": rows,
    }
