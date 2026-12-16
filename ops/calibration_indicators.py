"""Calibration-class watched indicators.

These are tracked for correlation with escalation rungs. They do not move
the operations arc, the live composite, or the global escalation index.
"""
import json
import statistics
from pathlib import Path

from ops.evidence_gate import gate

INDICATORS_PATH = Path(__file__).with_name("calibration-indicators.json")


def load_indicators(path=None):
    path = Path(path) if path else INDICATORS_PATH
    if not path.exists():
        return {"indicators": []}
    return json.loads(path.read_text())


def _month_key(year, month):
    return f"{int(year):04d}-{int(month):02d}"


def _prior_months(series, month, n=12):
    keys = sorted(series)
    if month not in series:
        return []
    idx = keys.index(month)
    if idx < n:
        return []
    return [series[k] for k in keys[idx - n:idx]]


def evaluate_ceo_departure_peak(node, month):
    """Evaluate one month. A spike is above mean+2sd of the trailing 12 months, or above the prior year's same month."""
    series = {k: v for k, v in (node.get("monthly_counts") or {}).items() if isinstance(v, (int, float))}
    count = series.get(month)
    record = {
        "id": node.get("id"),
        "name": node.get("name"),
        "class": "calibration",
        "month": month,
        "count": count,
        "spike": False,
        "reasons": [],
        "moves_composite": False,
        "moves_index": False,
        "surfaced": False,
    }
    source_record = {
        "source": node.get("source"),
        "url": node.get("source"),
        "source_class": node.get("source_class", "unknown"),
    }
    checked = gate(source_record)
    record["source"] = node.get("source")
    record["evidence_gate"] = "allowed" if checked["allowed"] else "insufficient evidence"
    if not checked["allowed"]:
        record["evidence_gate_reason"] = checked.get("reason")
        return record
    if count is None:
        record["note"] = "no monthly count"
        return record

    trailing = _prior_months(series, month, 12)
    if len(trailing) == 12:
        mean = statistics.mean(trailing)
        sd = statistics.stdev(trailing)
        threshold = mean + 2 * sd
        record["trailing_12_mean"] = round(mean, 2)
        record["trailing_12_sd"] = round(sd, 2)
        record["sd_threshold"] = round(threshold, 2)
        if count > threshold:
            record["reasons"].append("above two standard deviations over the trailing 12-month mean")

    year, mon = month.split("-")
    prior_key = _month_key(int(year) - 1, mon)
    prior = series.get(prior_key)
    record["prior_year_same_month"] = prior
    if prior is not None and count > prior:
        record["reasons"].append("above the prior year's same-month count")

    record["spike"] = bool(record["reasons"])
    record["surfaced"] = record["spike"]
    return record


def calibration_report(path=None, month=None):
    data = load_indicators(path)
    surfaced = []
    evaluated = []
    for node in data.get("indicators") or []:
        if node.get("id") != "ceo-departure-peaks":
            continue
        months = [month] if month else sorted(k for k, v in (node.get("monthly_counts") or {}).items() if v is not None)
        for item_month in months:
            result = evaluate_ceo_departure_peak(node, item_month)
            evaluated.append(result)
            if result["surfaced"]:
                surfaced.append(result)
    return {
        "class": "calibration",
        "moves_composite": False,
        "moves_index": False,
        "evaluated": evaluated,
        "surfaced": surfaced,
    }
