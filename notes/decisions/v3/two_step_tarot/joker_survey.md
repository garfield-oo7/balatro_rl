# Arm J and no-AO tooling survey (16 Dec 2026, read-only)

## Arm J and no-AO baseline survey (read-only; two probes, under 2 s, one core)

**1. Main mismatch: engine and table disagree on where joker swaps exist**
- The engine allows SwapJokersLeft/Right in every decision state: BlindSelect, SelectingHand, RoundEval, Shop and all five pack states (`jackdaw-core/src/legal.rs:59,77,84,189,118`). `step` refuses them only outside a decision phase or when a joker is pinned (`action.rs:395-419`). jackdaw-env's mask also marks them legal in all five phases (`jackdaw-env/src/mask.rs:169,186,197,219,238`).
- Our action table follows a different phase list. It lists types 15-16 only in `selecting_hand` and `shop`, and it ignores the type mask for idle types (`native/.../table.rs:162,174-187`; Python twin `compat_env.py:175-177`).
- The probe confirmed the engine side: 4 swaps were legal in blind_select, selecting_hand, round_eval, shop and pack_opening with 3 jokers.
- So for J to act "in every phase", the table needs edits on both routes.

**Joker order effects (engine)**
- **Order persists.** The probe set an order at blind select, and it was unchanged through round_eval, shop, the next blind_select and hand play.
- **Only two things re-sort jokers:** Amber Acorn, which shuffles 3 times (`blind.rs:135-141`, `event.rs:269-288`), and `align`, which only moves pinned jokers to the front (`area.rs:1006-1029`). Pinned jokers come from challenges, so this does not apply at White Stake.
- **Blueprint** copies the joker to its right and **Brainstorm** copies the leftmost (`joker/mod.rs:299-310`). Probe: Blueprint left of Joker scored 117 chips; Joker left of Blueprint scored 65.
- **Scoring runs left to right in joker order:** joker_main with edition +/x (+Mult before xMult matters), then other_joker effects such as Baseball Card (`scoring.rs:517-570`). Per-card retriggers and individual effects also follow joker order (`scoring.rs:328-357`).
- **Ceremonial Dagger** destroys the joker to its right (`joker/batch_d.rs:99-104`).

**2. Masking, AO1 and observation in our code**
- **Masking.** Both routes mask every idle type (15-20): native `wrapper_mask` (`table.rs:303-310`, `is_idle` at `:70`) and Python `RunWrapper.action_masks` (`balatro_wrappers.py:78,346-351`). shop08's `swap_mask` is refused under obs v3 (`native.rs:147-148`), so nothing from it carries over.
- **AO1 in training.** `JokerOrderLayer._exit` (`joker_order_layer.py:178-211`) runs at a sampled shop NextRound in Antes 1-8. It finds the type-15 table entry and plays it with `step_one_scripted`. That entry is in the base (prefix) mask, not the agent mask. `step_one_scripted` raises `max_steps` by one (`native.rs:319-350`). The layer then re-resolves NextRound.
- **AO1 at evaluation.** `joker_order_rule.play_moves` (`:439-463`) does the same on the Python route.
- **Observation.** Joker rows come in area order, `row[9] = i/20`; a face-down joker shows only its position (`jackdaw-env/observation.rs:927-962`). v3 keeps 8 rows (`v3_shapes.py:12`). The critic only sums joker key embeddings, so it does not see order (`v3_policy.py:21,135`).
- **Network.** In shop and pack phases, every index without a `shop_refs` row gets NEG (`v3_policy.py:216`). Elsewhere a swap would be scored only by the index-wise `action_net`. So J needs its own move head.

**3. Edits needed to evaluate and finalize a no-AO arm**
- **Training.** Drop `--joker-layer ao1` from the A2 launch (`notes/decisions/v3/ablation_a2/env.sh:38`). No v3 check requires the flag (`train_ppo_baseline.py:746-750`).
- **`rust_scripted_shop.py`.** Add an arm `V3 = dict(scripted=False, money=False)` (`:167`) and put it in `V3_ARMS` (`:174`). That keeps the `mech` stream, the sell-rule refusal and `MechanicsWrapper` (`rust_shop_panel.py:208,412,542`).
- **`v3_eval.py`.**
  - `ARM = "V3AO1"` is hard-coded (`:57`; also used at `:266,305,309,432,474`, and the ao1 sums at `:424-425`).
  - `ENV_ARGS` (`:187-188`) ignores `joker_layer`, so a no-AO copy would silently be evaluated with AO1.
  - Fix: pick the arm from the manifest, or refuse a mismatch.
- **`ao_check.py` and `finalize_panel.py`.** `run_job` always returns `ao_log: []` (`rust_shop_panel.py:607`, kept by the merge at `:638`). A no-AO arm therefore fails with "zero AO firing rows" (`ao_check.py:78-79`), and finalize refuses it (`finalize_panel.py:148`). Fix: add a no-AO exempt set, or invert the rule for new arms.
- **Tests that break.**
  - `test_ao_rule.py:72,77`, and `:87`, because the `*_ARMS` scan at `:52` catches `V3_ARMS`.
  - `test_v3_ao1.py:287-288`.
  - `test_shop26c_eval.py:193`: `ShopController("V3").ao_antes` defaults to `jor.ANTES`, not `ANTES_AO1`.
  - `test_v3_eval.py:35,86,384-391` and `test_v3_integration.py:74` pin `V3AO1`.
- **No change needed.** The `ao_firings` export is already guarded by the `ao` flag (`rust_shop_panel.py:775`).
- **Rule text.** `AGENTS.md:152-162` says these three tools still enforce the old rule.
- **Historical uses of `V3AO1`** in `notes/decisions/v3/ablation_a/{eval_queue,curves}_v3a.sh` and `v31/deep_dive/behaviour/behaviour.py` need no change.

**4. shop08r (the earlier joker-swap test)**
- **Setting.** Continuation of shop04c on obs v1. SwapJokersLeft only, in the shop only, with table index below 32. Cap of 10 swaps per visit. A SWAP column on the row, and a learned swap offset starting near 2% (amendment AM1) (`shop08_plan.md:76-95`; `README.md:73`).
- **Result.** shop08r minus shop08c, both with AO on: -0.040 ± 0.305 (CI -0.345 to +0.265), "NO MEASURED READING". The three copies disagree in sign (`rust_port/shop08/results/eval/verdict.txt`). With AO off: -0.029.
- **Undos.** Agent swaps 1143 / 495 / 178; undos were 41 / 33 / 34% of swaps (`RESULTS.md:50-51`). Every undo was inside a visit that hit the cap: about 2-3 real moves, then the same pair swapped back and forth until the cap (`shop09_facts.md:28-40`).
- **Owner decision.** Learned reordering was parked; an undo mask was named as a later candidate (`research/training_review_2026-11-19/joker_ordering.md:162`).
