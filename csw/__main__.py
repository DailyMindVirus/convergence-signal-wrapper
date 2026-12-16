"""CLI: python3 -m csw run --items FILE --asof YYYY-MM-DD [--dissent FILE.jsonl] [--links FILE.json] [--registry FILE.json]"""
import argparse, json, sys
from .coordinator import evaluate
from .params import load_params


def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="csw", description="Convergence signal wrapper (v0.1 draft, unvalidated)")
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--items", required=True, help="JSON file: a list of items, or an object with an 'items' list")
    ap.add_argument("--asof", required=True)
    ap.add_argument("--dissent")
    ap.add_argument("--links")
    ap.add_argument("--registry")
    ap.add_argument("--params")
    ap.add_argument("--json", action="store_true", help="print the full report as JSON")
    a = ap.parse_args(argv)
    raw = _load_json(a.items)
    items = raw["items"] if isinstance(raw, dict) else raw
    rep = evaluate(items, a.asof, params=load_params(a.params) if a.params else None,
                   registry=_load_json(a.registry) if a.registry else None,
                   dissent=_load_jsonl(a.dissent) if a.dissent else None,
                   links=_load_json(a.links) if a.links else None)
    if a.json:
        json.dump(rep, sys.stdout, indent=2)
        print()
        return 0
    S = rep["phase_scores"]
    print("as of %s | items in %d, after dedup %d | params %s" % (rep["as_of"], rep["items_in"], rep["items_after_dedup"], rep["params_sha256"][:12]))
    print("phases: " + "  ".join("%s %.1f" % (p, S[p]) for p in S))
    print("arc_raw %.1f | D %.3f L %.3f M %.3f | arc_adj %.1f | band %s | gate met %s | P6 tripwire %s"
          % (rep["arc_raw"], rep["D"], rep["L"], rep["M"], rep["arc_adj"], rep["band"], rep["gate_met"], rep["p6_tripwire"]))
    p6a = rep.get("p6a") or {}
    print("P6a %s/%s | distinct precursors %s | detected %s | arc ceiling without P6 %s | P6 item count %s"
          % (p6a.get("points"), p6a.get("max_points"), p6a.get("distinct_precursors"),
             p6a.get("detected"), rep.get("arc_ceiling_without_p6"),
             (rep.get("phase_counts") or {}).get("P6")))
    print("furthest active phase %s | verdict %s | evidence confidence %s (%.1f)" % (
        rep["furthest_active_phase"], rep["verdict"], rep["evidence_confidence"]["label"], rep["evidence_confidence"]["value"]))
    print("actor arcs: " + "  ".join("%s %.1f" % kv for kv in rep["actor_arcs"].items()))
    for t in rep["templates"]:
        print("template %s: %.1f (%s%s) input confidence %s" % (t["template"], t["score"], t["band"],
              ", shape only" if t["shape_only"] else "", t["confidence"]["label"]))
    for f in rep["falsifiers"] + rep["flags"]:
        print("note:", f)
    print(rep["wording"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
