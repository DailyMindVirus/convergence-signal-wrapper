"""Evidence gate: a promoted record needs a linked source URL the engine can classify."""
from urllib.parse import urlparse

KNOWN_CLASSES = ("S1", "S2", "S3", "S4", "S5")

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
    "reuters.com": "S3",
    "apnews.com": "S3",
    "theguardian.com": "S3",
    "bbc.co.uk": "S3",
    "bbci.co.uk": "S3",
    "aljazeera.com": "S3",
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
    host = _host(url)
    if not host:
        return None
    if host in DOMAIN_CLASSES:
        return DOMAIN_CLASSES[host]
    for domain, klass in DOMAIN_CLASSES.items():
        if host.endswith("." + domain):
            return klass
    # A linked URL whose own record carries a known class is classifiable.
    if record is not None:
        klass = record.get("source_class")
        if klass in KNOWN_CLASSES:
            primary = []
            for key in ("source", "url"):
                value = record.get(key)
                if isinstance(value, str):
                    primary.append(value.strip())
            if url.strip() in primary:
                return klass
    return None


def gate(record):
    classified = []
    for url in linked_urls(record):
        klass = classify_url(url, record)
        if klass:
            classified.append({"url": url, "source_class": klass})
    if classified:
        return {"allowed": True, "flag": None, "classified_sources": classified}
    return {
        "allowed": False,
        "flag": "insufficient evidence",
        "classified_sources": [],
        "reason": "no classifiable source link",
    }


def require_classifiable_source(record):
    result = gate(record)
    if not result["allowed"]:
        raise ValueError("insufficient evidence: no classifiable source link")
    return result
