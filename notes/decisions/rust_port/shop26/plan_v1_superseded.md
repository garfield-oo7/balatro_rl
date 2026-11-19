# shop26 plan: joker order inside training (AO as a free scripted step at every shop exit) — DRAFT

Round 26. Owner decision, 19 Nov 2026: option (a), run the joker-order rule AO inside training as a free, automatic
reorder at each shop exit; option (b), learned swaps, is the follow-up if copy-joker buying does not rise
(`notes/research/training_review_2026-11-19/owner_decision_joker_order.md`). Facts: `rust_port/shop26/facts/facts.md`
(F1-F7). Baseline recipe: the plain +1M continuation of the shop13c finals on fresh training deals, exactly as shop19's
F copies (`shop19_plan.md` sections 2-3). Draft by the Round 26 planning thread (Opus 5.5), 19 Nov 2026. Review: a fresh
GPT-6.2-Sol reviewer (at most 3 rounds), then the owner approves. Never a reward term: AO is a scripted step of the
environment; it adds no reward and PPO never sees it as an action.

## 1. Question and why it matters for the win rate
**Question.** When every training game has its jokers put in AO's order at each shop exit of Antes 3-8, as every
evaluation game already has, does a +1M continuation of the shop13c finals (a) buy more copy jokers (Blueprint,
Brainstorm) and (b) beat more blinds under arm AO, than a plain +1M continuation?

**Why.** Training and evaluation disagree about joker order. In training a bought joker lands at the right end of the
row and stays there (jackdaw `jackdaw-core/src/shop.rs:277-279`, `area.rs:375-379`), and the network cannot move it (swaps are masked,
`native/crates/balatro_native/src/table.rs:234-244`). A Blueprint at the right end copies nothing, so in training Blueprint is worth little and the
network learns to pass it by. At evaluation AO moves it next to a +Mult or xMult joker, where it copies that joker.
The shop13c line buys Blueprint 0-2 times per 1,000 games, and in 8,764 late shop exits with Blueprint
left on offer it bought none; when rule R bought Blueprint and AO placed it to copy a joker, the network sold 19 of 28
at a later shop, 14 at the very next one (facts F4 items 1, 2, 4). Copy jokers double the best joker on the board; more of them should move games
past the Ante 5-6 bosses, where most runs end, and so towards Antes 7-8, where the wins are.
A second, broader route (proposal P5, `improvements.md`): the network learns the value of boards that are later
reordered without ever playing them in that order. Training on AO-ordered boards removes that mismatch.

**Forecast before data.** Blinds: no measured reading is the likely outcome even at 15 copies per arm. AO changes the
order at about 5.6% of exits (shop07: 486 of 8,608), and training changes on the shop13c line have all read no measured
reading (shop12, shop13, shop18, shop19). Copy-joker buying: the training signal is thin. PPO learns only from what it
samples; at 0-2 Blueprint buys per 1,000 greedy games a training copy buys Blueprint perhaps a few dozen times in +1M
steps (about 9,000 games), so **a rise in Blueprint buying is unlikely to be measurable**; the readout will mostly see
Brainstorm, bought about ten times as often (facts F4 items 2 and 7). AO also leaves some copiers idle: Brainstorm
still copied nothing after AO in 28-61% of the firings where it did before (F4 item 6). In shop07 AO changed what a
copier copies at about 9-11 exits per 300 games (`shop07/results/ao_readout.txt`), about 300 per copy in +1M steps.

## 2. Design
- **Start models:** shop13c_s1-s3 finals, sha256 164f0d2c / e0a25f7e / 68de30e4, re-pinned at launch.
- **Recipe (both arms):** shop19 F's flags exactly: `--native --shop-actions --discard-menu --actions 640
  --seed-in-prefix --obs-version v2 --reseed --init-from shop13c_sK/final.zip --resume-lr 1e-4 --resume-ent-coef 0.01`,
  n_envs 5, n_steps 512, batch 1024, +1,000,000 steps, `--keep-ckpt 2`. Fresh training deals (`TRAIN{seed}x`, prefixes
  checked absent from lineage K's chain manifests, as shop19).
- **One change:** treatment adds `--ao-train` (section 3).
- **Treatment T:** 5 copies per lineage, `shop26o{a..e}_sK`, PPO seeds K+80, K+90, K+100, K+110, K+120: 15 copies.
- **Control C:** 5 plain copies per lineage, 15 in total. The 9 shop19 F copies (`shop19f{a,b,c}_sK`, seeds K+50, K+60,
  K+70) count as controls if gate G0 passes (section 5); then 6 new plain copies `shop26c{d,e}_sK`, seeds K+130, K+140.
  If G0 fails, 15 new plain copies `shop26c{a..e}_sK`, seeds K+130..K+170, and the shop19 copies become a descriptive row.
- **Ante scope:** Antes 3-8, the same as AO at evaluation (owner question 3).
- **Evaluation:** arm AO, greedy, every copy of both arms on the fresh block **971000-971999** (1,000 deals; 30 cells,
  30,000 games). Descriptive (AGENTS.md "After every training run"): panel 100000-100299, arms A and AO, for every new
  copy.
- **Order:** this draft -> Sol review -> owner approval -> freeze (sha256 + commit in a log row) -> build and tests
  (section 8) -> smoke -> G0 -> training waves -> exposure gates -> evaluation -> verdicts -> Sol result review ->
  write-up. The build-and-run thread starts only after the owner approves this plan.

## 3. The training layer (to FREEZE)
**Native scripted step.** New call `step_one_scripted(i, a)` on the native vector (and `NativeEnv::step_scripted`): the
same stack as `step` (engine step, observation, ObsCompat with the step's action type, hand-summary and shop-row
counters as the Python route's `_augment`) except, as the Python route's `RunWrapper.scripted` and AO's cap raise do
(`balatro_wrappers.py:370, 379`; `joker_order_rule.py:401`): no `R_STEP` (reward 0 for a swap), no `agent_steps` or
action-count increment, and the step does not count toward the 600-step cap. It refuses any action other than
SwapJokersLeft (type 15) in phase `shop` (fail closed). It must not end the episode; if it would, it raises.

**Layer** `JokerOrderLayer` (`scripts/joker_order_layer.py`, a `VecEnvWrapper` around `NativeVecEnv`, after the
Spectral and other layers' pattern). In `step_async`, for each env i:
1. If `phase_of(i) == "shop"`, the ante (`round_resets.ante`) is in 3-8, and `table_of(i)[a_i]` is NextRound:
2. read `snapshot_of(i)`; build the board with `joker_order_rule.board_ctx` / `classify`; if `noop_reason` is empty,
   take `target(board)` and `swap_plan(perm)`; play each swap with `step_one_scripted`, choosing the entry by the
   moving joker's `sort_id` as `fire` does (`joker_order_rule.py:356-403`);
3. assert the board is in the target order, NextRound is still legal under the agent's mask and at the same table
   index (re-resolved; a mismatch raises);
4. then the vector steps every env with the actions PPO chose.
PPO stores the NextRound it sampled with its own log-probability, and that NextRound is executed: the rollout contract
of `spectral_layer.py:17-23` holds, and no swap reaches the rollout buffer. AO's code is imported, never copied: one
implementation for training and evaluation (the shop05 precedent, `shop_search_rule.py:3-4`).

**Readouts.** Per episode in `info` and the layer log: `ao/firings`, `ao/ran`, `ao/changed`, `ao/swaps`, no-op counts
by reason, `ao/copy_changed` (a copier's target changed), `ao/unreadable`, `ao/s_up`, and `ao/copier_buys` (the
policy's sampled BuyCard / PickPackCard of Blueprint or Brainstorm, read from the snapshot only on those actions). The manifest records the layer
config, `joker_order_rule.config()` (version 1, value-table sha256) and the module sha256s. No sidecar: the layer has no
state across steps (facts F1c item 4).

**What stays unchanged.** Reward table, masks, observation, the network, hyperparameters, evaluation arms, AO itself.

## 4. Readouts and rules (fixed before data)
**Unit:** the training copy. Lineage K is a fixed block, as shop19: for a measure y, D = mean over K of (mean of T_K
copies - mean of C_K copies); SE from the pooled within-cell variance (6 cells, 24 residual df at 5 + 5 per lineage);
95% CI with t(24) = 2.064. Copies that stop are dropped and the df printed from the actual counts.

**Readout M, copy-joker buying (mechanism; decides the route to option (b)).** y = a copy's network acquisitions of
Blueprint or Brainstorm (shop BuyCard plus Buffoon-pack PickPackCard, `rule` empty in `events.csv`) per 1,000 games,
Antes 3-8, on the 1,000-deal block under arm AO. Per game rather than per offer because no shop13c record has an offer
log, so only this form can be sized from data (facts F4 items 1 and 7). The evaluation runs with `--offer-log`
(logging only; `rust_shop_panel.py:258, 331-348`), so the rate per affordable offer (price <= dollars; an offer at a
full board counts, as in `shop06_facts.md:90-93`) is printed beside M as a secondary readout.
- **RISES** if the lower end of D_M's CI is above 0. **FALLS** if the upper end is below 0. Otherwise **NOT SHOWN TO RISE**.
- Route: RISES -> option (b) stays parked; the write-up says order in training changed what the agent buys. NOT SHOWN
  TO RISE or FALLS -> option (b) (learned swaps with a cap, no step cost, no undo of the last swap) is planned next, as
  the owner set.
- Sizing (facts F6b'): pooled within-cell sd 4.3-5.0 per 1,000 games on a mean of about 20; at 15 vs 15 the 95%
  half-width is about 3.2-3.8 and a rise of about 5 per 1,000 (about +25%) is seen 80% of the time.
- Descriptive beside M: Blueprint and Brainstorm separately (Blueprint expected too rare to read), games holding a
  copier at an Ante 4+ blind entry or AO exit, copier sales, and training-side copier buys per copy (layer count).

**Readout B, blinds (decides whether later continuations train with AO).** y = a copy's mean blinds beaten under arm AO
on the block. **HELPS** if the lower end of D_B's CI > 0; **HURTS** if the upper end < 0; else **NO MEASURED READING**.
Expected half-width about 0.11 (s = 0.144 from shop19; facts F6b). Route: HELPS -> AO in training becomes part of the
continuation recipe. HURTS -> it does not, and the write-up looks for why before any (b) build. NO MEASURED READING ->
AO in training stays off by default (one change at a time); the recipe choice goes to the council with M's reading.

Two readouts answer two separate decisions; neither is used to rescue the other.

**Descriptive** (no verdict): per copy and arm: copy-joker holds (Ante 4+ blind entries with Blueprint or Brainstorm,
per game), copy jokers sold, Blueprint and Brainstorm buy rates separately, buy rates of the 28 xMult jokers, wins
(counts), Antes 1-4 against Ante 5+ blinds, per-ante pass rates; AO at evaluation: firings that changed the order,
copy targets changed; training-side: the layer's per-copy counts (section 3) and training blinds per 100k steps; the
Obelisk tracking line (standard). Deal-paired copies-mean T - C with its deal-only interval, labelled fixed-copy.

## 5. Gates and stop rules
- **G0, flag-off reproduction (only if the shop19 copies are to be reused):** on the Mac, with the build's code and the
  flag off, shop19fa_s1's command for 50,000 steps. PASS if its 50k checkpoint's parameters equal
  `shop19fa_s1/ckpt/ppo_6056272_steps.zip` bit for bit (or, if the Mac's torch is not bit-reproducible, the same
  rerun twice differs as much as from shop19's: the plan then counts it as FAIL). FAIL -> 15 new controls (section 2).
- **Lane gates:** as shop19's lanes (`scripts/shop19_mac_lanes.sh`: stop checks at +250k / +500k / +750k and on
  final.zip; one recovery per copy; a fired gate stops only its own copy, never replaced).
- **Exposure gates, every T copy (from the layer log):** firings only in Antes 3-8 and only at NextRound; 0 swaps that
  ended an episode; 0 `unreadable`; order changed at 2% to 15% of in-scope firings (shop07 5.3-5.6%); at least 50
  firings with a copier whose target changed over the +1M. A miss makes that copy INVALID (reported, counted against
  the recipe, not replaced).
- **Speed:** if the smoke's T lane runs below 0.75 x the control lane's steps/s, stop before the waves and port
  `target` to Rust (a plan amendment).
- **Evaluation validity:** INVALID RUN on any failure of section 6.

## 6. Validity checks
Minimum list (`notes/minimum_tests.md` items 1-4): start models and module pinned; each evaluation cell 1,000 deals
once each (300 for the panel); no masked action, dead end or truncation; identities as pinned; the same AO (version 1,
value-table sha256) at evaluation in both arms. Plus: every T manifest records the layer; no C manifest does; prefixes
fresh; training deals never include 971000-971999 or the panel (they are `TRAIN...` strings).

## 7. Loophole review
- The layer adds no reward. Its swaps cost nothing and are not agent steps; the agent cannot take them, choose them or
  repeat them, so there is nothing to stall on (the run01 stall came from idle actions the agent chose).
- AO fires once per exit, at the agent's NextRound: the agent cannot trigger extra firings.
- Truncation and the step cap: unchanged for the agent's own steps. A T game cannot run longer in agent steps because of
  the layer.
- Checks at the readout: blinds from blind rows match runs.csv; no game above 24; every win has 24; truncations 0.
- A T copy that "wins" M by buying copy jokers and then selling them at once would show in the holds and sales line;
  the write-up reports it.

## 8. Build and tests (minimum list, once at the final code)
It changes `native/` and the training env stack, so: `blast-radius` before the build, `tdd` for the tests below,
`review-diff` after, the golden-record check and the clean-clone regression (AGENTS.md "Tests"; `minimum_tests.md`
last paragraph). Code: `native/` scripted step and binding; `scripts/joker_order_layer.py`; `--ao-train` in
`train_ppo_baseline.py` (refused with the other layers and with `--late-starts`, as they refuse each other); a lane
script `scripts/shop26_mac_lanes.sh` copied from shop19's; `scripts/shop26_check.py` (exposure gates, M and B, G0).
Tests:
1. Flag off: the trainer's argument list and manifest unchanged; the native golden records pass; `step` unchanged.
2. `step_scripted` on recorded shop states equals the Python route's scripted swap: same state hash, reward 0, agent
   steps, action counts and step count unchanged; any other action type refused; a would-be terminal raises.
3. The layer on recorded shop states (several Ante 3-8 boards, one with Blueprint rightmost, one per no-op reason):
   the board after the layer equals `joker_order_rule.target` for the same snapshot taken through the evaluation route
   (`rs3.snapshot_of`), `classify` gives identical jokers from both snapshots with 0 unreadable.
4. Rollout contract: with a stub policy that picks NextRound in a shop, the stored action is NextRound at the same
   index, the reward of that transition equals the run without the layer, and no done comes from a swap.
5. The table RNG state is unchanged by a scripted shop swap.
6. Smoke (one, at the final code, Linux): a T lane and a C lane of 50k steps each from shop13c_s1: firings in scope
   only, changed share, copy changes, steps/s of each, manifests, and one evaluation of the T smoke model on 972000-972009
   with arm AO.

## 9. Machines and schedule
- shop25 Stage B holds both machines now (handoff). shop26 starts when shop25 releases them; nothing here runs before.
- Training on the Mac (three lanes per wave, about 21 min; T lanes about 23-25 min, facts F2), under the power rule.
  New lanes: 15 T + 6 C = 21 lanes, 7 waves, about 2.8 h (G0 PASS); or 30 lanes, 10 waves, about 4 h (G0 FAIL).
  Each wave mixes arms (T and C in the same wave where both remain) so time and machine load fall on both arms.
- Linux only when the Mac cannot run, one lane at a time (about 20-25 min each, UNVERIFIED), with T and C balanced
  between machines; the readout prints the machine per copy.
- Evaluation: 30,000 AO games, about 3.4 h on the Mac at W=12 (shop19: 24,000 in 2 h 52 min); panel A and AO for 21
  new copies, 12,600 games, about 1.5 h. On Linux W=8 about twice as long (UNVERIFIED).
- Build and tests about 4-6 h of agent time, including the clean-clone regression.

## 10. Deals
Evaluation 971000-971999; smoke 972000-972009; tests 972010-972029. All from the unseen 971000-974999 range (facts
F6e), away from shop25's 963000-965249.

## 11. Disk (expected)
Models: 21 new copies x about 30 MB with `--keep-ckpt 2`, about 0.65 GB (shop19 copies kept every 50k: 149 MB each).
Evaluation records: shop19's 24 fresh cells took 2.0 GB raw (`shop19_work/run/notes/decisions/rust_port/shop19/
results/out/fresh`), so 30 cells about 2.5 GB raw, compressed by `finalize_panel.py` at close (the ratio is not
measured here). Panel 12,600 games about 0.3 GB raw. Job copies `jobs/shop26/{build,run}` about 3.7 GB each on each
machine used. Close-out per protocol step 7.

## 12. Risks
- +1M may be too short for a thin signal (section 1). Raising the budget breaks the reuse of shop19's +1M controls.
- Python work in the training loop slows lanes (facts F2). The speed gate catches a large slowdown.
- The network sees the board after AO only at the next decision; it never learns why the order changed. That is the
  design of option (a); option (b) is where the network chooses the order.
- AO's S does not see chips or money jokers, so a Blueprint next to Bull stays where it is (facts F3).
- Reused controls were trained on 15 Nov; anything that drifted since (Mac OS updates, library builds) would differ
  between arms. G0 tests the main path.
