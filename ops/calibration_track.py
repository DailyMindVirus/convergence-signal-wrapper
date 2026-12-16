"""Blinded historical shadow run: a parallel calibration track (red-team fix 4, 16 Dec 2026).

Calibration only. This track runs alongside the theater scorer. It never gates the
three-theater chain or the documented-action rung rule, never changes live scoring,
the composite or the recorded index, and keeps its results apart from scores.

Layout (calibration/blinded-historical-shadow/):
  manifest.json   status ("not built" or "ready"), build rules, files reviewed
  cases.jsonl     one case per line: {"case_id", "as_of", "events": [...]}; no outcomes
  outcomes.jsonl  sealed outcomes: {"case_id", "escalated": true/false, "basis"}
                  read only after every case is scored
  results/        calibration results, one file per run

Blinding: outcome-like keys are stripped from case events before scoring, and any
event dated after the case's as_of date is dropped and counted as leakage.
"""
import datetime as dt
import json
import pathlib
import sys

from ops.theater_score import score_theater_state

ROOT = pathlib.Path(__file__).resolve().parents[1]
TRACK_DIR = ROOT / "calibration" / "blinded-historical-shadow"
NAME = "blinded-historical-shadow"
BLIND_KEYS = ("outcome", "escalated", "label", "result", "resolution", "hindsight", "notes_after", "outcome_basis")


def _manifest(track_dir):
    path = pathlib.Path(track_dir) / "manifest.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def status(track_dir=TRACK_DIR):
    track_dir = pathlib.Path(track_dir)
    manifest = _manifest(track_dir)
    cases = track_dir / "cases.jsonl"
    outcomes = track_dir / "outcomes.jsonl"
    built = bool(manifest and manifest.get("status") == "ready" and cases.exists() and outcomes.exists())
    return {
        "name": NAME,
        "role": "parallel calibration only",
        "status": "ready" if built else "dataset not built",
        "manifest_status": (manifest or {}).get("status"),
        "gates_rung": False,
        "changes_scores": False,
        "writes_index": False,
    }


def _date(event):
    for key in ("event_date", "known_date", "published", "publication_date"):
        value = event.get(key)
        if isinstance(value, str) and len(value) >= 10:
            return value[:10]
    return None


def blind_case(case):
    """Return (blinded events, leakage count) for one case."""
    as_of = str(case.get("as_of") or "")[:10]
    events = []
    leaked = 0
    for event in case.get("events") or []:
        if not isinstance(event, dict):
            continue
        day = _date(event)
        if as_of and day and day > as_of:
            leaked += 1
            continue
        events.append({k: v for k, v in event.items() if k not in BLIND_KEYS})
    return events, leaked


def _read_jsonl(path):
    out = []
    for line in pathlib.Path(path).read_text().splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def run_shadow(track_dir=TRACK_DIR, scorer=score_theater_state, write=True, index=63):
    """Score every case blind, then compare to sealed outcomes. Calibration only."""
    track_dir = pathlib.Path(track_dir)
    state = status(track_dir)
    if state["status"] != "ready":
        return dict(state, results=[], summary=None, written=None)

    scored = []
    for case in _read_jsonl(track_dir / "cases.jsonl"):
        events, leaked = blind_case(case)
        result = scorer(events, index=index)
        scored.append({
            "case_id": case.get("case_id"),
            "as_of": case.get("as_of"),
            "events_scored": len(events),
            "events_dropped_as_leakage": leaked,
            "chain_signal": bool(result.get("chain_signal")),
            "rung_up": bool(result.get("rung_up")),
        })

    # Outcomes are read only after every case is scored.
    outcomes = {o.get("case_id"): o for o in _read_jsonl(track_dir / "outcomes.jsonl")}
    summary = {"cases": len(scored), "with_outcome": 0}
    for signal in ("chain_signal", "rung_up"):
        summary[signal] = {"hit": 0, "miss": 0, "false_alarm": 0, "correct_quiet": 0}
    for row in scored:
        outcome = outcomes.get(row["case_id"])
        row["outcome_escalated"] = None if outcome is None else bool(outcome.get("escalated"))
        if outcome is None:
            continue
        summary["with_outcome"] += 1
        for signal in ("chain_signal", "rung_up"):
            fired, happened = row[signal], row["outcome_escalated"]
            key = "hit" if fired and happened else "miss" if happened else "false_alarm" if fired else "correct_quiet"
            summary[signal][key] += 1

    out = dict(state, results=scored, summary=summary, written=None)
    if write:
        results_dir = track_dir / "results"
        results_dir.mkdir(exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = results_dir / ("shadow-run-" + stamp + ".json")
        path.write_text(json.dumps(out, indent=2) + "\n")
        out["written"] = str(path)
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    track_dir = pathlib.Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else TRACK_DIR
    print(json.dumps(run_shadow(track_dir, write="--no-write" not in argv), indent=2))


if __name__ == "__main__":
    main()
