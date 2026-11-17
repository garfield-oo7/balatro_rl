# Stage 3: shop C (all arms), teachers, shop view, heads, C3, readouts (report for the council)

**Gate: PASSED 10 Nov 2026** (GPT-6.1-Sol, round 3 of 3, AGREE with no open objection;
`notes/decisions/advisor/rust_port/stage3_sol.md`, `stage3_sol_r2.md`, `stage3_sol_r3.md`).
- **Evidence:**
  - builder A Mac gate: 556 + 7 (`stage3/build/out_4567/mac_gate_A_SUMMARY.txt`);
  - two-route gate after the score API fold-in (`stage3/gate_coord/`): dict route 577, plus 1 environment skip rerun and passed; API route 568, with its 2 lookahead failures fixed in 2bd4fba and the 8-test file rerun;
  - SeenJokers fixes: cda143e and 0d8bd7c. `test_rs_shop_decisions.py` gives 21 passed on the Mac.
- **Admitted rule fixes, within round 1's source-bounded scopes and controls:**
  - G21: Seeing Double reads Smeared;
  - G17: Satellite counts distinct used Planets;
  - G22: 8 Ball tests room before it rolls;
  - G23's end-of-round part: the Gros Michel / Cavendish odds read probabilities normal. 42404f6's cause is `engine/game.py:1983-1994`, which builds the round-end snapshot without probabilities_normal.
- **Accepted limits:**
  - arm B `pack_picks` are covered by the regenerated complete rows only;
  - Stone re-centring is restricted to one-hand deck-value boards without a round end.
- **Not certified by this gate:** the deferred items (T replays, readouts, BC, A6b pruning; amendment A9), or activation of `main`.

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

### Steps 8-9, builder B (9 Nov; notes `stage3/build/notes_89.md`)

- **Built:**
  - `scripts/rust_baselines.py`: the greedy, greedy-discard, lookahead and menu-argmax players; the plain evaluator;
    the CLI, with the worker-chunk RNG replayed.
  - `scripts/rust_shop_view.py`: the four encoders rebuilt field by field, `describe`, and the consumable gate.
  - Five test files, plus `tests/test_rs_players_support.py`.
  - `rust_score.py` and `rust_shop_state.py` are untouched.
- **Data:** 273 files on seeds 793001+ (`stage3/regen/MANIFEST_B.json`). The seed check passes, and its control fails.
  Linux and the Mac give equal content on 9 of 9 games.
- **Step 8, bit-equal:**
  - 1,504,954 lookahead nodes over 678 decisions;
  - 1,215 greedy, greedy-discard and menu-argmax decisions;
  - the plain evaluator on 369,535 played combos and 5,000 synthetic hands.
- **Step 9, bit-equal:**
  - 16,533 shop rows on 1,059 states;
  - 2,705 consumable-gate answers;
  - both heads' forward passes.
  - The 36 Aura states differ only by the allowed expansion, and are equal with it switched off.
- **Mismatch classes:** 0 unexplained. Two compat measures, each with a switched-off control:
  - `PER_FRAME_FIELDS`: Swashbuckler `mult`, and Stencil and Throwback `x_mult`. 42404f6 never updates them, while
    Rust holds Lua's per-frame value. The measure restores 42404f6's value in the shop rows; switched off, 176 states
    differ.
  - `SHORT_NODE_FIX`: 42404f6 scores lookahead nodes with the live deck count. Switched off, 4,503 nodes differ, all
    with Blue Joker held.
  - One test-harness measure: 42404f6's table generator is replayed for tables subsampled on 9+ card hands.
- **A8:** one snapshot per decision, so there is no `to_dict` per node. A node costs 9.5 ms instead of 15.6 ms. The rest
  is `clone` + `replace_state` (about 8 ms), because no engine call sets the hand and deck. This is a score API
  candidate, listed under "Python-shaped patterns kept".
- **Coordinator check:** `test_rs_shop_view.py` spot-checked on the Mac, 8 passed. The Mac mirror's files are
  sha256-equal to the worktree's.
- **Carried to the steps 10-14 brief:**
  - **Required:** the per-frame fields in the base observation. `obs["joker"]` columns 10-11 read `ability.mult` and
    `x_mult` (42404f6 `env/observation.py:468-469, 1092-1093`). On Rust these hold Lua's per-frame value for
    Swashbuckler, Stencil and Throwback, so the agent's observation may differ from 42404f6's whenever one of them is
    held. Check this on states holding them. If they differ, apply the same measure in `obs_compat`, and record why
    the Stage 1 and 2 observation gates did not see it.
  - No Cerulean Bell decision in the data.
  - Step 10 wires `rust_shop_view.ShopActionsWrapper` into `evaluate.make_env`.
  - A latent 42404f6 crash on very short decks (`baselines.py:60`), kept as it is.

### Carried from the score API thread (10 Nov, 00:15 SGT)

- **Score API first part, gates 4.1 and 4.2: passed on the Mac.** The suite, T (36,252 calls) and C (1,131,155 calls)
  are byte-identical, or for 4.2's suite equal in content, against the Stage 2 Mac reference (`score_api/build.md`,
  65b0846 on branch `jackdaw-score-api`).
- **First speed reading** (run07_s1 driver, one repeat, steps/s with the policy): 42404f6 1,247; Rust today about 350;
  Rust with the API 740.
- **Required for the steps 10-14 brief:** in the checkpoint-driven speed games, 20 of the first 130 games split
  between 42404f6 and Rust. One example is seed 780072, step 57, where the same play scores 2,580 on 42404f6 and 3,870
  on Rust (a factor of 1.5, consistent with an edition bonus, G26). Each first split gets classified to an admitted
  rule fix with its switched-off control, or it blocks. The four Rust arms play identical games.

### Resolved: the per-frame joker fields in the base observation (10 Nov, first-campaign step 3 (d), 42ea6ab)

`obs["joker"]` columns 10-11 already equal 42404f6's rule on Rust. On 118 rows holding Swashbuckler, Stencil or
Throwback, through play and the shop, none differs (`first_campaign/build/probe_d2.log`). The control
(`probe_d3.log`) shows the game state holding Lua's per-frame values while the observation shows the config value:
0.2.3's base encoder does not read the per-frame field. No `obs_compat` change is needed. That is why the Stage 1 and
2 observation gates saw no difference. Only the shop rows needed the `PER_FRAME_FIELDS` measure.
