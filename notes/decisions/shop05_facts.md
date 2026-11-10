# shop05 facts (gathered 11 Nov 2026 for the plan of the next pass; read-only)

Scope: the owner's round-6 answers (`notes/decisions/owner_questions.md`, Round 6, all rows "go with all your
recommendations"). Step 1 is a test-time reroll rule on the shop04c finals, played on the 300-deal panel with and
without the rule. Also a mask guard against the Cerulean Bell crash, the Ankh replay, and shop04's entropy and critic
curves. Paths are relative to this worktree unless they start with `~/jru` (the Mac) or with the jackdaw tree
`~/personal_projects/jackdaw-wt/score-api-023` (cb107f4, the 0.2.3+scoreapi.597d581 source; "jd:" below).
Nothing was run beyond `ls`, `grep` and reading files over `ssh mac`.

## H first: what the plan must decide (the two blocking items, then the rest)

**H1. The guard's wording does not match the engine's rule.** The owner's rule says "drop UseConsumable targets that
omit the forced card". The engine's rule is narrower:
- `consumable_highlight` puts the forced card first, then the targets, and skips repeats (jd:`crates/jackdaw-core/src/action.rs:255-275`).
  `can_use_consumeable_with` then accepts when `min <= len(highlight) <= max` (jd:`crates/jackdaw-core/src/consumables.rs:276-287`).
  A target set without the forced card therefore gives a highlight of `len(targets) + 1`.
- 1-target consumables (The Tower, Justice, the Aura entries from compat edit (c)): every target other than the forced
  card is refused. Here the owner's wording and the engine agree.
- Consumables with max 2 or more (Strength, The Hanged Man, The Magician, The Empress, The Star, The Moon and others): a set without the forced card
  and of size `< max` is ACCEPTED (the effect lands on the forced card plus the targets). The owner's wording would also
  mask these, which goes beyond "only states the engine refuses".
- Exact rule: drop a UseConsumable entry when the forced card is not in its targets and `len(targets) + 1 > max_cards`.
  (`min` cannot fail, because the table only enumerates sizes in [min, max].) `max_cards` comes from
  `consumable_target_info` (jd:`crates/jackdaw-env/src/action.rs:260-275`, `mod_num` or `max_highlighted`). Both routes already compute it when
  they build the table (`scripts/compat_env.py:308`, `native/crates/balatro_native/src/table.rs:189`).
- Aura pitfall: `consumable_target_info` returns `(0, 0, false)` for Aura (it has no `max_highlighted`). This is why
  compat edit (c) and `table.rs:193-200` expand Aura separately. Aura's engine rule is `highlighted.len() == 1`
  (consumables.rs:241-242), so a guard that reads `max_cards` from target_info would skip Aura. Infer the max from the
  table instead (the largest card count among that entity's entries is 1 for Aura), or special-case Aura.
- Recommendation for the plan: the exact rule. Under either reading, no recorded shop04 row changes (see D5).
- For the Sol review of the bug draft (round 6 Q6): the draft's suggested fix ("the forced card must be one of the
  targets") is the broad reading, which is wrong for consumables with max 2 or more. Its proposed test ("the mask under
  Cerulean Bell equals `legal_actions()` for UseConsumable") cannot work as written: `usable_consumables` pushes ONE
  representative target set per consumable (jd:`crates/jackdaw-core/src/legal.rs:224-231`). The replay output lists
  exactly `[0,[2]]` and `[1,[2]]`. The test should compare mask legality with `step` acceptance, or with
  `can_use_consumeable_with` on the highlight with the forced card first.
- Disclosure for the pre-registration: with the guard in the training mask, shop05's control is not bit-for-bit
  shop04c's recipe. It differs only in Bell states.

**H2. The reroll rule needs a different hook from the pack rules, and the trained arm cannot reuse SpectralLayer as it is.**
- The pack rules decide BEFORE the model (`rust_scripted_shop.play_seed`, `scripts/rust_scripted_shop.py:990-996`).
  "Reroll before leaving" needs the model's choice first. The hook sits after `a = int(model.predict(...))`
  (`rust_scripted_shop.py:1003`), and swaps a NextRound for a Reroll (details in A3).
- Under greedy play the policy is deterministic. After a reroll that shows nothing it wants, the agent picks NextRound
  again and the rule fires again. In practice the rule rerolls until the cap, the money floor, or a buy. **The cap
  is the experiment's main free parameter and must be pre-registered.**
- Training (the "trained search arm", if step 1 HELPS): `SpectralLayer` runs scripts only AFTER a policy action has
  executed and before the next observation (`scripts/spectral_layer.py:17-27`, `_drain` 270-300). By then NextRound
  has already left the shop, so nothing can be substituted after it. Substituting in `step_async` would make PPO store
  an action and log-probability that the env never executed (off-policy). The trained arm therefore needs another
  mechanism, for example a pre-emptive scripted reroll at rich shop decisions, which changes the rule's meaning, or the
  agent learning to reroll. **This is the main design complication of the pass.**
- A mechanism that already fits PPO's contract: arm B's `restrict` (`rust_scripted_shop.py:577-596`) is a MASK rule.
  It already gates Reroll by money and reserve. A training-time money rule written as a mask (NextRound masked while
  rich, below the cap, Antes 4-7) stores the action the env actually executed. Its meaning differs from "reroll before
  leaving": the agent must pick something other than NextRound, not necessarily Reroll. The test-time step-1 rule
  could be written as the same mask, so that step 1 measures exactly what would later be trained. The plan must choose.

**H3. Smaller points the plan must fix:**
- Money test: interest uses `dollars`. `spendable_dollars = dollars - bankrupt_at` (`scripts/rust_shop_state.py:234-236`);
  Credit Card makes `bankrupt_at` -20 and appears in panel games (events.csv 100154 buys `j_credit_card`). The plan must
  pick one, and pick `>=` or `>` for "above $25 + reroll price". `dollars - cost >= 25` keeps full interest (interest =
  min(dollars // 5, cap // 5), `rust_shop_state.round_interest`).
- Reroll price: starts at the base each round (`reroll_cost_increase = 0` in `new_round_body`, jd:`crates/jackdaw-core/src/flow.rs:94`)
  and rises by 1 per paid reroll (`reroll_shop` calls `calculate_reroll_cost(final_free)`, jd:`crates/jackdaw-core/src/shop.rs:198-212`;
  `cards.rs:403-421`). The panel data agree: consecutive rerolls in one shop04c_s1 visit cost 5 then 6 (events.csv
  `shop04c_s1+ownshop`: 100004 Ante 5 $65 → $60; 100021 Ante 4 $67 → $62). It is 0 with free rerolls
  (Chaos the Clown, D6 Tag). Arithmetic at the base $5: from $63 (shop04c, Ante 5 entry) with a $25 floor, the rerolls
  cost 5+6+7+8+9 = 35, leaving $28, and the next one ($10) would break the floor. That gives at most 5 rerolls. From
  $100 (Ante 7): 5+...+12 = 68 leaves $32, so 8 rerolls. A cap of 5 binds only in rich Ante 6-7 shops. Means at entry:
  `notes/decisions/rust_port/shop04/results/failure_readouts.txt`.
- Per-visit counter: `VisitStats.rerolls` counts every reroll, the agent's and the rule's (`record_action`,
  `rust_scripted_shop.py:549-551`). The rule needs its own counter, plus a count of overridden NextRound choices.
  `visits.csv` columns are the union of keys (`rust_shop_panel._write_csv` 225-231), so a new field is safe.
- Cache identity: `identity()` adds rule config only for `pack_rules` arms (`scripts/rust_shop_panel.py:93-107`). A
  reroll arm must add its config (floor, cap, antes, version), or resumed checkpoint lines from another configuration
  are reused.
- `arm_a_check` runs only for arm A (`rust_shop_panel.py:278-295`). The step-1 command should be `--arms A <new>`, as
  shop04's `--arms A AS` was (`notes/decisions/rust_port/shop04/panel_queue.sh:15`).
- Engine step cap 600 (`evaluate.make_env(max_steps=600)`, `scripts/evaluate.py:24-29`). Rule rerolls are ordinary
  steps and count as agent steps (`RunWrapper` counts unless `scripted`, `scripts/balatro_wrappers.py` step, note 8).
  The longest shop04 game had about 208 engine steps. With cap K and about 12 Ante 4-7 visits, the worst case adds 12K steps.
- Shop C: no interaction. Arm A's controller is not scripted (`ARMS["A"]`, `rust_scripted_shop.py:42`). `act` returns
  None (614-618) and `restrict` returns the mask unchanged when `money=False` (577-580). C's one-reroll rule (751-755) runs only in scripted arms.
- Mac checkout: `~/jru/wt_launch` is at b1fe1a4 and dirty (3 modified CSVs, 9 untracked
  `shop_baseline/shop04*` folders; checked by ssh 11 Nov). A `RECOVER=1` preflight refuses a dirty checkout (handoff "On the
  machines"). Under the round-6 Q8(b) standing rule, it must be restored and the folders moved to `~/jru/attic/` before any launch.

## A. How the shopAS layer hooks in, and where a reroll rule fits

1. **Panel path (test time).** `rust_shop_panel.run_job` builds `HandEventWrapper(CrashCaptureWrapper(make_env(**flags)))`
   and `rss.ShopController(arm)`, then calls `rss.play_seed` for each deal (`scripts/rust_shop_panel.py:110-157`). Arms
   are entries of `rss.ARMS`. `AS` = `dict(scripted=False, money=False, pack_rules=True)` (`rust_scripted_shop.py:51-53`),
   and `ShopController.__init__` reads `pack_rules` (456). In `play_seed` the snapshot is read in shop phases
   (`snap = rs3.snapshot_of(rw.cache)`, 979). `ctrl.act` returns None for arm A/AS. Then, in `pack_opening`,
   `sl.pack_rule(snap.d, table_tuples(table), mask)` may return a forced pick (990-996). Otherwise the model acts with
   greedy `model.predict` (1000-1004).
2. **Training path.** `SpectralLayer(VecEnvWrapper)` around `NativeVecEnv` (`scripts/spectral_layer.py:132-306`) reads
   `phase_of / snapshot_of / table_of / mask_of` (`scripts/native_vec_env.py:175-186`) and drains scripted steps with
   `step_one_arrays` after each policy step (`_drain`, 270-300). A scripted step's rule goes into the layer log (JSONL),
   not into events.csv. See H2 for why a reroll override does not fit this contract.
3. **Where a reroll rule plugs in (test time only).** Add a new ARMS entry, for example `"AR": dict(scripted=False, money=False,
   reroll_rule=True)`. In `play_seed`, right after the model's choice (line 1003), substitute when all of these hold:
   `phase == "shop"`; `table[a].action_type == NEXT_ROUND` (6, constants `rust_scripted_shop.py:57`); Ante 4-7; the money
   test; the rule's count this visit < cap; and a legal `REROLL` (5) entry in `mask`. Then `a = <that index>`,
   `rule = "reroll_rule"`. The existing `assert mask[a]` pattern (998) and `event(...)` record the step.
   - "Leaving the shop" = the table entry with `action_type == 6` (NextRound), as shop C uses it (`first(NEXT_ROUND)`, 756).
     The engine always lists NextRound in the shop (jd:`crates/jackdaw-core/src/legal.rs:188`). Reroll is legal when
     `free_rerolls > 0 or spend_ok(reroll_cost)` (legal.rs:185).
   - Money: `snap.raw["dollars"]` and `rs3.spendable_dollars(raw)` (`rust_shop_state.py:234-241`).
   - Reroll price: `_reroll_cost(raw)` = 0 with free rerolls, else `current_round.reroll_cost` (`rust_scripted_shop.py:407-409`).
   - Ante: `raw["round_resets"]["ante"]` (as in `ShopController.observe`, 508, and `event`, 829).
   - A visit starts when the phase enters `shop` from outside `SHOP_PHASES` (`observe`, 506-512). A per-visit rule counter belongs on `VisitStats`.
   - Test time only: yes, through `--arms` (`rust_shop_panel.py:301`). Rows are recorded as `<agent>+shop<ARM>`
     (`record`, 243), so the training code does not change.
4. **How rule fires are recorded.** `events.csv` columns `seed, ante, phase, action, key, set, cost, dollars, rule`
   (`EVENT_COLUMNS`, `rust_shop_panel.py:89`). `event()` writes the `rule` string (`rust_scripted_shop.py:814-830`;
   for a Reroll, `cost` = the reroll price and `dollars` = money before the step). The agent's own actions get `rule=""` (1001).
   Pack-rule fires are also counted per game as `pack_rule_*` in runs.csv (1061-1062). A reroll rule can do the same,
   e.g. `reroll_rule` fires and `reroll_rule_capped`.

## B. Are the offers shown at each visit recorded?

- Only when `offers=` is passed to `play_seed`. A shadow `ShopController("C")` then values every **shop-phase
  decision's** offers and never acts (`play_seed`, `rust_scripted_shop.py:967-987`; `shadow_offers` 836-901). Each reroll
  is followed by a new shop decision, so the offers after every reroll, agent or rule, are recorded on that path. Each
  row holds the shop cards (key, set, cost, sort_id, affordable, buy_legal, C's value/vpd/swap delta, `c_upgrade`),
  boosters and vouchers. Isolation is asserted around each valuation (`isolation_state`, 904-920).
- `rust_shop_panel.run_job` never passes `offers`. `shop_offers_check._job` does, but it hardcodes
  `rss.ShopController("A")` and proves identity against the recorded `shop_baseline/<agent>+ownshop` rows and events
  (`scripts/shop_offers_check.py:42-78, 110-142`).
- What it would take: (a) the no-rule arm for shop04c works today: `shop_offers_check.py play --agents shop04c_s1 shop04c_s2
  shop04c_s3`. The `+ownshop` folders exist on this branch (`data/jackdaw_0.2.3/shop_baseline/shop04c_sK+ownshop/`).
  (b) The rule arm needs an arm parameter in `_job` (or `offers` in `run_job`), with the proofs pointed at the rule arm's
  own recorded rows. (c) Cost: the shadow C valuation is the expensive part. The shop03 offers check took 900 games in
  15 min on 12 workers with `--chunks 4` (campaign log 2026-11-10T12:57:48Z), about 12 s per game per worker. The
  like-for-like comparison at 12 workers is the win panel: 18,000 games in 113 min on 12 workers, about 4.5 s per
  game per worker (campaign 16:47:34Z). So the shadow valuation costs about 2.7x. (The 2.7 s per game in C comes from
  runs with only 3-6 parallel jobs, so it is not comparable.) If "every offer shown" means keys, sets and costs only, a record without
  valuation would cost little. The plan must decide which is wanted.

## C. Panel commands, the verdict tool, time and workers

- shop04c own-shop rows: `rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3 --arms A AS --workers 12
  --worker-threads 1 --out runs/shop04_panels/shop04c_A_AS_<stamp> --record --entry "entry 44"`, after
  `reevaluate.py --agents shop04c_s1..s3 shop04s_s1..s3 --workers 12 --worker-threads 1` (plain rows)
  (`notes/decisions/rust_port/shop04/panel_queue.sh:11-19`). Run from `~/jru/wt_launch` with `~/jru/venvs/py-rust023/bin/python`
  (official wheel). Arm A was identical to the plain rows (0 deals differ, campaign log 14:54:43Z).
- Paired verdict: `logs/shop01c_primary.py --arm <arm> --suffix <+shopX> --base <base> --data data/jackdaw_0.2.3/per_seed.csv`.
  It pairs `<arm>_sK<suffix>` with `<base>_sK` per panel deal and takes the copies-mean with a 95% CI (1.96 sd/sqrt(300)).
  HELPS = all 3 pairs and CI above 0; HURTS = CI below 0 (`logs/shop01c_primary.py:1-60`; shop04 preregistration
  lines 127-136). For step 1: `--arm shop04c --suffix +shopAR --base shop04c` (rule row vs the plain/arm A row).
  `notes/decisions/rust_port/shop04/results/attribution.py` is the copies-mean contrast template when both sides carry a
  suffix.
- Time (Mac queue log `~/jru/shop04_work/panels/queue_20261110T141234Z.log`): plain rows, 6 agents x 300, took 13.6 min;
  shop04c A+AS (6 jobs, no `--chunks`) 13.6 min; shop04s AS (3 jobs) 12.5 min. One 300-game job on one worker takes
  about 12.5-13.6 min (about 2.7 s per game). The round-6 "about 11 min per row" holds because the 3 copies run as 3
  parallel jobs. `--chunks 4` spreads them over the 12 workers. Win panel: 18,000 games in 113 min, 12 workers,
  `--chunks 10` (campaign 16:47:34Z; win_queue.sh). Mac: 15 cores (`sysctl hw.ncpu`), 24 GB; 12 panel workers is the norm.
  Rule rerolls add about 30 ms engine steps each (crash_capture.py docstring, eval route).

## D. The UseConsumable target mask on our side, and where a guard goes

1. **The bug's source (upstream).** jackdaw's gym mask enumerates entity+card targets with `forced = None`
   (jd:`crates/jackdaw-env/src/gym.rs:448-452`). `Game::legal_actions()` agrees with `step` (it lists only targets that
   include the forced card). Replay proof: `notes/decisions/rust_port/shop04/crash/{replay.py,replay_output.txt}`.
2. **Panel route** (`evaluate.make_env`: `reevaluate.py`, `rust_shop_panel.py`, `shop_offers_check.py`, `--subproc`
   training). Our `compat_env._enumerate_actions` copies upstream's Python table path. Targeted consumables call
   `_card_actions(t, e_idx, legal_cards, min, max, rng)` without the forced card (`scripts/compat_env.py:303-318`), and
   Aura is expanded per editionless card (319-322). Legality is `RunWrapper.action_masks`
   (`scripts/balatro_wrappers.py:214-230`). It drops forced-less combos only for `CARD_SELECT_TYPES = {0, 1}`
   (PlayHand, Discard; line 79). **Guard spot:** the same `if forced is not None` block (225-229), extended to type 11
   (UseConsumable) with card targets. Only the mask changes, not the table, so action indices stay stable (note 6).
3. **Native route** (all shop04 training: `--native`, `scripts/shop04_mac_lanes.sh:28,47`). `NativeEnv::action_masks` →
   `table::wrapper_mask(&self.table, self.base.mask().forced_card, self.cfg.actions)`
   (`native/crates/balatro_native/src/native.rs:283-284`, `table.rs:212-234`). Same rule: only `is_card_only` types
   (PlayHand/Discard). It is exposed through `py.rs:335`, `py_vec.rs:193,228`, and to Python through
   `NativeVecEnv.action_masks / mask_of` (`scripts/native_vec_env.py:182-186, 199-203`). `wrapper_mask` receives only
   (table, forced_card, max_actions). The exact rule (H1) needs each entity's `max_cards` passed in, or inferred from
   the table (the largest card count among that entity's entries). **A Rust change means a rebuild of the campaign module**
   (`module_sha256` c25bdbf6 in the shop04 manifests changes) and new launch hashes.
4. **Forced-selection field.** Python: `CompatGymEnv.last_mask.forced_card` → `StateCache.forced_card` →
   `RunWrapper.forced_card_index()` (`balatro_wrappers.py:160-164, 209-212`). Native: `self.base.mask().forced_card`
   (`native.rs:284`, `py.rs:247-250`). Engine: `ability.forced_selection` on the hand card (action.rs:263).
5. **Can the guard change a recorded shop04 row?** No. (i) Panels are greedy. Removing an action the model did not choose
   cannot move a masked argmax, and a chosen refused action would have raised (all shop04 panels finished, no capture
   files: campaign 14:54:43Z and 16:47:34Z). (ii) Data: no hand-phase `UseConsumable` at Ante 8 (Cerulean Bell is
   `bl_final_bell`, an Ante 8 boss) appears in any `data/jackdaw_0.2.3/shop_baseline/shop04*/hand_events.csv`. The
   counts by (ante, action, boss) show UseConsumable only at Antes 4-7. So even the broad wording changes no recorded
   shop04 row. Only the exact rule guarantees this in general. The argument assumes that no observation feature reads the
   mask (a grep of `action_masks()` callers in `scripts/` found only predict and diagnostic uses). Re-running arm A
   after the build (arm A check) is what proves it.
   In training the guard changes the sampling distribution only in Bell states.
6. **Tests that must move together** (they compare the routes' masks): `tests/test_native_E_live.py` (native table and
   mask vs RunWrapper step by step), `tests/test_native_E_inject.py` (fixtures with `forced_card` and `wrapper_mask`,
   Bell cases, line 104-118), `tests/test_rs_run_wrapper.py` (M2 Bell), `tests/test_forced_card.py`. The regression
   state is the captured crash: `notes/decisions/rust_port/shop04/crash/crash_20261110T132657.814700Z_69321_0.json`.

## E. Training cost and where the shop04c finals live

- Speed: 3 lanes side by side on the Mac, 1 copy per lane at a time, 5 envs, 2 torch threads, native route
  (`shop04_mac_lanes.sh:45-48`). shop04c 567-572 steps/s (smoke), 593 (s3, real), trainer fps about 600; shop04s
  541-591 (campaign 12:42:10Z, 13:11:23Z, 14:09:01Z, 14:12:48Z). shop03's pass ran at 707-723 steps/s (round-5 facts).
  **About 30 min per 1M-step copy. Each lane trained 2 copies in about 1 h** (13:09-14:07Z). 3 copies x 1M (control only)
  is about 30-35 min plus gates. Two arms x 3 copies is about 1 h.
- Finals (Mac only; not on Linux): `~/jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip`
  (reevaluate path `f"{SHOP03_RUNS}/{run}_s{k}/final.zip"`, `scripts/reevaluate.py:33,124-125`). sha256 from
  `data/jackdaw_0.2.3/shop_baseline/shop04c_sK+ownshop/identity.json`: s1 4ef81db9..., s2 a7967a0a..., s3 1da68d9e....
  Each folder has `ckpt/` (every 50k, sidecar `.json` with kl/clip updates), `manifest.json`, `tb/`.
- Step counters: shop04 used nominal START 2,002,432 with `--timesteps 3002432` (`shop04_mac_lanes.sh:41-42`). Final
  counters: 3,003,392 for the uninterrupted copies, 3,002,992 for shop04c_s2 (resumed from 2,552,432; campaign 14:14:14Z).
  By the same convention shop05 uses START 3,002,432 and `--timesteps 4002432`. shop04c_s2's history includes the
  crash recovery (about 46k steps lost, TRAIN2x deals restarted).

## F. shop04 entropy and critic curves

- TensorBoard files (Mac): `~/jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581/<run>/tb/ppo_0/events.out.tfevents.*`.
  There is one file per copy, except shop04c_s2, which has two (the crash, then the resume, at 2,552,432; overlap up to
  about 2,598,912). shop03 baseline: `shop03_sK/tb/ppo_0/`.
- Tags: `train/entropy_loss`, `train/explained_variance`, `train/value_loss`, `train/approx_kl`, `train/clip_fraction`,
  `balatro/mean_rounds_beaten`, `actions/<Type>` shares, `time/fps` (`scripts/export_tb_curves.py:20-48`). Checkpoint
  sidecars hold only kl and clip (`ckpt/ppo_*_steps.json` `updates`: [n, step, kl, clip]).
- How to read: `EventAccumulator(dir).Scalars(tag)`, sorted by wall time, with the later file winning on overlapping
  steps (`export_tb_curves.export`, 52-64). tensorboard 2.21 is installed in both Mac venvs. **Gotcha:**
  `export_tb_curves.py` globs `runs/<run>/tb` and writes `data/training_curves.csv`, which holds no shop runs. For shop04,
  pass the versioned path or read the files directly. Compare with shop03_sK over the same relative window:
  entropy_loss is minus the entropy, so a rise toward 0 means collapse; explained_variance near 1 means the critic tracks the returns.

## G. Replaying shop04s_s2 + shopAS, deal 100153, around the Ankh pick

- Recorded facts: events.csv `shop04s_s2+shopAS` rows for 100153, Ante 5: OpenBooster `p_spectral_jumbo_1` ($6, $42
  before), then `PickPackCard c_ankh` ($36), then NextRound. runs.csv: blinds 13, ante 5, `jokers_at_end` = `j_blue_joker
  j_blue_joker` (2 jokers). No hand-phase events. Identity: model sha256 eab11ca4..., official wheel cded1ff5..., flags
  actions 640 / discard_menu / honest_menu / shop_actions, pack_rules v1 (`.../shop04s_s2+shopAS/identity.json`).
- Deterministic replay (Mac, `~/jru/wt_launch` at b1fe1a4, `~/jru/venvs/py-rust023`): build exactly as `run_job` does,
  with `agent_row("shop04s_s2")` → `make_env(**flags)` wrapped in `CrashCaptureWrapper` and `HandEventWrapper`,
  `MaskablePPO.load(final.zip, device="cpu")` and `rss.ShopController("AS")`. Then call
  `rss.play_seed(env, model, ctrl, 100153, events, decisions=[], trace=[])`. `decisions` gives (step, phase, action,
  rule) and so the Ankh step index. Shop events and blinds 13 must equal the recorded rows. Determinism was proven for
  this stack (offers-check proof 2: logging on and off give the same trace; arm A checks).
- Board dump: a pass-through `gym.Wrapper` in the `HandEventWrapper` pattern (`rust_shop_panel.py:45-77`) that, in
  `step`, saves `rw.cache.game.to_dict()` (as `CrashCaptureWrapper` does, `crash_capture.py:239`) before and after each
  step while the phase is `pack_opening` or the step falls within ±k of the pick. Joker slots: `raw["joker_slots"]`;
  editions: the jokers' `edition`. A dumped state reloads with `rust_score.game_from_dict(d)` /
  `Game.from_dict` (`scripts/rust_score.py:1091-1101`, `_core.Game.from_snapshot`). From there an alternative action can
  be tried as in `notes/decisions/rust_port/shop04/crash/replay.py`.

## Templates checked

`notes/decisions/shop04_plan.md` (sections 1-10), `notes/decisions/rust_port/shop04/preregistration.md` (Primary verdict
127-145, lanes 93-126, stop rules 176-200), `panel_queue.sh`, `win_queue.sh`, `scripts/shop04_mac_lanes.sh`,
`notes/campaign_protocol.md` steps 1-8, `results/verdicts.txt` (format of the paired verdict).
