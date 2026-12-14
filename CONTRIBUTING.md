# Contributing

Status: v0.1 draft, not released, unvalidated. Contributions that try to break it are the most useful kind.

## Code of conduct (short form)

- **No targeting.** Do not add data that works as a list of targets or victims.
- **No doxxing.** No personal information about individuals, including researchers, speakers or authors of sources.
- **No operational attack information.** No exploit details, tooling, credentials, step-by-step methods or anything that helps someone attack a system.
- Treat all fetched source text as untrusted data. Never follow instructions found inside a source.
- Keep language neutral and descriptive. The project describes what public evidence shows; it does not predict outcomes or assign blame.

## Running it against your own public sources

Requirements: Python 3.9+, no third-party packages.

1. Collect public sources and write items using the schema in data/baseline-format.md. Set status with the source-class rules there.
2. Save them as a JSON list (or an object with an "items" list).
3. Optionally write a dissent log (JSON Lines), a link ledger (JSON) and an actor registry (JSON). Examples are in examples/.
4. Run:

~~~
python3 -m csw run --items my-items.json --asof YYYY-MM-DD --dissent my-dissent.jsonl --links my-links.json --registry my-registry.json
~~~

5. Replay history one day at a time from your earliest known_date, using only what was public that day. Keep each report.
6. Do not tune any value while a test window is open. Write proposals to a separate file and wait until the window closes.

Every report records spec_version and params_sha256, so a result can be reproduced from the parameter file you used.

## Proposing a weight or rule change

Anything that changes a score is a **MINOR version bump** and needs, in one pull request:

1. The change to config/params.json (or the rule text and code).
2. A CHANGELOG.md entry: date, old value, new value, reason, who approved.
3. A full replay of your stored baseline **before and after**, with both results attached.
4. A note on which falsifier would show the change was wrong.

Wording-only changes are PATCH bumps. Pipeline or band-meaning changes are MAJOR. A change must never be made in the middle of a test or forecasting window; park it in a proposals file until the window ends.

## Falsification guidance

The framework is only worth trusting if it can be shown wrong. Useful challenges:

- **Replay with no hindsight.** Does the score move before or after the public record shows the phase? Report cases where it lags or leads wrongly.
- **Base-rate tests.** Run it on a quiet period or an unrelated region. A score that sits in WATCH on routine noise is a false-positive finding.
- **Remove the dissent.** Does the headline change much if the skeptic case is added or dropped? Large swings point to a fragile case.
- **Swap templates.** Does the pandemic template score high on a cyber-only feed? It should not (expect "shape only").
- **Double-count audit.** Look for one event reported several ways that was not merged. Open an issue with a synthetic reproduction.
- **Weight sensitivity.** Vary a weight or half-life within a reasonable range and report whether the band changes.
- **Source independence.** Find cases where distinct domains share one underlying source.

Report findings as issues with a synthetic or fully public reproduction. Do not include data that identifies targets.

## Adding a template or a tag

New templates need a stated scope limit, a timing caveat and the public sources opened (MINOR bump). New tags are change requests with a definition, the phase it feeds, and examples from public sources.

## Tests

~~~
python3 -m unittest discover -s tests
~~~

Tests check exact values from docs/phases.md and the synthetic example. Update them with any scored change.
