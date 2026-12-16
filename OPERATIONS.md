# CSW Operations prototype

The original research engine and parameters are unchanged. This local Python 3.9+ operational layer collects RSS/Atom candidates, persists them in SQLite, accepts explicit analyst-reviewed incident records and generates JSON reports. It does not automatically verify or attribute incidents, publish alerts, or predict attacks.

From the repository root:

```
python -m ops collect
python -m ops queue
python -m ops approve reviewed.json
python -m ops report
```

Queue: `runtime/queue.json`. Reports: `runtime/report.json` (use `--out runtime/report-YYYY-MM-DD.json` to retain dated snapshots). Database: `runtime/csw.sqlite`. Use `python -m ops --db PATH --feeds PATH ...` for separate deployments. Feed URLs are starter configuration, not verified reachable in this environment. Edit `ops/feeds.json` to add regional and sector sources; advisories and natural hazards are candidates only, not automatically incidents. Feed source class is a suggestion, not verification. Run collection every six hours using your OS scheduler, then review and report. Do not expose the local database or reports publicly by default.

Review file is an array of records following `data/baseline-format.md` plus `event_key` (stable incident identifier), `reviewer`, `review_basis`, and `verification_basis` for verified records. Use the same event_key for corrections; supply all fields again. Check original reporting, event dates, independent corroboration and tags manually. Never classify routine warnings as incidents. Do not import historical or previous assistant datasets as verified without review. See `ops/review-example.json` for a synthetic example; do not approve it into production. Review timestamps prevent later reviews appearing in historical reports. Reports use a fixed 30-calendar-day public-knowledge window by default; this intentionally differs from the unrestricted original engine and may exclude older actor history. The report includes a verified-only sensitivity run, phase review flags (75+, operational heuristic), feed freshness, and reviewed-country counts. An empty or failed collection is marked INSUFFICIENT COLLECTION even if the raw engine says BASELINE. Feed health is not a coverage probability. No dissent or linkage ledger is passed by this prototype; use the original CLI for those analyses. No automatic deduplication across different URLs or incident keys: analyst must assign a shared event key. No automatic notification or scheduling is installed.

Tests: `python -m unittest discover -s tests`. Production prerequisites: validate feed availability and terms, expand multilingual regional coverage, implement analyst access control and backups, test scheduling and network failure recovery, calibrate against consistently collected historical data, and independently validate alert performance. The current prototype is local and single-operator; not production-certified.

## Local hardening, 15 Dec 2026

These hardening notes describe the operations layer as first built on 15 Dec 2026.

- BBC World and Al Jazeera use an incident filter. An item is kept only when its title or summary contains an incident keyword. A feed can also set require_sector, and then the item must mention one of the listed sectors. Specialist feeds are not filtered.
- The queue marks a candidate as a duplicate when its URL, title, or id matches the 85-item baseline or the 90-record list. Duplicates stay visible, with counts_as_new set to false. Approving a reviewed record that matches either list is rejected.
- `python -m ops queue --decide approve|reject --id CANDIDATE --reason TEXT` records the analyst decision and the reason. A reason is required. The queue output shows the latest decision and reason.

### Phase 1 manual promotion

`python -m ops promote --interactive --id CANDIDATE_ID` prompts for kind, phase and an existing evidence-supported tag (incident only), sector, actor, evidence class, affected country, event and knowledge dates, event key, reviewer and justification. Context/watch use phase `none`. Actor defaults to unknown; country and dates must be entered. Interactive records are always unverified. No feed classification templates or precursor tags are assigned. P3 is derived by the engine, not directly selectable. Existing batch commands remain unchanged.

`python -m ops promote runtime/completed-drafts.json --dry-run` uses the existing promotion and approval validation inside a rolled-back SQLite savepoint. It does not persist reviews. The CISA test was performed on a separate database copy; PHASE1-CISA-TEST.json is test evidence, not a production review.

## External candidates (side door)

When native RSS collection cannot run, externally collected candidates can be queued for review:

    python3 -m ops ingest-external FILE.json --dry-run
    python3 -m ops ingest-external FILE.json [--collector NAME] [--method web-research] [--label TEXT]
    python3 -m ops external-queue --out runtime/external-queue.json

FILE is a list or an object with items, candidates, drafts or records. Each record needs title, an http(s) url, and a collector and collection method (per record or batch). publication_date and event_date are optional ISO dates and are kept separately. Ingestion never verifies, decides or promotes. Review the queue, record a decision with queue --decide, then promote as usual. The evidence gate applies at promotion. See examples/external-candidates-sample.json (a research-draft fixture used by the tests; do not ingest it into the live queue). examples/external-candidates-gpt.json holds four real but unverified external research drafts with provenance; inspect them with --dry-run before any review.
