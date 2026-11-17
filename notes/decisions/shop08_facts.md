# shop08 facts: what both round-9 branches rest on

Written 11 Nov 2026 by the facts sub-agent of the shop08 questions thread (mcp:6420cdba). Purpose: give the shop08 plan
the code, data and cost facts for branch A (learned joker reordering) and branch C (hand play taught from the lookahead),
before LH reads out. Read-only on the Linux box at HEAD ece861e: `cat`, `grep`, `sed`, `find`, `git log`, and `awk` over
committed CSVs (each awk command is quoted where used); this file itself was edited with the Write and Edit tools and `sed -i`. No Python, tests, builds or Mac access. Line numbers are at
ece861e. `native/` has not changed since bffd3d8 (`git log --name-only bffd3d8..HEAD -- scripts native tests` lists only
joker_order_rule, lookahead_hand_rule, rust_baselines, rust_score, rust_scripted_shop, rust_shop_panel, shop07_check
and the two shop07 tests). So `rust_port/shop07/facts/reorder_code_facts.md` still holds for native code, with the
corrections in `shop07_facts.md` section 6.

Owner rules this file assumes (round 9, `owner_questions.md` lines 349-354 and the closing note after them): +1M-step continuation of the shop04c
finals, 3 copies per arm, no reward terms; AO on in every later arm at evaluation, control = recorded
`shop04c_sK+shopAO`; branch C only if the lower end of the LH-minus-A 95% CI is above +0.311, else branch A.

## 1. Training pipeline today

| Item | Fact | Evidence |
|---|---|---|
| Trainer | `scripts/train_ppo_baseline.py`, native route: `NativeVecEnv` (Rust env, Python SB3 learner) | `train_ppo_baseline.py:481`; shop04 prereg `rust_port/shop04/preregistration.md:32` |
| shop04c recipe | `--init-from runs/jackdaw_0.2.3+scoreapi.597d581/shop03_sK/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps 3002432 --seed K --run-name shop04c_sK`; trains trunk, shop head and critic. Launched by `scripts/shop04_mac_lanes.sh` (trainer call at `:162`) | `shop04/preregistration.md:31-32` |
| +1M continuation, existing template to adapt for shop08 (Sol r1 finding 7) | `scripts/shop05_mac_lanes.sh RUN K...` (RUN `shop05c` = plain continuation of shop04c, `shop05m` = + `--am-rule`). It reads each start zip's step counter (s1 3,003,392; s2 3,002,992; s3 3,003,392), sets `--timesteps START+1000000`, gates at START + 250k/500k/750k and final (untrunk, health, stop rules S1-S3), crash recovery `RECOVER=1`. Never run in production: shop05 step 2 was not run | `shop05_mac_lanes.sh:10-21, 42-51`; `shop05/preregistration.md:183-188`; handoff "shop05 closed" |
| Warm start mechanics | `--init-from` makes a new run folder, loads with `MaskablePPO.load(path, env=env, **overrides)`, sets `milestone_anchor` = the zip's counter; `--resume` is crash recovery in the same folder | `train_ppo_baseline.py:373-381, 518-524, 556` |
| Training-time layers | Python `VecEnvWrapper`s around `NativeVecEnv`: `SpectralLayer` (shop04s) and `SearchLayer` (shop05m, AM) | `train_ppo_baseline.py:486, 492` |
| Models | shop04c finals at `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{1,2,3}/final.zip` on the Mac (`~/jru/wt_launch`), sha256 4ef81db9 / a7967a0a / 1da68d9e. Not on Linux | `rust_port/shop05/start_models.sha256`; shop07 prereg lines 269-271 |
| Interpreters (Mac) | Evaluation: `~/jru/venvs/py-rust023` (official 0.2.3 wheel). Training: module c3ba9118 in `~/jru/shop05_work/module/venv` (shop05 rebuild, Bell guard v1). shop04c itself trained on campaign module c25bdbf6 | `shop05/preregistration.md:198-199`; `port_backlog.md` "Standing rule" |
| Speed (Mac) | shop04: 3 lanes side by side, 558-593 steps/s per copy, about 30 min per 1M-step copy, about 1 h for 6 copies. shop05 smoke (c3ba9118): plain 573-589 steps/s, AM layer 528-535 (about 9% cost), "about 30-32 min per 1M-step copy, about 1 h 5 min per lane (two arms) plus gates" | campaign log rows 271, 283-284, 316; `shop05/preregistration.md:282-286` |

**Consequence.** A two-arm pass (3 + 3 copies x 1M) is about 1 h 5 min of Mac wall time plus gates, if the new code
costs no more than the AM layer did. Any Rust change gives a new module digest, which needs a trial build and the
Mac-only checks: E_fixtures, cargo test and the native pytest suites (shop05: 3,588 records, 0 differences; 151 passed;
campaign rows 311-312). Each also needs a pre-registration line (`port_backlog.md` "Standing rule").

## 2. Branch A: learned reordering

**Where swaps are masked.**
- Python `RunWrapper.action_masks`: clears every type in `IDLE_ACTION_TYPES = {15..20}` when `mask_idle`, and restores
  the base mask if nothing is left (`balatro_wrappers.py:78, 253-262`). This route is used by evaluation
  (`evaluate.make_env`, `evaluate.py:24-29`).
- Rust `table::wrapper_mask`: same rule, no flag, no phase input (`native/crates/balatro_native/src/table.rs:234-244`;
  `is_idle` at `:69-71`). Training uses this route. `EnvConfig` has no mask option (`native.rs:19-34`).
- History: run01 (jackdaw's shaped reward, idle actions allowed) stalled on 396 `SortHandRank` steps in a row. Since
  then the wrapper masks idle types and charges -0.02 per agent step (`reorder_code_facts.md` section 5; notebook
  entry cited there). The stall was hand sorts, not joker swaps. No model has had a gradient through a swap since
  run02 (`reorder_code_facts.md` section 6).

**How the shop head scores a swap.** In shop and pack phases, logit i = `shop_out(tanh(shop_mid(tanh(shop_row([row_i
features, key_emb(row_i key)]) + shop_ctx(context)))))` for i < 32; indices 32 and later get -1e8 (`shop_head.py:115-141`).
The row describer fills only types 5..14 (Python `rust_shop_view.py:328-329`; Rust `shop.rs:709-711`; documented
`shop_view.py:25`). **A swap row is all zero**, so every swap in a decision gets the same logit. The hand phase uses
`SlotHeadPolicy` (`slot_head.py:84-125`: action_net + menu bias + `slot_head`); both heads share the trunk latent and the
critic (`shop_head.py:9-10, 123`).

**Swap actions on a board.** n jokers give 2(n-1) entries: Left(i) for i = 1..n-1, Right(i) for i = 0..n-2
(`table.rs:155-162`). Each adjacent exchange is listed twice (Left(i+1) = Right(i)). **5 jokers: 8 entries, 4 distinct
exchanges; 6 jokers: 10 entries.** Swap entries come last in the shop table (types enumerated in id order,
`table.rs:142-145`). The table lists swaps only in `shop` and `selecting_hand` (`reorder_code_facts.md` section 1).

**What adding swap descriptions touches.**
| Piece | Today | Change |
|---|---|---|
| Row layout | `shop_view.py:39-55`: N_ROWS 32, N_FEATURES 62, TYPE one-hot has 10 slots (types 5..14) | new columns (shape 32 x 62 -> 32 x 62+k) or reuse of existing columns (KEY / JOKER / ENTITY of the moving joker; direction has no column) |
| Python describer | `rust_shop_view.py:321-352`; space at `:363` | describe types 15/16 |
| Rust describer | `shop.rs:27-29` (N_ROWS, N_FEATURES), `:700-745` | same, then a parity test against Python and a module rebuild |
| Native obs space | `native_env.py:30, 51` (`SHOP_ROWS, SHOP_FEATURES = 32, 62`) | follows the new width |
| Model input | `shop_head.py:85` `shop_row = Linear(N_FEATURES - 1 + EMB, 64)` | a wider input means weight surgery; precedent `shop_head.build_from` (`:166-183`, `load_state_dict(strict=False)`, only head keys may be missing) |
| Logging | `ACTION_SHARE_TYPES` lacks swap names (`train_ppo_baseline.py:68-69`) | add them, or swap shares are not logged |
| Panel / eval | flags pass by position in `evaluate.run_panel` and `reevaluate.evaluate_row`; cache identity includes flags (`rust_shop_panel.py:114-144`) | a new flag in `make_env`, `reevaluate.ROWS`, and the identity |
| Tests | about six assert the current mask (`test_rs_run_wrapper.py` M1, M5; `test_wrapper_terminals.py`; `test_rs_p1_replay.py`; `test_shop05_bell_guard.py`; `test_native_E_inject.py`; `test_rs_cap_refusal.py`) | keep passing with the flag off; new tests with it on |

Migration gates (from `shop07_facts.md` 6.2): (i) under the **old** mask the migrated model gives the same logits and
actions as the shop04c final on recorded states; (ii) under the **new** mask, count changed decisions, swap probability
and ties. Zero-initialised new weights do not keep play unchanged once swaps are legal.

**Action cap per shop visit: does not exist; must be built.** jackdaw's own cap (10 free moves in a row, "enough to put
five jokers in any order") is off in our envs (`max_free_moves=None`, `compat_env.py:190`; campaign row 380). The only
caps are the 600-step engine cap (`env.rs:239-241`, `step_count >= max_steps`) and AM's per-visit k (cap 5,
`shop_search_rule.py:35-37`). Panel games average about 104-110 steps (AO s1-s3 `mean_steps` 107.6 / 109.7 / 109.5,
`rust_port/shop07/results/ao_play.txt`), so about 490 steps of room for a loop; the longest games (175-189 steps,
`reorder_code_facts.md` section 5) leave about 410. Each agent swap costs -0.02 reward
(`obscompat.rs:78`) and counts toward the 600 cap.

**Blueprint / Brainstorm targets in the observation: not exposed directly.** `obs["joker"]` has 5 rows x 15 in board
order: column 0 the key, column 9 the position i/20, columns 10-12 mult, xMult, chips (jackdaw
`observation.rs:927-963`; `MAX_COUNTS` 5 jokers, `env.rs:24`). Blueprint's row carries its own values, not its target's.
A policy must infer the target from neighbouring keys and positions. A 6th joker (Negative) is not in the observation.
The shop head's context includes the flattened joker rows, but the pooled key embedding ignores order
(`shop_head.py:120-123`).

**AO replaces any S- or P-suboptimal shop order at exit (how much score that leaves to a learned order: not measured).** `joker_order_rule.target` (`joker_order_rule.py:290-297`)
enumerates all orders and keeps the maximal surrogate S, then smallest P (Polychrome positions), then fewest moves M from
the current order, then R. The current order enters only through M and R. So with AO on at evaluation (round 9 Q4), at
every in-scope shop exit (Antes 3-8, greedy NextRound) a board that is S- or P-suboptimal is moved to an S-maximal
order. A board already S- and P-best is left as it is. What a learned shop order can still change under AO:
- order among S-equal arrangements: every firing the rule may reorder has several S-maximal orders (`n_max` > 1 on
  2,737 / 2,851 / 2,888 of 2,800 / 2,871 / 2,937 firings, equal to the counts with no no-op reason). Ties exist; whether
  they carry score is not measured. They cover what S does not model: per-card and held-in-hand stages, chips;
- no-op boards, where AO does nothing (Dagger survival is decided here): Baseball 54 / 20 / 45, Dagger 8 / 0 / 0, more
  than 6 jokers 0 / 0 / 4, fewer than 2 jokers 1 / 0 / 0 (s1 / s2 / s3);
- Antes 1-2, and order during a shop visit (scoring happens in blinds, after the exit).

AO changed the order on 155 / 158 / 173 firings, 5.5-5.9% of firings. Source: `awk -F, 'NR>1 {n++; r[$6]++;
if($8==1) ch++; if($12!="" && $12>1) nm++} ...'` over `data/jackdaw_0.2.3/shop_baseline/shop04c_sK+shopAO/ao_firings.csv`
(columns 6 reason, 8 changed, 12 n_max), matching `ao_play.txt`. In AO's driver the rule fires after the agent's own
decision, on whatever board the agent left (`rust_scripted_shop.py:1121-1132`).

**Scope of that statement (Sol facts r1 finding 1).** At eligible exits AO forces the final board into the S-maximal,
minimum-P set. Direct final-order differences can survive within that set (the M/R tie-break depends on the incoming
order, so AO does not restore one canonical order), on AO no-op boards and outside scope; their scoring value is
unmeasured. `n_max` counts S ties only; the number of S-and-P ties that can survive AO is no larger, may be equal, and is not counted separately here (Sol r2 finding 3).
A continuation-trained agent also changes more than order: training updates the whole model
(`train_ppo_baseline.py:518-522`, `freeze_trunk` false by default; `shop05_mac_lanes.sh:50-51` passes no freeze flag), so
buys, sales, exit timing, hand play and the boards AO receives can all improve or worsen. A paired treatment/control
result measures the complete trained recipe, not isolated ordering skill.

## 3. AO inside training

- **Today AO runs only in the evaluation driver.** Hook: `rust_scripted_shop._play_seed`, after the network's greedy
  `predict`, when the action is NextRound and `jor.in_scope` (`rust_scripted_shop.py:1121-1132`). `jor.fire` is tied to the
  Python stack: it reads `rw.cache`, sets `rw.scripted = True` (no agent step, no step reward), and raises the inner
  `BalatroEnvironment._max_steps` by one per swap (`joker_order_rule.py:356-424`). `play_seed` restores the cap
  (`rust_scripted_shop.py:1010-1022`).
- **The training env** is `NativeVecEnv` (`train_ppo_baseline.py:481`). The trainer's Python-route factory `make_env`
  (lines 31-55) is not used on the native route. `NativeVecEnv` exposes, per env: `phase_of`, `snapshot_of` (JSON of `game.snapshot()`),
  `table_of`, `mask_of`, `step_one_arrays`, `reset_one_arrays` (`native_vec_env.py:172-197`). There is no API to raise
  `max_steps` or to mark a step as scripted (`py_vec.rs` method list; `obscompat.rs:470`: "`scripted` is never set in the
  envs ported").
- **Hook point that fits:** a new `VecEnvWrapper` like `SearchLayer` (`shop_search_rule.py:131-202`). AO must act
  **before** the policy's NextRound executes. So in `step_async`, for each env whose action is NextRound in scope, it
  steps the swaps with `step_one_arrays`, then passes the re-resolved NextRound on. This is unlike `SpectralLayer`, which
  drains scripted steps after the policy step (`spectral_layer.py:270-301`). The pure parts of the rule (`classify`,
  `noop_reason`, `target`, `swap_plan`, `in_scope`) take a snapshot dict and can be shared, as `pack_rule` and `am_binds`
  are shared between training and evaluation.
- **What differs from evaluation unless Rust changes:** each swap through `step_one` is a full native step. It costs
  -0.02 reward, which a layer would sum into the NextRound transition. It counts toward the 600 cap and increments
  `run/agent_steps` (`native.rs:162-200`; `obscompat.rs:470-480`). SpectralLayer accepted and disclosed the same
  (`spectral_layer.py:21-24`). Size: about 1 swap per game (283 / 315 / 319 swaps in 300 games per copy, `ao_play.txt`).
- **Can `step_one` execute a wrapper-masked swap?** By code reading, yes. `py_vec.rs:217-226` calls
  `NativeEnv::step(a)`, which steps any `a < table.len()` without checking `wrapper_mask` (`native.rs:162-180`). The base
  step recomputes the engine's vanilla legality and counts the step (`env.rs:227-241`). Not tested: the native twin was
  never parity-tested on a swap step (`reorder_code_facts.md` section 1). UNKNOWN until a test steps a swap on both routes.
- **Snapshot format:** AO's value readers use `d["areas"]["jokers"]` and `ability` fields of the wheel's `to_dict()`
  (`rust_shop_state.py:290`). Native `snapshot_of` returns `game.snapshot()` (`engine.rs:28-30`). Existing shared rules
  read `areas` and `round_resets` from both. Whether every field the 51 VALUES readers use is identical: UNKNOWN. Settle
  with a test that compares `target()` on the native snapshot and the wheel `to_dict()` of the same states.

## 4. Branch C: hand play from the lookahead

**How LH chooses** (`lookahead_hand_rule.py`):
- Routing: at `selecting_hand`, Ante >= 5, the network decides first. A PlayHand / Discard choice is always replaced by
  LH's; other actions are kept (`:4-10`, `:157-158`; driver `rust_scripted_shop.py:1096-1109`).
- Search: `rust_baselines.Lookahead` with draws 8 and depth 2 (`:44-45`, `:136-146`). It plays at once when the best
  honest play clears or no discard is left; otherwise it compares `options` and breaks ties to play (`:185-190`). An
  option's value is the mean over 8 sampled draws of the next node's value; a node is worth 1 if its best play clears,
  0 with no hand left, and at depth 0 the 1/0 result of a greedy playout. So the value is an estimated chance of
  clearing the blind (`rust_baselines.py:329-374`).
- Honest view: face-down cards become a fixed placeholder (base 2 of Spades), the deck is sorted by visible attributes,
  previews use an independent RNG seeded from (deal, k), and the live game is used only for `clone()`
  (`lookahead_hand_rule.py:13-31, 99-108, 115-127`).
- LH runs on the official wheel's Python `Game` objects (`rust_score.Scorer`, `ViewLive` with `clone()` +
  `replace_state`). The native training env has no Python `Game` object, only the JSON snapshot (section 3).

**Cost.**
- Pilot: 20 non-panel games at W=10, 340.42 s wall and 2,066.6 s user CPU, so about 103 CPU-s per game (campaign
  row 396). Arm A with the recorder costs about 3.9 CPU-s per game (row 349).
- Per decision: not in git. The pilot output is timing-only and stays on the Mac
  (`runs/shop07_panels/lh_pilot_20261111T121247Z`). **Estimate only:** arm A plays about 13.8 Ante 5+ PlayHand/Discard
  decisions per game (4,137 in 300 G1 games). Command: `awk -F, 'NR>1 && $3>=5 {h+=$18; dsc+=$20} ...'` on
  `shop_baseline/shop04c_s1+ownshopG1/blinds.csv`; column check: 4,473 rows and `hands_played` sum 9,479, equal to
  the 9,479 rows of hands.csv. That gives roughly 7 CPU-s per routed decision: an illustrative extrapolation (different policy and deals), not a capacity budget. The pilot deals are not the panel, and LH
  changes game length. The `seconds` column of `lh_decisions.csv` is elapsed latency (`time.perf_counter`), not CPU time; budget branch C from whole-job elapsed/user/system time plus routed-label counts and the chosen teacher rollout policy (Sol r1 finding 4)
  (`lookahead_hand_rule.py:47-48`, `:195-209`).
- No `+shopLH` folder has landed in `data/jackdaw_0.2.3/shop_baseline/` at ece861e. LH was launched 14:29:55Z
  (`runs/shop07_panels/lh_20261111T1430Z`, campaign row 415).

**Existing teacher / BC tooling.** The tooling exists, but it was written for the pre-Rust engine and is **not ported**.
- `record_teacher.py` records the student's observation, mask, the teacher's label, rewards, returns and the
  lookahead's `v_play` / `v_discard`. It supports DAgger (`--student`, `--beta`) (`:1-25`). It imports `scripted_shop`
  and `lookahead_shop_panel.ScriptedHandModel` (`:129-130`): the 42404f6 stack.
- `train_bc.py`: cross-entropy on the teacher's label under the recorded mask, critic MSE on recorded returns; policies
  `menu`, `slot`, `shop`; `--gap-weight` (`:1-35`, `:323-344`).
- shop01 cloned shop C with `train_bc.py --policy shop --init <ft01>`: only the shop head trains, the trunk is frozen
  (`train_bc.py:24-35`; `scripts/shop01_lanes.sh:72`). Labels came from `record_shop_labels.py` (`:1-21`).
- The port backlog lists "`train_bc` / teachers / labels / `ScriptedShopWrapper`" as deferred, unported items
  (`rust_port/port_backlog.md:36`, item 3). Whether they import on the py-rust023 venv: UNKNOWN.
- Rust-route building blocks that exist: LH in `play_seed`; a "shadow LH (search run, answer dropped)" test that plays
  arm A exactly (campaign row 383); per-decision `lh_decisions.csv` (net and LH types and targets, no observations).

**Hand head and shop head.** `ShopHeadPolicy(SlotHeadPolicy)`. Outside shop and pack phases the logits are
SlotHeadPolicy's bit for bit; inside them the shop head replaces the first 32 (`shop_head.py:3-7, 128-141`). Both read
the shared trunk latent, and the critic is shared. `freeze_trunk` trains only the shop head and the critic
(`train_ppo_baseline.py:357-371`). No switch freezes the shop head while the hand side trains. A hand-only teacher loss
moves the trunk and so the shop head's context.

**What a teacher dataset or loss would need.**
- A Rust-route recorder: the network acts (or LH with probability beta), LH labels every routed decision, and the dump
  saves obs + mask + label + LH option values on non-panel deals. Not built.
- A BC step from the shop04c finals restricted to hand decisions, keeping the shop head (train_bc has no such mode),
  then the owner-allowed +1M PPO continuation. Alternatively, a teacher term in the PPO loss (not a reward term). No
  such loss exists in the trainer.
- Prior results with this route (pre-Rust engine): teacher01, slot01 and gapw01 clones of lookahead + C were all below
  run07 + C, with held-out hand agreement 0.40-0.54 and 29% of labels ties (README rows teacher01, slot01, gapw01).

## 5. Evaluation with AO on for new models

- `rust_shop_panel.py --agents` accepts only names that have a greedy row in `reevaluate.ROWS` (`rust_shop_panel.py:85-91`,
  `reevaluate.py:36`). New models need a ROWS entry (model path + `make_env` flags) like the shop05 rows
  (`reevaluate.py:131-141`).
- `--arms AO` works on any such agent. Identity includes `jor.config()` (`rust_shop_panel.py:139-141`). `--record`
  writes `<agent>+shopAO` rows and folders with `ao_firings.csv` (`:306-371`; AO rows are written like every non-A arm, `:330-371`). The arm-A check applies only to arm A
  results (`:372-380`), so AO-only recording needs no plain row. Recording arm A needs `reevaluate.py` plain rows first.
- No arm combines AO with LH or with any other rule. `ARMS` keys are single (`rust_scripted_shop.py:46-69`). The
  controller reads `ao` and `lh` independently, so a combined arm is a small addition plus tests and an identity entry.
- The primary tool `logs/shop01c_primary.py` names the base as `{base}_s{k}` with no suffix (`:46`), so it cannot pair
  `X_sK+shopAO` against `shop04c_sK+shopAO` as written. It needs a base-suffix option.
- Recorder cost: about +6% CPU (row 349); storage: shop07 added 114 MB raw, about 5 MB packed in git (round 9 facts table, `owner_questions.md`).
- Panel wall time per 3-copy arm (900 games, W=10, recorder on): G0 about 7.3 min (12:19:36 to 12:26:56Z, gate
  included), AO about 7.6 min (12:27:38 to 12:35:14Z, validity and exposure included), AF 436 s (rows 398-402, 358).
  LH: 2.6-4.3 h (round 9 facts).

## 6. Constraints from the owner's ideas and earlier entries

- No reward terms. Knowledge enters as baselines, teachers, features or search (`design_ideas.md:3-4, 99, 115`;
  AGENTS.md).
- Blueprint: the owner calls it "one of the most powerful cards in the game". The owner's round 7 note asks to unmask
  joker moves (`design_ideas.md:111-112`). The agent buys Blueprint 4 of 40 and Brainstorm 5 of 27 affordable Ante 4-7
  offers; copy jokers are on 2% of late boards (`shop07_facts.md` section 3).
- In-blind copy switching (owner, round 8 Q3: copy a money-on-discard joker while discarding, the scoring joker while
  playing) needs swaps during `selecting_hand`, outside the shop-only scope. Round 8 Q3 says it was "recorded in
  design_ideas.md", **but it is not there**. Its only record is `shop07_plan.md:181` and `owner_questions.md` round 8 Q3.
- The owner asked for shop reordering, not hand-phase swaps (`reorder_code_facts.md` open item 6). The table also offers
  joker swaps in `selecting_hand`; a shop-only flag must keep those masked.
- Lookahead as teacher: `design_ideas.md:11-17` ("The oracle is the Level-1 reference and teacher; PPO's job is to
  approximate it without rollouts").
- Honesty: Sol code r1 finding 1 (`advisor/rust_port/shop07_code_sol_r1.md:3`) states the network sees "legacy previews of
  hidden card identities and live future rolls" (citing `hand_features.py:33-35,110`, `rust_score.py:47-49,325-327`; not re-checked here). Verified by code inspection (Sol facts r1 finding 9: `hand_features.py:100-114` uses a legacy Scorer; `rust_score.py:46-52,326-329` live-copy future rolls and no face-down removal; LH uses its sanitised view, `lookahead_hand_rule.py:91-100,166-190`): the student network and the LH teacher see different information.

## Costs and risks per branch

| | Branch A: learned reordering | Branch C: hand play from LH |
|---|---|---|
| Build components | (1) swap row description, Python + Rust, parity test; (2) shop-only unmask flag in `RunWrapper`, `wrapper_mask`/`EnvConfig`/py_vec, `make_env`, `reevaluate.ROWS`, panel identity; (3) per-visit swap cap, both routes; (4) shop04c weight migration + gates (i) and (ii); (5) swap action-share logging; (6) Mac module rebuild + E_fixtures/cargo/native suites; (7) about six mask tests, new flag-on tests; (8) primary tool base suffix. Optional: AO-in-training layer (section 3) | (1) Rust-route teacher recorder (LH labels, DAgger beta) on non-panel deals; (2) BC from shop04c finals on hand decisions with the shop head kept (new train_bc mode, or port item 3); (3) +1M PPO continuation (existing lanes); (4) combined AO+LH-trained evaluation via `--arms AO`; (5) primary tool base suffix. No Rust rebuild if BC stays in Python |
| Mac training | about 1 h 5 min for 2 arms x 3 copies x 1M plus gates (section 1), plus any feature slowdown (AM layer: 9%) | label generation dominates: about 103 CPU-s per LH game. At teacher01's size (29,198 decisions) and the estimate of about 7 CPU-s per decision: about 57 CPU-h. The pilot got 2,066.6 / 340.42 = about 6 busy workers out of 10, so about 6 h (all 10 busy) to 9.5 h (pilot efficiency) of wall time (estimate). BC epochs: not measured on this network. Then about 1 h of PPO |
| Mac evaluation | plain rows (about 5 min per 3 copies, shop05 acceptance) + AO arm about 8 min per 3 copies, per arm | same; plus LH-only diagnostics at 2.6-4.3 h each if repeated |
| Main risks | AO at evaluation forces exits into its S-maximal, minimum-P set, so direct learned-order gains survive only within that set, on no-op boards and outside scope (section 2); the result measures the whole trained recipe, not ordering skill alone. Swap loops up to the 600 cap without a per-visit cap. -0.02 per swap makes swaps cost reward. Duplicate exchange entries double swap mass. Swap rows past row 32 unmeasured. Order pays off only in the next blind (sparse signal). Copy jokers rarely bought. Migration identity under the old mask | Earlier lookahead clones (teacher01, slot01, gapw01) were worse than PPO + C. 29% tied labels. Slot head off at hand size > 8. Hand BC moves the shared trunk and so the shop head. LH's view differs from the network's inputs. LH's measured gain is without AO (no LH+AO arm), so it may not add to AO's. An online teacher inside native training is not feasible at about 570 steps/s (LH needs wheel `Game` objects) |

## Open unknowns

1. **Blocking: which control the shop08 arms are compared to.** Round 9 Q4's rule names the recorded
   `shop04c_sK+shopAO` rows. Q3 option A describes "+1M training vs a plain +1M continuation, both evaluated with AO on".
   These are different controls: the first confounds the change with 1M more steps. Settle with the owner or the plan
   (a plain continuation costs one more 3-copy training arm, about 30 min in parallel lanes).
2. **Blocking for A: does AO fire after the agent's own swaps in the treatment arm?** If yes, direct learned order
   survives only as described in section 2 (scope paragraph). If no, the treatment arm drops a measured +0.311 aid. Settle in the
   plan before any build.
3. Whether AO also runs inside training (round 9 Q4 "follows Q3"): open for both branches.
4. Whether `step_one` executes a masked swap on the native route, and whether the native snapshot and the wheel
   `to_dict()` give AO the same target. Settle with two Mac tests.
5. LH cost per panel game: whole-job elapsed/user/system time of `lh_20261111T1430Z` and its routed-label count (`seconds` in `lh_decisions.csv` is latency only).
6. Starting swap probability of the shop04c heads on an all-zero row (needs one forward pass on recorded shop states).
7. Whether any real shop table puts swap rows past row 32 (`shop/table_over_cap/shop` readouts; not summarised).
8. Whether `record_teacher.py` / `train_bc.py` import on the py-rust023 venv.
9. Effort of each branch in build hours: not measured.
10. How much score sits in what the surrogate S does not model (S ties, per-card and held-in-hand stages, chips): the
    room a learned shop order has under AO. Not measured.
11. Whether `~/jru/shop05_work/module/venv` (module c3ba9118) still exists on the Mac: not checked (Linux box only).

## Additions from Sol facts r1 (`advisor/rust_port/shop08_facts_sol_r1.md`)

Finding 1 (blocking) is applied in section 2 ("Scope of that statement") and the risks table. Findings 4, 7 and 9 are
applied in place. The rest are requirements the plan must meet:

- **Swap rows (finding 2).** Every represented swap row is the same all-zero row, but only table rows 0-31 reach the shop
  head; actions at index 32 or more get NEG (`shop_head.py:115-141`). The plan specifies how tables longer than 32 rows
  are treated and checks that the needed swaps stay usable. The sixth joker is absent from `obs['joker']`, not from the
  whole observation: shop rows can describe its SellJoker action (`rust_shop_view.py:332-349`).
- **AO inside training (finding 3).** Section 3 describes the existing APIs, not a tested AO-training layer. Such a layer
  must handle a swap truncating the game, the terminal observation and reset, reward aggregation and a missing NextRound
  at the cap. The two Mac parity tests stay.
- **Hand-BC warm start (finding 5).** `train_bc.py` allows `--init` only for `--policy shop` (`:333-350`); its hand path
  builds a fresh model (`:369`). Branch C needs a tested hand-BC warm start that keeps shop04c's policy class,
  observation schema, other weights and PPO continuation metadata. It also needs these choices fixed: teacher rollout
  policy and beta, data size, non-panel seed ranges, game-level train/validation/test splits, tie handling, which
  parameters train, loss and critic targets, epoch selection and the post-BC PPO step counter. Freezing the shop-head
  tensors alone does not keep shop decisions when the shared trunk changes (`shop_head.py:123-125`).
- **Evaluation tooling (finding 6).** `logs/shop01c_primary.py` needs independent arm and base suffixes, with tests for
  300-deal coverage, duplicates and all three copies. A combined LH+AO arm would also need stream-recording changes
  (`rust_shop_panel.py:106-111,334-339`). Plain-row panels are optional for AO-only recording.
- **Launcher (finding 7).** `shop05_mac_lanes.sh` accepts only shop05c/shop05m (`:28`) and hard-codes names, logs, start
  models and checks; it defaults to the official-wheel interpreter (`:30-39`), so training needs an explicit PY for a
  validated native-module venv. +1M ends at START+1,000,960 with these rollouts (shop05 preregistration `:189-196`).
- **Migration and seed streams (finding 8).** `shop_head.py:166-183` is a SlotHead-to-ShopHead precedent, not a widening
  of an existing shop_row tensor: the plan maps old columns, keeps all old parameters, initialises new columns on
  purpose, defines optimizer-state handling and load compatibility. Old-mask equality and new-mask exposure gates stay.
  Continuation does not restore env episode counters: fresh envs with the same TRAIN prefixes revisit earlier training
  deals (`train_ppo_baseline.py:480-483,515-524`; `env.rs:148-156,196-208`). The plan keeps the existing convention or
  sets a new stream namespace for every arm alike; teacher and training deals never overlap the panel.

**Open unknowns 1-2: settled for the plan (Sol r1 design recommendations).**
1. Primary control for a training treatment: a plain +1M continuation (3 copies, same starts, budget, hyperparameters,
   module and panel), evaluated with AO on (round 9 Q3). The recorded `shop04c_sK+shopAO` rows stay as a secondary,
   frozen baseline: "better than today's system" (round 9 Q4). The frozen-only difference is never called the treatment
   effect.
2. AO keeps firing after the branch-A agent's own swaps, at the same exits, in treatment and control (round 9 Q4).
   Bypassing it would be a new treatment needing the owner. Branch A is learned decisions on top of AO; agent swaps and
   AO swaps are logged separately. AO inside training is a separate factor: it is chosen and pre-registered explicitly,
   or left out.

## Addendum, 12 Nov 2026: the LH result
- LH minus A (descriptive, frozen readout): +0.346 +/- 0.113 (CI +0.233 to +0.458); copies +0.353 / +0.380 / +0.303;
  better/worse deals 76/29, 76/20, 66/26; wins LH 9, A 8, AO 10 (`rust_port/shop07/results/lh_readout.txt`).
- LH minus AO (not pre-registered, paired by deal): +0.034 +/- 0.153 (CI -0.119 to +0.188): neither better nor shown
  equal (`lh_minus_ao_descriptive.txt`; Sol `shop07_results_lh_sol_r1.md` finding 6).
- LH was measured without AO (no LH+AO arm), so a plan must not assume the two gains add.
- Cost, measured: about 5 s per routed decision (build thread readout); 8,512 of 14,055 hand decisions changed; the
  900 games took about 2.2 h at W=10 (paused once). This replaces the 7 CPU-s estimate in section 4 for planning C.
- Disclosures: owner override of the timing gate; pause at 336/900 and per-game resume (the 336 games before the pause
  were not replayed to verify). Validity PASS (Antes 1-4 identical to G0 on every deal; 0 dead ends, masked, truncated).
- Branch under the recorded rule (`owner_questions.md` line 351): lower end +0.233 is not above +0.311, so "otherwise A".
  The owner confirms that clause (round 9 follow-up 3a).
