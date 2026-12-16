# 72-hour forecasting test: post-mortem

> Public copy of the internal post-mortem for a frozen 72-hour forecasting test (12 to 15 Dec 2026). Names of internal files (test-config.json, frozen-model.md, flags.jsonl, run-log.md, calibration-blind-spots.md, shutdown-watch files) refer to working records that are not in this repository. All times are US Eastern. **Finding: the test did not show predictive signal.**


Summary run: Wed 16 Dec 2026, 12:00 AM ET.
Window: Sat 12 Dec 2026, 11:58 PM ET through Tue 15 Dec 2026, 11:58 PM ET.
Frozen baseline: 70.6 ± 10 (12 Dec 2026). Near-miss rule: a cluster flagged inside the 0–9 day walk-back window where no escalation-theater score moved.

Sources read: test-config.json, frozen-model.md, flags.jsonl (20 records), run-log.md (passes 1–12), calibration-blind-spots.md. Counts below were computed in Python from flags.jsonl and checked against the run log. The two records agree on the final tally.

## Headline verdict

The test did not show predictive signal. It raised 8 flags, and all 8 ended as HIT, with 0 final NEAR-MISS, so the near-miss-to-hit ratio is 0:8. Every HIT was mechanical: theater (a) Iran/Hormuz was scored TIGHTENING inside the 0–9 day window, and the frozen model already treats that overlap as a base-rate coincidence. The one independent shutdown-watch marker set written during the window, the 14 Dec catch-up, left the global escalation index at 63, unchanged from 11 Dec. No new walk-back was recorded.

Equal-burden reading: the 8:0 hit record is what a loose same-window rule produces when one theater stays labeled TIGHTENING. It is not evidence that cyber clusters led an escalation. The mundane explanation fits the record at least as well as a predictive link, and the frozen model's own lead-lag finding points the same way.

## Test statistics

| Measure | Value |
|---|---|
| Monitoring passes | 12 (13 Dec 6:05 AM ET through 15 Dec 11:59 PM ET) |
| Distinct flags raised | 8 |
| Passes with no flag | 4 (passes 4, 5, 9, 12) |
| Final HIT | 8 |
| Final NEAR-MISS | 0 |
| Provisional NEAR-MISS later reclassified | 1 (CGI, pass 1, reclassified at pass 2) |
| Near-misses-to-hits ratio | 0:8 (0.00 near-misses per hit) |
| New walk-backs during the 72 hours | 0 (walk-back count stayed at 2, the pre-test Principal and Fortra cases) |
| CPF range | 63.5 to 81.5 |
| CPF at start / end | 67.6 / 81.5 |
| Passes inside the baseline band 60.6–80.6 | 8 of 12 |
| Passes above 80.6 | 4 (passes 8, 10, 11, 12, all 81.5) |

flags.jsonl has 20 records: 12 pass records, 7 separate flag records, and 1 reclassification. The NemesIIS flag is recorded on the pass 8 record itself, which is why there are 7 flag records for 8 flags. Duplicate pass and flag rows were not counted as extra flags. The running counters on the final pass are hit 8, near-miss 0, ratio 0:8.

## CPF by pass

| Pass | Time (ET) | CPF | Flag outcome |
|---|---|---|---|
| 1 | Sun 13 Dec, 6:05 AM | 67.6 | CGI, provisional NEAR-MISS |
| 2 | Sun 13 Dec, 11:56 AM | 69.5 | CGI reclassified HIT; UI cluster HIT |
| 3 | Sun 13 Dec, 6:00 PM | 69.5 | Vimo HIT |
| 4 | Sun 13 Dec, 11:58 PM | 69.5 | none |
| 5 | Mon 14 Dec, 6:05 AM | 63.5 | none |
| 6 | Mon 14 Dec, 11:58 AM | 66.5 | Mississippi MDES/MDOT HIT |
| 7 | Mon 14 Dec, 5:58 PM | 69.5 | Connecticut DOL HIT |
| 8 | Mon 14 Dec, 11:58 PM | 81.5 | NemesIIS HIT |
| 9 | Tue 15 Dec, 5:58 AM | 78.5 | none |
| 10 | Tue 15 Dec, 12:00 PM | 81.5 | RadNet/DeepHealth HIT |
| 11 | Tue 15 Dec, 6:05 PM | 81.5 | Redsys/MetLife HIT |
| 12 | Tue 15 Dec, 11:59 PM | 81.5 | none |

The jump to 81.5 at pass 8 is mostly a coverage catch-up: four confirmed government-target intrusions that earlier passes had missed were added, taking the Tier-1 7-day count from 6 to 10 (capped). The run log notes that counting US targets only would have given 7, and a composite of 72.5. Pass 9 dipped to 78.5 because the early-morning pass did not evaluate the theater term, the same handling as passes 1 and 5.

## Flag log

| # | Flagged (ET) | Cluster | Signals that converged | Final category | Why it was scored that way |
|---|---|---|---|---|---|
| 1 | Sun 13 Dec, 6:05 AM | CGI multi-state financial platforms (IL, MA Mosaic, AK IRIS, AZ, CO) | Disclosure-language shift; third-party involvement | HIT (was provisional NEAR-MISS) | Pass 1 saw no theater movement because theaters are scored at midday. At pass 2, 5.86 hours later, theater (a) was scored TIGHTENING on an IRGC mine claim that Reuters had not verified. |
| 2 | Sun 13 Dec, 11:56 AM | Multi-state unemployment-insurance attacks (MD state of emergency, SSA cutoff, UI sites down in several states) | Incident feed (gov target); disclosure-language shift (precautionary) | HIT | Theater (a) TIGHTENING the same day, on the same unverified claim. |
| 3 | Sun 13 Dec, 6:00 PM | Vimo state health-marketplace platforms, 9 states offline | Disclosure-language shift (precautionary); third-party involvement | HIT | Mechanical, same-day Hormuz TIGHTENING. The run log calls this weak: CENTCOM said no ships were hit. |
| 4 | Mon 14 Dec, 11:58 AM | Mississippi MDES / MDOT | Incident feed (gov target); disclosure-language shift (precautionary) | HIT | Theater (a) TIGHTENING, this time on the confirmed ACERS projectile strike (~7:05 PM ET 13 Dec). The flag is 16.9 hours after that strike. |
| 5 | Mon 14 Dec, 5:58 PM | Connecticut DOL ReEmployCT | Incident feed (gov target, accounts accessed); disclosure-language shift | HIT | Same-day Hormuz TIGHTENING carried from the midday pass. 22.9 hours after the ACERS strike. |
| 6 | Mon 14 Dec, 11:58 PM | NemesIIS/ARTEX, 80+ US government sites | Incident feed (confirmed webshells / code execution); disclosure-language shift (agencies not named) | HIT | Same-day Hormuz TIGHTENING carried from midday. 28.9 hours after the ACERS strike. |
| 7 | Tue 15 Dec, 12:00 PM | RadNet/DeepHealth, three intrusions in an SEC filing | Tier-1 intrusion; vague backlog; third-party entry; blast radius | HIT | Hormuz TIGHTENING continued (Al Kharsaah, 14 Dec). 40.9 hours after the ACERS strike. |
| 8 | Tue 15 Dec, 6:05 PM | Redsys payment gateway and MetLife benefits portals | Tier-1 intrusion; disclosure language; third-party entry | HIT | Hormuz TIGHTENING carried from the midday pass. 47.0 hours after the ACERS strike. |

## Convergence breakdown

Counted once per distinct flag, using the flag record where one exists and the pass record for NemesIIS. Labels were normalized across the two naming styles in the log.

| Signal | Flags | Which flags |
|---|---|---|
| Disclosure-language shift | 7 | CGI, UI, Vimo, Mississippi, Connecticut, NemesIIS, Redsys/MetLife |
| Incident feed / government target | 4 | UI, Mississippi, Connecticut, NemesIIS |
| Third-party involvement or entry | 4 | CGI, Vimo, RadNet, Redsys/MetLife |
| Tier-1 intrusion | 2 | RadNet, Redsys/MetLife |
| Vague backlog | 1 | RadNet |
| Blast radius | 1 | RadNet |

Seven of the eight flags paired a disclosure-language shift with one other signal. RadNet is the only flag that did not use disclosure language, and it is the only flag with four signals.

## Lead time against shutdown-watch and theater markers

No flag has a positive lead on a later escalation marker.

- The only flag that came before a theater score is CGI, at 6:05 AM ET on 13 Dec. It was reclassified 5.86 hours later, when pass 2 scored Hormuz TIGHTENING. That score rested on an IRGC claim dated the night of 12–13 Dec, which Reuters did not verify and which CENTCOM contradicted. The claim is not clearly later than the flag, so this is not a demonstrated lead.
- The first independently confirmed Hormuz kinetic event in the log is the ACERS strike at about 7:05 PM ET on 13 Dec. CGI, the UI cluster, and Vimo were flagged 13.0, 7.1, and 1.1 hours before that strike. The other five flags came 16.9 to 47.0 hours after it, while Hormuz stayed TIGHTENING.
- Those three earlier flags do not establish a lead either. The 13 Dec TIGHTENING call was disputed the same evening, and the frozen model found that 92% of December days already had a Tier-1 intrusion within 0–1 days, so precedence inside this window does not discriminate.
- Shutdown-watch files: none for 12, 13, or 15 Dec. The 14 Dec file is a post-pause catch-up marked "not part of the frozen test." It records global escalation 63, unchanged from 11 Dec; overall shutdown risk 44, down from 47; cascade 14, down from 24. Against that marker, the escalation index did not move, so there is no shutdown-watch lead time to measure.
- Federal shutdown markers eased rather than tightened: H.R. 1520 was signed 12 Dec, funding most agencies to 19 Mar 2027. Theaters (b), (d), and (e) stayed STABLE. Theater (c) was STABLE, then STABLE-watch on 15 Dec on a single-sourced Nvidia report, and was not scored as a move.

## Walk-backs

None observed. The 14-day walk-back count stayed at 2 on every pass. Mississippi MDES was restored with no breach confirmed; the run log records that as resolved, not a walk-back. Deloitte's "no evidence" wording was logged as seen, not a walk-back. CGI was still under investigation at the close.

## Why the near-miss counter stayed at zero

A NEAR-MISS requires a flagged cluster inside the 0–9 day window with no escalation-theater score movement. After pass 2, theater (a) was treated as TIGHTENING on each day a flag was raised, including evening and late passes that carried the midday status. Under that rule, a new cluster on those days becomes a HIT. The 0:8 ratio therefore says more about the scoring rule and a theater that stayed labeled TIGHTENING than about a low false-positive rate. It is not a usable false-positive calibration on its own.

## Verdict

**Noise, not predictive signal.** There was enough cyber movement, and enough theater labeling inside the test, to apply the frozen HIT rule. The rule marked every flag a HIT because Hormuz was scored TIGHTENING inside the window. The independent shutdown-watch escalation index did not move. No walk-back resolved the reclassification question the model actually supports. Equal burden: coincidence and a mechanical rule explain the tally without a lead link.

This is not "insufficient movement to judge" for the mechanical rule, because the rule was applied eight times. It is insufficient to claim a forecast, because no flag led a later marker and the one outside marker series was flat.

## Blind spots (calibration only, not scored)

These cases are copied from calibration-blind-spots.md. They are not frozen-test inputs and they do not change any statistic above.

### BS-001: Meta global outage, 2026-12-13/14 (MISSED)

- Logged: 2026-12-14 ~5:35 PM ET, at the owner's request.
- Category: Blind spot (coverage gap). The watch missed it entirely.
- Why missed: The daily scan (last output Dec 9) and the delayed-feed run (last run Dec 11, 8:20 AM ET) were paused. The frozen 72-hour passes that did run, including pass 4 at 11:58 PM ET on 13 Dec, mid-outage, only check cyber and security feeds (BleepingComputer, The Record, CISA), so there is no Meta mention. The last trend-log entry was ~10:58 PM ET on 13 Dec, about 10 minutes before onset.
- Start: ~10:50 PM ET Sun 13 Dec (business tools); Downdetector user reports from 11:08 PM ET (Instagram).
- Duration: ~3 to 3.5 hours; mostly recovered ~2:00–2:35 AM ET Dec 14.
- Scope: Global. Instagram, Facebook, WhatsApp, Messenger, Threads, Meta AI agent, Ads Manager, Marketing API, WhatsApp Business Platform.
- Peak: Instagram ~34,000 Downdetector reports ~11:45 PM ET (Reuters).
- Telemetry: Cloudflare Radar saw Meta traffic down up to 89%, 11:00 PM to 1:15 AM ET.
- Cause (Meta): Andy Stone, 7:33 AM ET Dec 14: technical issue in an internal system; "not a cyber attack." No deeper root cause given.
- Reporting: 7+ independent outlets (Reuters, BBC, CNBC, The Guardian, USA Today, Android Police, Indian Express). Confidence: HIGH.
- Open side item: Meta Audience Network reporting issue from 7:10 AM ET Dec 14, link unknown.
- Prior cases: Dec 4 2026 Instagram-only ~1 hour. Closest public match: June 12 2026 global multi-app outage (internal fault).
- Project relevance: None on substance (non-cyber, vendor-confirmed). Value is as a coverage-gap marker: consumer-platform disruptions are invisible while the daily scan and delayed feed are paused.

### BS-002: Brad Smith 60-day critical-infrastructure warning and Dimon/Smith Senate briefing (MISSED)

- Logged: 2026-12-15 ~3:58 PM ET, after a public X post raised the question of how these comments were missed.
- Category: Blind spot (coverage gap). Not a frozen-test input. Does not change the composite.
- Missed items: Fortune interview, 10 Dec 2026 3:29 PM ET, Microsoft president Brad Smith said a cyber disruption of critical infrastructure (water supply, food chain, or electrical grid) could happen in the next 60 days, "living on borrowed time." Separate: Axios, 11 Dec 2026, Dimon and Smith briefed senators that AI-enabled cyberattacks could disrupt banks and tech companies.
- What was on file instead: 8 Dec ~6:45 PM ET trend-log entry for Smith's earlier "neuralese" warning, scored NEW 30 as signaling/policy. The 14 Dec delayed-feed catch-up digest listed headlines about Smith urging Congress to accelerate AI regulation, dated 13 Dec, without the 60-day claim.
- Why missed: The Fortune interview landed after the 10 Dec morning runs. Saved daily scan reports stop at 9 Dec. The 14 Dec daily scan report does not mention Smith, Dimon, or the 60-day warning. Shutdown watch and delayed feed were paused; the 14 Dec catch-up did not carry the 60-day line. Frozen 72-hour passes check BleepingComputer, The Record, and CISA, which are incident feeds, not executive warnings.

## Method notes

- Distinct flags were counted from the final running hit and near-miss counters, the run-log tally, and the cluster names, not from the number of jsonl lines.
- Lead times use the timestamps in flags.jsonl and the ACERS strike time recorded in the pass 6 theater cross-reference (~19:05 ET 13 Dec).
- The 14 Dec shutdown-watch catch-up is cited only as the outside marker comparison. Its own header says it is not part of the frozen test, and it was not used to rescore any flag.
