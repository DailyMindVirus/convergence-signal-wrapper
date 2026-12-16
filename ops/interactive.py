"""Phase 1 manual form; no automatic classification or verification."""
import datetime as dt
from csw.params import load_params
from ops.workflow import draft
from ops.evidence_gate import require_classifiable_source

# Suggestions only. They are displayed, never written unless the analyst types them.
FEED_SUGGESTIONS = {
    'cisa': {'phase': 'P2', 'sector': 'government'},
    'cert-eu': {'phase': 'P2', 'sector': 'government'},
}


def complete(candidate, ask=input, show=print):
    if candidate.get('decision') != 'approve' or candidate.get('integrity', {}).get('quarantine'):
        raise ValueError('candidate must be approved and not quarantined')
    x = draft(candidate)
    show(candidate['title']); show(candidate['url']); show(candidate.get('summary', ''))
    show('Duplicate matches: ' + str(candidate.get('duplicate_matches', [])))
    if candidate.get('collection_source') == 'external':
        prov = candidate.get('provenance') or {}
        show('EXTERNAL COLLECTION (unverified): collector ' + str(prov.get('collector')) + ', method ' + str(prov.get('collection_method')))
        show('Claimed publication date ' + str(prov.get('publication_date')) + ', claimed event date ' + str(prov.get('event_date')) + ', claimed class ' + str(prov.get('claimed_source_class')) + ' (claims only)')
    suggestion = FEED_SUGGESTIONS.get(candidate.get('feed'))
    if suggestion:
        show('Suggested phase: ' + suggestion['phase'] + ' (suggestion only, not verified)')
        show('Suggested sector: ' + suggestion['sector'] + ' (suggestion only, not verified)')
    def required(label, default=None):
        value = ask(label + (f' [{default}]' if default else '') + ': ').strip()
        value = value or default
        if not value: raise ValueError('missing ' + label)
        return value
    def choice(label, options, default=None):
        value = required(label + ' (' + '/'.join(options) + ')', default)
        if value not in options: raise ValueError('invalid ' + label)
        return value
    phases = load_params()['phases']
    x['kind'] = choice('Record kind', ['incident','context','watch'])
    phase = choice('Phase', [p for p in phases if phases[p]['tags']] if x['kind']=='incident' else ['none'])
    if phase != 'none':
        x['tags'] = [choice('Evidence-supported scoring tag', phases[phase]['tags'])]
    x['sector'] = required('Sector')
    x['actor'] = required('Actor', 'unknown')
    x['source_class'] = choice('Evidence class', ['S1','S2','S3','S4','S5','unknown'])
    x['country'] = required('Affected country (or unknown)')
    for field in ('event_date','known_date'):
        x[field] = dt.date.fromisoformat(required(field)).isoformat()
    x['event_key'] = required('Event key')
    x['reviewer'] = required('Analyst name or ID')
    x['review_basis'] = required('Evidence and classification justification')
    if candidate.get('duplicate'):
        if choice('Override hard duplicate', ['yes','no']) != 'yes': raise ValueError('hard duplicate not overridden')
        x['allow_duplicate'] = True
        x['duplicate_reason'] = required('Duplicate override reason')
    if choice('Confirm unverified record', ['yes','no']) != 'yes': raise ValueError('promotion cancelled')
    require_classifiable_source(x)
    return x
