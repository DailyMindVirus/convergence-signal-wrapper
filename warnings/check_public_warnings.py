#!/usr/bin/env python3
"""Blanket scan for public claims about cyber disruption of critical infrastructure.

Pulls recent public items from news search feeds, official statements, and a
saved snapshot of public social posts. Flags a claim when the same item says
all three of these, whoever said it:

1. cyber activity
2. disruption of critical infrastructure, such as water, food, the grid, power,
   energy, pipelines, hospitals, transport, or communications
3. a stated time window, such as "within 60 days" or "in the coming weeks"

The scan does not look up named people. Context only. It does not score, does
not write forecast-test files, and does not publish.
"""
import argparse
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOCIAL = HERE / "social-posts.jsonl"
REPORT = HERE / "last-check.md"
FLAGS = HERE / "blanket-flags.jsonl"

NEWS_QUERIES = [
    "cyber disruption critical infrastructure",
    "cyberattack water food power grid",
    "cyber attack critical infrastructure warning",
    "AI cyberattack infrastructure",
]
OFFICIAL_FEEDS = [
    ("CISA news", "https://www.cisa.gov/news.xml"),
    ("NCSC news", "https://www.ncsc.gov.uk/api/1/services/v1/news-rss-feed.xml"),
]

CYBER = re.compile(r"\bcyber(?:attack|attacks|security|[- ]?attack|[- ]?attacks)?\b|\bhack(?:ing|ers|ed)?\b", re.I)
INFRA = re.compile(
    r"critical infrastructure|water(?: supply)?|food(?: chain| supply| supply chains| supplies)?|"
    r"power grid|\bgrid\b|electricity|energy sector|pipeline|hospital|transport|telecom|"
    r"communications network|essential services",
    re.I,
)
DISRUPT = re.compile(r"disrupt|disruption|attack|knock(?:ed)? out|outage|take(?:n)? offline|shut(?:ting)? down", re.I)
WINDOW = re.compile(
    r"(?:within|in|over|during)\s+(?:the\s+)?(?:next\s+)?(?:\d+|a|one|two|three|few|several|coming)\s+"
    r"(?:business\s+)?(?:hours?|days?|weeks?|months?|years?)"
    r"|(?:next|coming)\s+(?:\d+\s+)?(?:hours?|days?|weeks?|months?|years?)"
    r"|within\s+(?:the\s+)?(?:next\s+)?(?:hours?|days?|weeks?|months?)"
    r"|by\s+(?:the\s+end\s+of\s+)?(?:january|february|march|april|may|june|july|august|september|october|november|december|\d{4})",
    re.I,
)
REPORTING_WINDOW = re.compile(
    r"(?:report|reporting|disclose|disclosure|notify|notification|ransom payment).{0,40}within",
    re.I,
)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def parse_date(value):
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def rss_items(url, source_type, source_name):
    root = ET.fromstring(fetch(url))
    out = []
    for item in root.findall("./channel/item"):
        title = item.findtext("title") or ""
        desc = item.findtext("description") or ""
        desc = re.sub(r"<[^>]+>", " ", desc)
        out.append({
            "source_type": source_type,
            "source_name": source_name,
            "title": title,
            "text": (title + " " + desc).strip(),
            "url": item.findtext("link") or "",
            "published": item.findtext("pubDate") or "",
            "published_dt": parse_date(item.findtext("pubDate")),
        })
    return out


def news_url(query, days):
    q = urllib.parse.quote(f"{query} when:{days}d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"


def social_items():
    if not SOCIAL.exists():
        return []
    out = []
    for line in SOCIAL.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        out.append({
            "source_type": "social",
            "source_name": "public X posts",
            "title": (row.get("text") or "")[:140],
            "text": row.get("text") or "",
            "url": row.get("url") or "",
            "published": row.get("created_at") or "",
            "published_dt": parse_date(row.get("created_at")),
        })
    return out


def stated_windows(text):
    windows = []
    for match in WINDOW.finditer(text):
        span = text[max(0, match.start() - 50): match.end() + 10]
        if REPORTING_WINDOW.search(span):
            continue
        windows.append(match.group(0))
    return windows


def html_to_text(html):
    import html as htmllib
    article = re.search(r"<article[\s\S]*?</article>", html, re.I)
    chunk = article.group(0) if article else html
    chunk = re.sub(r"<script[\s\S]*?</script>", " ", chunk, flags=re.I)
    chunk = re.sub(r"<style[\s\S]*?</style>", " ", chunk, flags=re.I)
    chunk = re.sub(r"</?(?:p|div|br|h[1-6]|li|section|blockquote|tr)[^>]*>", "\n\n", chunk, flags=re.I)
    chunk = re.sub(r"<[^>]+>", " ", chunk)
    chunk = htmllib.unescape(chunk)
    chunk = re.sub(r"[ \t]+", " ", chunk)
    chunk = re.sub(r"\n\s*\n+", "\n\n", chunk)
    return chunk.strip()


def resolve_google_news(url):
    """Return the publisher URL for a Google News article link, or None."""
    if "news.google.com" not in url or "/articles/" not in url:
        return None
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        page = resp.read().decode("utf-8", "replace")
    sg = re.search(r'data-n-a-sg="([^"]+)"', page)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page)
    if not sg or not ts:
        return None
    aid = url.split("/articles/")[1].split("?")[0]
    inner = json.dumps([
        "garturlreq",
        [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None, 0, 1],
         "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0],
        aid,
        int(ts.group(1)),
        sg.group(1),
    ])
    freq = json.dumps([[["Fbv4je", inner, None, "generic"]]])
    data = urllib.parse.urlencode({"f.req": freq}).encode()
    post = urllib.request.Request(
        "https://news.google.com/_/DotsSplashUi/data/batchexecute",
        data=data,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
        },
    )
    with urllib.request.urlopen(post, timeout=20) as resp:
        body = resp.read().decode("utf-8", "replace")
    found = re.search(r'https?://(?!news\.google\.com)[^"\\]+', body)
    if not found:
        return None
    return found.group(0)


def fetch_article_text(url):
    """Fetch full article text. Returns (text, status). status is full or fallback reason."""
    if not url or not url.startswith("http"):
        return None, "no url"
    target = url
    try:
        if "news.google.com" in url and "/articles/" in url:
            resolved = resolve_google_news(url)
            if not resolved:
                return None, "google news link did not resolve"
            target = resolved
        req = urllib.request.Request(target, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
            ctype = resp.headers.get("Content-Type", "")
        if resp_blocked(raw):
            return None, "blocked"
        text = raw.decode("utf-8", "replace")
        if "html" in ctype.lower() or "<html" in text[:500].lower() or "<article" in text.lower():
            text = html_to_text(text)
        text = text.strip()
        if len(text) < 80:
            return None, "page returned too little text"
        return text, "full"
    except Exception as exc:
        return None, f"error: {type(exc).__name__}"


def resp_blocked(raw):
    sample = raw[:4000].decode("utf-8", "replace").lower()
    markers = ("access denied", "captcha", "enable javascript", "attention required", "request blocked")
    return any(m in sample for m in markers) and len(raw) < 20000


def decide_text(item, fetch=fetch_article_text):
    """Use full article text when the page can be read; otherwise headline or snippet."""
    headline = item.get("text") or ""
    body, status = fetch(item.get("url") or "")
    if body and status == "full":
        # Keep the headline, but as its own paragraph so it is not glued to distant article text.
        return (headline.strip() + "\n\n" + body).strip(), "full", status
    return headline, "headline_or_snippet", status


WORD_SPAN = 100


def _word_index(text, pos):
    return len(re.findall(r"\S+", text[:pos]))


def _condition_spans(text):
    spans = {"cyber": [], "infra": [], "disrupt": [], "window": []}
    for kind, pattern in (("cyber", CYBER), ("infra", INFRA), ("disrupt", DISRUPT)):
        for match in pattern.finditer(text):
            spans[kind].append((_word_index(text, match.start()), _word_index(text, match.end())))
    for match in WINDOW.finditer(text):
        span = text[max(0, match.start() - 50): match.end() + 10]
        if REPORTING_WINDOW.search(span):
            continue
        spans["window"].append((_word_index(text, match.start()), _word_index(text, match.end()), match.group(0)))
    return spans


def _colocated(spans):
    """True when one cyber, infrastructure, disruption, and time-window match sit within WORD_SPAN words."""
    if not all(spans[k] for k in ("cyber", "infra", "disrupt", "window")):
        return False, []
    hits = []
    for window in spans["window"]:
        for cyber in spans["cyber"]:
            for infra in spans["infra"]:
                for disrupt in spans["disrupt"]:
                    starts = [cyber[0], infra[0], disrupt[0], window[0]]
                    ends = [cyber[1], infra[1], disrupt[1], window[1]]
                    if max(ends) - min(starts) <= WORD_SPAN:
                        hits.append(window[2])
    # unique, stable
    seen = []
    for hit in hits:
        if hit not in seen:
            seen.append(hit)
    return bool(seen), seen


def classify(item):
    text = item["text"] or ""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        paragraphs = [text]
    windows = []
    for paragraph in paragraphs:
        ok, found = _colocated(_condition_spans(paragraph))
        if ok:
            windows.extend(found)
    if windows:
        seen = []
        for w in windows:
            if w not in seen:
                seen.append(w)
        return True, seen
    # Across paragraph breaks, allow a bounded span of about 100 words.
    flat = re.sub(r"\s+", " ", text)
    return _colocated(_condition_spans(flat))


def in_window(item, start, end):
    dt = item["published_dt"]
    if dt is None:
        return True
    return start <= dt <= end


def main():
    parser = argparse.ArgumentParser(description="Blanket scan for timed cyber-disruption claims about critical infrastructure.")
    parser.add_argument("--days", type=int, default=14, help="Collection window in days, ending now. Default 14.")
    parser.add_argument("--start", help="Inclusive start date, YYYY-MM-DD UTC.")
    parser.add_argument("--end", help="Inclusive end date, YYYY-MM-DD UTC.")
    args = parser.parse_args()

    if args.start and args.end:
        start = datetime.fromisoformat(args.start).replace(tzinfo=timezone.utc)
        end = datetime.fromisoformat(args.end).replace(tzinfo=timezone.utc) + timedelta(days=1) - timedelta(seconds=1)
    else:
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=args.days)
    collected = []
    errors = []
    coverage = []

    for query in NEWS_QUERIES:
        url = news_url(query, args.days)
        try:
            items = rss_items(url, "news", "Google News search")
            collected.extend(items)
            coverage.append(f"news: Google News RSS, query '{query}', {len(items)} items")
        except Exception as exc:
            errors.append(f"news query failed: {query}: {exc}")

    for name, url in OFFICIAL_FEEDS:
        try:
            items = rss_items(url, "official", name)
            collected.extend(items)
            coverage.append(f"official: {name}, {len(items)} items")
        except Exception as exc:
            errors.append(f"official feed failed: {name}: {exc}")

    social = social_items()
    collected.extend(social)
    coverage.append(f"social: saved public X search snapshot, {len(social)} posts")

    seen = set()
    unique = []
    for item in collected:
        key = (item["url"] or item["text"][:180]).strip()
        if key in seen:
            continue
        seen.add(key)
        if in_window(item, start, end):
            unique.append(item)

    flags = []
    text_basis = {"full": 0, "headline_or_snippet": 0}
    from concurrent.futures import ThreadPoolExecutor

    def enrich(item):
        decided, basis, status = decide_text(item)
        return item, decided, basis, status

    with ThreadPoolExecutor(max_workers=8) as pool:
        enriched = list(pool.map(enrich, unique))

    for item, decided, basis, status in enriched:
        text_basis[basis] = text_basis.get(basis, 0) + 1
        probe = dict(item)
        probe["text"] = decided
        hit, windows = classify(probe)
        if not hit:
            continue
        flags.append({
            "source_type": item["source_type"],
            "source_name": item["source_name"],
            "published": item["published"],
            "title": item["title"],
            "url": item["url"],
            "stated_time_windows": windows,
            "text_basis": basis,
            "fetch_status": status,
            "kind": "context",
            "scored": False,
        })

    FLAGS.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in flags))

    by_type = {}
    for row in flags:
        by_type[row["source_type"]] = by_type.get(row["source_type"], 0) + 1

    lines = [
        "# Blanket public-warning scan",
        "",
        "Context only. Not a score. Not keyed to any named person.",
        "",
        f"Collection window: last {args.days} days, from {start.date().isoformat()} to {end.date().isoformat()} UTC.",
        "A flag requires cyber activity, disruption of critical infrastructure, and a stated time window in the same item.",
        "",
        f"Items scanned after deduplication: {len(unique)}",
        f"Flagged claims: {len(flags)}",
        f"Decision text: full article {text_basis.get('full', 0)}, headline or snippet fallback {text_basis.get('headline_or_snippet', 0)}",
        f"Flagged by source type: news {by_type.get('news', 0)}, official {by_type.get('official', 0)}, social {by_type.get('social', 0)}",
        "",
        "## Sources covered",
        "",
    ]
    lines.extend(f"- {line}" for line in coverage)
    if errors:
        lines.extend(["", "## Fetch errors", ""])
        lines.extend(f"- {err}" for err in errors)
    lines.extend(["", "## Flagged claims", ""])
    if not flags:
        lines.append("- none")
    for row in flags:
        window = "; ".join(row["stated_time_windows"])
        lines.append(f"- [{row['source_type']}] {row['published']} | {row['title']} | window: {window} | {row['url']}")
    REPORT.write_text("\n".join(lines) + "\n")
    print(REPORT)
    print(f"scanned={len(unique)} flagged={len(flags)} news={by_type.get('news', 0)} official={by_type.get('official', 0)} social={by_type.get('social', 0)} errors={len(errors)} full={text_basis.get('full', 0)} fallback={text_basis.get('headline_or_snippet', 0)}")


if __name__ == "__main__":
    main()
