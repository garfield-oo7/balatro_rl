# BLOCKERS FOUND 2

Astra review of `c9893ee78..1497a5d02` under `scripts/`, `native/` and `tests/`. The two later commits through
`1a7511e2` changed only the build status. Hold training for B1. B2 concerns model admission to evaluation.

## B1. The Serpent leaves the slot head scoring the wrong cards

`scripts/v3_policy.py:208` calls the inherited slot head. Its gate in `scripts/slot_head.py:64-68` sees the
configured hand size and a count capped at eight (`native/crates/balatro_native/src/env.rs:92`,
`scripts/compat_env.py:286`). Both can still be eight when ten cards are in hand. The per-action draw of up to
218 combinations has already happened by the time v3 protects the play/discard prefix
(`native/crates/balatro_native/src/table.rs:117,206-209,239-245`, `scripts/compat_env.py:332`).

I ran the following fixture through both routes using `tests/test_v3_public.py` and `tests/shop09_support.py`.

```python
nat = test_v3_public._nat()
for route in (nat, nat.py):
    obs = run_prefix(route, Fixture("serpent", 1097000, [
        ("boss", "bl_serpent"), ("step", SELECT), ("step", DISCARD, test_v3_public._single)]))
    _, sel, on = slot_head.slot_layout({k: torch.from_numpy(v[None]) for k, v in obs.items()})
    bad = [i for i, e in enumerate(route.table()) if e[0] <= 1
           and e[2] != sel[0, i].nonzero().flatten().tolist()]
```

Discarding one card draws three. Both routes returned `on=True` and 434 mismatches among 436 play/discard slots.
With zero-based indices, slot 2 plays card 5 while the head scores card 2. Slot 4 plays card 8 while the head
scores card 4. Route equality alone passes. A learned slot term will feed the wrong card features into the
action scores and gradients. This breaks the explicit fallback in `build_plan.md:252`.

**Smallest fix.** Emit a v3-only public flag for actual hand length above eight before padding on both routes.
Use it to zero the slot term on those rows, leaving the base logits and menu intact. Assert the head is off
after this discard on both routes and that whenever it is on, each active selection matches the table.
This needs no wider hand representation or change to v1/v2.

## B2. V3AO1 accepts policies that override a greedy choice with a scripted sale

`scripts/v3_eval.py:166-209` accepts native v2 copies and checks environment flags. At
`scripts/rust_shop_panel.py:520` the worker loads the zip without checking the policy's sell rule.
`scripts/rust_scripted_shop.py:1992-1993,2084,2455` calls deterministic prediction and counts changes after
the fact. `scripts/shop_head.py:173-193` can replace the network's choice inside that call. This violates A7
even when the controller flags are correct. Fresh `V3Policy` copies reject sell rules at construction
(`scripts/v3_policy.py:173-174`), so this affects imported policies.

I tested the policy directly in memory with a v2 observation space, a fresh `ShopHeadPolicy(sell_rule="ln3")`,
shop phase, five jokers and two legal slots. Only slot 1 was a SellJoker. The network's tied logits gave greedy
slot 0, deterministic prediction returned slot 1, and `sell_rule_changed` rose to 1. A7's untrained-network test
uses a policy with no rule, so it cannot catch this case.

**Smallest fix.** Immediately after loading, refuse any `arm in rss.V3_ARMS` with
`getattr(model.policy, "sell_rule", None) is not None` before processing games or reusing rows. Test refusal
for both `mass` and `ln3` and acceptance of an ordinary copy. Keep historical arms unchanged.

## Earlier six launch checks

1. **Training path covered.** `test_a1_fresh_v3_trains_saves_and_reloads`,
   `test_gradients_reach_the_actor_head_the_critic_and_both_embeddings`, `test_effective_mismatch_stops`,
   `test_trainer_reads_back_reward_cap_and_max_steps` and `test_tiny_v3_run_records_the_v3_recipe`.
2. **Actions partially covered.** `test_reroll_boss`, `test_buy_and_use_ref_and_execution`, `test_target_refs`,
   `test_death_left_converted_into_right`, `test_in_hand_use_consumable_executes`, `test_p0_pack_extremes_fit`,
   `test_subsample_keeps_play_and_discard` and `test_native_v3_env_rows_and_logits_match_the_dense_reference`.
   The prefix check misses B1. The planned 500-deal completeness check remains separate.
3. **Public information and route parity covered, A7 partial.** `test_n1_determinization`,
   `test_v3_natural_lockstep`, `test_v3_lockstep_with_s3_flags` and `test_ao1_swaps_are_free_at_a_forced_exit`.
   The builder records official-wheel A9 in `build_status.md:22`. `test_a7_training_route_replaces_only_nextround`
   and `test_a7_evaluation_route_with_ao1_swaps` use v2 settings (`tests/test_v3_ao1.py:44`). B2 lacks a refusal test.
4. **Restart covered for the tested settings.** `test_n4_stop_and_resume_equals_straight`,
   `test_replay_restores_a_game_with_scripted_swaps`, `test_resume_with_a_changed_fixed_flag_is_refused_before_any_write`
   and `test_schedules_follow_num_timesteps`. N4 varies observation version and action count but omits v3 reward
   and the visit cap (`tests/test_v3_trainer.py:34-39,59-70`). The full recipe integration test runs straight through.
5. **Rewards and caps covered.** `test_skip_skip_lose_pays_nothing_then_minus_one`, `test_skip_then_beat_big_pays_two`,
   `test_plain_ante_and_boss_pays_its_pre_step_slot`, `test_hieroglyph_replay_pays_zero_until_the_old_maximum`,
   `test_win_pays_twenty_five`, `test_truncation_pays_zero_and_is_not_a_loss`, `test_cap_across_a_pack_opening_and_return`,
   `test_ao1_swaps_are_free_at_a_forced_exit`, `test_v3_game_cap_is_the_constructor_max_steps` and
   `test_v3_lockstep_legacy_reward_with_cap`. I also checked Petroglyph in memory on both routes. Redemption
   paid zero and the next four clears paid 0, 0, 0, 1. I found no dedicated Petroglyph regression.
6. **Audit partially covered, Mac fit unmeasured here.** `test_copy_spec_refusals`, `test_tiny_run_output_is_a_standard_panel_output`,
   `test_readout_forced_exits_absent_and_unpaired_refused` and `test_v3_eval_plays_the_v3_model_on_the_python_route`.
   Keep the separate panel and AO checks. These tests cannot establish three-copy peak memory or throughput (A6).

## Non-blockers

- `scripts/v3_eval.py:301,320` reports 0/0 AO1 firings/changes on a merged fixture where `ao_check` finds 1/1. `rust_shop_panel.py:579` moves the log to the job. Sum row fields `ao_firings` and `ao_changing_firings` instead. Raw logs and wins survive.
- `notes/decisions/v3/s1/completeness.py:62-68,145-146` can falsely reject BuyAndUse. I verified The Hermit takes $20 to $34 after a $3 charge. Check the charge separately from the effect.
- `scripts/v3_eval.py:270,326-330` collapses duplicate game seeds and can accept the same missing deal across copies. Check each copy against the requested range before using a standalone summary.
- `scripts/train_ppo_baseline.py:201-204` uses cumulative steps after restart. Use windowed throughput or step differences for the Mac speed gate.

## Verification scope

162 targeted unit tests passed on two cores at reduced priority, covering public observations, actions, rewards,
parity, packed versus dense scoring, readout arithmetic, argument parsing, schedules and settings checks.
The coverage list also names tests inspected in source. I ran no training, panel evaluation or Mac job.
