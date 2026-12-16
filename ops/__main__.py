"""Operational collection and analyst review. No automatic incident attribution."""
import argparse, datetime as dt, hashlib, json, pathlib, sqlite3, urllib.request, urllib.parse, xml.etree.ElementTree as ET, email.utils, html, re
from csw.coordinator import evaluate
from csw.items import validate, integrity_scan
from csw.params import load_params
from csw.precursor import PRECURSORS
ROOT=pathlib.Path(__file__).resolve().parents[1]
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def load(p): return json.loads(pathlib.Path(p).read_text())
def dump(p,x):
 p=pathlib.Path(p); p.parent.mkdir(parents=True,exist_ok=True); tmp=p.with_suffix(p.suffix+'.tmp'); tmp.write_text(json.dumps(x,indent=2,ensure_ascii=False)); tmp.replace(p)
def dbopen(p):
 p=pathlib.Path(p); p.parent.mkdir(parents=True,exist_ok=True); c=sqlite3.connect(p); c.row_factory=sqlite3.Row
 c.executescript('''CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY, payload TEXT, first_seen TEXT); CREATE TABLE IF NOT EXISTS reviews(seq INTEGER PRIMARY KEY, event_key TEXT, payload TEXT, reviewed_at TEXT); CREATE TABLE IF NOT EXISTS health(seq INTEGER PRIMARY KEY, feed TEXT, checked TEXT, ok INTEGER, count INTEGER, error TEXT); CREATE TABLE IF NOT EXISTS decisions(seq INTEGER PRIMARY KEY, candidate_id TEXT, decision TEXT, reason TEXT, decided_at TEXT);'''); return c
def clean(s): return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',s or ''))).strip()[:2000]
def parse_feed(raw,feed):
 if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper(): raise ValueError('DTD prohibited')
 root=ET.fromstring(raw); out=[]
 for e in root.findall('.//item')+root.findall('.//{*}entry'):
  def val(*names):
   for n in names:
    x=e.find('{*}'+n)
    if x is not None and x.text: return x.text
   return ''
  url=val('link'); link=e.find('{*}link')
  if not url and link is not None: url=link.get('href','')
  if urllib.parse.urlparse(url).scheme not in ('http','https'): continue
  title=clean(val('title')); stamp=val('pubDate','published','updated'); desc=clean(val('description','summary'))
  if not title: continue
  try: published=email.utils.parsedate_to_datetime(stamp).date().isoformat()
  except Exception:
   try: published=dt.date.fromisoformat(stamp[:10]).isoformat()
   except ValueError: published=None
  ident=hashlib.sha256(url.encode()).hexdigest()[:24]
  row=dict(id=ident,title=title,url=url,published=published,summary=desc,feed=feed['id'],region=feed['region'],source_class=feed['source_class'],integrity=integrity_scan(title+' '+desc))
  if not passes_feed_filter(row, feed): continue
  sectors=matched_sectors(row, feed)
  if sectors: row['matched_sectors']=sectors
  out.append(row)
 return out

INCIDENT_KEYWORDS = (
 "cyber", "cybersecurity", "cyberattack", "cyber attack", "hack", "hacked", "hacking", "ransomware",
 "breach", "intrusion", "malware", "outage", "offline", "shutdown", "shut down",
 "data leak", "ddos", "denial of service", "phishing", "wiper",
)
SECTOR_TERMS = {
 "government": ("government", "ministry", "agency", "federal", "municipal"),
 "finance": ("finance", "bank", "banking", "payment"),
 "energy": ("energy", "power grid", "electric", "oil", "utility"),
 "health": ("health", "hospital", "clinic"),
 "technology": ("technology", "software", "cloud", "telecom"),
 "shipping": ("shipping", "port", "maritime"),
 "aviation": ("aviation", "airport", "airline"),
 "water": ("water",),
 "food": ("food", "grocery"),
 "retail": ("retail",),
 "education": ("university", "school", "education"),
}

def _feed_text(row):
 return ((row.get("title") or "") + " " + (row.get("summary") or "")).lower()

def _whole_word(term, text):
 term = str(term).strip().lower()
 if not term:
  return False
 return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text) is not None

def matched_sectors(row, feed):
 wanted = feed.get("sectors") or list(SECTOR_TERMS)
 text = _feed_text(row)
 found = []
 for sector in wanted:
  terms = SECTOR_TERMS.get(sector, (sector,))
  if any(_whole_word(term, text) for term in terms):
   found.append(sector)
 return found

def passes_feed_filter(row, feed):
 """General news feeds keep incident-shaped items only.

 A feed with incident_filter keeps an item only when it contains an incident keyword.
 If that feed also sets require_sector, the item must mention one of the listed sectors.
 Specialist feeds without incident_filter are unchanged.
 """
 if not feed.get("incident_filter"):
  return True
 text = _feed_text(row)
 keywords = feed.get("keywords") or INCIDENT_KEYWORDS
 if not any(_whole_word(k, text) for k in keywords):
  return False
 if feed.get("require_sector"):
  if not matched_sectors(row, feed):
   return False
 return True

def _norm_url(url):
 if not isinstance(url, str):
  return ""
 url = url.strip()
 if not url:
  return ""
 parts = urllib.parse.urlsplit(url)
 if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
  return ""
 host = parts.hostname.lower()
 path = (parts.path or "").rstrip("/")
 query = parts.query
 scheme = parts.scheme.lower()
 return scheme + "://" + host + path + (("?" + query) if query else "")

def _norm_title(title):
 return re.sub(r"\s+", " ", (title or "").strip().lower())

def load_reference_records(paths=None):
 if paths is None:
  paths = [
   ROOT / "ops" / "reference" / "baseline-85.json",
   ROOT / "ops" / "reference" / "live-90.json",
  ]
 records = []
 for path in paths:
  path = pathlib.Path(path)
  if not path.exists():
   continue
  raw = load(path)
  items = raw["items"] if isinstance(raw, dict) and "items" in raw else raw
  label = path.name
  for item in items:
   records.append((label, item))
 return records

def duplicate_matches(candidate, references):
 """Match a candidate or reviewed record to the 85-item baseline or the 90-record list."""
 urls = set()
 for key in ("url", "source"):
  n = _norm_url(candidate.get(key))
  if n:
   urls.add(n)
 for field in ("source_urls", "independent_sources", "independent_source_urls"):
  values = candidate.get(field) or []
  if isinstance(values, str):
   values = [values]
  for extra in values:
   n = _norm_url(extra)
   if n:
    urls.add(n)
 title = _norm_title(candidate.get("title"))
 cid = candidate.get("id")
 matches = []
 for label, item in references:
  reasons = []
  item_urls = set()
  for key in ("url", "source"):
   n = _norm_url(item.get(key))
   if n:
    item_urls.add(n)
  for field in ("source_urls", "independent_sources", "independent_source_urls"):
   values = item.get(field) or []
   if isinstance(values, str):
    values = [values]
   for extra in values:
    n = _norm_url(extra)
    if n:
     item_urls.add(n)
  if urls & item_urls:
   reasons.append("url")
  if title and title == _norm_title(item.get("title")):
   reasons.append("title")
  if cid and cid == item.get("id"):
   reasons.append("id")
  if reasons:
   hard = any(r in ("title", "id") for r in reasons)
   matches.append({
    "list": label,
    "id": item.get("id"),
    "matched_on": reasons,
    "match": "duplicate" if hard else "possible duplicate",
   })
 # Red-team fix 3 (16 Dec 2026): semantic suggestions on actor, target, place, date and type.
 # Always possible duplicates; exact title or id rules alone make a hard duplicate.
 from ops.semantic_dedupe import semantic_matches
 by_key = {(m["list"], m["id"]): m for m in matches}
 for sm in semantic_matches(candidate, references):
  existing = by_key.get((sm["list"], sm["id"]))
  if existing is not None:
   existing["semantic_matched_on"] = sm["semantic_matched_on"]
   continue
  matches.append(sm)
 return matches

def record_decision(c, candidate_id, decision, reason):
 decision = (decision or "").strip().lower()
 reason = (reason or "").strip()
 if decision not in ("approve", "reject"):
  raise ValueError("decision must be approve or reject")
 if not reason:
  raise ValueError("analyst reason is required")
 row = c.execute("SELECT id FROM candidates WHERE id=?", (candidate_id,)).fetchone()
 if row is None:
  raise ValueError("unknown candidate id")
 c.execute(
  "INSERT INTO decisions(candidate_id, decision, reason, decided_at) VALUES(?,?,?,?)",
  (candidate_id, decision, reason, now()),
 )
 c.commit()
 return {"candidate_id": candidate_id, "decision": decision, "reason": reason}

def latest_decisions(c):
 rows = c.execute(
  "SELECT candidate_id, decision, reason, decided_at FROM decisions WHERE seq IN (SELECT max(seq) FROM decisions GROUP BY candidate_id)"
 ).fetchall()
 return {r["candidate_id"]: {"decision": r["decision"], "reason": r["reason"], "decided_at": r["decided_at"]} for r in rows}

def queue_rows(c, references=None):
 if references is None:
  references = load_reference_records()
 decisions = latest_decisions(c)
 out = []
 seen_urls = {}
 for r in c.execute("SELECT * FROM candidates ORDER BY first_seen DESC"):
  item = dict(json.loads(r["payload"]), first_seen=r["first_seen"])
  matches = duplicate_matches(item, references)
  urls = _candidate_urls(item)
  earlier = None
  for u in urls:
   if u in seen_urls and seen_urls[u] != item.get("id"):
    earlier = seen_urls[u]
    break
  if earlier:
   matches.append({"list": "queue", "id": earlier, "matched_on": ["url"], "match": "possible duplicate"})
  for u in urls:
   seen_urls.setdefault(u, item.get("id"))
  hard = [m for m in matches if m.get("match") != "possible duplicate"]
  possible = [m for m in matches if m.get("match") == "possible duplicate"]
  item["duplicate"] = bool(hard)
  item["possible_duplicate"] = bool(possible)
  item["duplicate_matches"] = matches
  item["counts_as_new"] = not hard
  decided = decisions.get(item.get("id"))
  item["decision"] = decided["decision"] if decided else None
  item["decision_reason"] = decided["reason"] if decided else None
  item["decided_at"] = decided["decided_at"] if decided else None
  out.append(item)
 return out
def queue(c, references=None):
 return queue_rows(c, references)

def decide(c, candidate_id, decision, reason):
 return record_decision(c, candidate_id, decision, reason)

def _candidate_urls(item):
 urls = set()
 for key in ("url", "source"):
  n = _norm_url(item.get(key))
  if n:
   urls.add(n)
 for field in ("source_urls", "independent_sources", "independent_source_urls"):
  values = item.get(field) or []
  if isinstance(values, str):
   values = [values]
  for extra in values:
   n = _norm_url(extra)
   if n:
    urls.add(n)
 return urls

def review_duplicate_matches(c, x):
 matches = duplicate_matches(x, load_reference_records())
 linked = x.get("candidate_id")
 candidates = []
 for r in c.execute("SELECT * FROM candidates ORDER BY first_seen, id"):
  candidates.append(json.loads(r["payload"]))
 origin = None
 if linked:
  for candidate in candidates:
   if candidate.get("id") == linked and x.get("id") == "C-" + linked and x.get("source") == candidate.get("url"):
    origin = candidate
    break
 if origin is not None:
  merged = dict(x)
  for field in ("source_urls", "independent_sources", "independent_source_urls"):
   values = []
   for src in (x, origin):
    extra = src.get(field) or []
    if isinstance(extra, str):
     extra = [extra]
    values.extend(extra)
   merged[field] = values
  origin_matches = duplicate_matches(origin, load_reference_records())
  # Keep a hard match on the originating candidate id or title even if the draft id differs.
  seen = {(m.get("list"), m.get("id"), tuple(m.get("matched_on") or [])) for m in matches}
  matches = list(matches)
  for m in origin_matches:
   key = (m.get("list"), m.get("id"), tuple(m.get("matched_on") or []))
   if key not in seen:
    matches.append(m)
    seen.add(key)
  review_urls = _candidate_urls(merged)
 else:
  review_urls = _candidate_urls(x)
 for candidate in candidates:
  if origin is not None and candidate.get("id") == origin.get("id"):
   continue
  if review_urls & _candidate_urls(candidate):
   matches.append({"list": "queue", "id": candidate.get("id"), "matched_on": ["url"], "match": "possible duplicate"})
 return matches

def collect(c,feeds):
 for f in feeds:
  try:
   req=urllib.request.Request(f['url'],headers={'User-Agent':'CSW-Operations/0.1 (public RSS reader)'})
   with urllib.request.urlopen(req,timeout=15) as r: raw=r.read(4_000_001)
   if len(raw)>4_000_000: raise ValueError('feed too large')
   rows=parse_feed(raw,f)
   for x in rows: c.execute('INSERT OR IGNORE INTO candidates VALUES(?,?,?)',(x['id'],json.dumps(x),now()))
   c.execute('INSERT INTO health(feed,checked,ok,count,error) VALUES(?,?,?,?,?)',(f['id'],now(),1,len(rows),''))
  except Exception as e: c.execute('INSERT INTO health(feed,checked,ok,count,error) VALUES(?,?,?,?,?)',(f['id'],now(),0,0,str(e)[:500]))
  c.commit()
def approve(c,rows):
 try:
  _approve(c, rows)
  c.commit()
 except Exception:
  c.rollback()
  raise

def _review_candidate_id(x):
 ident = x.get('candidate_id')
 if isinstance(ident, str) and ident.strip():
  return ident.strip()
 return None

def _reviewed_candidate_ids(c):
 out = {}
 for r in c.execute('SELECT event_key,payload FROM reviews'):
  ident = _review_candidate_id(json.loads(r['payload']))
  if ident:
   out.setdefault(ident, r['event_key'])
 return out

def _approve(c,rows):
 allowed={t for p in load_params()['phases'].values() for t in p['tags']}|{x[1] for x in PRECURSORS}
 # One review per candidate (16 Dec 2026): direct approval, batch promotion and the
 # interactive form all end here, so a second review of a queue candidate is refused
 # whatever event key it carries.
 reviewed = _reviewed_candidate_ids(c)
 batch = set()
 for x in rows:
  ident = _review_candidate_id(x)
  if ident:
   if ident in reviewed:
    raise ValueError('candidate ' + ident + ' already has a review entry (event key ' + str(reviewed[ident]) + '); a second review is blocked')
   if ident in batch:
    raise ValueError('candidate ' + ident + ' appears twice in this batch; one review per candidate')
   batch.add(ident)
 for x in rows:
  validate(x)
  for k in ('known_date','event_date'): dt.date.fromisoformat(x[k])
  if x['event_date']>x['known_date']: raise ValueError('event date after knowledge date')
  if not x.get('event_key') or not x.get('reviewer') or not x.get('review_basis'): raise ValueError('event_key, reviewer, review_basis required')
  if x['source_class'] not in ('S1','S2','S3','S4','S5','unknown'): raise ValueError('invalid source class')
  if urllib.parse.urlparse(x['source']).scheme not in ('https','http'): raise ValueError('source URL required')
  if integrity_scan(x['title']+' '+x.get('notes',''))['quarantine']: raise ValueError('quarantined content')
  if x['status']=='verified' and not x.get('verification_basis'): raise ValueError('verification basis required')
  if x['kind']=='incident' and not set(x['tags'])&allowed: raise ValueError('no scoring tag')
  matches = review_duplicate_matches(c, x)
  hard = [m for m in matches if m.get("match") != "possible duplicate"]
  possible = [m for m in matches if m.get("match") == "possible duplicate"]
  if hard and not x.get('allow_duplicate'):
   raise ValueError('duplicate of existing baseline or live list: ' + ', '.join(m['id'] or '' for m in hard))
  if x.get('allow_duplicate') and hard and not str(x.get('duplicate_reason') or '').strip():
   raise ValueError('duplicate override requires reason')
  stored = dict(x)
  if possible:
   stored["possible_duplicate"] = True
   stored["possible_duplicate_matches"] = possible
  if hard:
   stored["duplicate"] = True
  c.execute('INSERT INTO reviews(event_key,payload,reviewed_at) VALUES(?,?,?)',(x['event_key'],json.dumps(stored),now()))
def report(c,asof,days,out,feeds):
 start=(dt.date.fromisoformat(asof)-dt.timedelta(days=days-1)).isoformat(); cutoff=asof+'T23:59:59.999999+00:00'
 rows=[json.loads(r['payload']) for r in c.execute('SELECT payload FROM reviews WHERE reviewed_at<=? AND seq IN (SELECT max(seq) FROM reviews WHERE reviewed_at<=? GROUP BY event_key)',(cutoff,cutoff))]; rows=[x for x in rows if start<=x['known_date']<=asof]
 health=[dict(r) for r in c.execute('SELECT * FROM health WHERE seq IN (SELECT max(seq) FROM health WHERE checked<=? GROUP BY feed)',(cutoff,))]; fresh=[h for h in health if h['ok'] and h['checked'][:10]==asof and h['feed'] in {f['id'] for f in feeds}]
 from ops.evidence_gate import gate
 scored=[]; insufficient=[]
 for x in rows:
  checked=gate(x)
  if checked['allowed']:
   scored.append(x)
  else:
   flagged=dict(x); flagged['evidence_gate']='insufficient evidence'; flagged['evidence_gate_reason']=checked['reason']; insufficient.append(flagged)
 full=evaluate(scored,asof); verified=evaluate([x for x in scored if x['status']=='verified'],asof)
 rows=scored
 result={'asof':asof,'window_start':start,'collection':{'configured':len(feeds),'fresh_success':len(fresh),'health':health,'reviewed_events':len(rows),'countries':sorted({x['country'] for x in rows}),'coverage_note':'Feed availability is not global incident coverage.'},'assessment_status':'REVIEW REQUIRED' if rows and len(fresh)==len(feeds) else 'INSUFFICIENT COLLECTION','engine':full,'verified_only':verified,'phase_review_flags':[p for p,v in full['phase_scores'].items() if v>=75],'wording':full['wording'],'insufficient_evidence':[{'id':x.get('id'),'event_key':x.get('event_key'),'flag':'insufficient evidence','reason':x.get('evidence_gate_reason')} for x in insufficient]}
 from ops.calibration_indicators import calibration_report
 result['calibration_indicators']=calibration_report()
 from ops.external_ingest import external_collection_report
 result['external_collection']=external_collection_report(c,asof,start)
 dump(out,result); print(json.dumps({'status':result['assessment_status'],'score':full['arc_adj'],'band':full['band'],'verified_score':verified['arc_adj'],'reviewed':len(rows),'fresh_feeds':len(fresh),'configured':len(feeds)},indent=2))
def main():
 p=argparse.ArgumentParser(); p.add_argument('--db',default='runtime/csw.sqlite'); p.add_argument('--feeds',default=str(ROOT/'ops/feeds.json')); sub=p.add_subparsers(dest='cmd',required=True)
 sub.add_parser('collect'); d=sub.add_parser('draft'); d.add_argument('--out',default='runtime/drafts.json'); m=sub.add_parser('promote'); m.add_argument('file',nargs='?'); m.add_argument('--interactive',action='store_true'); m.add_argument('--id'); m.add_argument('--dry-run',action='store_true'); cycle=sub.add_parser('cycle'); cycle.add_argument('--outdir',default='runtime/snapshots'); q=sub.add_parser('queue'); q.add_argument('--out',default='runtime/queue.json'); q.add_argument('--decide', choices=['approve','reject']); q.add_argument('--id'); q.add_argument('--reason'); a=sub.add_parser('approve'); a.add_argument('file'); ext=sub.add_parser('ingest-external',help='queue externally collected JSON candidates for review; never verifies or promotes'); ext.add_argument('file'); ext.add_argument('--collector'); ext.add_argument('--method',dest='collection_method'); ext.add_argument('--label'); ext.add_argument('--dry-run',action='store_true'); ext.add_argument('--out',default='runtime/external-queue.json'); xq=sub.add_parser('external-queue'); xq.add_argument('--out',default='runtime/external-queue.json'); r=sub.add_parser('report'); r.add_argument('--asof',default=dt.datetime.now(dt.timezone.utc).date().isoformat()); r.add_argument('--days',type=int,default=30); r.add_argument('--out',default='runtime/report.json'); args=p.parse_args(); c=dbopen(args.db); feeds=load(args.feeds)
 with c:
  if args.cmd=='collect': collect(c,feeds)
  elif args.cmd=='queue':
   if args.decide:
    if not args.id: raise SystemExit('queue --decide requires --id')
    record_decision(c, args.id, args.decide, args.reason)
   elif args.id or args.reason:
    raise SystemExit('--id and --reason require --decide')
   dump(args.out, queue_rows(c))
  elif args.cmd=='draft':
   from ops.workflow import draft
   dump(args.out, [draft(x) for x in queue_rows(c) if x.get('decision')=='approve' and not x.get('integrity', {}).get('quarantine')])
  elif args.cmd=='promote':
   from ops.workflow import promote
   if args.interactive:
    if args.file or not args.id: p.error('interactive promotion requires --id and no file')
    from ops.interactive import complete
    candidate=next((x for x in queue_rows(c) if x['id']==args.id),None)
    if candidate is None: p.error('unknown candidate id')
    for prior in c.execute('SELECT payload FROM reviews'):
     if json.loads(prior['payload']).get('candidate_id')==args.id:
      raise SystemExit('candidate ' + args.id + ' already has a review entry; a second interactive promotion is blocked')
    try: rows=[complete(candidate)]
    except (EOFError,KeyboardInterrupt): raise SystemExit('promotion cancelled')
   else:
    if not args.file or args.id: p.error('batch promotion requires a file and no --id')
    x=load(args.file); rows=x['items'] if isinstance(x,dict) else x
   if args.dry_run:
    def preview(conn, records):
     conn.execute('SAVEPOINT promotion_preview')
     try: _approve(conn,records)
     finally:
      conn.execute('ROLLBACK TO promotion_preview'); conn.execute('RELEASE promotion_preview')
    promote(c,rows,preview,queue_rows)
    print('Dry run passed; no review committed.')
   else: promote(c,rows,approve,queue_rows)
  elif args.cmd=='cycle':
   collect(c, feeds)
   stamp=dt.datetime.now(dt.timezone.utc)
   folder=pathlib.Path(args.outdir)/stamp.strftime('%Y%m%dT%H%M%S%fZ')
   dump(folder/'queue.json', queue_rows(c))
   report(c, stamp.date().isoformat(), 30, folder/'report.json', feeds)
  elif args.cmd=='approve':
   x=load(args.file); approve(c,x['items'] if isinstance(x,dict) else x)
  elif args.cmd=='report': report(c,args.asof,args.days,args.out,feeds)
  elif args.cmd=='ingest-external':
   from ops.external_ingest import ingest, external_queue
   blob=pathlib.Path(args.file).read_bytes()
   if args.dry_run:
    c.execute('SAVEPOINT external_preview')
    try: summary=ingest(c,json.loads(blob),args.collector,args.collection_method,args.label,blob,commit=False)
    finally:
     c.execute('ROLLBACK TO external_preview'); c.execute('RELEASE external_preview')
    summary['dry_run']=True
   else:
    summary=ingest(c,json.loads(blob),args.collector,args.collection_method,args.label,blob)
    dump(args.out, external_queue(c))
   summary.pop('guards',None); print(json.dumps(summary,indent=2))
  elif args.cmd=='external-queue':
   from ops.external_ingest import external_queue
   dump(args.out, external_queue(c))
if __name__=='__main__': main()
