# Precursor mapping: abnormal money or market flows

Local draft, 15 Dec 2026. Point value changed from 3 to 1 on 15 Dec 2026 at 6:05 PM ET, at the owner's request. Not wired into the frozen 72-hour test, the live composite, or the public repo.

## Rule

Every market-movement item the daily scan already emits is evaluated. Qualifying kinds: selloffs, futures gaps, volume spikes, index moves, and crypto market moves. Deposit withdrawals and currency hoarding also qualify, because those were the money-flow form in the 1933 and Greece 2015 cases.

If the item meets the threshold below, tag it `precursor-abnormal-flows` and award 1 point on the precursor checklist, once per distinct flow episode. The same episode reported on several days counts once.

## Threshold (draft, not fitted)

Award the tag only when the item itself records at least one of:

- A broad equity index, or a major crypto asset, down 7% or more in one session. 7% is the Level 1 market-wide circuit-breaker decline that fired on 9, 12, 16, and 18 March 2020.
- A broad equity index, or a major crypto asset, down 10% or more from a recent peak within about 10 days. The February 2020 selloff was 12.8% from the 19 February peak by 28 February.
- Deposit withdrawals or currency hoarding running at least three times the prior daily pace. In Greece in June 2015, daily withdrawals rose from about €200–300 million to about €1 billion.

A futures gap or volume spike qualifies only when the item states a move of that size, or states that volume or the gap is far outside the recent pace and gives the comparison. A price level alone, with no size of move, does not qualify.

## Exclusions

Do not tag:

- Access outages, technical bugs, vendor breaches, or precautionary offlines of banking apps. The 16 Nov 2026 Chase, Bank of America, and Wells Fargo access outages are excluded. Chase attributed them to a technical bug.
- Ordinary moves below the threshold, including a correction of about 3%, a futures move of about 0.5%, or a crypto price quote with no abnormal change.
- Oil, gold, or currency moves, unless the item is a deposit-withdrawal or hoarding flow.
- A scheduled withdrawal halt or a declared bank holiday. Those are stops, not the abnormal-flow precursor.
- Rate decisions, as such.

## Checklist use

P6a requires a checklist total of 6 or more and at least two different precursors. This mapping can supply the abnormal-flow precursor's 1 point. It does not by itself declare P6a or P6b.
