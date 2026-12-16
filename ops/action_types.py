"""Documented action-type overlay (16 Dec 2026, pre-push fixes).

Existing records carry no action_type, so nothing in current data can raise the
rung. This module applies ops/reference/action-type-overlay.json to COPIES of
events at scoring time: an annotation is used only where the record's own text or
an already opened source documents the action, and each annotation carries its
evidence. There is no keyword tagging here. coverage() counts records that still
lack an action type.
"""
import copy
import json
import pathlib

from ops.theater_score import DOCUMENTED_ACTION_TYPES, action_type

OVERLAY_PATH = pathlib.Path(__file__).with_name("reference") / "action-type-overlay.json"


def load_overlay(path=None):
    return json.loads(pathlib.Path(path or OVERLAY_PATH).read_text())


def validate_annotation(entry):
    problems = []
    if entry.get("action_type") not in DOCUMENTED_ACTION_TYPES:
        problems.append("action_type must be one of " + ", ".join(DOCUMENTED_ACTION_TYPES))
    if not entry.get("id"):
        problems.append("missing record id")
    if not (entry.get("evidence_url") and entry.get("evidence_quote") and entry.get("opened")) and not entry.get("record_text"):
        problems.append("needs an opened source (url, quote, opened date) or the record's own text")
    return problems


def apply_action_types(events, data=None):
    """Return (copies with documented action types applied, report)."""
    data = data if data is not None else load_overlay()
    events = [copy.deepcopy(e) for e in events]
    by_id = {e.get("id"): e for e in events if e.get("id")}
    applied, skipped = [], []
    for entry in data.get("annotations", []):
        problems = validate_annotation(entry)
        event = by_id.get(entry.get("id"))
        if event is None:
            problems.append("record not in this run")
        if problems:
            skipped.append({"id": entry.get("id"), "problems": problems})
            continue
        if action_type(event) is None:
            event["action_type"] = entry["action_type"]
            event["action_type_basis"] = {"overlay": "action-type-overlay.json", "evidence_url": entry.get("evidence_url"),
                                          "evidence_quote": entry.get("evidence_quote"), "opened": entry.get("opened")}
        applied.append(entry["id"])
    return events, {"applied": applied, "skipped": skipped}


def coverage(events):
    typed = [e.get("id") for e in events if action_type(e) is not None]
    return {"records": len(events), "with_action_type": len(typed), "without_action_type": len(events) - len(typed),
            "typed_ids": typed, "note": "untagged records are left untagged; no keyword guessing"}
