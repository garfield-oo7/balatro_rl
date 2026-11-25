# shop26 Stage C pre-registration — FROZEN v3 (24 Nov 2026)

**Frozen 24 Nov 2026, about 23:20 SGT,** after council round 3: Sol (`gpt-6.2-sol` high, normal speed, per the
owner's 24 Nov rule) and Opus 5.5 high both AGREE with 0 blocking objections; their non-blocking edits are applied. The
sha256 of this file is in the freeze row of the campaign log. Changes after this point go through a logged amendment.
Next: the build on its own branch (native `step_one_scripted`, the layer, the teacher loader, the recorder, the probe
tool, the Stage C admission, tests T1-T9, the clean-clone regression), then the smoke and the Mac module build. No job
runs before the build's acceptance checks pass and a `mac-claim` row is written. The owner answered round 2 on 24 Nov
(about 20:45 SGT): R2-1 **A** (`REORDER_TRAIN = AO1`) and R2-2 **A** (he almost never sells a Blueprint that copies a
strong joker).

Council: round 1 (both DISAGREE), round 2 (both DISAGREE), round 3 (both AGREE, 0 blocking):
`advisor/shop26_stageC_{sol,opus}_r{1,2,3}.md`. Sections 13 and 14 list every objection and where it landed.

Inputs: the approved plan `rust_port/shop26_plan.md` v4.1 (sections 4-9; owner "A, A, A", 19 Nov 17:30 SGT); Stage B
records `shop26/stageB/records/` (route "C1: value confirmed", bank 1,336 labels sha256 1f6f13cf...); gate council
notes `advisor/shop26_gate_{opus_r1,sol_r1,sol_r2}.md`; facts `shop26/stageC/facts/{code,data,process}_facts.md`,
with the AO1-carry checks `stageC/facts/scripts/{ao1_carry,ao1_k_rerank}.py` and their `out/` files.
Where this file and the plan differ, this file (once frozen) wins for Stage C, and each difference is listed in
section 12. Everything the plan sets that this file does not change (lane checks and stop rules, validity, monitoring,
the full-cohort rule, crash recovery) applies as written in plan v4.1.

## 0. Owner decisions in force

- **22 Nov 2026, 00:00 SGT** (relayed by Lab after the read-only joker reordering audit), verbatim: "Approved:
  reorder-in-training is a REQUIRED arm in Stage C: AO runs at each shop exit from Ante 1, as a free scripted move (no
  step penalty, not counted toward the step cap, not in PPO's rollout), with no reward term. Judge it first on whether
  the agent buys and keeps Blueprint (mechanism readout), then on blinds. Also plan a dedicated AO2-vs-AO test on the
  current baseline (AO2 is NOT going into the baseline until that test passes)." Item 1 of that decision was not
  relayed to this thread. From the record it is the guard the audit's question 1 proposed, now AGENTS.md "Joker reorder:
  never drop it" (owner, 22 Nov 00:00 SGT; `notes/decisions/handoff.md:459`), which every Stage C arm follows (sections 2 and 6).
- **24 Nov 2026, round 2:** R2-1 A: the reorder in training (O, OT) and in C1's evaluation of every arm is AO1 (AO v1's
  rule at Antes 1-8). R2-2 A: he almost never sells a Blueprint that copies a strong joker.
- 21 Nov 23:25 SGT: planning only until frozen and reviewed; delete nothing without Agam's path-list approval
  (including `jobs/shop26/run/out`); Sol work on `gpt-6.2-sol`; jobs on the Mac when idle and on charge, Linux as
  identity partner or fallback; coordinate Mac time through the campaign log and the handoff.
- Baseline note (23 Nov): LHF2RR78AOa4 is the project baseline (Round 29). C1 and C2 compare inside shop26 (P against
  O and OT, all under the same reorder, no LH or RR), so the baseline change does not alter them; it changes section 10.
- 19 Nov: 0a (order in training as a free scripted reorder), 0c (goal: the agent learns the value of copy jokers,
  buying included; "the main priority now"), 0e-0g (his Blueprint habits), round 1 (plan v4 approved, all stages).

## 1. Question, and an honest forecast

**Question.** Does the agent's own buying and keeping of Blueprint change when (O) the joker reorder AO1 runs inside
training, and (OT) a teacher also shows the sale-then-buy; and, after that, does it beat more blinds?

**Forecast before any data** (from the facts; descriptive):
- The fixed parents buy about 1.9 Blueprints per 1,000 games (shop buys 0.93 + pack picks 1.00; data_facts 4). They
  keep their own Blueprints (2 of 29 sold within one blind), but sell 71% of the Blueprints rule K forced on them
  (data_facts 2). All of Kk - Kf (+0.70) comes from those sales.
- **O (AO1 alone).** In training a bought joker now lands where AO1 puts it, so a Blueprint can copy from Ante 1. AO1
  leaves some bought Blueprints idle: on Stage B's Kk trades, 50 of 405 fitting Blueprint trades end with no live target
  under AO1, against 5 under AO2 (`out/ao1_carry.txt`); on 353 trades live under both, AO1 copies a different joker
  in 88 (Opus r2). At the parents' rate the agent meets about 23 Blueprint games
  per +1M steps, so the forecast is a small or unmeasurable change in buying.
- **OT (buy teacher).** The bank shows buys only. The nearer Stage B guide for a buy-only teacher is Kf - base (+0.13,
  CI -0.14..+0.40), not V (+0.83); both are AO2 numbers.
- **Count floor.** (kept) needs 30 Blueprint acquisitions per candidate arm. At the parents' rate 3 copies x 2,000 deals
  give about 12. Unless buying changes a lot, **(kept) is HOLD**, and the arm's buying verdict still stands (5.1).

## 2. Arms (C1: 3 lineages x 1 copy per arm, +1M steps from the shop13c finals)

| Arm | Training | Status |
|---|---|---|
| `P` | shop19 F recipe, no reorder in training | control (approved) |
| `O` | P + AO1 at every shop exit from Ante 1, as a free scripted move (section 3) | **REQUIRED** (owner, 22 Nov) |
| `OT` | O + the copier buy teacher (section 4) | approved candidate |

- **`REORDER_TRAIN = AO1`** (owner, R2-1 A). AO1 is AO VERSION 1's decision rule (`joker_order_rule.py`, score S, keys
  S, P, M, R) at shop exits of **Antes 1-8**. Today's AO scope is Antes 3-8 (`joker_order_rule.py:53, 330-331`), so AO1
  needs an ante-scope parameter; the existing `ao=True` arms keep Antes 3-8 (test in section 3). AO1 costs about 1 ms
  a call. AO2 is not used anywhere in Stage C's training or evaluation. Stage B's O2 record ("AO2 replaces AO in
  evaluation, training, K's ranking and the labels") is superseded for Stage C by the owner's answer (an owner
  amendment, logged).
- **Evaluation:** every C1 and C2 copy, P included, is evaluated greedy under AO1 (Antes 1-8), so P, O and OT differ
  only in training. Every evaluation arm sets `ao=True` with the AO1 scope (AGENTS.md "Joker reorder: never drop it").
- **Keeping is measured, not taught: K0** (section 5.2). No fourth arm.
- **Seeds (C1).** One PPO seed and one training-deal stream per lineage, shared by P, O and OT of that lineage: PPO seed
  K+80, prefix `TRAIN{K+80}x`, first-reset numeric deals 81-87 (K = 1, 2, 3; clear of every used set, code_facts 2).
  With 5 envs the lineages' numeric sets overlap (81-85, 82-86, 83-87); this is accepted, as the pairing is within
  lineage. Before launch the build checks every manifest under `runs/` on **both** machines (unevaluated runs
  included) for PPO seeds 81-83 and prefixes `TRAIN81x`-`TRAIN83x`, and confirms each env's first reset and prefix in
  the lane log.
- **Seeds (C2 and C2-O).** An ordered, disjoint seed-slot table, prelisted at the freeze, keyed by (arm, lineage,
  slot): slots 1-10 for each of P, O and OT in each lineage (90 slots). Slot (a, K, i) has PPO seed 100 + 5 x index
  (index = its 0-based position in the table, so the first slot has seed 100; numeric reset ranges seed..seed+4, no overlap) and prefix `TRAIN{seed}x`. Slots
  are used in order; C2-O uses slots 1-5 of the P and O cells; the conditional C2 uses slots 1-n of its two cells. The
  table is checked against code_facts 2, the manifest search above and every evaluation block.

## 3. The free scripted move (owner's three properties as acceptance tests)

The native training vector has no scripted step today: every `step` costs -0.02, adds one agent step and counts toward
the 600 cap (`native.rs:177-200`, `obscompat.rs:470-479`). The evaluation route's AO already moves jokers with scripted
swaps that cost nothing and do not count toward the cap, and re-resolves NextRound in the final table
(`rust_scripted_shop.py:2128-2142`). Stage C needs:
- a `native/` change: `step_one_scripted(i, a)`: SwapJokersLeft by **moving sort id**, legal in the **base** table, in
  a shop only, fail-closed (an illegal or stale request raises and the lane stops). The policy's mask stays the idle
  mask: no swap row enters the policy mask, the shop-swap flag stays off, and the shop observation stays at 62 columns;
- the layer `scripts/joker_order_layer.py`: when the sampled action is NextRound in a shop of Antes 1-8, it runs AO1 on
  the live snapshot, plays its swaps through `step_one_scripted`, then **re-resolves the NextRound row in the final live
  table** and checks it is legal before playing it. PPO stores the **sampled** index, its mask, its log-probability and
  the observation it was sampled from. There is exactly one AO1 attempt per sampled shop exit, including a no-op;
- a new `balatro_native` module build on the Mac (none exists on either machine), the clean-clone regression (AGENTS.md
  "Tests": `native/` changed), golden records at the branch head, and **training on the Mac only** (Linux has never
  trained on the native route; check G6 never ran, process_facts 1).

Acceptance tests, each a launch blocker:
- **T1 no step penalty:** on a **nonterminal** shop exit, a reorder-plus-NextRound transition returns exactly the
  reward of NextRound alone, and equals the evaluation route's on the same live state.
- **T2 not counted toward the cap:** remaining budget, agent-step count and action count after the transition equal
  those of NextRound alone, compared at charged steps 598 and 599 with a multi-swap exit; the 600th agent decision
  still happens and the cap fires where it fires without swaps. Engine step counts are reported separately.
- **T3 not in PPO's rollout:** the actual rollout buffer entry for the transition holds the sampled NextRound index,
  its original mask, its log-probability and the pre-swap observation; no swap appears as an action, observation or
  reward in the buffer.
- **T4 no reward term:** the reward function's code and its golden records are unchanged with the flag on.
- **T5 same as evaluation:** on an **Ante 1 copier board that AO1 actually moves**, and on an Ante 3-8 board, the whole
  transition equals the Python evaluation route on the same live state (game hash, next observation with shop rows,
  table, mask, reward, counters, and the next table draw that uses the table RNG), including a reset between
  `step_async` and `step_wait` and a second env finishing normally (plan section 9).
- **T6 flag off changes nothing:** with the flag off, behaviour, trainer arguments, configuration and golden records equal
  today's; only the newly pinned build's provenance fields may differ.
- **T7 AO1 decision identity:** AO1's decision from the native snapshot equals the Python evaluation route's on
  recorded states of Antes 1-2 and 3-8: same `classify`, 0 unreadable, same permutation.
- **T8 legacy AO unchanged:** every existing `ao=True` arm still fires only at Antes 3-8, with byte-identical firings on
  recorded fixtures.
- **T9 stale and illegal requests:** an illegal swap, a swap by a sort id no longer held, and a NextRound row missing
  from the final table each fail closed; the settled permutation equals AO1's target.
- **Plan 9's remaining tests:** the teacher's masked loss and gradient on a sale label and on a buy label; no teacher
  step after update 195; the Blueprint recorder (5.1, 5.3) and the sale snapshot (5.1) on fixtures; the Stage C
  admission tests (section 6); `tests/test_ao_rule.py` and `scripts/ao_check.py` on the new arms. One smoke of each real
  route at the final code (one OT lane 50k steps with steps/s; one evaluation route), per AGENTS.md "Tests".

## 4. The copier teacher (arm OT)

### 4.1 The bank under AO1
The bank's labels were made in AO2 games, with K ranking its sale in AO2's order (`copier_trade_rule.py:216-226`).
Two read-only checks on the saved Kk states (committed scripts and outputs under `stageC/facts/`) measure how much of
it holds under AO1:
- **Live under AO1** (`ao1_carry.py`, Opus r1 appendix A, re-run with identical counts): the bought copier, placed
  rightmost on the post-trade board and ordered by AO1, resolves to a `COMPAT` target. Blueprint fitting trades 355 of
  405 (AO2: 400); Brainstorm 305 of 307. AO v1's score counts Mult jokers only, so a Blueprint on a board without one
  stays rightmost and idle.
- **Same trade and same target under AO1** (`ao1_k_rerank.py`, corrected in council r2; it replaces
  `ao1_sale_rerank.py`, which read the saved `alt_sales` action-table rows as held-joker indices): for every K firing,
  K's full candidate set is rebuilt with K's own `paths` from the saved exit state, action table and agent mask
  (SellJoker and BuyCard rows mapped by entity target), and K's own `choose` ranks it in AO1's order. **Hard checks in
  the script, both passed on all 982 firings:** the rebuilt candidate count equals K's logged `n_trades`, and the
  recorded trade is in the set. Also: ranked in AO2's order the set reproduces the recorded trade on 99 of 99 sampled
  firings; no scoring failure. Liveness and the AO1 target are tested on the trade's own post-buy snapshot; the AO2
  target is K's logged `exit_target_sid`; a full board is held jokers >= `joker_slots` (K's `pre_full`).

| Blueprint firings | Fitting (405) | Probe (167) |
|---|---|---|
| AO1-ranked K makes the recorded trade | 367 | 153 |
| ... and the Blueprint is live under AO1 | 328 | 133 |
| ... and its AO1 target equals the recorded AO2 target | **266** | **98** |

**Proposal (v3, merging Sol r2 "repaired A" and Opus r2 "stricter A"): the AO1-consistent bank.** A trade is
AO1-consistent when AO1-ranked K makes the recorded trade, the bought copier is live under AO1, and its AO1 target is
the AO2 target recorded at that exit. The same rule applies to Brainstorm. The teacher fits only AO1-consistent trades
(a pair's sale and buy labels together); (took) and (stayed) read the AO1-consistent full-board probe paths. Frozen
counts (`out/ao1_k_rerank.txt`; per-firing list `out/ao1_k_rerank_list.json`, sha256 27c9887a...). The freeze receipt pins
the listing, the exact fit and probe manifests derived from it, the AO2 reproduction (99 of 99 sampled firings, every
10th file: 82 of them sales, 79 with more than one candidate) and the refusal counters (0 scoring failures, 0 preflight refusals):

| Blueprint, AO1-consistent | s1 | s2 | s3 | Plan 3.6 floor |
|---|---|---|---|---|
| Fitting trades (direct + sale) | 77 of 130 | 95 of 137 | 94 of 138 | 40 |
| Full-board sale-and-buy pairs | 58 of 99 | 79 of 105 | 83 of 118 | 20 |
| Full-board probe paths | 21 of 36 | 24 of 41 | 28 of 39 | 10 |

Brainstorm: 212 of 307 fitting and 55 of 103 probe trades. Excluded trades' probe states are printed as "AO1-blind"
(idle under AO1), "AO1-other-trade" or "AO1-other-target" states, descriptive only.

**What this bank rests on, stated for every write-up.** Each kept label is a legal, funded decision at a real shop state
that AO1-ranked K would also make, with the same copied joker as in the game where V was measured. Plan 3.5 tied the
spending gate to "one reorder used for everything"; the owner's R2-1 answer moved training and evaluation to AO1, so
this is one plan amendment in two parts: the owner chose the reorder (AO1, R2-1), and the council decided how that
choice changes the spending gate: **V = +0.83 under AO2 is the historical spending gate for C1, and AO1 is the live
test**. V is an AO2 average over the whole Blueprint-only stratum, with no measured value for the kept subset. AO1 is
measured by OT's own C1 lines and, if it advances, C2. The value of the trade under AO1 is unmeasured, the states
come from AO2 games (AO1 play could reach different shops), and an AO1-compatible target can still be weak.

**Fallback if round 3 does not converge (the more conservative option): B, an AO1 re-scan bank** (Opus r2, Sol r1).
The three parents re-scan 922000-926999 under AO1 with K ranking in AO1 order, over **all copier strata** so Brainstorm
keeps labels (Sol r2); Kk+AO1, Kf+AO1 and the AO1 base play the selected deals; plan v4.1's validity, coverage,
one-family extension (927000-929999, then reserved) and V rules run on the AO1 outputs, with V read on the Blueprint-only
stratum; a new hashed bank and probe manifest keep the original fit/probe split, with the AO1-live filter frozen before
the re-scan. V at or below zero stops OT; a positive V whose interval crosses zero takes the value-unconfirmed route; a
coverage shortfall holds OT. OT's lanes start only after B's route is logged, and no C1 readout opens before then; the
later OT wave stays matched to its P and O copies by lineage, seed and machine. 927000-929999 is then reserved as B's
count-only extension, and its games are in the budget. Cost:
about 18,000 games, about 2-2.5 Mac h at W=12, plus a readout and its review.

**Either way:** the same floors (per lineage at least 40 fitting Blueprint trades, 20 full-board pairs, 10 full-board
probe paths); on the Mac, in the OT lane's job copy, the loader recomputes the subset with committed code before the first update and refuses on any count or
hash mismatch, or a missed floor; a missed floor holds OT only. **P and O never wait on this gate.**

### 4.2 Fitting
- Both copiers are fitted (owner goal 0c covers copy jokers; Brainstorm's buy alone measured +0.56, CI +0.26..+0.86,
  under AO2). Each batch holds at least half Blueprint rows when the lineage has them, and Blueprint sale and buy rows
  in every batch. Brainstorm stays descriptive in every gate line.
- Loss: masked cross-entropy of the labelled row over the full saved mask (plan section 4), coefficient 1.0, batch
  `min(256, n)`, a fixed seeded order without replacement. **On for updates 1-195, off afterwards** (a new shop loader,
  not `lh_teacher`'s hand loader, with an off switch and its test).
- Logged per update: teacher loss, KL of the teacher step, agreement on the fitting labels by copier, by decision type
  (direct, sale, buy) and by ante band (1-2, 3-8).
- The +500k milestone file holds the weights after update 195 (code_facts 2); it is the probe checkpoint, bound to its
  sidecar's completed update count, and `final.zip` to its own.
- Probe deals 925500-926999 stay held out from fitting and tuning.

## 5. Readouts and gates

### 5.1 Mechanism readout first (owner: "first on whether the agent buys and keeps Blueprint")
Each candidate arm (O and OT) is read on its own against the matched P copy of its lineage. **O gets its own verdict;
it is not only a step towards OT.** One recorder runs in P, O and OT alike, with no sale restriction in any arm.

**Recorder definitions.**
- An **acquisition** is a Blueprint shop buy or pack pick, recorded by sort id with its phase and the blinds-completed
  count at that moment.
- A **voluntary sale within one blind**: a SellJoker of that sort id while the blinds-completed count is at most one
  above the count at its acquisition, including same-shop sales and sales in a blind or a pack. Forced removals, games
  that end inside the window, and the share of acquisitions observed through the whole window are reported separately.
- A **live blind entry**: a blind entry holding a Blueprint whose target, on the actual joker order entering that
  blind, is a compatible joker (`joker_order_rule.COMPAT`).
- At every shop decision with a held Blueprint the recorder saves the current target and the target under an
  immediate AO1 exit. At every SellJoker of a held copier it saves a snapshot of the board just before the sale.

**Gate lines** (thresholds as approved in plan section 4 unless stated):
- (games) each candidate lineage has more Blueprint acquisitions and more live blind entries per 1,000 games than its
  matched P copy, on the fixed sample of 5.3.
- (kept) on Blueprint alone, pooled over the arm's three copies: at least 30 acquisitions; at most 25% of them sold
  voluntarily within one blind (all such sales count); at least half of the blind entries holding a Blueprint are live
  blind entries. Beside it, descriptive: the share of those sales whose Blueprint was live under AO1 just before the sale
  (from the sale snapshot), and the live target at the sale, which is not evidence that the target was strong.
- (took), OT only: at completed update 195, each OT copy's median P(K's sale, then the Blueprint buy) on the frozen
  full-board probe paths of 4.1 is at least 0.05.
- (stayed), OT only: at the final checkpoint that median is at least 0.01 and at least ten times the matched P copy's.
- (no collapse) pooled over lineages, mean blinds on the fixed sample at most 0.33 below P's.
- Printed beside, never gating: the all-sale P(acquire) and direct-buy probes, the weak-board controls (restated under
  AO1: a no-target board, a weak-xMult board, a Mail-In Rebate board, a rich Baron board, and one AO1-blind board such
  as Photograph + Hanging Chad, where AO1 cannot place the Blueprint), the AO1-blind probe states of 4.1, the training
  exposure of plan section 4 readout 5, Brainstorm's numbers.

**Route, in this order (per candidate arm; council r2).** Each line's result is recorded separately: (games), the
acquisition count and the (kept) result, (no collapse), and for OT each teacher line. The route then reads:
1. **Incomplete cohort.** A required copy of the arm or of its matched P stopped, is invalid or was resumed from a
   checkpoint: the arm's contrasts are HOLD (insufficient evidence); survivor contrasts are descriptive only.
2. **Harm.** (no collapse) fails on a complete cohort: the arm stops (HARM).
3. **No buying change.** (games) fails: NO BUYING CHANGE; plan section 4's routes (training exposure first, then the
   implementation, then the feature). Otherwise the (games) pass is retained as the arm's buying result.
4. **Teacher lines (OT only).** Missing probe coverage or a failed bank gate (4.1): the teacher claim is HOLD. (took)
   fails: plan section 4's "did not take" diagnosis. (took) passes and (stayed) fails: "took but did not stay". Any of
   these blocks conditional C2 for OT; OT's (games) result stands as reported.
5. **Keeping.** With the applicable lines above passed: under 30 acquisitions, HOLD on keeping (buying result stands,
   keeping not measurable); (kept) measured and failed (25% or live-entry line), BOUGHT, NOT KEPT: route to a
   keep-teaching arm (K1 form) under its own amendment; (kept) passes, PASS: the arm is eligible for conditional C2.
If both arms PASS, OT advances (the approved tie-break). Any outcome not covered: no conditional C2 for that arm, and
the council names the route. OT's bank, probe and smoke gates apply to OT only: if OT is held before launch, the six P
and O copies still train and play both blocks. O's blinds are read in 5.4 whatever its route is. C1 reports O - P, OT - P
and the inherited OT - O contrast (descriptive); an OT - P result alone cannot isolate what the teacher adds to O.

### 5.2 Keeping: K0 (council r1, both seats)
Buy teacher only; keeping is measured by (kept), with free policy decisions. K1 (a loss on selling a live copier) would
act on about 23 Blueprint games per +1M steps and would make OT differ from O in two ways at once; K2 (a sale mask)
makes keeping true by construction and teaches nothing. The owner's R2-2 answer (almost never sells a Blueprint that
copies a strong joker) sets keeping as the target behaviour: it enters through the (kept) line, its descriptive
live-sale share, and the BOUGHT, NOT KEPT route. No reward term in any arm.

### 5.3 Fixed C1 sample and the Blueprint opportunity readout
- **Fixed sample.** Every scheduled C1 copy (nine) plays both blocks, 971000-971999 and 973000-973999, whatever its
  acquisitions or outcomes. The sample closes there; no further deals are drawn. All (games), (kept) and (no collapse)
  lines read the two blocks together.
- **Opportunity.** Per copy and deal, the first shop decision (Antes 1-8) at which a Blueprint shop offer is visible and
  passes plan 3.3's shared eligibility test: a legal direct buy with the cash, or a legal S/D sale followed by a funded,
  legal buy in K's isolated preflight (the buy row need not be legal before the sale). A buy at that state counts. The offer is followed by sort id to its
  purchase, its loss from the shelf (reroll or exit), or the shop exit. Per-visit opportunity counts and Buffoon-pack
  Blueprint picks (with their own denominator) are printed beside.
- **Readout, descriptive:** the buy share per copy and per arm with a 95% Wilson interval (descriptive: deals are shared and exposure depends on the policy), and purchase fates. Each
  policy can change which shops and offers it sees, so this conversion rate is descriptive. At least 100 copy-deal
  opportunities per arm make it "adequate"; below that it is marked "sparse", with counts by lineage. Expected: about 40
  per 1,000 deals per copy (598 eligible offers in 15,000 parent games), so about 240 per arm.

### 5.4 Then blinds (owner: "then on blinds")
**C1 ordinary-deal reading (descriptive for the trained copies: six if OT is held before launch, nine otherwise).** O minus P and OT minus P, greedy AO1, all three
matched lineage pairs on the 2,000 fixed deals: equal-lineage mean, every lineage difference, and a paired
deal-cluster interval (whole deals resampled jointly across lineages, copies fixed). Its one use in a rule is the
no-collapse line.

**C2-O: O's blinds verdict on ordinary deals.** The reorder acts in every game, so O's blinds are tested on ordinary
deals with new copies. **Eligibility:** a complete, valid O and P C1 cohort (route step 1) whose measured (no collapse)
line passes, **whatever O's mechanism verdict**, because the owner orders mechanism first and blinds second without
making the first a gate on the second.
- Cohort: O against P, 5 new copies per lineage per arm (30 lanes): seed slots 1-5 of the P and O cells (section 2).
- Deals: 2,000 ordinary deals, 939000-939999 plus 974000-974999. 974000-974999 is re-checked against the campaign log
  at the freeze; if it is taken, the freeze picks another unseen block outside 944000-949999 and logs it.
- Endpoint: B_O = the equal-lineage difference in mean blinds, copies as the unit, pooled within-cell variance, 24
  residual df; two-sided p-value and 95% interval.
- Sensitivity at the same variance assumptions: 80%-power detectable difference at alpha 0.05 about +0.13 (point copy
  sd 0.144) and +0.24 (upper 0.237); at alpha 0.025 (both endpoints scheduled) about +0.145 and +0.266. A smaller true
  effect is reported as unresolved. C2-O costs about 12 Mac h (training and evaluation, section 7) for a test that may
  well end "unresolved"; this is stated before it runs.

**Joint decision rule (council r2).** The scheduled family is C2-O and, if an arm reaches PASS with both screens passed,
the conditional C2. With both scheduled, Holm's correction applies to the two two-sided primary p-values: the smaller
is tested at 0.025, and if it rejects, the other at 0.05. HELPS or HURTS uses the adjusted significance and the
estimated direction; the conditional C2 keeps its ordinary-block guard for HURTS; ordinary 95% intervals are reported
beside. With one endpoint scheduled it is tested at 0.05. An invalid endpoint (full-cohort rule) has no confirmatory
reading and counts as p = 1 in the family.

**Conditional C2 (the arm that advances from 5.1).** As plan section 6, with these frozen now:
- Smallest worthwhile gain +0.30 blinds per parent-selected deal; 80% power; two-sided 95%.
- Parent lists: the three parents scan 934000-938999 under AO1 with the shadow recorder; a lineage's list is the deals
  where the parent's first eligible K exit (K ranked in AO1 order) is Blueprint only. Both arms play the list in full.
- **Overlap screen:** on the probe-block deals that the same AO1 parent rule selects (from the AO1 probe-block parent
  scan, section 8), every listed deal counts once; numerator: deals where P has a qualifying Blueprint opportunity (5.3's
  definition, a qualifying buy before the exit included; pack picks separate). At least 20% in each lineage, numerator
  and denominator printed; an empty list fails.
- **Precision screen (planning model).** For each lineage K, s_delta,K^2 = the sample variance of (advancing C1 copy
  minus P) over every listed AO1 probe-screen deal (at least 30 complete paired deals per lineage, else the screen
  fails), m_K = the realised size of the fresh AO1 parent list. v_K = tau^2 + s_delta,K^2 / (2 m_K); SE =
  sqrt(2 x sum_K v_K / (9n)) for n copies per lineage per arm; power from a noncentral t with 6n - 6 df, noncentrality
  0.30 / SE, two-sided cutoffs at the alpha set below. **tau = 0.25 binds** (above the 0.21 implied by the upper end of shop19's copy sd,
  sqrt(0.237^2 - 0.0119), to allow more spread on opportunity deals); 0.10, 0.15, 0.21 and a stress case 0.30 are
  printed. n = the smallest value from 5 to 10 with 80% power at tau 0.25, at alpha 0.025 when C2-O is scheduled and
  0.05 when the conditional C2 runs alone; above 10, the screen fails. An ordinary-deal sensitivity with the paired sd
  4.87 is printed. The scheduled family (one endpoint or two) is recorded before the first C2 lane, so a later failure
  cannot reset the cutoff. (For scale, with that sd and 190 deals per lineage at tau 0.25: n = 8 gives 82% power at 0.05 and 73%
  at 0.025; n = 10 gives 83% at 0.025; Sol r2.)
- **Cohort:** the advancing arm and P, the first n seed slots of their cells (section 2). P's slots 1-5 are shared with
  C2-O; if O advances, O's slots 1-5 are shared too. Each manifest names all required cells and evaluation blocks. The
  outcome rule uses 6n - 6 residual df with the realised n.
- A failed or undefined screen means no conditional C2 benefit run under this design. Endpoint, HELPS/HURTS (with the
  ordinary-block direction guard for HURTS) and the full-cohort rule as plan section 6. The realised lists and cohort
  are recorded before any C2 training.

## 6. Code, pins, identities and admission
- The Stage B code 97fa9d015 is the historical identity. Three pinned files changed since (`replacement_rule.py`,
  `rust_scripted_shop.py`, `rust_shop_panel.py`), so Stage B's expected identity fails by bytes at head (code_facts 4).
  97fa9d015 stays available for historical readback and diagnosis only; its success never clears a Stage C failure.
- **Stage C identities** are pinned at the build head for: the AO1 parent-scan runner, the trainer and its native
  module, the active teacher bank and probe manifest (4.1), the probe tool, and the evaluator.
- **Saved-state check.** Before any probe readout the Stage C route must reproduce every used label's observation
  sha256, mask and table, every used probe path's sale-to-buy step, and the alternate-sale rebuilds. (took) and
  (stayed) read the saved observations directly; `Rebuilt` is needed for the all-sale P(acquire) and the weak-board
  exits saved as hashes only. Any mismatch fails the Stage C route until diagnosed and corrected.
- **Admission.** Stage C gets its own arms and an explicit Stage C admission in `rust_shop_panel.py` before the generic
  `--deal-list` path that triggers Stage B (`rust_shop_panel.py:874-887`); the Stage B flags, fences
  (`shop26_stage_b.py:59-64`) and pins stay fail-closed. Launch and result manifests bind the stage, the expected
  cells, model and code hashes and the ordered deal lists. Tests cover accepted and refused crosses between the Stage B
  and Stage C routes on a fixture block distinct from counted and probe deals, and require AO evidence before recording.
- **Reorder rule:** every Stage C evaluation arm carries `ao=True` with the AO1 scope, so `tests/test_ao_rule.py` and
  `scripts/ao_check.py` pass on it; no Stage C arm joins `LEGACY_NO_REORDER_ARMS`.
- **C1 launch also needs:** the parents' sha256, numeric first-reset logs, the matched wave schedule (one lineage's P, O
  and OT per wave), the plan's lane checks, and the restart-from-parent rule (no checkpoint resume).
- **`native/` and other experiments:** Stage C's `native/` change lands on shared branches only after its own
  clean-clone regression and golden records; the campaign log is checked first for any experiment that pins the obs v2
  digest (`public_view.digest()` covers `native/crates/balatro_native/src/*.rs`).

## 7. Machines and Mac time
- Training: the Mac only. Evaluation: the Mac when idle and on charge; Linux as fallback and identity partner (a short
  Linux-Mac identity on a few deals before Linux plays any counted game). Before each launch: `scripts/machine.py`,
  `ssh mac uptime`, `pmset -g batt`, and the open `mac-claim` rows. On battery: the 5-minute power protocol for work
  that may fall back to Linux; training lanes wait for AC or the owner's permission, as Linux is not qualified.
- Threads take the Mac in turn through `mac-claim` rows; never stop another thread's job.
- **Estimates (Mac, W=12; re-estimated from the final smoke, with the worker count, before launch):**

| Step | Games or lanes | Mac hours |
|---|---|---|
| AO1 probe-block parent scan (section 8) | 4,500 games | about 0.6 |
| Bank re-scan, only under fallback B (4.1) | about 18,000 games, plus up to 3 x 3,000 extension games (927000-929999) if B's extension fires | about 2-2.5, plus about 1 |
| C1 training | 9 lanes | about 1.5-1.8 |
| C1 evaluation, both blocks | 9 copies x 2,000 = 18,000 games | about 2.2-3.8 |
| C1 screens and probes | a few hundred games; forward passes | under 0.5 |
| C2-O (if O shows no collapse) | 30 lanes; 30 x 2,000 = 60,000 games | about 5-6 training + about 7 evaluation |
| Conditional C2 (if an arm passes) | 15,000 parent games; 6n lanes; about 190 deals x 6n copies + ordinary block | about 2 + 3.5-7 + 3-7 |

## 8. Deals
- C1 evaluation 971000-971999 and 973000-973999 (both always played). C2 parent scan 934000-938999; C2 ordinary block
  939000-939999 (shared with C2-O); C2-O second block 974000-974999. Screen games and the AO1 probe-block parent scan
  replay the probe block 925500-926999 (spent by design). Under fallback B (4.1), the AO1 re-scan replays 922000-926999 (spent by design) and may extend into 927000-929999.
- The log to row 1179 shows no game in these blocks; 972000-972029 are spent fixtures. Each production block is reserved
  once, by exact range, in the freeze row, after a fresh log check.
- Not used by Stage C: 944000-949999 (the AO2-vs-AO candidate), 983000-985999 and 953000-955999 (released by Round 30,
  kept out), the spent 980000-980999 and 988006, and 927000-929999 (unspent; reserved only if fallback B runs).

## 9. Storage and disk (nothing is removed)
- `jobs/shop26/run/out` (3.5 GB) is the only copy of Stage B's games and side files. Before Stage C relies on a Mac copy,
  the whole out is copied (never moved) to the Mac backup by explicit file list with verified sha256; the side folders,
  the needed `results.json` rows and manifests go to the Stage C job copy the same way.
- Finalizing outs removes uncompressed originals, so it waits for the owner's approval with a path list, at Stage C's
  close-out. `finalize_panel.py`'s AO check is run on each intended output separately.
- **Disk budget (cap, recorded at the freeze):** C1 about 1.5 GB per 9,000 evaluation games (so about 3 GB for both
  blocks), 9 x 60 MB of lanes, the AO1 scans' outs at 175 KB per game; C2-O and C2 the same per game and per lane. The
  freeze records the peak per machine and a cap; a launch that would pass the cap stops for the owner.

## 10. The AO2-vs-AO test on the current baseline (own file, own freeze)
Owner: "AO2 is NOT going into the baseline until that test passes." It gets its own pre-registration
(`shop26/stageC/ao2_vs_ao_baseline.md`, to draft), frozen on its own, so it neither blocks C1 nor waits for it.
- **The current baseline is LHF2RR78AOa4** (Round 29 HELPS, d60d5117e). The test is **LHF2RR78AOa4 (AO) against
  LHF2RR78AO2a4 (AO2)**, re-checked against the live baseline at its freeze.
- No `LHF2RR78AO2a4` arm exists. RR's estimator ranks trades in AO v1's order (`replacement_rule.py:242-250, 988`). A
  clean first test changes the final reorder only and keeps RR's ranking order fixed. If the treatment also changes
  RR's ranking order, the first divergence can come on deals where the baseline holds no copier at a shop exit, so the
  eligibility is widened and the contrast renamed. The pinned code admits LHF only on the Round 29 routes.
- AO2 differs from AO only on copier boards (about 2.4% of games); a blinds gain over all games is probably not
  resolvable (about +0.003). The design plays the deals where the baseline holds a copier at a shop exit (equality
  outside them proved on a control sample), with the first-divergence rule, paired selection, harm margin, idle-copier
  endpoint and control identities fixed before any game. The claim is scoped to the tested baseline and its copier
  opportunities.
- **AO1 is not a baseline candidate either** until its own test passes. AO1 changes every board in Antes 1-2, and its
  test-time effect on the baseline is unmeasured.

## 11. Open items
- Council: closed (round 3, both AGREE). The bank is the AO1-consistent bank (4.1); fallback B is not used.
- Before the freeze: the campaign log is re-checked for the deal blocks and for experiments pinning the obs v2 digest.

## 12. Differences from plan v4.1
- Arm O is required and gets its own mechanism verdict (owner, 22 Nov); plan section 4 let O advance only on OT's lines.
- The reorder in training and evaluation is AO1 at Antes 1-8 (owner, R2-1), not AO2 as Stage B's O2 record says; the
  C2 parent rule, K's ranking in the parent scans and the screens are re-based on AO1.
- The teacher bank and probe paths are re-based on AO1 (4.1). V (+0.83) and Stage B's routes are AO2 numbers.
- (games) and (kept) use the recorder definitions of 5.1 (voluntary sales by blinds-completed clock; live entries on
  the actual order). The live-sale share is a new descriptive line.
- An ordered route and a BOUGHT, NOT KEPT route to a keep-teaching arm are added (5.1).
- The C1 sample is both blocks for every copy, always (5.3); the plan's count-triggered extra block is replaced.
- A Blueprint opportunity readout is added, descriptive (5.3).
- C2-O, a blinds test of O on ordinary deals with 30 new lanes, is added (5.4).
- The conditional C2 power method, tau 0.25 binding, and n from 5 to 10 copies per lineage per arm replace the plan's
  fixed 5 (5.4).
- The native contract (scripted swaps by sort id in the base table, NextRound re-resolved, PPO keeps the sampled
  action) and tests T7-T9 are added (section 3).
- Stage C gets its own identities and admission route (section 6) and a disk cap (section 9).
- AO2 enters no baseline until its own test passes; AO1 neither (section 10).
- Training is on the Mac only, after a native module build.

## 13. Council round 1: dispositions

| Objection | Disposition | Where |
|---|---|---|
| Sol 1: AO2 evidence does not establish AO1 | partly accepted: P and O independent of the bank gate; the AO1 parent scans for C2 and the screens; V called an AO2 number. In v3: the AO1-consistent bank (same trade, live, same target), with the re-scan as fallback B | 4.1, 8, 12 |
| Sol 2: mechanism verdict incomplete | accepted: K0, plan thresholds for (took)/(stayed) on the AO1 paths, recorder definitions, ordered route | 5.1, 5.2 |
| Sol 3: biased opportunity denominator, open stopping | accepted: both blocks always; first-opportunity readout, descriptive; 30-acquisition floor kept | 5.3 |
| Sol 4: blinds rules open | accepted: fixed-copy C1 reading, overlap rule, Sol's power formula; changed: tau 0.25 binds (Opus) and n from 5 to 10; added: C2-O as O's blinds verdict (Opus), see 5.4 | 5.4 |
| Sol 5: native contract | accepted in full; T1-T3, T5 sharpened; T9 added | 3 |
| Sol 6: identity, admission, disk | accepted | 6, 7, 9 |
| Opus B1: 50 of 405 Blueprint trades idle under AO1 | accepted and tightened: the filter also drops trades AO1-ranked K would not make, and (v3) trades whose AO1 target differs from the recorded AO2 target | 4.1 |
| Opus B2: share bought zero by construction | accepted (first visible decision); extension rule changed to both blocks always (Sol 3) | 5.3 |
| Opus B3: two (kept) definitions | accepted: all-sales gate; live-sale share descriptive from a sale snapshot | 5.1 |
| Opus non-blocking 1-11 | accepted: T7, T8, weak boards under AO1, AO1 probe-block scan, ante-band agreement, 158/41 replaced, inherited sections, seed search, deal re-check, saved-observation probes, Lab check | 1-3, 5, 6, 8, 11 |
| Sol non-blocking (section 10, deals, machines, storage) | accepted | 7-10 |

## 14. Council round 2: dispositions

| Objection | Disposition | Where |
|---|---|---|
| Sol r2-1 and Opus R2-B1: `alt_sales` read as held indices | confirmed and fixed: `ao1_k_rerank.py` rebuilds K's full set from the saved table and mask; hard checks (count equals `n_trades`, recorded trade present) pass on all 982 firings; AO2 reproduces 99 of 99 sampled; full board by `joker_slots`; liveness on the real post-buy snapshot. Both seats' corrected counts agree (101/113/114 live and same trade) | 4.1 |
| Opus R2-B2: bank source B | partly accepted: v3 takes Opus's stricter A (adds the same-target condition; committed counts 77/95/94, where Opus r2 estimated 77/95/93 and 20/23/28 probe paths, the difference being the target comparison) and Sol's framing (AO2 V as the historical spending gate, AO1 the live test, one amendment of plan 3.5 in two parts: the owner chose AO1, the council kept AO2's V as the historical gate); B is the written fallback, scanning all copier strata (Sol r2) | 4.1, 8 |
| Sol r2-2: the C1 table can contradict itself | accepted: an ordered route (cohort, harm, buying, teacher lines, keeping); OT's gates apply to OT only; P and O play both blocks if OT is held | 5.1 |
| Sol r2-3: joint C2 design | accepted: an ordered seed-slot table (10 slots per arm and lineage); C2-O on slots 1-5; conditional C2 on slots 1-n; Holm on two-sided p-values; power at 0.025 when C2-O is scheduled; 6n - 6 df; an invalid endpoint counts as p = 1 | 2, 5.4 |
| Sol r2 non-blocking | accepted: opportunity wording, Wilson interval descriptive, OT - O contrast kept, the 944000 fallback removed, T6 provenance, AO2 and AO1 value both published | 3, 5.1, 5.3, 5.4, 4.1 |
| Opus r2 non-blocking | accepted: the P copies C2-O uses (slots), Holm's power cost stated, and about 12 Mac h printed beside C2-O's likely "unresolved" | 5.4, 7 |
