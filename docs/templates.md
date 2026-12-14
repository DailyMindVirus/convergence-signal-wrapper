# Template tracks

Each template is a JSON file describing a reference scenario: target sectors, scenario features, actor roles and a phase sequence. A track scores how much the **shape** of the last 30 days of incidents resembles it.

**Scope limit (every track, every output):** similarity only. No motive, attribution, planning or foreknowledge is inferred about anyone, including speakers or exercise organizers. Names in template metadata are provenance only and are never used in scoring.

## The two tracks

| Track | File | Neutral name | What it is |
|---|---|---|---|
| A | templates/gates-rogue-ai.json | AI-misuse warning template | Public statements (29 Nov to 11 Dec 2026) warning about AI-enabled attacks and open-weight models with safeguards removed. These are statements, not an exercise. |
| B | templates/event-201.json | Pandemic tabletop template | A public 2019 tabletop exercise on a fictional pandemic. Organizers are metadata only. |

The file names keep the original provenance. Inside the docs and reports the neutral names are used.

**Timing caveat (Track A, mandatory in every output):** the statements were made while the incident wave they describe was already under way. A match shows the description fits events, not that anyone knew in advance.

**Track B** is a pandemic template. Against a cyber-led set of events its scenario features should score low, and a "shape only" band is the expected result. It is included as a control that shows the method does not simply report a match for every crisis.

## Isolation

The tracks run on the same clean item set and the same phase scores. A track cannot read another track's output, the actor workers' output, the skeptic's output or the arc. The coordinator only places results side by side. A track's score or band never changes another track's, the arc or the alert band.

## Scoring (exact values)

- Window: incidents with known_date in the last 30 days.
- coverage(element) = best status weight among window incidents that match the element (0 if none). A match is a tag overlap or sector membership.
- sectors = mean coverage over target_sectors; features = mean over scenario_features (computed features included); actor_roles = mean coverage over named_actor_roles; sequence = share of the template's phase sequence with S_p at least 25.
- raw = 100 x (0.30 x sectors + 0.40 x features + 0.15 x sequence + 0.15 x actor_roles).
- score = raw x (0.5 + 0.5 x features). Sectors, sequence and actor roles match almost any crisis, so the scenario features, which carry the template's identity, scale the whole score.
- Band: near-match if score is at least 60 **and** features at least 50%. Partial if 40 to 59. Otherwise low. If features are below 50% and raw is at least 40, the band is tagged "shape only: scenario type differs".

## Independent input confidence

conf = 100 x (0.5 x VS + 0.3 x min(1, matched_items / 6) + 0.2 x SC)

- VS: mean status weight of the window incidents matching any template element.
- matched_items: count of those incidents.
- SC: share of template elements matched by incidents from 2 or more distinct source domains.
- Labels: High at 70 or more, Medium 40 to 69, Low below 40.

This is confidence in the *inputs to the score*. It is not confidence that the scenario is happening. A high value next to a "shape only" band does not mean a match.

## Adding a template

A new template is a JSON file with the same fields plus a stated scope limit, a timing caveat and the sources opened. It gets its own isolated track and its own confidence. It is a MINOR version change.

## Output schema

~~~json
{"worker":"template","template":"ai-misuse-warning","spec_version":"0.1.0-draft","as_of":"YYYY-MM-DD",
 "score":0.0,"raw":0.0,"band":"near-match|partial|low","shape_only":false,
 "breakdown":{"sectors":0,"scenario_features":0,"sequence":0,"actor_roles":0},
 "confidence":{"value":0,"label":"High|Medium|Low","VS":0,"matched_items":0,"SC":0},
 "window_incidents":0,"timing_caveat":"...","scope_limit":"similarity only; no motive, foreknowledge or planning inferred"}
~~~
