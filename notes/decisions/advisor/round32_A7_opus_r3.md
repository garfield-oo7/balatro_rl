# Round 32 amendment A7 v3, council round 3 (the last): Opus seat

**Seat.** Opus (`claude-opus-5-5`, high). Read-only except this file. I ran no games, opened no Phase 2 output and
computed no score. I used no cores beyond reading files.

**Read this round.**
- `round32/amendment_A7.md` v3, and the diff from v2 (`git diff 4291fb83e 50190acf3`).
- `advisor/round32_A7_sol_r2.md` and my `advisor/round32_A7_opus_r2.md`.
- Plan v4 sections 3.1, 6.4, 6.5, 6.6, 7 and 8.
- `tests/test_round32_p2_stage2b.py`: header S1-S4, and the E5 and E6 bodies.
- Plan 6.3, A4 items 1, 4 and 10, and A6 items 6 and 20, against the rewritten items 5, 9, 14, 16 and 17.
- `scripts/round32_p2_alloc.py` (`Allocation`), `scripts/round32_p2_dispatch.py` lines 535-555 (`_run`), and
  `round32_rules.L_V`.

**My round 2 objection is met.** Item 2 now carries my coverage-case bullet word for word. My gaps A, B and C are in
items 13, 9 and 16.

**Sol's round 2 replacements.** I checked that v3 holds Sol's text for items 1, 2, 5, 9, 10, 11 (pilot cost), 14, 16
and 17. It does: each of Sol's nine quoted blocks is a substring of v3 after whitespace and quote marks are
normalized (checked with an inline script, no file written). Item 18 holds Sol's three further choices.

**Checks against the tests.** I read every `_reason(` and `"reason"` assertion (lines 615, 689, 697, 715, 728,
749, 784, 803, 1025 and 1081). No v3 reading breaks one:
- E3 unvalidated horizon (615). The clears score like the losses, with nothing missing, so no validation check is
  open. E_max on validated cells is 10/30, so "unvalidated horizon" leads.
- E10 rich world (1081). Four A8-Small losses are unfinished, so the E floor check is open first. The reason is a
  coverage reason.
- Table rows (1025). Non-roster rows keep their Phase 1 status and reason (items 1 and 11).
- E6 effect below the floor. E's upper bound is 2.5/30. Item 1 lists winner risk only when E's upper bound reaches
  the floor, so the reason is "Phase 2 effect below the floor". No mass is missing, so no validation check is open.
- E6 winner risk. E is 13.2/30 and W is 0.1. E's upper bound minus W is 0.34, below the floor. The reason is
  "winner risk".
- E6 failure. The all-later E_max is 10/30, strictly below the floor, so the row fails under item 10. With the upper
  bound at 0.40 it stays unresolved.
- E6 unvalidated horizon. E_max on validated cells is 10/30, so "unvalidated horizon" is primary under item 1. E's
  upper bound plus the outside ceiling (10.4/30) reaches the floor, so `outside_reach_closes_gap` is True (item 13).
- E5 unresolved direction. Item 2 now uses the sign sets of both banks, so the open bank B mass gives a coverage
  reason.

## Items

### 1. Status reasons: AGREE
- **Faithful.** Yes, to 6.4 and plan 7. Status comes first. "Unvalidated horizon" leads when 6.4 applies, and the
  other reasons are kept after it. Plan 7 asks for "the specific reason, including ...", so keeping them is supported.
- **More conservative reading.** None. Reasons never decide status here.
- **Status change.** No.

### 2. Which unknown mass gives each coverage reason: AGREE
- **Faithful.** Yes, to plan 7 ("unallocated mass is never dropped") and 6.5's three gates. Both banks' sign sets
  fix the direction gap Sol found. My bullet keeps the validation route.
- **More conservative reading.** See open choice A below. It is a reading of v3, not a change to it.
- **Status change.** No. It changes the reason only, and the bullet says so.

### 3. Point estimates and gate bounds: AGREE
Unchanged from v2. The full-range test is the conservative reading of 6.5. It can change a status, in the direction
both seats asked for.

### 4. Unavailable or unusable E: AGREE
Unchanged from v2. An unresolved direction makes E unusable. No status change beyond item 3.

### 5. K12 and the cash vouchers of K11: AGREE
- **Faithful.** Yes, to 6.3. One K11 E, status and reason. The voucher section enters no gate. The share now has a
  denominator: all of K11's in-horizon Phase 1 loss mass, by item 15's normalization. `round32_rules.L_V` holds
  `v_seed_money`, `v_reroll_surplus`, `v_clearance_sale` and `v_overstock_norm`. 6.3's "If its E is below the floor"
  could also be read as K11's own reason. That changes only the reason, and v3 keeps the cash caveat in K11's
  detail.
- **More conservative reading.** None that 6.3 supports equally. Gated voucher rows would change the roster.
- **Status change.** No.

### 6. Recurrence: AGREE
Unchanged. It never changes a status.

### 7. Partly missing units: AGREE
Unchanged. It can change a status through validation and W, in the conservative direction.

### 8. The bootstrap deal union: AGREE
Unchanged. Intervals enter no gate.

### 9. Refusal counts and the unknown weight: AGREE
- **Faithful.** Yes, to A4 item 1 ("Count its draws and allocation-adjusted weight by rule") and A6 item 6 (the two
  kinds reported separately). Sol's text puts clear and winner mass in their own frames, with unvalidated cells
  included. My gap B maps the two S2 fields.
- **More conservative reading.** None. These are readouts.
- **Status change.** No.

### 10. The floor: AGREE
- **Faithful.** Yes. Plan 7 says a class fails only when coverage "establishes that its all-later-loss E_max is below
  the floor". Equality is not below. The pass checks use "at least", as plan 7's "E >= 0.363" does.
- **More conservative reading.** v3 is it. A strict ceiling test makes a failure harder.
- **Status change.** Only at exact equality. It moves a row from failed to unresolved, which Sol asked for. My
  round 1 fact F2 (carried, not rechecked): no Phase 1 E_max lies between 0.363 and 0.363029.

### 11. Table columns: AGREE
- **Faithful.** Yes, to plan 8. The subtotal is labelled worker seconds and states its inputs. The exposure count
  uses the census weights of 3.1 (arrivals 1, others 2, over the known 3,000), so 900 x (weight sum) / 3,000 is the
  expected count of certainly qualifying games in a 900-game pilot.
- **More conservative reading.** v3 already leaves the full wall cost unavailable without a full price.
- **Status change.** No. Cost enters no gate.

### 12. The outside-reach check: AGREE
Unchanged. Pilot eligibility is not a status.

### 13. Interface choices: AGREE
My gap A is in. See open choice B for one header line the tests-only edit also needs.

### 14. Input checks: AGREE
- **Faithful.** Yes, to 6.5 and A6 item 20 ("bind the implementation, frozen allocation and work-unit inputs, both
  banks, D and the logged forecast and caps"). The current binding (`round32_p2_dispatch.py` `_run`, lines 535-545)
  holds the implementation, a sha256 of the canonical units list, the banks, the D log and the cap. It holds no
  allocation weights. So reproducing the allocation from the frozen frames is the right check.
- **More conservative reading.** v3 is it. It rejects more bad inputs.
- **Status change.** Only in that a rejected run gives no status.

### 15. The stratum denominator: AGREE
Unchanged. It is the faithful reading of 6.5's weighted mean.

### 16. Bootstrap readout details: AGREE
- **Faithful.** Yes, to A4 item 10 and 3.1 (seed 32, 2,000 draws). A4 item 10 keeps the allocated E denominators,
  validated cells and zero-allocation mass fixed, and recomputes the AUC pair weight. v3 says the same. A fresh
  generator for each sorted union makes the output independent of input order, as E10 needs.
- **More conservative reading.** None. Intervals enter no gate.
- **Status change.** No.

### 17. Winner-risk coverage readout: AGREE
- **Faithful.** Yes, to 6.5 and A4 item 4 (a winner's estimate is usable only when the Ante 8 Boss cell validates).
  The frozen W bound decides. The readout keeps known harm and holds validation fixed.
- **More conservative reading.** None. The readout enters no gate.
- **Status change.** No.

### 18. Further readouts: AGREE
- **Faithful.** Yes. The first bullet matches S2 (null AUC when there is no comparison). The second matches 6.4,
  which says: "If coverage can change validation, mark the cell unvalidated for the affected rule. Recompute
  within-reach E_max and E on each rule's validated cells." So E's bounds over a fixed validated set are the frozen
  text, not a choice. The third matches plan 7's net harm readout.
- **More conservative reading.** For the second bullet, one could take E's lower bound over every set of cells that
  some completion might validate. That would make a pass harder. But 6.4 fixes the set explicitly, so it is not
  equally supported.
- **Status change.** Yes, through the first two bullets. The first can stop a cell validating. The second sets E's
  bounds. Both act in the direction 6.4 fixes and Sol asked for. The item's source line "None enters a gate" is
  inaccurate for those two bullets; only the net harm readout enters no gate.

## Other open choices the list misses

Neither can change a status. Both are readings of v3 text. I would AGREE with or without them.

- **A. Zero-allocation clear frames in item 2.** I read v3 as coherent and ask the coordinator to record this
  reading. Item 7 decides item 2's fourth check (validation). Under item 7 a zero-allocation frame cannot supply
  observed support, so it never opens that check. The bullet then covers those frames, but only when the cell's E
  contribution at its upper bound could lift E's upper bound to the floor. This is the third case of my round 2
  trace: otherwise the reason is unchanged. For the non-Boss cells of K2, K4, K5, K7 and K11, "incomplete coverage"
  is named only when that E condition holds. The other reading counts every zero-allocation cell as an open
  validation check. It would always name "incomplete coverage" before "Phase 2 effect below the floor" for those five
  rules. That reading names more unknown mass, but plan 7 names coverage only "when that unknown mass can change a
  gate". Both readings change the reason only.
- **B. Where D enters `estimate`.** Item 14 says "Supply D explicitly with the checked inputs" and "The synthetic
  fixture supplies its own D". S1 has no D input. It says "D is the length of a bank's pair list". The tests-only
  edit in item 13 should add the field. Proposed line for item 13: "S1 gains `out["D"]`, the D from the checked D
  log. The synthetic fixture sets it to its own D (4). `estimate` refuses a unit whose pair lists are not both that
  length."

## Status changes, summary

Nothing new in v3 changes a status in a direction neither seat asked for. Item 10 can move a row from failed to
unresolved at exact equality, as Sol asked. Item 14 can only reject a run. Item 18's first two bullets act on
validation and E's bounds in the direction 6.4 fixes. Items 2, 9, 11, 16 and 17 change reasons and readouts only. The
readings that move a status are items 3, 4, 7, 10, 15 and 18, each from a seat's text or the frozen text.

A7: AGREE
