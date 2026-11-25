# Round 33 choice-of-lever council, round 1: Opus seat

Seat: Opus (claude-opus-5-5, high), written 26 Nov 2026 by the Opus seat, working independently of the Sol seat.
Brief: `notes/decisions/rust_port/round33/lever_brief.md`. The seat was read-only and played no games. Its scratch
scripts are in `/tmp/round33_lever_opus/` (`exposure2.py`, `pairsd.py`). The built-in advisor tool (Fable) reviewed the
approach once before this note was written. Its points are folded in below.

Numbers marked **[recomputed]** come from this seat's own scripts over the raw records. Every other number is copied
from the file cited next to it.

## 1. Recommendation

**Train the learned shop with the baseline's own shop-exit rule inside training: RR78 acts at the network's shop exits
in Antes 4-8 during a +1M-step PPO continuation of the shop13c copies (call the recipe RRL).** The network then learns
every shop decision it still makes (buys, sales, its own rerolls, packs, planets, cash) in a game where RR78 upgrades the
board at the exit, which is the game it plays at test time.

Hypothesis: on the shop13c lineage, RRL copies played with RR78 at test time beat plain +1M continuations (Stage C's P
copies) played with RR78 at test time. The gain comes from the network's own shop decisions, so it adds to the baseline
stack instead of repeating what RR78 already does.

The first step costs no new training. It plays RR78 at the AO1C copies' own exits on spent deals, which acts out Stage
C's same-state check. A 3-lane pilot comes next. The pilot can kill the lever cheaply (sections 3 and 4).

## 2. The route to the headline win rate

**Why not Stage C's candidate 1, a teacher that copies R/RR, as the lever.** At test time the baseline LHF2RR78AOa4
already runs R's score check and RR's rerolls at every Ante 4-8 shop exit (`scripts/rust_scripted_shop.py` `ARMS`:
`LHF2RR78AOa4` has `rr78=True`). A network that learned to make the same trades would, in the baseline stack, find
RR78 doing them anyway. What is left for the teacher is mid-visit trades, more than one trade per exit and Antes 1-3,
where R/RR never acted and so never produced a label. The teacher can make the learned-only agent (AO1C) better. By
construction it adds about nothing to the headline. That makes it a learned-only step (section 6, rank 2).

**Why RRL has a route.** In RRL, RR78 is part of the environment during training, not something to imitate. PPO
learns what the network should do *given* that RR78 acts at the exit. A gain therefore comes from decisions RR78 does
not make, and it shows up in the stack the baseline uses.

- **Trained:** 15 RRL copies (5 per lineage), +1M steps each from shop13c_s1/s2/s3, the same recipe as Stage C's P
  plus the RR78 layer, on fresh PPO seed slots.
- **Screen stack (cheap):** `RR78AO1C`, a new arm. The network plays the hands, RR78 acts at the Antes 4-8 exits, then
  AO1 reorders the jokers. This is AO1C plus RR78.
  - Control: Stage C's 15 P copies in the same arm.
  - Unit: the copy, with the Stage C verdict rule.
- **Headline stack:** LHF2RR78AOa4, against the P copies in the same stack. This comes only after the screen passes
  (section 5). LHF needs its own admission on that route, because the pinned code admits LHF only on the Round 29-32
  routes.
- **The nearest analogue failed. Here is why RRL is different.** Stage C's O arm put AO1 inside training and got
  B_O -0.030, CI [-0.181, +0.122]
  (`git show 2c897faea:notes/decisions/rust_port/shop26/stageC/c2o/c2o_result.md`). AO only reorders. shop07 found
  that the reorder changed the order at 486 of 8,608 exits (entry 47), and it never touches cash or the shelf. RR acts
  far more on the parents' own exits:
  - **Rerolls:** RR rerolled in 338 of 450 games and spent $31-45 per game.
  - **Trades:** there was an RR-only trade in 164 of 450 games. Separately, R traded in 130 of 450 games on another
    deal block.
  - **Cash:** mean cash at the Ante 6 shop entry fell from $80-88 to $46-48.

  Sources: `round25/stageA/readoutA.txt` and `shop21/results/stageA/stageA_readout_v2.txt`. Both ran on shop13c+AO
  with network hands. That much change gives training something to adapt to. AO1 did not.
- **The headline comparison is against the three shop13c finals.** The P copies in the headline stack are assumed to
  match those finals. That is not measured.

## 3. Feasibility (before anything is built)

**Exposure: the condition R/RR need is common at AO1C's own exits [recomputed].** The data are 15 P copies × 2,000
deals = 30,000 C2-O games (`~/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m*/ckpt/shop26c2p*_AO1C_*.jsonl`).
- **Checks:** mean blinds 14.639 and 560 wins, both equal to `c2o_result.md`. Shop visits and `ao_log` rows matched
  in every game.
- **Antes 4-6:** 6.16 shop exits per game. 65.8% of them meet the precondition: 5+ jokers at the exit, no agent joker
  trade in that visit, and at least $30 at the exit. 84.4% of games have at least one such exit. Per copy this runs
  from 81.1% to 86.7%. Two per-copy minimums, which may come from different copies: 1,621 of 2,000 games with such
  an exit, and 7,616 such exits.
- **Antes 7-8:** 0.74 exits per game. 19.5% of games have such an exit.

This is a **precondition count, not a pass rate**. C2-O saved no shelves, so whether a joker was on offer and whether
R's check would pass are both unknown. The $30 cut is a stand-in for R's $25 reserve plus a cheap joker. On the
parents (shop13c+AO, network hands, Antes 4-6), R fired 6.1-6.5 times per game and traded at 152 of 2,843 firings
(`stageA_readout_v2.txt`). Those numbers come from a different deal block and a different AO version, so they are a
guide only. They are not added to the RR numbers either.

**The kill thresholds, stated now (they are not about exposure):**
- **K0, build and identity (stops before any lane).**
  - Every `RR78AO1C` game must equal its C2-O AO1C record up to RR78's first action. A game where RR78 never acts must
    equal the record throughout.
  - RR78 must act, by a trade or a reroll, in at least 25% of each copy's games. On the parents RR rerolled in 69-78% of
    games, so a lower rate means the build is wrong.
  - The RR78 training layer must add at most 4 s per training game, measured on a 20k-step spike. That keeps one lane
    within about 13 core-hours.
  - The pilot lane's wall time must be stated before it runs, projected from the spike. The 4 s limit bounds core time
    only (section 4).
- **K1, the lever kill (the pilot).** This is the mean over the three lineages of (the RRL pilot copy minus the mean of
  that lineage's five P copies), played in `RR78AO1C` on deals 939000-939999. If it is **≤ 0.00 blinds**, the lever
  stops.
- **K2, behaviour (the pilot, at no extra cost).** The pilot's own records hold the events stream, so this costs
  nothing to read. Take the RRL copy's own actions at Antes 4-8: rerolls per visit, joker sales per visit and mean cash
  at the exit. If all three measures sit inside the range of that lineage's five P copies, in all three lineages, the
  lever stops. That is the O arm's pattern: no change in buying.

**Detectable effect.** The realised AO1C copy sd is 0.201, so 15 against 15 copies detects about 0.21 blinds at 80%
power (`c2o_result.md`). The copy sd in `RR78AO1C` is unknown. Step 1a measures it on the 15 P copies.
- **Sizing of K1:** take a copy sd of 0.20 and the deal noise in a copy mean on 1,000 shared deals. The SE of K1 is then
  about 0.13.
- **What K1 does across true effects:**
  - True effect +0.21: kills about 5% of the time.
  - True effect +0.10: kills about 22%.
  - True effect 0: kills half the time.
- K1 only ever kills. A pilot pass is not evidence for the lever. Stage C's C1 (+0.434 on three lineage pairs, not
  repeated) is the warning.

**Plausible effect, stated plainly.** No measurement predicts RRL's size. The closest data are a null (O) and a run of
flat plain continuations: shop10 -0.07, shop13 +0.08, shop19 +0.04, Stage C P (entries 50, 53, 59, 72). My forecast in
the screen stack is 0 to +0.2 blinds, with roughly a one-in-four chance of +0.21 or more. That is why the first
training spend is a 3-lane pilot with a kill and not 15 lanes.

**Same-state and replay design (process rule 1).** Step 1a is a deterministic greedy replay. It is not a label
estimator: no AUC and no allocation. Label support is not needed. Its only identity requirement is K0's prefix check
against records that already exist. If the council picks the teacher (rank 2), its labels would come on-policy from RR
running in shadow inside training. Label support per target would then be RR's count of
passing trades, not firings, because most firings end in `no_pass`. The parents' rates were 152 R trades per 450 games
(`stageA_readout_v2.txt`) and 221 RR-only trades per 450 games (`readoutA.txt`), on two different deal blocks. Over a
+1M lane of about 9,500 games that is about 3,200 R trades and about 4,700 RR-only trades.

## 4. The first step and its cost

**Step 1a: RR78 at AO1C exits, no training, spent deals.**
- **Build:**
  - Arm `RR78AO1C` = AO1C plus `rr78=True` (R/RR unchanged, scope Antes 4-8, before AO1). It sets `ao`, so the
    joker-reorder rule holds.
  - A route that admits it only for the 15 Stage C P finals on 939000-939999. The `s26c` arms play only on the Stage C
    route (`SHOP26C_ARMS`), so the route needs its own guard.
  - The prefix-identity check against the C2-O records.
  - This is small. Process rule 4 applies: one child for the red test and a fix under 10 lines.
- **Run:** 15 copies × 1,000 deals = 15,000 games. RRAO took 5.5-6.6 worker-s per game on the parents (RR78 adds Antes
  7-8), so allow about 7 s per game: about 29 core-hours. That is **about 2.5 h on the Mac at W=12**, or about 5 h on
  Linux at W=6. Disk is under 3 GB before `finalize_panel.py`; one C2-O shard of 16,000 games with recorder streams is
  2.9 GB.
- **Outputs:**
  - K0.
  - The RR78 trade, reroll and spend rates per copy. This is Stage C's same-state question, acted out.
  - RR78AO1C minus AO1C per copy (descriptive). This is the learned-only ceiling a perfect R/RR teacher could reach.
  - The copy sd in this stack.
  - RR's seconds per game, which is the price of running it in training.

**Step 1b: the RRL pilot.**
- **Build:** an RR78 training layer on the pattern of `scripts/joker_order_layer.py`, which reads the env's live
  snapshot and plays scripted moves through `NativeVecEnv.step_one_scripted`.
  - R decides from a snapshot dict. `replacement_rule.evaluate(d)` scores each trade on a throwaway game built from that
    dict (`preflight`: `rs.game_from_dict(d)`, at `2c897faea`). It never touches the live game.
  - The layer then plays the chosen sale, buy and rerolls as scripted steps.
  - The spike tests one path: at the same state, the native env's snapshot gives the same dict as the evaluation
    route's `rs3.snapshot_of(...)`, and R's decision matches. If not, stop at K0.
  - Fallback, not planned: replay on a spare env with a hash check, as `late_starts.restore` does.
- **Lanes:** 3, one per lineage, +1M steps from shop13c_sK, fresh seed slots clear of `seed_slots.tsv` and the used
  ledger. The only difference from P is RR78 in the loop: no AO1 in training.
  - Stage C lanes run about 9,200-9,800 episodes each
    (`git show 2c897faea:notes/decisions/rust_port/shop26/stageC/c1/readout/c1_readout.json`).
  - Plain training costs about 1 core-s per game. Derivation: Stage C ran 30 lanes in about 5.7 h of wall time on 15
    Mac cores (brief), about 85 core-hours for about 285,000 games, so at most about 1.1 core-s per game.
  - RR adds about 3 s per game (R 0.87-0.92 s and RR 1.6-2.0 s per game on the parents), so one lane is about 11
    core-hours.
  - Wall time is set by RR, not the core count. Like the AO1 layer, RR runs in the main training process, one env at a
    time. A lane then takes at least 9,500 × 3 s, about 8 h, however many cores are free.
  - Three lanes in parallel on the Mac: **about 8-9 h of wall time**. On Linux, where one training run fills the cores
    and lanes run one after the other, about 25-27 h. So the pilot is a Mac job.
  - A process pool for RR's scoring (the `--shop-pool` helper of `scripts/shop_in_loop.py` is the precedent) could cut
    that time. It is an optional build item, and its gain is measured on the spike.
- **Evaluation:** `RR78AO1C` on 939000-939999, 3,000 games, about 0.5 h on the Mac. Then K1.

**Total before any lever spend:** about 12 h of Mac time (2.5 h + 8-9 h + 0.5 h) and about 1 GB of models. The
build is the main cost and risk.

## 5. What comes after (if K1 does not fire)

1. **Twelve more RRL lanes** (15 in all), about 130 core-hours. Each lane takes about 8 h of wall time (section 4).
   Stage C ran 3 lanes at a time. At 4 at a time on the Mac that is 3 batches, about 25 h, unless the pool from step 1b
   cuts the per-lane time.
2. **The screen verdict.**
   - Setup: 15 RRL copies against 15 P copies in `RR78AO1C`, on fresh deals. 927000-928999 has never been played, and
     Stage C's freeze receipt released it (campaign log row 2026-11-24T15:21:16Z at `2c897faea`). This seat read only
     that row and the brief, not the other ledger rows or the `rust_scripted_shop.py` deal guards. Recheck at the
     pre-registration.
   - Size and cost: 2,000 deals per copy, 60,000 games, about 117 core-hours, about 10 h on the Mac.
   - Verdict rule: Stage C's, the equal-lineage difference of copy means, two-sided alpha 0.05. It detects about 0.21
     if the copy sd stays near 0.2.
   - Mechanism lines: the network's own rerolls, sales, buys and cash at Antes 4-8, against P.
3. **Headline confirmation, only if the screen says HELPS.**
   - Setup: RRL against P in LHF2RR78AOa4, after LHF's admission on that route. The headline stack costs 103.4 s per
     game for LH2RR78AOa4 and 117.3 s with LHF (`round29/panel/README.md:76`).
   - Cost: 15 against 15 copies on 300 deals is 9,000 games, about 290 core-hours, about 29 h on the Mac at W=10.
   - Unknown: the copy sd in that stack. The three shop13c copies rank s2 > s3 > s1 learned-only (AO 14.62 / 14.82 /
     14.66) but s3 > s1 > s2 in the baseline (15.95 / 15.82 / 16.25) on the same panel
     (`data/jackdaw_0.2.3/eval_summary.csv`). With per-deal single-copy differences that spread by 4.2-5.1 blinds
     **[recomputed]**, three copies say nothing about transfer.
   - The panel row (300 deals) is then recorded as usual.

## 6. Alternatives, ranked

1. **RRL (recommended).** The only learned-shop lever whose gain adds to the baseline stack by construction. It shares
   its build (RR inside the training loop) with rank 2.
2. **R/RR teacher, Stage C candidate 1, with on-policy labels.** RR78 runs in shadow inside training and the teacher
   stays on throughout, which fixes Stage C's stale bank and the fall after switch-off.
   - It is the better choice if the council weighs the owner's learned-only agent above the headline. It does nothing
     for the headline (section 2).
   - Its kill comes free from step 1a. If RR78AO1C minus AO1C, pooled over the 15 copies, is below +0.30 blinds,
     stop. Stage C's best agreement was 0.73-0.82 on buy rows and only 0.27-0.45 on sale rows, and R's trade is a sale
     then a buy. So even a generous 70% capture of the ceiling gives 0.30 × 0.7 = 0.21, which is no more than 15
     against 15 copies can detect.
3. **Shop training with the scripted hand player (LH) in the loop.** It is the right idea for late-game value, but at
   about 103 s per game × about 9,500 games it costs about 270 core-hours per lane. Not affordable.
4. **Cash hoard through what the network sees or can do.** C2-O P median entry cash: $76 at Ante 5, $153 at Ante 8.
   But every unscored spending rule has been flat (shop05 +0.03, entry 45; Round 28 B1). In the baseline, RR already
   spends the cash: parents' Ante 6 entry cash fell from $80-88 to $46-48.
5. **OT v2, a repaired copier teacher.** Low exposure. Stage B's whole-population effect was +0.049 (entry 65).
6. **A scripted rule from Round 32's Phase 1.** No cell validated. Phase 2 readouts are diagnostics only (Sol's
   reporting rule).

**Count asked for in the brief (entries 40-73, this seat's own count from the notebook headings):**
- **Training aimed at the shop's decisions:** shop01b (40), shop02 (42), shop03 (43), shop04 (44), shop08 (48), shop26
  Stage C (72). Since the Rust port (entry 43) that is only shop04, shop08 and Stage C.
- **Plain or general continuations:** shop10, shop13, shop19.
- **Hand-play training:** shop12, shop18.
- **Scripted shop rules at test time:** 14 (shop01c, 05, 06, 07, 14, 15, 16, 21, 22, 25, 26B, Rounds 27, 28, 30).
- **Scripted hand play at test time:** five (shop11, 17, 20, Rounds 29, 31).
- **Facts passes:** shop09, Rounds 24, 30 and 32 (entry 73).

The owner's point holds: three targeted learned-shop tries since the port. The last shop-training gains were shop02
(+2.8) and shop03 (+0.54).

## 7. Open risks

- **Build:** R builds its throwaway game from a snapshot dict (`rs.game_from_dict`), so the open question is narrow:
  does the native env's snapshot equal the evaluation route's dict at the same state? If it does not, RRL and rank 2
  both need engine work. The spike in step 1b tests this before any lane runs.
- **Cost drift:** RR inside a training lane runs in Python, one env at a time, so the lane's wall time is set by RR
  (about 8 h per lane, section 4). K0's limits are checked on the spike, not assumed.
- **Provenance:** this seat did not read LHF's admission guard or the deal guards in `rust_scripted_shop.py`. Those
  statements rest on the brief.
- **Plateau:** plain continuations have been flat. RRL may teach nothing new in 1M steps. K1 is there to catch this
  cheaply.
- **Adapting to RR is legitimate, but watch for loopholes.** The network may stop rerolling itself or hold more cash
  for RR. That is fair play, because RR is part of deployment, not a reward term. Still, check loopholes as shop25 did:
  rerolls only above the interest cap, no stalling.
- **Transfer to the headline is unmeasured.** The screen stack keeps the network's hand play, while the headline stack
  uses LH from Ante 4. A screen gain could shrink once LH plays the hands.
- **Deals:** 939000-939999 was spent by C2-O and is facts-only. 927000-929999 is unspent and unreserved. 944000-949999
  is held for AO2 against AO. Recheck all three in the campaign log at the pre-registration.
- **The joker reorder is never dropped:** every arm here sets `ao` (AO1 in RR78AO1C, AO in the headline stack). AO1
  stays out of the baseline until its own test.

LEVER: RRL, a +1M-step PPO continuation of the shop13c copies with the baseline's exit rule RR78 acting inside training so the network learns its own shop decisions around it, whose first step plays RR78 at the 15 Stage C P copies' own exits on spent deals 939000-939999 (arm RR78AO1C, prefix-identical to C2-O, no training) and then trains a 3-lane RRL pilot evaluated in that arm.
KILL: the pilot's mean over the three lineages of (RRL copy minus its lineage's five P copies) in RR78AO1C on 939000-939999 is at or below 0.00 blinds, or the RRL copies' own Antes 4-8 rerolls per visit, joker sales per visit and exit cash all sit inside their lineage's five-P-copy range in all three lineages (or, earlier, K0: prefix identity fails, RR78 acts in under 25% of any copy's games, or the RR78 training layer adds more than 4 s per training game).
