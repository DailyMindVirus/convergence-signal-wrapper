# Per-actor arcs: stacking vs parallel incidents

Draft v0.1, unvalidated. Purpose: show whether the overall score is carried by one actor's progression through the phases (consistent with a single campaign) or by several unrelated streams that happen to overlap in time (parallel incidents). Per-actor arcs are **diagnostic**. They do not feed the overall score and are never summed into it.

## Actor classes

| Class id | Contains |
|---|---|
| state-linked-theater | Items attributed, on documented evidence, to a state-affiliated unit active in a conflict theater, including that unit's own claims |
| ai-framework | Items where a documented agentic offensive framework was observed in use. The class tracks the **tool**, not an identity: operators may be anyone |
| other-state | Other state-linked actors |
| unknown | Everything else, including unattributed items and named non-state groups until a class is added |

Assignment priority: a named identity at level A2 or above beats a tool observation, which beats unknown. Each item lands in classes by weight; weights always sum to 1 (mass conservation).

## Attribution levels

| Level | Meaning | Weight to the named class |
|---|---|---|
| A3 | Official attribution from a primary source, or a first-party statement that the tool was observed in the incident | 1.0 |
| A2 | The actor's own claim, or a named attribution by one credible vendor or outlet, or two independent major sources naming the same actor | 0.6 |
| A1 | Circumstantial: shared tooling or targets, "suspected X", officials speaking without attribution | 0.3 |
| A0 | None | 0 (100% unknown) |

The unassigned share stays in the unknown class. Tool-class items default to A3 if verified, A2 if claimed, A1 if unverified.

## Reassignment (deterministic, never retroactive)

- **R1** A new primary-source attribution naming the actor moves the item to that class at A3.
- **R2** Two independent first-party or major sources naming the same actor: A2.
- **R3** Campaign inheritance: an unknown item sharing a campaign_id with an A2-or-better item may take A1 (0.3) toward that actor, never more. It lapses after 30 days unless a new source refreshes it.
- **R4** A first-party source documents a framework in use: move to ai-framework (level by status).
- **R5** Never reassign on language, timing, target fit, code comments or who benefits. Those are not evidence.
- **R6** Reassignment takes effect on the date of the new source. Earlier as-of dates keep the old assignment. Every move is logged. In the item schema this is the class_history field.

## Arc computation

For class c (and, inside it, each named actor key), take items with assignment weight a_i:

- E_p^c = sum a_i x status_weight x decay, with the same weights, half-lives and k as docs/phases.md.
- S_p^c = 100 x (1 - exp(-E_p^c / k_p)); arc_c = sum weight_p x S_p^c.
- P3 for a class uses only actor clusters (not method clusters) whose events were assigned to that class, scaled by the mean assignment weight.
- Items with actor_role = target-of-response (for example sanctions on a named unit) count in the class's P5, so the arc shows how far the *response* has progressed against that actor.
- Per-actor arcs use the global k values **unrescaled**, so they run low and are read as lower bounds. The global arc is computed from all clean items, never as a sum of actor arcs (the saturation curve is nonlinear).
- Report: arc_c, S_p^c, furthest active phase, phase order (which phase went active first), days since the newest item.

## Reading the arcs: stacking vs parallel

| Pattern | Reading |
|---|---|
| One class's arc is a large share of arc_raw, and its phases went active in order P2 then P3 then P5 (or P4) | **Consistent with single-actor stacking.** Still requires linkage evidence (link ledger) before the word "campaign" is used |
| Most mass sits in the unknown class, or the arcs of several classes are each small | **Consistent with parallel incidents.** The headline score is mostly co-occurrence |
| Phase mass comes from several classes that went active at unrelated times | **Parallel streams.** Do not read as one arc |
| A class's P5 is driven mainly by target-of-response items | The response is ahead of the evidence of conduct. Check that the underlying attribution is at A2 or better |
| The share of arc_raw held by classes other than unknown rises only through reassignments (R1 to R4) | The change is an attribution event, not new activity. Compare against the earlier as-of replay |

These are reading aids, not tests. The verdict that matters for the whole cluster comes from D and L (docs/workers.md). Arcs show *where* the mass sits; the skeptic and the link ledger decide how much of it is connected.

## Actor registry

A registry is a JSON list of {actor, aliases, history}. Aliases are used to merge name variants. History entries (dated, out-of-window) are listed beside current items and **never scored**. Equal footing: every country scores identically (event score = 100 x status weight x sector weight; critical sectors 1.0, others 0.6). See examples/synthetic-registry.json.

## Output schema

See the actor worker schema in docs/workers.md.
