# Round 32 amendment A7 v2, council round 2: Opus seat

**Seat.** Opus (`claude-opus-5-5`, high). Read-only except this file. I ran no games, opened no Phase 2 output and
computed no score. I used synthetic reasoning only.

**Read this round.**
- `round32/amendment_A7.md` v2, and the round 1 reviews `advisor/round32_A7_sol_r1.md` and
  `advisor/round32_A7_opus_r1.md`.
- Plan v4 sections 4.1, 6.3, 6.4, 6.5, 7 and 8.
- A4 items 1-4 and 10.
- A6 items 6, 12 and 20. The normalized dispatcher reasons are in A6 item 12, as A7 cites them.
- `round32/phase2_roster.md`, and `round32/lever_decision.md` items 9 and 12. Lever item 9 matches plan 7's gates
  and status text. Lever item 12 gives the one-pilot rule, the early harm stop and the reservation recheck.
- `round32/p2_stage2b_brief.md`.
- `tests/test_round32_p2_stage2b.py`: header S1-S4, the `_reason` helper, and the E1, E3 (all), E4, E5, E6, E7 and
  E8 bodies.
- The header and late rows of `round32/results/phase1_table_v2.tsv`, a frozen Phase 1 output. It has no per-cell
  E_max.

**Carried from round 1, not rechecked.** My round 1 fact F2: `round32_rules.FLOOR` is 0.363029, and no Phase 1 E_max
lies between 0.363 and 0.363029.

**Checks against the tests.** No v2 reading breaks a current assertion:
- `_reason` takes the text before the first " (". So item 1's string format keeps E3 and E6 exact.
- E6 effect below the floor: E's upper bound is 2.5/30, so v2 gives "Phase 2 effect below the floor". Winner risk
  needs E's upper bound at the floor or above, so it is not listed. The test accepts this.
- E6 winner risk: E is 13.2/30 with nothing missing, and W is 0.1. E's upper bound minus W is 0.34, below the floor.
  v2 gives "winner risk".
- E5 coverage can flip: the open bank B mass is named as a coverage reason (item 2, direction gate).
- E1: the fixtures use equal weights inside each stratum, so item 15's normalized weights give the count denominator.
- E3 own AUC: K1 has exactly 10 scored clears, so its own AUC applies (0.65) and the cell is unvalidated. No unit is
  missing, so item 7's activation clause does not fire.
- E3 pooled weights: K12's zero-allocation A7-Big clear frame keeps its membership count (9/16). Item 7's last bullet
  keeps this.
- E6 unavailable E: `outside_reach_closes_gap` is True. Under item 12 only the plausibility answer can be True
  without usable E. See open choice A below.

## Items

### 1. Status reasons: AGREE

- **Faithful.** Yes, to 6.4, plan 7 and S4 ("whatever else applies"). My round 1 objections are kept: which bound of
  E, the string format, and "unvalidated horizon" first. Sol's are kept: status first, the failed reason, and reason
  order never decides status.
- **More conservative reading.** None that moves a status. Reasons never decide status here.
- **Status change.** No.

One loss from my round 1 text: when E's upper bound is below the floor and W is above 0, v2 does not list winner
risk. I had listed it after the effect reason. The row still publishes W, so the owner still sees it. I accept Sol's
narrower trigger.

### 2. Which unknown mass gives each coverage reason: DISAGREE

- **Faithful.** Mostly. The join keeps my objection: the combined mass, and a named kind when both kinds are needed
  together. It drops one clause of Sol's round 1 text: "Use the same rule when missing validation evidence can change
  a gate."
- **More conservative reading.** Yes, Sol's clause, below.
- **Status change.** No. It changes the reason only.

v2's first sentence tests coverage on validation. But the naming order lists only E, the direction and winner risk.
Take a rule where coverage leaves cell X unvalidated (6.4). Its validated E_max stays at the floor or above, so 6.4's
"unvalidated horizon" does not apply. E's upper bound is below the floor. X's loss draws are scored, but they stay out
of E because X is unvalidated. If X validated, X's contribution could lift E's upper bound to the floor. Unknown clear
mass can then change the E floor gate. Plan 7 says such a rule "stays unresolved ("incomplete coverage" or
"reconstruction gap")". v2 would give "Phase 2 effect below the floor" and never name the cell. That misreads plan 7.
It would also tell the next lever council that the effect is small when the real limit is coverage.

**Trace on the frozen roster.** K2, K4, K5, K7 and K11 have no ordinary clear slots. Their non-Boss cells have clear
frames with zero allocation, so those cells cannot validate (roster). That unallocated clear mass is unknown mass
under plan 7. So the bullet below counts those cells as coverage cases. For each of these five rules:
- If E_max on its validated cells (the Ante 8 Boss alone) is below the floor, the primary reason is "unvalidated
  horizon" (item 1). The bullet does not apply.
- Otherwise, if E's upper bound is below the floor and the scored non-Boss loss changes could lift it to the floor,
  the primary reason becomes "incomplete coverage", with the cells named. Under v2 it would be "Phase 2 effect below
  the floor".
- Otherwise, the reason is unchanged.

The Phase 1 table has no per-cell E_max, so I cannot say which case each rule falls in. Every case is unresolved.
Item 3's gates and item 12's answers do not change.

A frame with no clear unit at all, like K7 in the E3 own-labels test, holds no unknown mass. Its cell is unvalidated
for want of a label, and that is not a coverage case.

Replacement: add this bullet at the end of item 2's text.

> - Validation is also a route by which coverage changes a gate. A cell is a coverage case when it is unvalidated for
>   the rule (6.4) and some completion of the unknown units in its AUC inputs (missing, refused, unsupported or
>   unallocated clear and loss units in the contributing frames) would validate it. A cell unvalidated with no unknown
>   unit in its AUC inputs, such as a rule frame with no clear unit, is not a coverage case. When adding a coverage
>   case cell's E contribution at its upper bound would bring E's upper bound to the floor, the unknown mass in that
>   cell's AUC inputs joins the bank A loss mass for naming, by the same kinds and the same tie rule. The detail names
>   the cell. This is for naming only: item 3's gate results and item 12's answers do not change.

### 3. Point estimates and gate bounds: AGREE

- **Faithful.** Yes. Sol's full-range test is the same test as my round 1 "same side of the threshold". It is the
  reading 6.5 supports ("unresolved when coverage can change ...").
- **More conservative reading.** Requiring equal endpoints would block every pass with any missing draw. 6.5 does not
  support it equally.
- **Status change.** Yes. It is the conservative reading.

### 4. Unavailable or unusable E: AGREE

- **Faithful.** Yes, to plan 7 ("else E is not usable") and A4 item 10.
- **More conservative reading.** v2 already takes it: an unresolved direction makes E unusable.
- **Status change.** No. Such a rule cannot pass under item 3 anyway.

### 5. K12 and the cash vouchers of K11: AGREE

- **Faithful.** Yes, to 6.3. The join keeps my objections: one K11 E, status and reason; the key as a named loader
  input; and the voucher section outside `rows`. It adds Sol's unknown-key clause and the unmeasured mechanisms. S1
  and E10 stay true, because `estimate` still ignores `public` and `descriptor`.
- **More conservative reading.** Splitting K11 into gated voucher rows would make K11 harder to judge, but it would
  change the frozen roster. 6.3 says "reported by voucher key", not gated by it. It is not equally supported.
- **Status change.** No. The voucher section decides nothing.

### 6. Recurrence: AGREE

- **Faithful.** It is an inferred reading. Plan 7 names the reason, and 4.1 limits Phase 2 to the first decision.
  Sol agreed that Phase 2 adds no recurrence test.
- **More conservative reading.** A recurrence test in Phase 2. No frozen text defines one.
- **Status change.** No.

### 7. Partly missing units: AGREE

- **Faithful.** Yes, to 6.4 and 6.5. My AUC bounds are kept. The concordance bound is exact, not loose: concordance
  rises with clear scores and falls with loss scores. So all clears at their low ends and all losses at their high
  ends is one achievable joint assignment. Sol's activation clause can only withhold validation. The W and harm text
  is the round 1 text both seats agreed.
- **More conservative reading.** Count toward the 10 only units with every bank A draw scored. The text supports it
  less well. 6.4 says "scored copy-deals", and the AUC bounds already carry the partial missingness. It would also
  drop a unit for one unsupported draw out of D. I keep v2.
- **Status change.** Yes, through validation and W. Each choice is the conservative one except the support count
  above.

### 8. The bootstrap deal union: AGREE

- **Faithful.** Yes, to A4 item 10. Both seats agreed in round 1.
- **More conservative reading.** A roster-wide union. It does not widen intervals in one direction, so it is not more
  conservative.
- **Status change.** No. It enters no gate.

### 9. Refusal counts and the unknown weight: AGREE

- **Faithful.** Yes, to A4 item 1 and A6 item 6. The join keeps my count unit (once per work unit, bank and draw) and
  my clear-and-winner number. Sol's target-frame weights fix the multi-target weight that my round 1 text left loose.
  The unknown-weight column uses the E bounds' normalized weights, so it reconciles with the E bounds.
- **More conservative reading.** None. These are readouts. Larger readout numbers would not make any gate harder.
- **Status change.** No. See open choice B for the S2 field mapping.

### 10. The floor: AGREE

- **Faithful.** Yes. Plan 7 and lever item 9 print 0.363029 in brackets, and `round32_rules.FLOOR` uses it.
- **More conservative reading.** 0.363029 is the stricter number for a pass. For a failure the lower 0.363 would be
  stricter. Phase 2 takes "failed" from Phase 1's all-later E_max. By my round 1 fact F2, no Phase 1 E_max lies
  between the two numbers.
- **Status change.** No.

### 11. Table columns: AGREE

- **Faithful.** Yes, to plan 6.3 and 8, A4 items 2 and 3, and lever item 12. Sol's per-frame cash means settle the
  multi-target weight. The pilot cost is reported only when it covers the full 900-game pilot. My formula survives as
  a labelled continuation-only subtotal, with its 2 x D correction. This settles my round 1 question about the
  pilot's span.
- **More conservative reading.** Leaving pilot cost unavailable when only continuation timings exist. Sol offered it
  as an alternative. A labelled subtotal is shown beside its formula and says what it leaves out, so it misleads no
  one.
- **Status change.** No. Cost enters no gate.

### 12. The outside-reach check: AGREE

- **Faithful.** Yes, to plan 7 and lever item 9. The join keeps my objections. Eligibility uses E's lower bound. With
  unusable E, the answer counts the outside ceiling alone. Sol's stricter eligibility and "a zero ceiling cannot close
  a gap" are kept.
- **More conservative reading.** v2 already takes the stricter reading at each choice.
- **Status change.** No. Pilot eligibility is not a status.

With no validated cell, the within-reach ceiling is 0. So the sentence "Say when the within-reach ceiling alone
already reaches it" can never fire. This is harmless.

### 13. Interface choices: AGREE

- **Faithful.** Yes, to S1-S3. My REASONS change and Sol's tests-only list are both kept. "No existing assertion is
  weakened" holds. Adding reasons to REASONS widens no assertion that uses COVERAGE_REASONS or an exact string.
- **More conservative reading.** Re-checking the Phase 1 gate inside `estimate` could change which rows are scored,
  against the frozen roster. It is not conservative.
- **Status change.** No.

Open choices A and B below belong here as mappings. They need no further round.

### 14. Input checks: AGREE

- **Faithful.** Yes, to 6.5 and A6 item 20. This is my round 1 text, with Sol's added checks on the work units and
  banks.
- **More conservative reading.** v2 already takes it. It refuses interrupted, failed, refused, timing-mode and
  markerless outputs.
- **Status change.** Only in the sense that an invalid run gives no status.

### 15. The stratum denominator: AGREE

- **Faithful.** Yes, to 6.5's "weighted sample mean". I withdraw my round 1 note. Count and weighted denominators
  agree only when design weights are equal inside a stratum. The inclusion probability is constant inside a stratum,
  so the normalized weight is proportional to the design weight.
- **More conservative reading.** The count denominator is not more conservative in general. It can push a stratum
  outside its fixed mass in either direction.
- **Status change.** Yes, when a stratum has unequal weights. v2 is the faithful reading. E1's fixtures still pass.

### 16. Bootstrap readout details: AGREE

- **Faithful.** Yes, to A4 item 10: seed 32, 2,000 draws, the 2.5th and 97.5th percentiles, and undefined AUC
  replicates counted.
- **More conservative reading.** None. The intervals enter no gate.
- **Status change.** No. See open choice C for the generator's scope.

### 17. Winner-risk coverage readout: AGREE

- **Faithful.** Yes, to 6.5. The frozen W bound decides, and a winner outside the horizon stays fully at risk.
- **More conservative reading.** None. The readout enters no gate.
- **Status change.** No.

Every late roster horizon reaches the Ante 8 Boss (roster, W_1 = 0). So the readout covers unscored in-horizon
winners. For the five saturated winner reserves (K2, K4, K5, K7, K11), those are the unsampled winners. Item 2 names
them as "incomplete coverage" (unallocated mass) only when scoring them could change the E - W check.

## Other open choices the list misses

None of these can change a status. The coordinator can fold them into item 13 as mappings. I would AGREE to v3 with
or without them.

- **A. `outside_reach_closes_gap`.** S2 has one bool. Item 12 has two answers: plausibility and direct eligibility.
  E6's unavailable-E test needs True without usable E, so the bool must hold the plausibility answer. Proposed: "The
  S2 field `outside_reach_closes_gap` holds item 12's plausibility answer. Direct eligibility has its own field."
- **B. The S2 aggregate fields.** Item 9 reports by bank. S2 has one `refused_unknown_weight` float and a `total`
  count. Proposed: "`refused_unknown_weight` is bank A's mass, since bank A carries E's gates. `refused_recorded.total`
  is the union of the two kinds over both banks." E8 passes either way.
- **C. The bootstrap generator.** Item 16 names `default_rng(32)`, but not whether one stream serves every statistic
  or each deal list gets its own. E10 requires byte-identical output in any container order. Proposed: "Each rule's
  deal list and each cell's pooled deal list gets a fresh `numpy.random.default_rng(32)`."

## Status changes, summary

Nothing in v2 can change a status in a direction neither seat asked for. The readings that can move a status are item 3
(full-range gates), item 4 (unresolved direction), item 7 (AUC bounds, the activation clause, and W for a partly
scored winner) and item 15 (weighted denominator). Each came from a seat's round 1 text. Items 3, 4 and 7 make a pass
harder or keep more mass unknown. Item 15 is the faithful reading of 6.5. My item 2 change affects only the reason.

A7: DISAGREE (items 2)
