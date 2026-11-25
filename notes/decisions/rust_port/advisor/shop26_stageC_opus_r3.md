VERDICT: AGREE

# shop26 Stage C pre-registration DRAFT v3: Opus seat, council round 3 (24 Nov 2026)

Reviewed: `rust_port/shop26/stageC_prereg.md` DRAFT v3 at 21b02ff21, the four earlier reviews, `ao1_k_rerank.py` with
`out/ao1_k_rerank.txt` and `out/ao1_k_rerank_list.json`, plan v4.1 sections 3.4-3.6, `owner_questions.md` R2-1, and the
K code the script calls (`copier_trade_rule.py:216-261`, `replacement_rule.py:242-250`). I ran two small read-only
checks on the committed listing (one core, `nice -n 19`, no games played). I wrote nothing except this file.

While I worked, commit f09f23a89 landed (Sol r3 AGREE, with non-blocking edits to v3). I reviewed 21b02ff21 as briefed.
Where f09f23a89 already makes one of my edits, I say so. I also read the f09f23a89 diff. **My AGREE holds at
f09f23a89 too**, which matters because the freeze happens at the branch head.

## Blocking objections

None.

## Non-blocking points

1. **Who amended plan 3.5.** At 21b02ff21, lines 171 and 448 call the use of historical V "an owner amendment of 3.5".
   The owner's R2-1 answer chose the reorder only (`shop26/owner_questions.md:53`). It did not decide the spending
   gate. The council decides that under the Autonomy rule. **f09f23a89 fixes this in 4.1** ("one plan amendment in two
   parts"). Also fix the Opus R2-B2 row of section 14 to match, and report the amendment to the owner at the freeze.
2. **Say that the subset has no V of its own.** V = +0.83 is the AO2 average over the whole Blueprint-only stratum. The
   266 kept fitting trades are a subset chosen after the fact, and nobody measured V for that subset. Add one sentence to
   "What this bank rests on" (4.1).
3. **Count differences from my round 2.** My r2 appendix gave 77 / 95 / 93 fitting trades, 58 / 79 / 82 full-board
   pairs and 20 / 23 / 28 probe paths. v3 freezes 77 / 95 / 94, 58 / 79 / 83 and 21 / 24 / 28. Section 14 credits
   77 / 95 / 94 to me. The live and same-trade counts match every cell I printed in r2 (101 / 113 / 114 live and same
   sale; 355 live), so the difference lies in the target comparison alone. The likely cause, which I did not verify:
   v3 compares target sort ids on the real post-buy snapshot, and I compared target keys on a board I built myself. Every floor clears by about 2x on either set of numbers. Freeze the committed
   script's numbers, and in section 14 call them "the committed script's counts; Opus r2 had a slightly different
   method".
4. **The AO2 reproduction sample.** My r2 bar was a sample of at least 80 sale labels. The 99 sampled firings
   include 82 sale labels, so the bar is met (my check 2). But `choose` returns at once when a firing has one
   candidate (`copier_trade_rule.py:230-231`), so those firings reproduce trivially. 79 of the 99 sampled firings (all
   79 are sales) have more than one candidate. The freeze receipt should say "99 sampled firings, 82 sale labels, 79
   with more than one candidate".
5. **Section 8 still says 927000-929999 is unused.** Line 373 (380 at f09f23a89) lists it under "Not used by Stage C".
   Line 369 and 4.1 say B may extend into it. Write: "927000-929999: used only if fallback B is taken and its
   count-only extension fires; reserved in that case". f09f23a89 adds the reservation to 4.1 but not to section 8.
6. **Section 7 under B.** f09f23a89 says the extension's games are in the budget, but the table in section 7 does not
   list them. Add "up to about 9,000 extra scan games plus the K arms on their eligible deals" to the B row. (This is my
   r2 non-blocking point 7. Section 14 says it was accepted, but the text does not carry it.)
7. **Section 1's forecast** should give the target-change fact with its ante-band split: on fitting Blueprint trades
   that stay live under both rules, AO1 moves the copier to a different target on 20 of 55 at Antes 1-2 and 68 of 298
   at Antes 3-8 (Opus r2 check 3). This is my r2 point 6. Section 14 says it was accepted, but the text does not carry
   it. Under A the bank drops these trades, so the fact matters mostly for the forecast.
8. **The seed-slot index.** "PPO seed 100 + 5 x index (index = its position in the table)" does not say whether the
   index counts from 0 or 1 (line 80). Give the first and last seeds (for example 100 and 545) in the freeze row.
9. **The header is stale.** Line 8 says "v2 answers council round 1". Change it to "v3 answers rounds 1 and 2
   (sections 13 and 14)".
10. **The loader recompute** (4.1 "Either way") should say which machine runs it: the Linux box, which holds the raw
    Stage B out, or the Mac after the sha256-checked copy of section 9. f09f23a89 already pins the listing sha256
    (`27c9887a97fa7bea5a414aef35632fe011afe3f1c76a9bc533407e6f699afc80`, which matches my read) and the manifests.
11. **f09f23a89 dropped the pre-freeze Lab check.** It replaces the open item ("the Lab thread confirms whether item
    1 of the 22 Nov decision touches Stage C") with an inference "from the record", and deletes it from section 11.
    Neither seat asked for that, and my r1 asked for the check. The inference is supported:
    `notes/decisions/handoff.md:459` records "Joker reorder never drops (owner, 22 Nov 00:00 SGT)", with the same
    timestamp as the decision. Section 0 should cite that line. Otherwise, restore the Lab check.

## Answers

### 1. Are my round-2 blocking objections resolved?

- **R2-B1 (`alt_sales` rows read as joker indices): resolved.** `ao1_k_rerank.py` rebuilds K's whole candidate set
  with K's own `paths`, from the saved table and mask, and decodes rows by their entity target (lines 75-82). It ranks
  the set with K's own `choose`. The patched `family_order` uses AO v1's target at every ante with no ante check
  (line 24; `replacement_rule.py:242-250`), so the AO1 ranking at Antes 1-2 is real. `choose` reads `family_order`
  from module globals (`copier_trade_rule.py:242`), so the patch takes effect. Both hard checks are asserts in the
  script (lines 117-120), and the committed output ends with "HARD CHECKS PASSED 982". The full-board test uses
  `joker_slots`, as Sol asked. I recounted the Blueprint table from the listing (check 1). It matches 4.1 cell for
  cell, and all 572 Blueprint firings have both the matching count and the recorded trade.
- **R2-B2 (bank source): resolved by the form I named in round 2.** My r2 ruling for B rested on plan 3.5, which tied
  the spending gate to the training reorder. I also said that if Sol ruled A, the stricter A (live, same sale, same
  target, counts from the fixed script) was the form I could accept in round 3. v3 takes exactly that form, freezes
  counts from the fixed script, and amends 3.5 openly instead of treating V as an AO1 number. The B fallback now
  carries the AO1-live filter, the extension, the "OT waits, P and O do not" rule and the "no C1 readout before B's
  route" rule.

### 2. The bank: rule on it

**The AO1-consistent bank (A), with the wording edits of points 1 and 2.** Fallback B stays written as the
conservative fallback.

Reasons:
- **The kept labels are the AO2 trades that AO1 repeats exactly.** On each kept state, AO1-ranked K makes the
  recorded trade, the copier is live under AO1, and it copies the same joker (by sort id) as in the game where V was
  measured. Of the remaining uncertainty, only the value under AO1 is unmeasured. The draft says so.
- **B buys little protection for its cost.** Plan 3.5 lets only a point estimate of V at or below zero stop OT. B costs
  about 2-2.5 Mac h plus a readout and a review. The spend it would guard first, OT's C1 slice (3 of 9 lanes and 6,000
  of 18,000 evaluation games), costs about 1.2-1.9 Mac h by section 7's rows. OT's C2 runs only if OT passes the
  mechanism gate and both screens, and C2 is itself the blinds test under AO1. B's V would also measure K's forced
  trades, not what the teacher adds, so it would still not answer the live question.
- **Why I weigh the cost differently from round 2.** In r2 I used the same comparison as a reason for B: B is cheap
  next to what it guards. The cost facts have not changed. What changed is the bank. In r2 the choice was B against a
  bank that kept 63 trades on which AO1 gave the copier a different target, and those trades had no value evidence
  at all. The
  stricter bank drops them, so B would now guard only the gap between AO2's V and the same trades played under AO1.
  For that gap, B's price is no longer worth paying.
- **The floors clear by about 2x.** Fitting: 77 / 95 / 94 against 40. Pairs: 58 / 79 / 83 against 20. Probe paths:
  21 / 24 / 28 against 10. P and O never wait on this gate.

Plan 3.5 now has two parts. The owner chose AO1 (R2-1). The council, under the Autonomy rule, keeps V = +0.83 under AO2
as the historical spending gate, and OT's C1 lines and C2 are the live AO1 test. The write-up must say that V is an AO2
number for the whole stratum and was not measured on the kept subset.

### 3. The ordered C1 route (5.1) and the joint C2 rule with the seed-slot table (2, 5.4)

**Correct and complete, apart from point 8.**
- **The route.** It reads incomplete cohort, then harm, then buying, then the teacher lines (OT only), then keeping,
  and each line is recorded separately. No outcome now matches two verdicts. A (games) pass survives a failed teacher
  line. The teacher gates hold OT only. P and O play both blocks if OT is held. Any case the route does not cover goes
  to the council, which is a safe default. This resolves my r2 point 4 and Sol r2-2.
- **The joint C2 rule.**
  - Holm on the two two-sided p-values is valid whatever the dependence. The two tests share P slots 1-5, and O slots
    1-5 if O advances.
  - An invalid endpoint counts as p = 1, so a failed C2-O makes the conditional C2 the smaller p. It is then tested at
    0.025, which matches the power cutoff it was sized at.
  - f09f23a89 records the scheduled family before the first C2 lane, which closes the last gap.
  - The degrees of freedom are right: 30 lanes minus 6 cells gives 24 for C2-O, and 6n - 6 for the conditional C2.
- **The seed slots.** They are ordered and disjoint, and each slot's numeric resets (seed to seed+4) stay clear of
  the C1 set 81-87 and of every set in code_facts 2 (1-7, 21-27, ..., 71-77). Only the index base is unstated
  (point 8).

### 4. Defects v3 introduced

No blocking defect. The new text adds:
- the "owner amendment" attribution (point 1, fixed in 4.1 at f09f23a89);
- the section-14 credit for counts I did not produce (point 3);
- the "99 of 99" line, which does not say how many firings were trivial (point 4);
- the seed-slot formula without an index base (point 8).

f09f23a89 adds one more: it drops the pre-freeze Lab check (point 11).

Points 5-7 and 9 are older text that v3 did not update. The native contract, the admission route, the deals, the
machines and the storage rules read as in round 2. No arm has a reward term. AO2 enters no Stage C training or
evaluation, and every Stage C arm keeps a reorder (AO1 scope, `ao=True`).

## Appendix: diagnostics (read-only, Linux, one core, `nice -n 19`)

**Check 1: the 4.1 table from the committed listing.** I loaded `out/ao1_k_rerank_list.json` (sha256 27c9887a...afc80,
982 rows, all `pair_valid`). I counted the Blueprint rows where `ao1_same`, `live` and `same_target` all hold, by
lineage, split and type. Fitting (direct + sale_free + sale_full) came to 15+4+58 = 77, 12+4+79 = 95 and 8+3+83 = 94.
Full-board pairs came to 58 / 79 / 83 and full-board probe paths to 21 / 24 / 28. On all 572 Blueprint rows,
`n_trades_equal` and `recorded_in` were both true.

**Check 2: the AO2 sanity sample.** The script samples every 10th file of the 982 (sorted). That gives 99 firings: 82
sale labels (`type` not `direct`) and 17 direct buys. 79 firings have `n_candidates` > 1, and all 79 are sales.

`git ls-files` shows that the script, the text output and the listing are tracked.
