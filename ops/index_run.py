"""One prototype index scoring run with confidence stored beside, not inside, the score.

python3 -m ops.index_run [--write] [--no-links] [--no-action-types]

Uses the 85-item baseline and the 90-record list as the run's events, applies the
documented enables-links overlay, scores theater state, and rates confidence.
The index value passed in (default 63, the last recorded index) is echoed, never
written back. --write saves the run to runtime/index-runs/ as a separate file.
"""
import datetime as dt
import json
import pathlib
import sys

from ops.action_types import apply_action_types, coverage
from ops.competing_hypotheses import assess_trees
from ops.enables_links import apply_links
from ops.index_confidence import assess
from ops.normalize import normalize_items
from ops.theater_score import score_theater_state

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUN_DIR = ROOT / "runtime" / "index-runs"
LAST_RECORDED_INDEX = 63


def reference_events():
    events = []
    for name in ("baseline-85.json", "live-90.json"):
        raw = json.loads((ROOT / "ops" / "reference" / name).read_text())
        events.extend(raw["items"] if isinstance(raw, dict) else raw)
    return events


def run(events, index=LAST_RECORDED_INDEX, offsets=None, use_links=True, links=None,
        use_action_types=True, action_types=None):
    link_report = None
    action_report = None
    if use_links:
        events, link_report = apply_links(events, links)
    if use_action_types:
        events, action_report = apply_action_types(events, action_types)
    score = score_theater_state(events, index=index, offsets=offsets)
    confidence = assess(normalize_items(events), score)
    return {
        "run_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "score": score,
        "index_confidence": confidence,
        "competing_hypotheses": assess_trees(score, events),
        "action_types": dict(action_report or {}, coverage={k: v for k, v in coverage(events).items() if k != "typed_ids"},
                             typed_ids=coverage(events)["typed_ids"]),
        "enables_links": link_report,
        "recorded_index_written": False,
        "composite_written": False,
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = run(reference_events(), use_links="--no-links" not in argv,
              use_action_types="--no-action-types" not in argv)
    if "--write" in argv:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        path = RUN_DIR / ("index-run-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".json")
        path.write_text(json.dumps(out, indent=1) + "\n")
        out["written"] = str(path)
    s, c = out["score"], out["index_confidence"]
    print(json.dumps({"index": s["index"], "rung_up": s["rung_up"], "chain_signal": s["chain_signal"],
                      "escalatory_action_detected": s["escalatory_action_detected"],
                      "net_escalation_judgment": s["net_escalation_judgment"]["status"],
                      "adjudication_required": s["adjudication_required"],
                      "index_confidence": c["confidence"],
                      "factors": {k: v["rating"] for k, v in c["factors"].items()},
                      "rung_finding": c["rung_finding_status"],
                      "link_confidence": [{"link": l["link_id"], "relationship": l["relationship_status"], "confidence": l["confidence"]} for l in c["enables_links"]],
                      "competing_hypotheses": out["competing_hypotheses"]["status"],
                      "action_types": out["action_types"]["coverage"],
                      "collapsed_chains": len(s["collapsed_chains"]),
                      "enables_links": {k: v for k, v in (out["enables_links"] or {}).items() if k != "note"},
                      "written": out.get("written")}, indent=1))


if __name__ == "__main__":
    main()
