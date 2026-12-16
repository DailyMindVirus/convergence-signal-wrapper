"""Conservative review drafts and explicit promotion; no automatic verification."""
import json
import datetime as dt

def _draft(candidate):
    return dict(candidate_id=candidate['id'], id='C-'+candidate['id'],
                title=candidate['title'], source=candidate['url'],
                known_date=candidate.get('published'), event_date=None,
                country=None, sector=None, actor='unknown', tags=[],
                status='unverified', kind=None, source_class=candidate['source_class'],
                event_key=None, reviewer=None, review_basis=None,
                verification_basis=None, candidate_summary=candidate.get('summary',''),
                published_date=candidate.get('published'),
                cross_references=[])

def draft(candidate):
    x = _draft(candidate)
    if candidate.get('collection_source') == 'external':
        # Provenance travels with the draft; promote() re-copies it from the queue so it cannot be edited.
        x['collection_source'] = 'external'
        x['external_provenance'] = candidate.get('provenance')
    return x

def promote(c, rows, approve, queue):
    candidates={x['id']:x for x in queue(c)}
    prepared=[]
    seen_in_batch=set()
    for row in rows:
        x=dict(row); ident=x.get('candidate_id'); candidate=candidates.get(ident)
        if not candidate or candidate['decision']!='approve':
            raise ValueError('candidate must exist and have latest decision approve')
        if candidate.get('integrity',{}).get('quarantine'):
            raise ValueError('candidate quarantined')
        if x.get('source')!=candidate['url'] or x.get('id')!='C-'+ident:
            raise ValueError('candidate source and id must match draft')
        if candidate['duplicate'] and x.get('allow_duplicate') is not True:
            raise ValueError('duplicate candidate requires explicit override')
        if x.get('allow_duplicate') is True and not str(x.get('duplicate_reason') or '').strip():
            raise ValueError('duplicate override requires reason')
        for key in ('country','sector','event_key','reviewer','review_basis','known_date','event_date','kind'):
            if not isinstance(x.get(key),str) or not x[key].strip(): raise ValueError('missing review field: '+key)
        if not isinstance(x.get('tags'),list) or not all(isinstance(t,str) for t in x['tags']): raise ValueError('tags must be a list of strings')
        if x['known_date']>dt.datetime.now(dt.timezone.utc).date().isoformat(): raise ValueError('future knowledge date')
        # One review per candidate (16 Dec 2026): batch promotion refuses a second review of
        # the same candidate, under another event key or the same one, and a repeat in one batch.
        if ident in seen_in_batch:
            raise ValueError('candidate ' + ident + ' appears twice in this batch; one review per candidate')
        seen_in_batch.add(ident)
        prior=c.execute('SELECT event_key,payload FROM reviews').fetchall()
        for p in prior:
            old=json.loads(p['payload'])
            if old.get('candidate_id')==ident:
                if p['event_key']!=x['event_key']:
                    raise ValueError('candidate already assigned to another event; candidate ' + ident + ' already has a review entry; a second review is blocked')
                raise ValueError('candidate ' + ident + ' already has a review entry under the same event key; a second review is blocked')
        x['queue_decision_reason']=candidate.get('decision_reason') or candidate.get('reason'); x['queue_decided_at']=candidate['decided_at']
        if candidate.get('collection_source') == 'external':
            # External side door: provenance comes from the queue record, not the review file,
            # and the evidence gate applies at promotion as well as at scoring.
            from ops.evidence_gate import require_classifiable_source
            x['collection_source'] = 'external'
            x['external_provenance'] = candidate.get('provenance')
            require_classifiable_source(x)
        x.pop('candidate_summary',None); prepared.append(x)
    approve(c,prepared)
