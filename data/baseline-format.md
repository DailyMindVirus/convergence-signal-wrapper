# Baseline format

Draft v0.1. Two things are described here: the **item schema** you write when you build your own baseline, and the **counts-only sample** (data/sample-baseline.json) that shows the shape of a real baseline without publishing its contents.

## Item schema (one event, one record)

~~~json
{
  "id": "string, stable",
  "known_date": "YYYY-MM-DD  (day it became PUBLIC; drives decay and replay)",
  "event_date": "YYYY-MM-DD  (when it happened; may be earlier)",
  "title": "short plain text",
  "country": "country, region or 'International'",
  "sector": "one value from the sector vocabulary",
  "actor": "named actor, or 'unattributed'",
  "actor_role": "perpetrator | target-of-response",
  "actor_class": "state-linked-theater | ai-framework | other-state | unknown",
  "attribution": "A0 | A1 | A2 | A3",
  "class_history": [{"date": "YYYY-MM-DD", "actor_class": "...", "attribution": "A3"}],
  "tags": ["closed vocabulary below"],
  "status": "verified | claimed | unverified | denied",
  "status_history": [{"date": "YYYY-MM-DD", "status": "claimed"}],
  "kind": "incident | context | watch",
  "event_key": "slug shared by every report of the SAME underlying event",
  "campaign_id": "slug for the same operation, tool or flaw across events, or null",
  "source": "URL actually opened",
  "source_class": "S1 | S2 | S3 | S4 | S5",
  "independent_sources": ["other URLs reporting it from their own sourcing"],
  "notes": "plain text",
  "cross_references": [{"id": "other event or candidate id", "link_type": "enables | depends-on | same-actor | same-target", "note": "optional plain text"}]
}
~~~

Required: id, known_date, event_date, title, country, sector, actor, tags, status, kind, source, source_class. The rest are optional and default to unknown, A0 and perpetrator. `cross_references` is optional and defaults to an empty list. Each entry names another event or candidate id, a link type of enables, depends-on, same-actor, or same-target, and an optional note.

- **Point-in-time replay** uses only items with known_date on or before the as-of date, and each item's status and actor class as of that date. No hindsight.
- **kind**: incident = a real event; context = statements, advisories, background (no phase); watch = tracked but not scored.

## Source classes and status assignment

| Class | What |
|---|---|
| S1 | Primary official (government releases, regulator notices, registers, court dockets, official alerts) |
| S2 | First-party vendor or victim (security blogs, status pages, victim notices) |
| S3 | Major outlet with its own sourcing |
| S4 | An actor's own claim (leak sites, state-media statements, a group's own post) |
| S5 | Social media, aggregators, forums, dashboards |

Status rules: **verified** = S1 or S2 confirms the event itself, or 2+ independent S3 outlets report it from their own sourcing. **claimed** = an S4 claim relayed by S3, a single S3 outlet citing unconfirmed sources, or a partial confirmation. **unverified** = S5 only, or a single unconfirmed relay. **denied** = an S1 authority contradicts the claim. Outlets that repeat one primary source count as one report.

## Vocabularies

- Sectors: government, military, intelligence, energy, water, finance, aviation, shipping, ports, health, telecom, nuclear-research, courts, food (critical, weight 1.0); manufacturing, retail, consumer, tech, cloud, insurance, education, media (other, 0.6).
- Tags, P1: official-noncyber-cause, official-benign-explanation, precautionary-no-exploit, claim-denied.
- Tags, P2 (cyber): intrusion, data-theft, third-party-compromise, ai-assisted-intrusion, autonomous-exploitation, precautionary-offline, ddos, data-extortion, ics-ot-sabotage, malware, credential-theft.
- Tags, P4: supply-stress. P5: institutional-emergency. P6: authority-stop.
- Template-only tags: service-disruption, open-weight-model-used, long-dwell, pathogen-outbreak, healthcare-spread, pathogen-air-export, pathogen-exponential, countermeasure-shortage.
- The vocabulary is closed. A needed new tag is a change request (CONTRIBUTING.md).

## Counts-only sample

data/sample-baseline.json holds aggregate counts from an 85-item working baseline covering roughly 35 days from mid-November 2026: items by kind, by phase, by verification status, by sector and by actor class. It contains **no** incident names, victims, agencies, vessels, vulnerability identifiers or links, and is not meant to be rebuilt into a list of any of those.

Fields: schema_version, kind, note, window_days_approx, items_total, by_kind, by_phase, by_verification_status (all items, and incidents only), by_sector, by_actor_class. P3 is computed from clusters, so it has no tagged count. Because an item can sit in more than one phase, phase counts can exceed the number of phase-bearing items.

Actor-class heuristic used for the sample (primary class, incidents only): named state-affiliated theater actor first; then items tagged with an AI-assisted or autonomous method; then "suspected state" attributions; everything else unknown. This is a counting convention for the sample, not an attribution.

## Building your own baseline

1. Choose a start date. Public reporting lags, so replay before your first well-sourced day will be thin.
2. Write items with the schema above. Record known_date as the day it became public, not the event date.
3. Merge reports of one event under a shared event_key (guard G1).
4. Run a replay one day at a time with the CLI and keep each day's report.
5. Keep any detail-bearing baseline private if it would read as a target list. Publish counts, not names.
