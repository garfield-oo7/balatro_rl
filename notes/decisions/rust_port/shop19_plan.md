# shop19 plan: noise or training-deal stream (plain continuations from the shop13c finals, obs v2)

Round 20 (`notes/decisions/owner_questions.md`, decided by recommendation). Facts: `rust_port/shop19/facts/stream.md`
(a) and `rust_port/shop19/facts/money.md` (b). Never a reward term: the recipe is shop13c's plain +1M continuation;
only the PPO seed and the training-deal stream vary.

## 1. Question and why it matters for the win rate
shop18's two plain continuations from the same finals differed by +0.252 +/- 0.129 blinds (deal interval), but shop18d
changed the PPO seed and the training deals together [superseded by section 9 item 1: warm starts kept the parent
PPO seed, so shop18d changed the training deals only] (facts (a) section 1), and at the copy level the gap is not
distinguishable from zero (t = 1.33 on 2 df). Two readings lead to different work:
- **Stream:** replaying the lineage's training deals (`TRAIN{K}x{i}_0..~1800`, trained on in at least five
  continuations) costs blinds. Then every continuation should train on fresh deals: a cheap recipe gain.
- **Noise:** one continuation's mean blinds varies by about 0.22 around its recipe's mean (facts (a) section 3). Then a
  trained recipe test at +0.15 needs about 44 copies per arm, so the project should test changes that are fixed at
  evaluation time or large, or pool copies.
The study measures both: the stream effect (primary) and the training-copy sd (secondary, the number every later
recipe test needs).

## 2. Design
- **Trainer flag** `--deal-seed N` (`scripts/train_ppo_baseline.py`): with `--seed-in-prefix`, the deal prefix becomes
  `TRAIN{N}x` instead of `TRAIN{seed}x`; `--seed` still seeds PPO. Absent = today's behaviour, byte-identical
  (argument absent from the manifest). Recorded in the manifest; the resume path refuses a mismatch.
- **Cells** (lineage K = 1, 2, 3; start `shop13c_sK/final.zip`, +1,000,000 steps, shop13c's recipe and flags, module
  pinned a6471310, lanes as shop18c's):
  - **R (replayed stream):** `--deal-seed K`, PPO seeds K+20, K+30, K+40 -> runs `shop19ra_sK`, `shop19rb_sK`, `shop19rc_sK`.
  - **F (fresh stream):** no `--deal-seed` (prefix `TRAIN{seed}x`), PPO seeds K+50, K+60, K+70 -> runs `shop19fa_sK`,
    `shop19fb_sK`, `shop19fc_sK`.
  18 new lanes, 3 per (lineage, stream); six waves of three, about 2.1 h. Fresh prefixes `TRAIN{K+50|60|70}x` appear
  in no manifest of lineage K's chain (checked at the smoke).
- **Not in the primary:** shop18c_sK (R, seed K) and shop18d_sK (F, seed K+10) selected the question; they are
  re-evaluated on the same block as a labelled descriptive row with an "including them" sensitivity line.
- **Evaluation:** never-played block 950000-950999 (1,000 deals), arm AO, greedy, 24 agents (18 new + shop18c/d x 3):
  24,000 games, about 2.7 h at W=12 (measured 18,000 AO games in 2 h 00 min). Panel 100000-100299 arms A and AO for the
  18 new copies (10,800 games, about 1.4 h; descriptive, AGENTS.md "After every training run").

## 3. Rule (fixed before data)
- **Unit:** the training copy. y = a copy's mean blinds beaten (AO) over 950000-950999 (all copies play the same deals).
- **Primary S = mean(F) - mean(R)**, lineage as a fixed block: S = mean over K of (mean of F_K copies - mean of R_K
  copies); SE from the pooled within-cell variance s^2 (6 cells, 12 residual df): SE = s x sqrt(2/9) (for 3 + 3 per
  lineage); 95% CI with t(12) = 2.179. **FRESH HELPS** if the lower end > 0; **REPLAY HELPS** if the upper end < 0; else
  **NO MEASURED READING**. Loophole check clean is required for any reading (no masked actions, dead ends, truncations).
- **Forecast before data:** s about 0.245 -> half-width about 0.25. NO MEASURED READING is the likely outcome; a true
  +0.25 reads FRESH HELPS about half the time. The +0.252 that raised the question is a selected estimate.
- **Secondary N (training-copy sd):** s with its chi-square 95% CI (12 df), and separately within R (6 df) and within F
  (6 df); F's spread includes stream-to-stream variation, R's shares one stream. The deal part is estimated and
  subtracted: sigma_train^2 = s^2 - mean per-copy deal variance (from the per-deal differences between copies of a cell,
  divided by 1,000), printed beside it. Then the budget line: copies per arm for +0.15 at 80% power, two-sided 5%.
- **Scope:** continuations from these three finals, lineage fixed; not a statement about other starts or budgets.
- **Descriptive:** shop18c/d on the block (the sensitivity line S including them as R/F copies); deal-paired copies-mean
  F - R with its deal-only interval (labelled as fixed-copy); Antes 1-4 vs Ante 5+; wins; per-copy means; panel A/AO;
  the **Obelisk tracking line** (shop16_check's code).

## 4. What the result decides (fixed before data)
- **FRESH HELPS:** fresh training deals become the default for every later continuation (`--deal-seed` set to an unused
  value per pass) and the write-up reads shop18d's gap as at least partly stream. A pooled base is then picked only on
  new deals.
- **REPLAY HELPS:** the replayed stream stays; the write-up says so.
- **NO MEASURED READING:** the stream is not shown to matter; later continuations still use a fresh stream (it removes
  one confound at no cost), stated as a convention, not a finding.
- **Whatever S reads, N routes the next pass:** if the lower end of sigma_train's CI is at or above 0.10, a trained
  recipe test needs the copy counts of the budget line and the next passes test fixed-checkpoint (evaluation-time)
  changes or large effects first; if the upper end is below 0.10, trained 3-copy comparisons on 2,000 deals stand
  and shop18d's gap was mostly stream or deal noise.
- The late money (facts (b)): see section 7.

## 5. Validity and controls (minimum list plus)
- Start models' sha256 = shop13 pins (164f0d2c / e0a25f7e / 68de30e4); module pinned.
- The smoke (one short lane each of R and F at a small budget) prints the first deal names played: R must show
  `TRAIN{K}x{i}_0, _1, ...` with a manifest seed different from K; F's prefix must be absent from lineage K's chain
  manifests; the recovery command carries `--deal-seed`; the manifest records it.
- `--deal-seed` absent: the trainer's argument list and manifest unchanged (unit test).
- Every evaluation cell 1,000 (or 300 panel) deals once each, no masked actions, dead ends or truncations; identities
  as pinned. No `native/` or observation change: no clean-clone regression.

## 6. Stops and recoveries
- A lane gate fires: that copy stops, is reported and never replaced; the primary runs on the copies left (cell sizes
  printed; SE from the actual counts).
- One recovery per copy (as shop18): a recovery restarts the deal counter at 0, so a recovered F copy replays its own
  early deals; such copies are flagged in the readout and the primary is also printed without them.
- Validity failure: INVALID RUN, nothing recorded. A loophole-looking result goes to the owner before any claim.

## 7. The late money (facts (b))
To be filled from `shop19/facts/money.md` after its counts are checked against the raw files. Only if the facts show
a spend that stays useful (no joker slot needed, or a held purchase) does shop19 add a fixed-checkpoint test-time rule
on the shop13c finals, with its own rule and forecast written here before any game.

## 8. Selection after data
Seen and never used to tune: panel 100000-100299, 900000-900499, 910000-910299, 920000-921999, facts 930000-930149,
931000-931049, 932000-932299 (money facts), 960000-960009 (build smoke), labels 941000-943599. 950000-950999 is played
once, at the evaluation (refused by shop19_check outside the fresh block; `rust_shop_panel.py` itself does not refuse it,
so it is a convention for every other tool).

## 9. Sol plan r1 (DISAGREE, 4 must-fix) and the changes taken (15 Nov 2026, before any build is final or any lane runs)
Review: `rust_port/advisor/shop19_plan_sol_r1.md`. Each must-fix checked against the code by the coordinator. These
items supersede the lines of sections 1-6 they name.
1. **PPO seeds did not reach continued models** (checked: `train_ppo_baseline.py:641-645` passes only lr/ent overrides;
   SB3 load restores the saved `seed` and `_setup_model` seeds from it). New opt-in flag **`--reseed`** (absent = legacy,
   byte-identical): on a warm start it passes `seed=--seed` into the load; the manifest records `effective.seed` read
   from the loaded model; a resume refuses a mismatch. **All 18 lanes use `--reseed`** (R: also `--deal-seed K`). The
   smoke checks the loaded model's seed. Section 1's premise is corrected: shop18d differed from shop18c in training
   deals only (facts (a) section 1). Each env's first reset plays a numeric seed, so prefix deals start at `_1`; the
   smoke prints the actual first deal names (this small common exception to the R/F labels is disclosed).
2. **Training-variance estimator.** Deal part of a cell's copy-mean variance = mean over distinct copy pairs (a, b) of
   var over deals of (y_a - y_b), divided by 2m (m = 1,000), pooled with weights n_c - 1. sigma_train^2 = s^2 - deal part
   is **descriptive only** (a point estimate, negative values reported as such). The routing quantity is **s**, the
   uncorrected copy-mean sd at m = 1,000 conditional on this block, with its chi-square 95% CI on sum(n_c - 1) df; s_R
   and s_F printed separately (F includes stream-to-stream variation, R conditions on one replayed stream).
3. **Failure policy.** The confirmatory S and N readings are printed only if all 18 lanes finish with no gate stop and no
   recovery. Otherwise: NO CONFIRMATORY READING, with survivor sensitivities labelled descriptive (no replacements). A
   machine crash (not a gate) restarts that lane from scratch with the same seeds (partial folder kept aside), never
   resumed. General counts for any descriptive unbalanced analysis: S = sum_K (mean_FK - mean_RK) / 3, SE = s x
   sqrt(sum_K (1/n_FK + 1/n_RK) / 9), df = sum over nonempty cells (n_c - 1); an empty cell gives no S.
4. **Section 4's low-noise route is removed.** N routes by a budget line: copies per arm for +0.15 at 80% power,
   two-sided 5%, independent arms, normal approximation, 2 x (1.96 + 0.8416)^2 x s^2 / 0.15^2, at s's point estimate
   and at its CI upper end. If the point-estimate budget exceeds 12 copies per arm, the next passes favour
   fixed-checkpoint (evaluation-time) tests or effects large enough for the copies they can afford, stating that budget
   in their plan. A small s here is conditional on these parents and this protocol; it does not validate earlier 3-pair
   recipe claims or decompose shop18d's selected gap.
Should-fixes taken: the primary's assumptions are stated (independent Gaussian copy errors of common variance,
conditional on the three parents and the fixed block 950000-950999; a claim over new evaluation blocks would also need
the arm-by-deal term) and a heteroscedastic sensitivity is printed (Var(S) = (1/9) sum_K (s_F^2/n_FK + s_R^2/n_RK),
Satterthwaite df; descriptive). The 0.22 is an illustrative planning value; "44" was Sol's shop18 pairs figure at
difference sd 0.352 (independent arms: about 34 / 42 / 44 per arm at sd 0.22 / 0.245 / 0.25). Wording: FRESH HELPS
would be "consistent with a stream contribution" for this protocol, not a decomposition of shop18d's gap; fresh deals
after NO MEASURED READING are a convention, not evidence that replay is harmless. shop18c/d stay descriptive with no
fallback promotion; 950000-950999 is refused by smokes and the money facts and is seen after its one evaluation.
Note: with `--reseed`, the shop18c/d rows remain "lineage PPO seed K" copies; they differ from the new copies in that
respect too, another reason they stay out of the primary.

## 10. Amendment AM1: the voucher arm AOV (fills section 7; written before any game on 970000-970999)
Round 20 Q7 (decided 15:47 SGT, commit 1802554d). Facts (b) `shop19/facts/money.md`; code checks and whitelist
`shop19/build/voucher_checks.md` (whitelist fixed from code, `scripts/voucher_rule.py` version 1, before any outcome);
smoke `shop19/build/voucher_smoke.txt` (975000-975029, PASS). Built-in advisor on the rule shape. Named for Sol at the
result review (Sol plan r2 did not see it).
- **Arm AOV:** AO, plus: at a shop decision, if RedeemVoucher is legal for a whitelisted voucher and dollars - price >=
  $25, the rule redeems it (a scripted step, not an agent step). 16 keys kept (Overstock/Plus, Tarot and Planet
  Merchant/Tycoon, Hone/Glow Up, Reroll Surplus/Glut, Grabber/Nacho Tong, Wasteful/Recyclomancy, Telescope,
  Observatory); 16 excluded: Hieroglyph/Petroglyph (lower the ante: blinds beaten would rise without better play),
  Paint Brush/Palette, Crystal Ball/Omen Globe, Antimatter (cards or slots the network cannot see), Magic Trick/Illusion
  (an offer kind never met), Seed Money/Money Tree and Clearance Sale/Liquidation (inputs only a voucher writes; Seed
  Money also moves the $25 threshold), Director's Cut/Retcon (no action), Blank (no effect). No ante gate (as built;
  the $25 floor keeps interest). Caveat for the whole arm: every redemption sets an owned-voucher input
  (`global[90:122]`) that greedy play never set; the blinds measure the package, input shift included.
- **Cells:** shop13c_s1-s3 (+ov2; pinned 164f0d2c / e0a25f7e / 68de30e4), arms AO and AOV, never-played block
  970000-970999 (1,000 deals; `--aov-production`), 6,000 games, played after the stream pipeline's ALLDONE.
- **Rule:** V = AOV - AO, deal-paired copies-mean over 1,000 deals, 95% (z 1.96, k = 1); the checkpoints are fixed, so
  the interval is deal uncertainty for these three copies (scope: these copies). **Exposure gate:** in every copy at
  least 50% of AOV games have a rule redemption (smoke 74%; facts 84% had an offer). **HELPS:** gate met, lower end > 0,
  validity clean (no masked actions, dead ends, truncations; excluded keys never redeemed by the rule; accounting
  steps = agent_steps + rule_swaps + aov_redeems), loophole review clean. **HURTS:** upper end < 0. Else NO MEASURED
  READING. Gate missed: NOT EXPOSED (no verdict).
- **Forecast before data:** half-width about 0.075 (fixed-checkpoint shop arms read about +/-0.13 at 300 deals,
  scaled to 1,000). Meaningful effect +0.10 (a quarter of LH's +0.38 headroom). Six earlier test-time shop arms read at
  or below zero; NO MEASURED READING is the most likely outcome. The direct effects (Grabber +1 hand, Wasteful +1
  discard) could plausibly move late blinds; the input shift could cost.
- **Decides:** HELPS -> the agent's unspent money has a measured use; the next money pass trains the agent to redeem
  (no reward term: e.g. the rule in the training loop or a teacher), and a whitelist ablation (hands/discards vs shop
  vouchers) is the descriptive follow-up. HURTS -> voucher rules set aside. NO MEASURED READING with upper end below
  +0.10 -> vouchers set aside for the fixed agents. Otherwise -> recorded, no further voucher arm without a new reason.
- **Descriptive:** per copy; Antes 1-4 vs Ante 5+; wins; redemptions per game and by key and ante; dollars at shop
  entry AOV vs AO; the Obelisk tracking line.

## 11. Results (15 Nov 2026)
- **Costs measured:** six training waves 15:32-17:37 SGT (about 21 min each, 18 lanes, 0 stops, 0 recoveries); fresh
  block 24,000 AO games 17:37-20:29 SGT (W=12); panel 10,800 games to 21:48 SGT; AOV 6,000 games 21:52-22:36 SGT.
- **Validity PASS** (fresh 24 cells x 1,000, panel 36 cells x 300, AOV 6 cells x 1,000; no masked actions, dead ends or
  truncations; AOV excluded keys never redeemed, accounting holds). Data adds-only.
- **Stream (primary S, confirmatory):** F - R **+0.039, 95% CI -0.109 to +0.187 (t 12): NO MEASURED READING.** Lineage
  differences +0.047 / -0.155 / +0.224. Including shop18c/d (descriptive): +0.090 (-0.062 to +0.243).
- **Noise (N):** s 0.144 (95% CI 0.103 to 0.237, df 12); s_R 0.161, s_F 0.124; deal part 0.0119, sigma_train about 0.094
  (point). Budget for +0.15 at 80% power: 15 copies per arm at s, 40 at the CI upper end -> route: fixed-checkpoint
  tests or large effects; fresh training deals kept as a convention (section 4).
- **Vouchers (AM1):** V = AOV - AO **-0.010 +/- 0.088 (CI -0.098 to +0.078): NO MEASURED READING**, exposure MET
  (66-74% of games with a redemption, 1.17-1.30 per game); per copy -0.115 / +0.087 / -0.002; wins 48 vs 47 of 3,000.
  Upper end below +0.10: vouchers set aside for the fixed agents. Late money still unspent in AO (Ante 5+ entry about
  $80); AOV's mean Ante 5+ shop-entry balance is about $15 lower (different visits, not a measured outflow); the rule's
  redemptions cost $37,280 over 3,000 AOV games ($12.43 per game, $19,690 of it at Ante 5+).
- **Sol result r1 AGREE (no must-fix;** `advisor/shop19_eval_sol_r1.md`): S, s, its CI, the 15 / 40 budget and V
  reproduced from the CSVs; AOV loophole review clean over 30,000 games. Should-fixes for the write-up: legacy warm
  starts kept the parent PPO seed (shop18d = deal stream only); S and N are conditional on these parents, this block
  and the variance model; NO MEASURED READING does not show replay harmless; 0.094 is descriptive; 15 / 40 are
  independent-arm normal approximations. Vouchers: package scope; owned-voucher inputs were absent in greedy play
  (unknown in sampled training); no per-key claim. The readout's diagnostics footer mixes blocks (new copies' rows are
  the 300 panel games, shop18c/d rows the fresh block): not quoted as the fresh failure distribution. Next-pass view:
  one mechanistically justified large-effect change (e.g. late-blind hand and discard use), at s = 0.144 three copies
  per arm read about +0.33 at 80% power (+0.54 at s's upper end); fixed-checkpoint tests when a new high-exposure
  mechanism exists.
- **Obelisk tracking line:** 78-88 of 9,000 fresh AO games per stream hold Obelisk; 20 / 21 of 3,000 (AO / AOV); lead
  >= 10 on 0-2% of Obelisk hands. No exposure change: no build.
- Readouts: `shop19/results/out/readout.txt`, `aov_readout_stdout.txt`.
