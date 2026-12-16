"""External candidate ingestion (side door). Review queue only.

Externally collected candidates (for example records gathered by another
assistant's web research when native RSS collection cannot run) enter the
existing candidate queue marked collection_source='external'. Ingestion never
verifies, never decides and never promotes. Promotion still goes through the
existing queue decision, ops.workflow.promote, the evidence gate and
ops.__main__.approve. External batches are logged in their own table and
reported separately from native RSS feed health.
"""
import datetime as dt, hashlib, json, os, re, urllib.parse
from csw.items import integrity_scan
from ops.evidence_gate import classify_url

KNOWN_CLASSES = ('S1', 'S2', 'S3', 'S4', 'S5')
# Fields an external record may not set. They are stripped and the guard is recorded.
DECISION_FIELDS = ('decision', 'decision_reason', 'decided_at', 'promoted', 'promote', 'promotion',
                   'approved', 'approval', 'review', 'reviewer', 'review_basis', 'reviewed_at',
                   'verification_basis', 'verified', 'event_key', 'allow_duplicate', 'duplicate_reason',
                   'queue_decision_reason', 'queue_decided_at')
# Markers of a known contaminated payload. A record containing one is rejected and its text is not stored.
# The built-in markers are kept as SHA-256 digests of lowercase words so the marker text is not reproduced
# in this repository. CSW_BLOCKED_MARKERS (comma-separated) adds plain substring markers for a local run.
BLOCKED_MARKER_SHA256 = frozenset((
    '9402c830b3f57a6f452d0f2db900a225adbd58e2cccb18214135869cc46d4e70',
    '93dbf6365e4f609a767e1a0d7e9de3b3e31deece8ffd2d282a149dd089ffeb05',
))
EXTRA_BLOCKED_MARKERS = tuple(m.strip().lower() for m in os.environ.get('CSW_BLOCKED_MARKERS', '').split(',') if m.strip())


def has_blocked_marker(text):
    low = (text or '').lower()
    if any(m in low for m in EXTRA_BLOCKED_MARKERS):
        return True
    return any(hashlib.sha256(w.encode('utf-8')).hexdigest() in BLOCKED_MARKER_SHA256 for w in re.findall(r'[a-z0-9]+', low))
ALIASES = {
    'url': ('url', 'source_url', 'source', 'link'),
    'title': ('title', 'headline'),
    'publication_date': ('publication_date', 'published_date', 'published', 'pub_date'),
    'event_date': ('event_date', 'occurred', 'event_occurred'),
    'summary': ('summary', 'description', 'notes', 'note', 'excerpt'),
    'source_class': ('source_class', 'evidence_class'),
    'collector': ('collector', 'collected_by'),
    'collection_method': ('collection_method', 'method'),
    'collected_at': ('collected_at', 'retrieved_at', 'accessed_at'),
}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def ensure_tables(c):
    c.execute('CREATE TABLE IF NOT EXISTS external_ingest(seq INTEGER PRIMARY KEY, batch_id TEXT, ingested_at TEXT, '
              'collector TEXT, collection_method TEXT, input_sha256 TEXT, received INTEGER, accepted INTEGER, '
              'already_queued INTEGER, rejected INTEGER, guards TEXT, errors TEXT)')


def _pick(record, key):
    for name in ALIASES[key]:
        value = record.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _date(value, label):
    if value is None:
        return None
    try:
        return dt.date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        raise ValueError(label + ' is not an ISO date')


def _clean(text, limit=2000):
    return re.sub(r'\s+', ' ', text or '').strip()[:limit]


def load_batch(raw):
    """Accept a list, {"items": [...]}, {"candidates": [...]} or {"drafts": [...]}; return (meta, records)."""
    if isinstance(raw, list):
        return {}, raw
    if isinstance(raw, dict):
        for key in ('items', 'candidates', 'drafts', 'records'):
            if isinstance(raw.get(key), list):
                meta = {k: v for k, v in raw.items() if k != key and isinstance(v, (str, int, float, bool)) }
                return meta, raw[key]
    raise ValueError('external batch must be a list or an object with items/candidates/drafts/records')


def normalize_record(record, batch, ingested_at):
    """Return (candidate, guards). Raises ValueError to reject. Never sets a decision or verified status."""
    if not isinstance(record, dict):
        raise ValueError('record is not an object')
    guards = []
    url = _pick(record, 'url')
    parts = urllib.parse.urlsplit(url or '')
    if parts.scheme.lower() not in ('http', 'https') or not parts.hostname:
        raise ValueError('source URL (http or https) required')
    title = _clean(_pick(record, 'title'), 500)
    if not title:
        raise ValueError('title required')
    summary = _clean(_pick(record, 'summary'))
    text = ' '.join([title, summary, _clean(record.get('label') or record.get('provenance_note') or '')])
    if has_blocked_marker(text):
        raise ValueError('blocked payload marker; record text not stored')
    integrity = integrity_scan(text)
    if integrity['quarantine']:
        raise ValueError('integrity quarantine; record text not stored')
    collector = _pick(record, 'collector') or batch.get('collector')
    method = _pick(record, 'collection_method') or batch.get('collection_method')
    if not collector or not method:
        raise ValueError('collector and collection_method required (record or batch level)')
    publication_date = _date(_pick(record, 'publication_date'), 'publication_date')
    event_date = _date(_pick(record, 'event_date'), 'event_date')
    warnings = []
    if publication_date and event_date and event_date > publication_date:
        warnings.append('event_date after publication_date')
    claimed_status = record.get('status')
    if claimed_status not in (None, '', 'unverified'):
        guards.append({'guard': 'no_auto_verify', 'field': 'status', 'claimed': str(claimed_status)[:40], 'forced': 'unverified'})
    for field in DECISION_FIELDS:
        if field in record and record[field] not in (None, '', False, [], {}):
            guards.append({'guard': 'no_auto_promote', 'field': field, 'action': 'stripped'})
    claimed_class = _pick(record, 'source_class')
    # The collector's class label is a claim. The queue keeps only a class the evidence gate's
    # domain list recognises; otherwise unknown, and the analyst classifies at promotion.
    domain_class = classify_url(url)
    source_class = domain_class or 'unknown'
    if claimed_class and claimed_class != source_class:
        guards.append({'guard': 'source_class_claim_not_trusted', 'claimed': claimed_class[:20], 'queued': source_class})
    ident = 'ext-' + hashlib.sha256(url.encode()).hexdigest()[:20]
    provenance = {
        'collection_source': 'external',
        'source_url': url,
        'collector': str(collector)[:200],
        'collection_method': str(method)[:200],
        'collected_at': _pick(record, 'collected_at') or batch.get('collected_at'),
        'ingested_at': ingested_at,
        'batch_id': batch.get('batch_id'),
        'input_sha256': batch.get('input_sha256'),
        'original_id': str(record.get('id'))[:120] if record.get('id') is not None else None,
        'publication_date': publication_date,
        'event_date': event_date,
        'claimed_source_class': claimed_class,
        'claimed_status': claimed_status,
        'label': _clean(str(record.get('label') or batch.get('label') or ''), 300) or None,
        'theater': record.get('theater') if isinstance(record.get('theater'), str) else None,
        'country': record.get('country') if isinstance(record.get('country'), str) else None,
        'warnings': warnings,
        'guards_fired': guards,
    }
    candidate = dict(id=ident, title=title, url=url, published=publication_date, summary=summary,
                     feed='external', region=batch.get('region') or 'external', source_class=source_class,
                     integrity=integrity, collection_source='external', provenance=provenance)
    return candidate, guards


def _counts(c):
    return tuple(c.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in ('reviews', 'decisions', 'health'))


def ingest(c, raw, collector=None, collection_method=None, label=None, input_bytes=None, commit=True):
    """Queue externally collected candidates. Returns a summary. No decision, review or health row is written."""
    from ops.__main__ import duplicate_matches, load_reference_records, _candidate_urls
    ensure_tables(c)
    meta, records = load_batch(raw)
    ingested_at = now()
    batch = dict(meta)
    if collector: batch['collector'] = collector
    if collection_method: batch['collection_method'] = collection_method
    if label: batch['label'] = label
    blob = input_bytes if input_bytes is not None else json.dumps(raw, sort_keys=True).encode()
    batch['input_sha256'] = hashlib.sha256(blob).hexdigest()
    batch['batch_id'] = 'ext-batch-' + ingested_at.replace(':', '').replace('-', '')[:15] + '-' + batch['input_sha256'][:8]
    before = _counts(c)
    references = load_reference_records()
    queued_urls = {}
    for r in c.execute('SELECT id, payload FROM candidates'):
        for u in _candidate_urls(json.loads(r['payload'])):
            queued_urls.setdefault(u, r['id'])
    summary = {'batch_id': batch['batch_id'], 'collection_source': 'external', 'received': len(records),
               'accepted': [], 'already_queued': [], 'rejected': [], 'guards_fired': 0,
               'hard_duplicates': 0, 'possible_duplicates': 0, 'decisions_written': 0, 'reviews_written': 0,
               'promoted': 0, 'verified': 0}
    all_guards = []
    for n, record in enumerate(records):
        try:
            candidate, guards = normalize_record(record, batch, ingested_at)
        except ValueError as e:
            summary['rejected'].append({'index': n, 'reason': str(e)})
            continue
        if c.execute('SELECT 1 FROM candidates WHERE id=?', (candidate['id'],)).fetchone():
            summary['already_queued'].append(candidate['id'])
            continue
        matches = duplicate_matches(candidate, references)
        for u in _candidate_urls(candidate):
            if u in queued_urls and queued_urls[u] != candidate['id']:
                matches.append({'list': 'queue', 'id': queued_urls[u], 'matched_on': ['url'], 'match': 'possible duplicate'})
        hard = [m for m in matches if m.get('match') != 'possible duplicate']
        if hard: summary['hard_duplicates'] += 1
        elif matches: summary['possible_duplicates'] += 1
        candidate['provenance']['duplicate_screen_at_ingest'] = matches
        c.execute('INSERT INTO candidates VALUES(?,?,?)', (candidate['id'], json.dumps(candidate), ingested_at))
        for u in _candidate_urls(candidate):
            queued_urls.setdefault(u, candidate['id'])
        summary['accepted'].append(candidate['id'])
        summary['guards_fired'] += len(guards)
        all_guards.extend(dict(g, candidate_id=candidate['id']) for g in guards)
    if _counts(c) != before:
        c.rollback()
        raise RuntimeError('external ingestion attempted to write a review, decision or health row; rolled back')
    c.execute('INSERT INTO external_ingest(batch_id,ingested_at,collector,collection_method,input_sha256,received,accepted,already_queued,rejected,guards,errors) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
              (batch['batch_id'], ingested_at, batch.get('collector'), batch.get('collection_method'), batch['input_sha256'],
               len(records), len(summary['accepted']), len(summary['already_queued']), len(summary['rejected']),
               json.dumps(all_guards), json.dumps(summary['rejected'])))
    summary['guards'] = all_guards
    if commit:
        c.commit()
    return summary


def external_queue(c):
    from ops.__main__ import queue_rows
    return [x for x in queue_rows(c) if x.get('collection_source') == 'external']


def external_collection_report(c, asof=None, start=None):
    """External collection status, kept apart from native RSS feed health."""
    has = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='external_ingest'").fetchone()
    batches = []
    if has:
        for r in c.execute('SELECT batch_id,ingested_at,collector,collection_method,received,accepted,already_queued,rejected FROM external_ingest ORDER BY seq'):
            day = r['ingested_at'][:10]
            if (start is None or day >= start) and (asof is None or day <= asof):
                batches.append(dict(r))
    queued = [json.loads(r['payload']) for r in c.execute('SELECT payload FROM candidates')]
    queued = [x for x in queued if x.get('collection_source') == 'external']
    from ops.__main__ import latest_decisions
    decisions = latest_decisions(c)
    states = {'pending': 0, 'approve': 0, 'reject': 0}
    for x in queued:
        d = decisions.get(x['id'])
        states[d['decision'] if d else 'pending'] += 1
    promoted = 0
    for r in c.execute('SELECT payload FROM reviews'):
        if json.loads(r['payload']).get('collection_source') == 'external':
            promoted += 1
    return {'batches': batches, 'queued_candidates': len(queued), 'queue_decisions': states,
            'promoted_reviews': promoted,
            'note': 'External collection is reported apart from native RSS feed health and never counts toward fresh_success.'}
