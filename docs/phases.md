# Phases P1 to P6 and scoring rules

Draft v0.1. All numbers below are the exact values in config/params.json. They are judgment calls, not fitted to outcomes.

## Phase definitions

An item (one real event) can sit in more than one phase; each phase counts it once. Only items with kind = "incident" get phases. Statements, advisories and background are "context" and get none. P3 is computed from clusters, never tagged by hand.

| Phase | Name | Entry rule | Typical sources |
|---|---|---|---|
| P1 | Official denial or minimization | An outage or incident where the official explanation is benign (non-cyber cause, precaution with no exploitation claimed), or a claim that another authority denies. It counts *ambiguity*. It does **not** mean the official explanation is false. | Operator status pages, post-mortems, regulator notices |
| P2 | Scattered unconnected incidents | A cyber incident (intrusion, data theft, denial of service, extortion, sabotage, precautionary offline after suspicious activity) that is verified or credibly claimed. No link between incidents is assumed. | Vendor advisories, victim notices and filings, major outlets |
| P3 | Cross-border actor or method repetition | Computed: the same *named* actor in 2 or more countries within 365 days, or the same method in 2 or more countries with 3 or more events inside 30 days. | Derived from P2 items plus an actor registry |
| P4 | Supply, market or theater pressure | A physical or market disruption: strikes on shipping or chokepoints, port force majeure, plant stoppages, emergency supply measures. Kinetic or theater pressure on logistics belongs here. Claims count at reduced weight. | Maritime alerts, port and trade-body notices, emergency supply orders |
| P5 | Institutional emergency response | Extraordinary government action: state of emergency, disconnection of systems, criminal probe of a campaign, sanctions on a named unit, emergency directive. Routine advisories and hearings are context. | Government releases, official registers, court filings |
| P6 | Formal service suspension or official stop | A government-declared halt of a national-scale system (market closure, bank holiday, national ground stop, network suspension) declared **because of an attack or the crisis**. A stop caused by an equipment fault or change error is P1, not P6. A funding lapse is context. | Primary official declarations (source class S1) |

Tag-to-phase rule (deterministic): P1 if any P1 tag or status = denied. P2 if any P2 tag and status is verified, claimed or unverified. P4, P5 and P6 by their single tag (supply-stress, institutional-emergency, authority-stop).

## Status weights

| Status | Weight | Meaning |
|---|---|---|
| verified | 1.0 | A primary official or first-party source confirms the event itself, or 2+ independent major outlets report it from their own sourcing |
| claimed | 0.5 | An actor's own claim relayed by a major outlet, a single outlet citing unconfirmed sources, or a partial confirmation |
| unverified | 0.3 | Social or aggregator sources only, or a single unconfirmed relay |
| denied | 0.15 | A primary authority contradicts the claim. Denied items sit in P1 and are not dropped |

Only **verified** items use the slower "confirmed" half-life.

## Decaying multipliers

age = max(0, as_of minus known_date) in days, where known_date is the day the item became *public*.

decay = 0.5 ^ (age / half_life), using the confirmed half-life only if status is verified.

| Phase | Weight | Half-life unconfirmed (days) | Half-life confirmed (days) | Saturation k |
|---|---|---|---|---|
| P1 | 0.05 | 5 | 14 | 4 |
| P2 | 0.10 | 7 | 21 | 8 |
| P3 | 0.15 | 10 | 30 | 2 |
| P4 | 0.20 | 5 | 14 | 2.5 |
| P5 | 0.20 | 7 | 21 | 2 |
| P6 | 0.30 | 3 | 10 | 1 |

## Scoring

- E_p = sum over signals in phase p of status_weight x decay.
- S_p = 100 x (1 - exp(-E_p / k_p)). A saturating curve: each extra item adds less.
- arc_raw = sum over phases of weight_p x S_p.
- Phase is **active** when S_p is at least 25. The furthest active phase is the last of P1 to P6 that is active.
- Weights of P1 to P5 sum to 0.70, so arc_raw cannot reach 75 without P6 evidence.

### P3 cluster rules

- Actor cluster: score = 100 x min(1, 0.5 + 0.25 x (countries minus 1)) x mean status weight.
- Method cluster: score = 50 x min(1, 0.4 + 0.2 x (countries minus 1)) x mean status weight. Capped at 50 because common methods repeat everywhere at base rate.
- A cluster is a **hit** at score 40 or more. Each hit is a P3 signal: strength = score / 100, dated at the cluster's latest event, status verified if score is at least 75 (actor) or 30 (method), else claimed.
- A "suspected X" with no named source is not a named actor. Out-of-window history is listed and never scored.
- Known limit: P3 is derived from P2 items, so the two partly overlap.

### Bands (applied to the skeptic-adjusted arc)

| Band | Rule |
|---|---|
| BASELINE | arc_adj below 40 |
| WATCH | 40 up to 75, or 75 and above with the gate unmet |
| ESCALATION-THRESHOLD | arc_adj at least 75 **and** S_P5 at least 50 **and** S_P6 at least 50 (gate on unadjusted scores) |
| P6 tripwire (record flag) | any verified item from a primary official source in P6, whatever the arc |

The furthest active phase and template bands are reported beside the band, never folded into it. With k = 1, one verified P6 item at age 0 gives S_P6 = 63.2 and one claimed item gives 39.3, so a claim alone cannot pass the gate.

### Worked check

One verified P5 item at age 0: E = 1.0, S = 100 x (1 - e^(-1/2)) = 39.3. A verified P1 item 32 days old: decay = 0.5^(32/14) = 0.205.
