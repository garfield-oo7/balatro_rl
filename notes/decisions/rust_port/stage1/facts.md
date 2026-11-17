# Stage 1 (env layer): facts with evidence

9 Nov 2026, Opus 5.5 helper (brief `helper_brief_facts.md`). Read-only fact gathering; no code changed. Probes: four
one-line API probes in `py-rust023` and `py-42404f6` (`taskset -c 5`, game seeds `700001` and named `S1F_*`; no panel or
pilot seed). Citations: `plan` = `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` (frozen v4); `bw` =
`scripts/balatro_wrappers.py`; `ev` = `scripts/evaluate.py`; `ss` = `scripts/sim_smoke.py`; `up:` = upstream
`v0.2.3` (`git -C ~/personal_projects/jackdaw-balatro show v0.2.3:<path>`); `py:` = 42404f6 as installed in
`~/.cache/jdvenvs/py-42404f6/lib/python3.13/site-packages/jackdaw/`; `vi` = `stage0/vi/` (Stage 0 prototype). Every
Stage 0 number below is a prototype, not a passed gate (`stage0.md:6`).

## 1. What Stage 1 must deliver

Stage row: plan:158. Design and gates: plan section 4 (plan:338-383). Inventory row: plan:100 (`balatro_wrappers.py`,
gate A + T) and plan:107 (`evaluate.py`, `sim_smoke.py`, gate "suite, T"). Report: `notes/decisions/rust_port/stage1.md`,
reviewed by Sol and Opus into `notes/decisions/advisor/rust_port/stage1_<reviewer>.md`, at most three rounds (plan:144-147).
Budget: 1-2 cores, about one week (plan:158).

Modules to build (plan:346-366):
- `PyAdapter`: composition around `DirectAdapter`, so upstream takes the Python-table path. Prototype `vi/compat_env.py:127-152`.
- `CompatGymEnv(adapter_factory=PyAdapter, max_free_moves=None, on_refusal="raise")`, a subclass of upstream
  `BalatroGymnasiumEnv` with a full copy of `_enumerate_actions` (up: `jackdaw/env/gymnasium_wrapper.py:512-571`) and edits
  (a) skip types 21/22, (b) idle types 15-20 under 42404f6's legality, (c) Aura expanded in place, (d) 42404f6's numpy
  subsampler, plus **(e)** no SellJoker/SellConsumable at round eval (accepted by both reviewers, `stage0.md:218-222`).
  The copy takes `_card_actions`, `_cached_card_actions`, `_card_combos`, `_subsample`, `CARD_COMBO_BUDGET` with it
  (plan:357-359). Prototype: `vi/compat_env.py:61-268` (edits (a)-(d); (e) exists only as the probe switch
  `VI_ROUND_EVAL_NO_SELL`, `:55, 226-227`).
- Seams pointed at the copy: `set_combo_budget`, `install_full_card_table`, `set_action_space` (rebinds `_jw.MAX_ACTIONS`
  **and** `_jw._MASK_TABLE`) (plan:359-366).
- `RunWrapper` with one per-step `StateCache`: phase, ante, dollars, `won`/`done` from `game_state()`, the `hand` view read
  once and only in hand play, `forced_card` from the `ActionMask`; invalidated on every reset and every step, scripted ones
  included (plan:364-366).
- `game_state().won`, never the raw flag (plan:100; `stage0/viii/won_result.txt`).
- Versioned run paths (plan:158; section 8, plan:445-455).
- `evaluate.py`, `sim_smoke.py` on the new env (plan:107).
- Speed table of the plain env only (plan:383).

## 2. Every test the stage row names, mapped to the code it touches

Gate list: plan:158 and plan:368-383. "Existing test" = the 42404f6 test that covers the behaviour today.

| # | Test (plan wording) | Code it touches | Existing test / prototype evidence |
|---|---|---|---|
| M1 | idle never legal | `RunWrapper.action_masks` bw:206-216 (`IDLE_ACTION_TYPES` bw:60); copy edit (b) | `test_wrapper_terminals.py:43, 66` (indirect); none direct |
| M2 | Bell keeps the 99 of 218 with the forced card | `RunWrapper.forced_card_index` bw:197-204 (reads `raw_state["hand"][i].ability["forced_selection"]`, must become `ActionMask.forced_card`); `action_masks` bw:217-221; `install_full_card_table` bw:111-121 (must patch the copy) | `test_forced_card.py:10-51` (mutates `raw_state` hand at :16, :38); vi: Bell on 8/10/12-card hands, `forced_card` and `card_mask` equal on 258 states |
| M3 | no all-false mask | fallback bw:215-216 | `test_run_wrapper_dead_end.py:11-25` (empties the table, asserts the all-false mask and the dead-end path) |
| M4 | 21/22 never legal | copy edit (a) | vi: types 21/22 set in 17 raw Rust shop masks, removed by (a) |
| M5 | invalid masks never fall back to a suppressed action | fallback bw:215-216 restores the whole base mask (idle included) | none; meaning open (Q-R2) |
| T1 | tables entry for entry vs 42404f6 on transferred states and tapes | `CompatGymEnv._enumerate_actions`, `_card_actions`, `_subsample`, reset seeding | vi: 8,404/8,832 builds equal; 404 Aura; 24 round-eval sells (G203) |
| T2 | at 500 and 640 slots | `set_action_space` bw:127-131 | `test_run10_recipe.py:85-92`; vi exercised 640 |
| T3 | budgets 200 and 218 | `set_combo_budget` bw:68-70 | `test_full_combo_table.py:19-35`; `test_fast_enumeration.py:39-47` |
| T4 | oversized hands (above 8 cards, 381 combos at 9) and tables past `MAX_ACTIONS` | copy `_card_actions` (cache branch at `_CACHE_MAX_COMBOS` 1024) and whole-table `_subsample` | vi: hands 9-12 (12 cards = 1,585 combos), 4 x 218 entries past 640 |
| T5 | forced selection | copy's `_card_actions` without `required`; legal-card set equal to 42404f6's (plan:361) | vi (above) |
| T6 | states with an Aura differ only by the expansion | copy edit (c) | vi: 404 builds, all equal with (c) off; 57 exact shifts, 347 over the slot limit (different `rng.choice` argument) |
| T7 | round-eval table equals 42404f6 (condition on edit (e)) | copy edit (e) | `stage0.md:221-222`; vi with sells off: 171/172 native runs equal to game over |
| T8 | `consumable_target_info` equals 42404f6's `get_consumable_target_info` for every targeted consumable | copy, `game._g.consumable_target_info(area, e_idx)` | vi: 1,347/1,347 |
| T9 | `NotPortedError` truncations count 0 in every parity run (plan:376-377) | `CompatGymEnv.step` must surface `info["not_ported"]` (see section 3, fact F7) | none |
| R1 | `r_blind`, `r_ante` | `RunWrapper.step` bw:271-276 (phase transition, ante increase) | `test_wrapper_terminals.py:31-43` |
| R2 | `r_win` at the Ante 8 boss | bw:280-286 (reads `raw_state["won"]`) | `test_win_terminates.py:10-21` (sets `raw_state["won"] = True`) |
| R3 | **loss at the Ante 8 boss is not a win** | bw:280-283 must read `game_state().won` | `stage0/viii/won_result.txt` (Rust only) |
| R4 | `r_loss`, `r_truncation` | bw:284-289 | `test_wrapper_terminals.py:31-43` |
| R5 | dead end | bw:243-261 (`_dead_end_record` reads `raw_state` keys) | `test_run_wrapper_dead_end.py` |
| R6 | `max_agent_steps` | bw:269-270 | `test_wrapper_terminals.py:46-51` |
| R7 | scripted steps carry no step cost; action counts | bw:262-268, bw:240 | `test_wrapper_terminals.py:54-66` |
| C1 | cap and refusal reachability with a fixed tape | `CompatGymEnv` kwargs; up: `balatro_env.py:209-230` (free-move count, `IllegalActionError` re-raised under `"raise"`) | none; upstream defaults are `max_free_moves=10` (probe: `DEFAULT_MAX_FREE_MOVES` 10) and `on_refusal="truncate"` (up: `gymnasium_wrapper.py:241-242`) |
| K1 | cache invalidation on reset and scripted steps | new `StateCache` in `RunWrapper` | none |
| K2 | at most one `Game.hand` read per step | `StateCache`; `Game.hand` is a JSON view (up: `jackdaw/core/game.py:240-246`), 185 us (plan:343) | none |
| A1 | Aura: capacity, pack use, held use | copy edit (c); execution path up: `balatro_env.py:216-219` -> `rust_env.py:71-74` (`factored_to_engine` gets `card_target`) -> `action.rs:310-313` (plan:131-132) | vi enumerated only, never executed (`vi/report.md`, open item 4) |
| A2 | no editionless card: Aura masked; editioned first card | edit (c) (`c.edition is None` filter, `vi/compat_env.py:259-262`) | vi: Aura with an editioned first card |
| A3 | each target executes and the hand matches vanilla's rule | Rust `UseConsumable(entity, card)` / `PickPackCard(entity, card)`; vanilla `c_aura` config `{}` game.lua:575, `can_use` card.lua about 1512 (plan:128-131) | none |
| A4 | `shop_view` row and head cap with the expansion | `scripts/shop_view.py:75-106` (`describe`, `NCARDS`), `N_ROWS` 32 (:39), over-cap count (:146-147); a Stage 3 module | none (Q-R4) |
| P1 | T of the plain env with a fixed action tape on 30 non-panel seeds | the whole stack; plan section 5 T (plan:390-396) | Stage 0 (vii): greedy, greedy-discard 30/30 to game over, narrow (no jokers, Antes 1-2; Opus ref 8, `stage0.md:255-256`) |
| S1 | speed table of the plain env only | `sim_smoke.py`, a bench harness | entry 37 (`site/lab_notebook.html` id `jackdaw-42404f6`); `notes/decisions/rust_speed_measurement.md` section 4 |

Existing env-layer test files that must be ported (all import jackdaw through `balatro_wrappers`):
`test_fast_enumeration.py` (59 lines), `test_forced_card.py` (51), `test_full_combo_table.py` (64),
`test_run_wrapper_dead_end.py` (33), `test_win_terminates.py` (21), `test_wrapper_terminals.py` (106; its last two tests
need `runs/run07_s1/final.zip`, `shop_in_loop` and `export_tb_curves`: Stage 3 consumers), `test_run10_recipe.py:85-92`
(640 slots; the rest of that file is the discard menu, Stage 2). `test_slot_head.py:62-69` reads `jw._card_combos`'
signature (the 0.2.3 signature has `stop`, so its branch holds).

## 3. Every call into jackdaw in the three scripts, with the 0.2.3 equivalent

### `scripts/balatro_wrappers.py`

| Line | 42404f6 use | 0.2.3 | Fact |
|---|---|---|---|
| 56 | `import jackdaw.env.gymnasium_wrapper as _jw` | same module | |
| 57 | `from jackdaw.env import ActionType, BalatroGymnasiumEnv, DirectAdapter` | all exported (up: `jackdaw/env/__init__.py:17-87`); `ActionType` 0-20 same names, plus `RerollBoss` 21, `BuyAndUse` 22 (up: `action_space.py:66-91`) | |
| 70 | `_jw.CARD_COMBO_BUDGET = ...` | upstream global exists (up: `gymnasium_wrapper.py:62`) but upstream's `_card_actions` would sample with `Xoshiro256`; plan: patch the **copy's** global | F1 |
| 73-74 | `_jw._card_combos`, `_jw.FactoredAction` | exist; `_card_combos(legal, first, stop, required)` same signature as 42404f6 (py: `gymnasium_wrapper.py:88-101`; up: `:107-120`) | |
| 102 | `hasattr(_jw, "_cached_card_actions")` | true (up: `:131-143`), so `install_fast_enumeration` stays a no-op, as on 42404f6 | |
| 108 | `_jw._card_actions` with `required` | exists with `rng: Xoshiro256` (up: `:146-172`); 42404f6's takes `np.random.Generator` (py: `:127-153`) | F1 |
| 121 | `_jw._card_actions = _unfiltered_card_actions` | must patch the copy's global instead (plan:359-361; `vi/compat_env.py:105-112`) | F1 |
| 131 | `_jw.MAX_ACTIONS = n` only | 0.2.3 `action_masks()` returns `_MASK_TABLE[min(n, MAX_ACTIONS)].copy()` (up: `:391-394`); `_MASK_TABLE` is built once at import for 500 (up: `:59-61`). At 640 slots a table above 500 entries raises `IndexError`, a shorter one gives a 500-wide mask that `RunWrapper.action_masks` rejects (bw:208-209). 42404f6 builds the mask from `MAX_ACTIONS` each call (py: `:296-300`) | F2 |
| 140-147 | `BalatroGymnasiumEnv(adapter_factory=DirectAdapter, ...)` | with `DirectAdapter` 0.2.3 takes the Rust fast path (`_core.GymEnv`, up: `:259-276`), not the Python table; the plan uses `CompatGymEnv` + `PyAdapter` | |
| 182 | `self.env._inner._adapter.raw_state` | absent: 0.2.3 `DirectAdapter` has no `raw_state` (up: `game_interface.py:154-200`); the live run is `env._inner._adapter.game` (a `jackdaw.core.Game`; with `PyAdapter`, its `.game` forwards) | F3 |
| 185-186 | `raw_state["round_resets"]["ante"]` | `Game.ante` (up: `core/game.py:207-209`) or `game_state().ante` | |
| 190, 210, 247, 257, 264 | `self.env._action_table` | same attribute on the Python-table path (up: `:314, 356, 377`) | |
| 193-194 | `raw_state["phase"]` | `Game.phase` (`GamePhase` StrEnum, same six values on both, up: `engine/actions.py:52-63`, py: `:47-58`) | |
| 200-203 | `raw_state["hand"][i].ability["forced_selection"]` | `ActionMask.forced_card` (probe: `ActionMask` has `forced_card`); it reaches only `_enumerate_actions(mask, info)`, so `CompatGymEnv` must keep it for the cache | F4 |
| 207, 216 | `self.env.action_masks()` | exists; see F2 | |
| 244 | `self.env._inner` | `BalatroEnvironment` on the Python path (up: `gymnasium_wrapper.py:278-287`) | |
| 248-253 | `_dead_end_record`: `raw_state` `blind_on_deck`, `blind.name`, `dollars`, `hand`, `hand_size`, `jokers`, `consumables`, `shop` | `game_state().blind_on_deck`, `.hand_size`, `.dollars`; `Game.blind.key` (`BlindView` has `key`, no `name`, up: `core/views.py:76-87`); `len(Game.hand)`; `CardView.key` over `Game.jokers`, `Game.consumables`; `len(Game.shop_jokers)`; `inner._seed_prefix`, `_episode_count`, `_step_count` exist (up: `balatro_env.py:131, 135-136`) | F3 |
| 264 | `ActionType(int(...)).name` | same | |
| 280, 283 | `raw_state.get("won")` | **`game_state(game).won`** (up: `game_interface.py:98-100`). Raw `Game.won` and `run.won` are True after an Ante 8 boss **loss** (`stage0/viii/won_result.txt`; upstream docstring G260, up: `game_interface.py:46-49`). 42404f6 sets `won = True` only when the boss falls at `ante >= win_ante` (py: `engine/game.py:2205-2206`) and `False` at a game over (py: `:794`), so 42404f6's raw read was right and Rust's would not be | F5 |
| 265 | `self.env.step(action)` | Python-table path: `_inner.step(factored)`, then `_enumerate_actions` (up: `:360-389`); with `PyAdapter` the step goes `adapter.step(rust_factored_to_engine(action, game))` then `env_view` (up: `balatro_env.py:212-219`) | F6, F7 |

### `scripts/evaluate.py`

No direct jackdaw call. `make_env` (ev:24-37) builds `RunWrapper(make_base_env(...))`, then `HandSummaryWrapper`
(Stage 2) and `ShopActionsWrapper` (Stage 3) behind flags. `run_panel` (ev:40-82) reads `info["run/*"]` and
`info["score/*"]` only. `--model` loads `sb3_contrib.MaskablePPO` (ev:119-120): **`py-rust023` has no `sb3_contrib`,
`torch` or `pytest`** (probe; `py-42404f6` has all three; the Mac's `py-rust023` has the same package set,
`mac_setup.md:14`). Default `--seed-offset 100_000` (ev:99) is the panel: Stage 1 runs must pass a non-panel offset.

### `scripts/sim_smoke.py`

`BalatroGymnasiumEnv(adapter_factory=DirectAdapter)` with upstream defaults (ss:9, 13); reads
`info["balatro/ante_reached"]`, `info["balatro/won"]` (ss:27-28), `observation_space.spaces`, `action_space`. On 0.2.3 this
runs unchanged but measures a different env: the Rust fast path with `max_free_moves=10`, `on_refusal="truncate"` and
upstream's table (types 21/22, Rust idle legality). The info keys exist on both paths (up: `:384-386, 460-462`).

### Facts referenced above

- **F1** The copy owns the generator: upstream's `_card_actions` and `_subsample` take `Xoshiro256` (up: `:95-97, 146-172`;
  `jackdaw/env/sampler.py`). Two Stage 3 consumers patch or call `jw._subsample` with a numpy generator:
  `scripts/failure_analysis.py:140-150` (counts table cuts) and `tests/test_recipe_readouts.py:186-194`. On 0.2.3 the
  seam to patch is the copy's `_subsample`; Stage 1 creates it, Stage 3 points those readers at it.
- **F2** `set_action_space` must rebind `_MASK_TABLE` (prototype `vi/compat_env.py:120-123`). `action_space =
  Discrete(MAX_ACTIONS)` is read at construction (up: `:310`) on both engines, so set it before building the env, as today.
- **F3** `RunWrapper.raw_state` has no 0.2.3 counterpart. Other readers of `raw_state` / `_inner._adapter` outside the
  three scripts: 22 scripts (count by `grep`), e.g. `hand_features.py` (7), `failure_analysis.py` (7), `shop_in_loop.py`
  (5), `shop_view.py` (3), `scripted_shop.py` (3): Stages 2 and 3.
- **F4** Forced card: on 0.2.3 a combo without the forced card is refused by the engine (`IllegalActionError`, Stage 0 (i),
  `stage0.md:138-139`), which `on_refusal="raise"` re-raises (up: `balatro_env.py:226-228`).
- **F5** Win step (probe, `GameBuilder` Ante 8 `bl_final_acorn`, seed `S1F_win`): after the winning play, `game_state()`
  gives phase `round_eval`, ante **9**, `won` True, `done` False, `blind_on_deck` `Boss`. 42404f6's `_round_won` sets
  `won` and calls `_advance_ante` (py: `engine/game.py:2205-2214`), so its ante is 9 too; 42404f6's `blind_on_deck` is
  `Small` (:2215). `blind_on_deck` is read by `_dead_end_record` (bw:248) and by Rust's `observation.rs:675`, so this is
  the same class-D timing as F10 (converter class D), not a separate finding. Neither is a gate yet: Stage 1's reward test confirms on both engines (`r_ante` and `run/ante` at the
  win step). With `end_on_win=True` both base envs terminate at the win (py: `balatro_env.py:144`; up: `:237`), so the
  wrapper's own win termination (bw:280-282) is a no-op on both.
- **F6** Every reset builds a new adapter on both engines (up: `balatro_env.py:164`; py: `:107`), so the live `Game` object
  changes at each reset: the cache must re-read `env._inner._adapter.game` after reset.
- **F7** The 0.2.3 Python-path `step` forwards `refused` into `step_info` but **not `not_ported`** (up: `:383-388`;
  `not_ported` is set by `BalatroEnvironment.step`, up: `balatro_env.py:220-222, 255-256`, and truncates). The plan's "count
  0 `NotPortedError` truncations" needs `CompatGymEnv.step` to surface it.
- **F8** 42404f6's Python path read targets from `info["raw_state"]` with `get_consumable_target_info(card)` (py:
  `:362-379`); 0.2.3's from `info["game"]._g.consumable_target_info(area, e_idx)` (up: `:545-565`). The structure and the
  call sites (once at reset, once per non-terminal step) match (py: `:266, 284`; up: `:356, 377`).
- **F9** Seeding is the same on both: `reset(seed=s)` gives game seed `str(s)` (py: `:256-258`; up: `:345-347`) and table
  generator `default_rng(s)` in the copy (py: `:253-254`); an unseeded reset uses `f"{seed_prefix}_{episode_count}"` (up:
  `balatro_env.py:156`; py: `:100`). The seed prefix does **not** change a seeded game, so `reset(seed=100001)` plays panel
  deal 100001 whatever the prefix.
- **F10** Observation spaces: same keys and shapes on both engines (probe: `global` 235, `hand_card` 8x15, `joker` 5x15,
  `consumable` 2x7, `pack_card` 5x15, `shop_item` 10x9, `entity_counts` 5; `Discrete(500)`). Values are not checked: the
  converter classes report says Rust's `observation.rs:675` reads `blind_on_deck` with class-D timing, "Stage 1 concern"
  (`stage0/conv_classes/report.md:56-57`), and plan section 3's compatibility encoder (plan:327-336) requires every
  differing field to be rebuilt to 42404f6's value or put to the owner.
- **F11** `ACTION_VERSION`: 0.2.3 reports 2 (probe; up: `action_space.py:111`); 42404f6 has none (`grep` 0 hits). Plan
  section 8 manifests record it, so a 42404f6 manifest records "none".

## 4. How the code selects the engine, and where versioned paths live

- **No backend switch.** The port branch is Rust-only: `.balatro` and `main` stay on 42404f6 until Stage 6; the port runs in
  `~/.cache/jdvenvs/py-rust023`; the 42404f6 side of every parity check runs from the frozen checkout
  `~/.t3/worktrees/balatro_rl/pre-rust-port` (tag `pre-rust-port` = 38087c5) in `py-42404f6` (plan:149-154). Stage 4's gate
  is "suite green in `py-rust023`; old suite green in the frozen checkout" (plan:161). So `balatro_wrappers.py` on this
  branch replaces the 42404f6 code; it does not branch on the engine.
- **Version label.** `jackdaw_version()` = `importlib.metadata.version("jackdaw")` (plan:432), a Stage 4 item (plan:161).
  Facts: the 0.2.3 wheel reports `0.2.3`; the 42404f6 install reports `0.1.0` (`jackdaw-0.1.0.dist-info`), so the version
  string alone does not name a Python commit. Today's `reevaluate.jackdaw_commit()` reads `direct_url.json`
  `vcs_info.commit_id` (`scripts/reevaluate.py:124-125`); the 0.2.3 wheel's `direct_url.json` has `archive_info` only
  (`{"url": "file:///.../jackdaw-0.2.3-...whl", "archive_info": {}}`), so it raises `KeyError`. The Stage 0 speed harness
  `notes/decisions/rust_speed_bench/bench_env.py` imports it, so that harness fails on 0.2.3 as written.
- **Versioned paths** (plan:452-455): `runs/jackdaw_0.2.3/<name>/`, `logs/jackdaw_0.2.3/`, `data/jackdaw_0.2.3/teacher/`;
  `manifest.json` per run (wheel URL and hash, engine version, `ACTION_VERSION`, observation layout version, project
  commit, env flags, source checkpoint and its version); refuse to overwrite. Fixtures `tests/fixtures/0.2.3/` (plan:432).
  In code today only `scripts/train_ppo_baseline.py:325` builds a run folder (`Path("runs") / args.run_name`); `evaluate.py`
  and `sim_smoke.py` write nothing; `reevaluate.data_dir()` builds `data/jackdaw_<commit>` (`reevaluate.py:136`).

## 5. Stage 0 obligations that land in Stage 1

| Obligation | Source | What Stage 1 adds |
|---|---|---|
| Edit (e): round-eval table equals 42404f6's entry for entry; G203 recorded as never admitted | `stage0.md:218-222`; Opus `advisor/rust_port/stage0_opus.md:150-160`; Sol `stage0_sol.md:57` | (e) in the copy (types 9 and 10 skipped at `round_eval`, CashOut and UseConsumable kept); the table test T7 |
| Sixth Sense on a debuffed six: lockstep fixture | `stage0.md:169` (Rust `scoring.rs:586-602`; 42404f6 `scoring.py:931-958`, `if sc.debuff: continue`; Lua 1.0.1o `card.lua:2604`); Opus r2 ref 1 (`stage0_opus_r2.md:34-41`) | a state with Sixth Sense, a six debuffed by a suit boss, The Pillar or Verdant Leaf, played alone as the round's first hand, on both engines; expected: Rust destroys it and makes a Spectral, 42404f6 does neither; score equal; admitted as a rule fix only with the source line and the transferred-state reproducer |
| Aura tests (enumerated, never executed in Stage 0) | `vi/report.md` open item 4 | A1-A4 above |
| (vi) coverage gaps: Spectral packs and cards only in edited states; no Buffoon or Celestial pack holding a targeted card; no Ante 8 state; no Negative joker at full slots; no sticker eligibility | `vi/report.md` open item 3; Opus `stage0_opus.md:178`; Sol `stage0_sol.md:69` ("Stage 1's listed Aura execution, cache, refusal/cap, terminal, sticker and pack cases remain Stage 1 requirements") | hand-built or injected states for each, through the table gate; a difference is either equal, an Aura shift, or a rule-fix mask change cited with its source line (plan:370-372 names "Negative jokers at full slots, sticker eligibility" as examples) |
| (vii) is narrow; Stage 1's T on 30 seeds is the real divergence test | `stage0.md:255-256` (Opus ref 8) | P1 on fresh non-panel seeds with jokers and shops |
| G22 (8 Ball rolls only with consumable room), Sixth Sense Glass order: stream-only rule-fix candidates on live play | `stage0.md:168, 170`; `stage0_opus_r2.md:31-33` | T must classify such a divergence with its source line, not absorb it |
| G38 (Standard-pick deck position) | `vi/report.md` (700131 at 218/640); `stage0.md:246-247` needs the Lua `CardArea:emplace` line before admission | the one remaining native-lockstep difference; T classifies it |
| G206 idle legality: handled by edit (b) | `vi/report.md` open item 2 | test M1 and T1 |

## 6. Speed-table requirements

- Plan: "Speed table of the plain env only" (plan:383); "Speed tables from Stages 1-3 beside entry 37's" (plan:441). Speed
  is not a gate (plan:469-473); forecast for the plain env about 3x (plan:473).
- Reference numbers (plan:340-343): fast path 61,000 steps/s random play; Python-table path through a composition adapter
  6,900 steps/s with upstream's defaults; 42404f6 2,269 steps/s. Primitive costs: `clone` 1.6 us, `action_mask` 0.3,
  `observation_buffer` 0.8, `env_view` 1.6, `hand` view 185 us, `to_dict` 1,353 us, `from_dict` about 2,500 us.
- Entry 37's protocol: random play, one core, 20,000 steps, median of 3; plain env 1,800 -> 2,269 steps/s (ca0c061 ->
  42404f6). Harness: `rust_speed_bench/bench_env.py` (kinds `base`, `run07`, `run10`, `rustgym`), output
  `rust_speed_measurement.md` section 4 (plain env 2,269 on 42404f6; Rust 0.2.2 `BalatroGymnasiumEnv` 25,214).
- AGENTS.md: print `scripts/machine.py` before a measurement; vet with the `benchmark-checklist` skill. Linux box: shop03
  holds cores (plan:166); pin with `taskset`.

## 7. Infrastructure Stage 1 can reuse

- Walk tapes: `stage0/walks/tapes/` (43 seeds, 700101-700143); regeneration on the Mac verified 43/43 (`mac_setup.md:22-29`).
- Table exporter and comparer: `vi/export_py.py` (42404f6 side, 2,208 cases in 17 s), `vi/compare_rs.py` (10 s),
  `vi/native_py.py` / `vi/native_rs.py` (172 lockstep runs, 96 s + 12 s), one core (`vi/report.md`, commands).
- Converter prototype: `stage0/convert.py` (`py_state_to_snapshot`), with the field audit `stage0/field_audit.md` and the
  converter classes `stage0/conv_classes/report.md`; strict import and re-export stable on 720 walk steps
  (`stage0.md:18`); the Stage 2 converter is the deliverable (plan:159).
- Mac: `ssh mac`, both venvs and the frozen scripts in `~/jru/`, `~/.cache/jdvenvs` symlinked; code moves by rsync only,
  the port branch is not pushed; the Mac runs port diagnostics and parity batches only, no training (`mac_setup.md`).
