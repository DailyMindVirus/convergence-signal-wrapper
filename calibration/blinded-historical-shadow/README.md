# Blinded historical shadow run (calibration track)

Added 16 Dec 2026 as red-team fix 4.

Status: **dataset not built.** No local historical case set fits this track, and no cases were invented. See manifest.json for the files that were reviewed and why they were not used.

What it is: a parallel calibration track. ops/calibration_track.py scores each historical case blind with the same theater scorer, then compares to sealed outcomes. It reports hits, misses, false alarms and correct quiet periods for the chain signal and for rung_up.

What it is not: a gate. The three-theater chain and the documented-action rung rule run without waiting for this track. It does not change live scoring, the composite or the recorded index. Results stay in results/ and are kept apart from scores.

Run: `python3 -m ops.calibration_track` (prints status; with no dataset it returns "dataset not built" and writes nothing).
