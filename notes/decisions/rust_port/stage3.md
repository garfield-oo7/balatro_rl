# Stage 3: shop C (all arms), teachers, shop view, heads, C3, readouts (report for the council)

Plan row 3 (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:160`). Facts: `stage3/facts.md`; build plan:
`stage3/plan_draft.md` (steps 0-14); cost measurements: `stage3/cost/`. Decision log:
`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## Decisions taken before the build (council confirms at the gate)

The coordinator took these on 9 Nov after checking the helper's claims and consulting the built-in advisor tool. Each
answers one of the plan draft's questions Q1-Q9. Any of them can be objected to at the gate.

1. **Inventory correction, Q1 and Q5.** The plan says nothing is dropped (Sol 1, accepted). These five items are in no
   inventory row, so this is a gap in the text, not a cut:
   - `record_teacher.py`, `menu_ceiling.py`, `gap_noise_check.py` and `slot_map_check.py` are ported in Stage 3 under
     the readouts row. Each reads `raw_state`; the coordinator checked this with grep. The other eight scripts in facts
     section 1 get an import check.
   - The `E2` arm (`scripted_shop.py:77`) is ported and gated with the other stage-2 arms.
2. **Build on the current `rust_score` route, Q2 (option A).** The score-with-edits API (branch `jackdaw-score-api`)
   is not yet approved. Stage 3 does not wait for it.
   - When it lands, its gate re-checks Stage 2's and Stage 3's recorded A and T outputs.
   - The API is additive: the old route stays, and a capability check picks the new one.
   - The score-API thread was told this. If that thread cannot keep the API additive, this question goes to the next
     owner round. Steps 0-3 do not depend on it.
3. **One snapshot adapter per decision, Q3 (option A).** `to_dict` goes through `StateCache`, with cards as dicts keyed
   by `sort_id`.
   - A joker that is offered, bought, scaled and sold must re-enter the Buffoon-pack estimate with its new fields, as
     42404f6's live object does.
   - The `_seen` refresh test for that case is a **required** step-1 acceptance check.
4. **Ported tests re-seeded, Q4 (Stage 1's R1 rule).**
   - Ported tests that played panel or pilot seeds are re-seeded in 795001+. The old tests stay as the record.
   - `test_recipe_readouts.py`'s check against recorded panel rows becomes, in Stage 3, a comparison against the frozen
     checkout's regeneration on non-panel seeds.
   - The check against recorded panel rows is not dropped: it moves to Stage 5, where panel replays are allowed under the
     usual rules.
5. **No `debug_add` refill in Stage 3, Q6.** The plan calls it optional. Shop C stage 1 costs about 207 board builds per
   visit (`stage3/cost/`), which the pad route handles within the Mac batches.
6. **T pass rule for lookahead + C, Q7.** A first divergence may be attributed to a named rule fix whose stream the node
   reads (for example G22, Sixth Sense Glass). The attribution needs two pieces of evidence:
   - the node record;
   - a switched-off control **run on that node** that gives 42404f6's choice.

   If no control can be built for that node, the divergence is unexplained and blocks the gate (owner rule 1). The
   weak attribution form (Stage 2 R4) is not evidence.
7. **`train_bc` parity, Q8.**
   - The inputs must be equal array by array.
   - Then one short epoch with a fixed torch seed in **one** environment, on both input sets, must give equal losses.
     One environment means the torch version is not a variable.
   - No longer training (that is Stage 7).
8. **G36 second half, Q9.** This stays an obligation (`stage2.md`). It is settled in Stage 3 only if T reaches the
   state; otherwise it carries to Stage 5.
9. **Seed block.** Stage 3 uses game seeds 790001-799999, in sub-blocks:
   - 795001+ for re-seeded tests;
   - 790001-790035 already used by the cost pass.

   This block is logged in the TSV. 780001+ belongs to the score-API thread. The helper's first cost pass used
   780001-780004; that output was deleted and rerun on 790001+.

The helper also corrected one point in the plan. `sim.pending_cashout` holds the round total, not the interest
(`v0.2.3 event.rs:261`, `snapshot.rs:965`; converter `convert.py:410`). The interest readout is recomputed and tested
against 42404f6's `round_earnings.interest`.

## Build log

(steps follow `stage3/plan_draft.md`)

### Steps 1-3 (9 Nov, builder notes `stage3/build/notes_123.md`)

- **Built:**
  - `scripts/rust_shop_state.py`: the snapshot adapter, one `to_dict` per decision memoised on `StateCache`. It also
    holds the helpers, `SeenJokers`, `passives` and `size_of`.
  - `rust_view.RsCard`: 11 defaulted fields added. `rust_score.py` is unchanged.
- **Step 2 data** (`stage3/regen/MANIFEST.json`, 467 files with sha256): every target met. The visit counts were C 334,
  D 118, C2 200, C2s 194, D2 130, E2 159, C3 383, run07_s1+C 328 and B 89. C3's Fortune Teller and Steel/Stone cases
  needed injected states (seeds 794201+). The seed check passes, and its control fails. Linux and Mac give the same
  content.
- **Tests:**
  - `test_rs_shop_state.py` (12) covers 4,972 decision states and 2,007 cash-outs. It includes the required `_seen`
    refresh test.
  - `test_rs_shop_passives.py` (6) covers 3,637 Stage 0 (iii) cases and 22,190 recorded `_passives` calls.
  - Every control fails.
  - The coordinator reran both on Linux: 18 passed. The Mac gate: 460 passed, 0 failed, 0 errors, 0 skipped, plus
    `check_convert` 7 passed.
- **Mismatches:** 0 unexplained.
- **Carried to later steps:**
  - the 2.4 fixtures (step 5 onward);
  - `round_interest` with rentals, untested because White Stake has none;
  - `BoardSequence` record depth, which may need deeper hooks for step 5's per-hand RNG checks;
  - `SeenJokers`: a joker destroyed between two decisions. Step 6 either refreshes on hand-play steps or shows the case
    never occurs;
  - step 6 callers use `current_round`, `DiscardsLeftMemo` or `round_interest`, not 42404f6's scratch keys.
