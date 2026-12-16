"""Evidence gate: a promoted record needs a linked source URL the engine can classify.

Red-team fix 2 (16 Dec 2026): source-class eligibility and claim truth are separate.

- Eligibility: a URL is classifiable only from DOMAIN_CLASSES (exact host or
  subdomain suffix). A record's own source_class label is a claim and never
  makes its own URL classifiable.
- Claim truth: the gate does NOT verify that a claim is true. Each result carries
  claim_verification, which reports checked=False unless the record holds an
  explicit claim_check block (result, basis, checked_by). A status of verified
  is a label and does not count as a claim check.
"""
from urllib.parse import urlparse

KNOWN_CLASSES = ("S1", "S2", "S3", "S4", "S5")

GATE_SCOPE = "source eligibility only; the gate does not verify claim truth"

CLAIM_CHECK_RESULTS = ("supported", "contradicted", "unresolved")

# Domains with a recorded known class. unknown is not classifiable.
DOMAIN_CLASSES = {
    "cisa.gov": "S1",
    "cert.europa.eu": "S1",
    "earthquake.usgs.gov": "S1",
    "usgs.gov": "S1",
    "eia.gov": "S1",
    "sec.gov": "S1",
    "justice.gov": "S1",
    "whitehouse.gov": "S1",
    "governor.maryland.gov": "S1",
    "commonsbusiness.parliament.uk": "S1",
    # Added 16 Dec 2026: same institution as commonsbusiness.parliament.uk (UK Parliament
    # committee publications); missing by omission, not added to preserve a pass.
    "committees.parliament.uk": "S1",
    # Added 16 Dec 2026: defense.gov is the official US defense department domain, an
    # obvious omission beside justice.gov and whitehouse.gov. It carries the NDS node.
    "defense.gov": "S1",
    # Added 16 Dec 2026: jcs.mil is the official Joint Chiefs of Staff domain and carries the
    # NMS node; obvious omission beside the other official government domains.
    "jcs.mil": "S1",
    "reuters.com": "S3",
    "apnews.com": "S3",
    "theguardian.com": "S3",
    "bbc.co.uk": "S3",
    "bbci.co.uk": "S3",
    "aljazeera.com": "S3",
    # Added 16 Dec 2026: challengergray.com is the configured publisher of the CEO-departure
    # calibration node (ops/calibration-indicators.json); class kept at its recorded S3.
    "challengergray.com": "S3",
    "microsoft.com": "S2",
    "cloud.google.com": "S2",
    "1password.com": "S2",
    "github.com": "S4",
    "x.com": "S5",
}


def _host(url):
    if not isinstance(url, str):
        return ""
    url = url.strip()
    try:
        parts = urlparse(url)
    except ValueError:
        return ""
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return ""
    host = parts.hostname.lower()
    return host[4:] if host.startswith("www.") else host


def linked_urls(record):
    urls = []
    for key in ("source", "url"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            urls.append(value.strip())
    for field in ("source_urls", "independent_sources", "independent_source_urls"):
        values = record.get(field) or []
        if isinstance(values, str):
            values = [values]
        for extra in values:
            if isinstance(extra, str) and extra.strip():
                urls.append(extra.strip())
    return urls


def classify_url(url, record=None):
    """Return the domain-registry class of a URL, or None.

    record is accepted for backward compatibility and ignored: a record's own
    source_class label never makes its URL classifiable.
    """
    host = _host(url)
    if not host:
        return None
    if host in DOMAIN_CLASSES:
        return DOMAIN_CLASSES[host]
    for domain, klass in DOMAIN_CLASSES.items():
        if host.endswith("." + domain):
            return klass
    return None


def claim_verification(record):
    """Report whether claim truth was checked. The gate itself never checks it."""
    check = record.get("claim_check") if isinstance(record, dict) else None
    out = {
        "checked": False,
        "result": None,
        "basis": None,
        "checked_by": None,
        "note": "claim truth not checked; " + GATE_SCOPE,
    }
    if not isinstance(check, dict):
        return out
    result = str(check.get("result") or "").strip().lower()
    basis = str(check.get("basis") or "").strip()
    by = str(check.get("checked_by") or "").strip()
    if result in CLAIM_CHECK_RESULTS and basis and by:
        out.update(checked=True, result=result, basis=basis, checked_by=by,
                   note="claim check recorded by reviewer; not performed by the gate")
    else:
        out["note"] = "claim_check incomplete (needs result, basis, checked_by); " + GATE_SCOPE
    return out


def gate(record):
    classified = []
    unclassified = []
    for url in linked_urls(record):
        klass = classify_url(url)
        if klass:
            classified.append({"url": url, "source_class": klass})
        else:
            unclassified.append(url)
    label = record.get("source_class")
    mismatches = [
        c["url"] for c in classified
        if label in KNOWN_CLASSES and c["source_class"] != label
    ]
    common = {
        "classified_sources": classified,
        "eligibility_basis": "domain registry",
        "claimed_source_class": label,
        "label_used_for_eligibility": False,
        "label_mismatch_urls": mismatches,
        "claim_verification": claim_verification(record),
        "gate_scope": GATE_SCOPE,
    }
    if classified:
        return dict(common, allowed=True, flag=None)
    reason = "no classifiable source link"
    if unclassified and label in KNOWN_CLASSES:
        reason += "; the record's own source_class label does not make its URL classifiable"
    return dict(common, allowed=False, flag="insufficient evidence", reason=reason)


def require_classifiable_source(record):
    result = gate(record)
    if not result["allowed"]:
        raise ValueError("insufficient evidence: no classifiable source link")
    return result
