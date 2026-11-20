AGREE

# shop26 Stage B gate: Opus seat, round 1 (20 Nov 2026)

Question: does route "C1: value confirmed" (`shop26/stageB/records/gate.txt`, sha256 baae0718, committed 09:06 SGT
20 Nov) follow plan v4.1 section 3.5 and the frozen prereg, and can it be acted on? Read-only review. I read the
committed records, lists, logs, campaign rows 899-929, `shop26_readout.py` and `shop26_check.py`. I parsed no raw
results.

## Verdict on the route

The route stands. Every step below is checked against the files.
- **Code:** `git diff 97fa9d015..HEAD -- scripts/ native/ requirements-rust.txt` touches only `build_results_page.py`,
  `shop25_interim.py` and `shop25_record.py`. The sha256 of `shop26_readout.py`, `shop26_check.py`,
  `shop26_stage_b.py` and `copier_trade_rule.py` in this worktree equals the freeze commit's. `k_part.sh:7-8` runs from
  this worktree and refuses a dirty `scripts/`.
- **Order (prereg 7):** scan done 06:40 SGT; AO2 and controls 07:33; extension record 07:34; o2 record 07:35; k-lists
  07:36; K tranche 07:36-07:54; sizing readout 07:55 (sd, SE and MDE only, no mean); K rest from 07:55; gate 09:05;
  bank 09:06 (log mtimes and the Z stamps in `run/logs/*.log`).
- **Records written once and read back:** `write_record` refuses an existing file (`shop26_readout.py:736-741`). The
  o2 record's `extension_record` 78b6d054 equals sha256 of the canonical `extension.json`. Its scan and AO2 digests
  equal the extension record's. The gate and bank commands require the o2 record's family, block choice and scan/AO2
  digests (`:800-805`). Each record file has one commit (27ebd5b97, d2ba94450, b84db7c85).
- **Extension (7.4):** Blueprint-only eligible counts AO 573 and AO2 572 (floor 150). Fitting counts per lineage are
  130/138/138 and 130/137/138 (floor 40). `extend: false` is correct.
- **O2 (7.5):** N 363 (at least 150); mean +0.107 (at least 0); lower end -0.116 (above -0.5); idle copiers 158 for AO
  against 41 for AO2. AO2 selected, correct.
- **Gate (3.5):** coverage is per lineage on the Blueprint-only stratum of Kk, fitting deals for purchases and pairs,
  and probe deals for paths (`:579-622`). Values: purchases 130/137/138 (floor 40), pairs 99/105/118 (floor 20),
  probe paths 36/41/39 (floor 10), with all tried paths rebuilt and no failures. V for Blueprint is +0.832, CI
  +0.553..+1.111, N 572, G 324. Point estimate above 0 and lower end above 0 give "value confirmed" (`:676-707`).
  Brainstorm does not enter the route.
- **Checks:** every prereg 9 validity item has a PASS line in the four K validity files (the scan and AO2 files: every
  non-K item): K dollars, K once, step accounting, side records, terminated and untruncated, wins at 24, hashes.
  `pairs` passes prefix identity on the 14 PREFIX fields, the same trade (step, path, sale and buy sort ids,
  `hash_after`), and K lists equal to the eligible sets. Rank-order passes. Controls: 25 PASS. The minimum list holds:
  masked 0 and dead ends 0 everywhere. Linux only (M1 closed, row 892).
**Must-fixes: none.**

## Should-fixes (none of them changes the route)
1. **Plan 3.3 says Kk's mask lifts and the engine's forced removals "are reported"**, and no committed output reports
   them. `kk_lifts` and `k_copier_removed` are recorded (`copier_trade_rule.py:403`), but the readout prints Kf
   removals and resales only in the STOP branch (`shop26_readout.py:691-692`). Before the owner report, either add a
   descriptive, counts-only readout under a dated amendment row and through committed code (Kk lifts, forced removals
   in both arms, Kf copier removals and resales within one blind, sold-joker classes, all by stratum), or have the
   report say these counts are not yet read. V is Kk minus base whatever these counts are, so the route does not
   depend on them.
2. **The gate and bank command lines are not logged.** The o2 record binds the scan and AO2 inputs, and `k_cells`
   binds the K sets to exactly the eligible games. But no record or row names the K outs the gate read. Add the exact
   command lines to the campaign row or to `records/` so the readout can be rerun.
3. **No per-lineage V is printed.** Three lineages pooled can hide one that drives the result. This is optional
   descriptive output, under the same amendment as item 1.

## What the owner report must say
- In plain words: on the 3.8% of games where the fixed agent meets a Blueprint it can afford (with a sale if needed),
  forcing the buy and forbidding its sale (Kk) adds **+0.83 blinds per such game (95% CI +0.55 to +1.11)**. The same
  forced buy with the agent free to sell it again (Kf) adds +0.13 (-0.14 to +0.40), not distinguishable from zero.
  Kk minus Kf is +0.70 (+0.53 to +0.87). **On Blueprint, almost all of the measured value comes from keeping it.**
  Why the agent loses that value under Kf is not read yet: "it sells the Blueprint" is an inference, not a measured
  count (should-fix 1).
- Brainstorm (2.7% of games): +0.63 with keeping and +0.56 without. The sale restriction barely matters there. This
  is reported only; it neither clears nor blocks anything.
- **Size over all games:** all-scan +0.049 (+0.035 to +0.063) blinds per game, below the 0.11 half-width of an
  ordinary-deal comparison. That is why any confirmation must run on Blueprint-opportunity deals. Stage B makes no
  claim about the panel or the win rate.
- **What V is not:** V measures a scripted trade plus a sale ban on the fixed shop13c agents. It does not bound what
  teaching can achieve, up or down (plan 3.5): a forced late buy costs cash and a joker, and the agent never trained
  with a working copier.
- **AO2 replaced AO** by the frozen rule, through the floor test and the idle-copier drop (158 to 41 of 3,236 copier
  boards). O2 itself is +0.107, with a CI spanning zero (-0.116 to +0.331): no blinds gain from the reorder is shown.
- K traded in all 982 eligible games, at each game's first eligible exit; every label group was valid. Coverage was
  met in every lineage. The bank holds 1,336 labels, sha256 1f6f13cf. Every check passed. No extension was taken
  (927000-929999 stay unspent). Everything ran on Linux.
- Next: Stage C1 trains 9 copies. It has not started; it needs its own plan step and council first (below).
- Missing counts (should-fix 1), named as pending if they are not read before the report.

## What Stage C's plan step must address first
1. **The teacher teaches the buy, not the keep.** Its labels are K's SellJoker and BuyCard rows (plan 3.6,
   `:171-173`). The nearer Stage B analogue for a buy-only teacher is Kf minus base (+0.13, CI spanning zero), not V.
   The plan step must state this forecast, and treat C1's (kept) line (at most 25% of Blueprints sold within one
   blind) as the crux. It must also say what arm O, the reorder in training, is expected to do to keeping. Whether a
   keep signal should be added is a council question for that plan step, decided before the freeze; a keep signal
   would be teacher labels, never a reward term.
2. **No decline examples.** K traded in every eligible game, so the bank only ever shows "buy". The weak-board control
   (C1 readout 2) and its fixtures (rich Baron, weak xMult, Mail-In Rebate unsupported, no target) are the only guard
   against indiscriminate buying. Build them before launch. Among Kk's trades, 11 Blueprint buys had no copy
   target at exit ("-" in the coverage breakdown, all strata and blocks); some may be in the bank.
3. **The bank mixes copiers.** `bank()` has no copier filter (`:625-650`), so the 1,336 labels include Brainstorm
   rows. Say whether Brainstorm rows are fitted, and check that the loader's per-batch Blueprint rule holds.
   Independent-replay check of sha256 1f6f13cf before any training (prereg 6).
4. **The C2 precision freeze comes first.** Plan 6 requires the council to fix the smallest worthwhile conditional
   gain and the power method before any C1 readout opens. Inputs available now: the tranche's paired sd per Blueprint
   game is 2.71 (Kk) and 2.27 (Kf). V of +0.83 is a scripted reference with keeping enforced, not a target for a
   taught policy. The thread's planning value of +0.30 sits between Kf and V.
5. **AO2 in the training layer** (plan 5) now runs the estimator at every in-scope NextRound on a copier board.
   Measure steps/s against shop19 F before launch, and pin the layer to `joker_order_rule` VERSION 2.
6. **Code and baseline drift:** Round 27 edits `replacement_rule.py`, `rust_scripted_shop.py` and
   `rust_shop_panel.py` (all in `CODE_FILES`, row 911), and shop25 made LH2RRAOa4 the new baseline (rows 898 and 905).
   The C1 plan must pin its code and state that shop26's comparisons stay against its own frozen controls.
