# S5: V3Policy on reference-stored shop rows (12 Dec 2026)

Goal: the policy side of the owner's decision D-caps (build plan 2.2, 2.6). The network rebuilds each populated
action's row from `shop_base`, `shop_cards` and `shop_refs`, scores only those rows in the actor's shop head and pools
only them in the critic. It never runs a row layer over all 2,304 slots.

## What changed

- `scripts/v3_policy.py`: the layout is read from the observation space. If `shop_refs` is present, the policy uses
  the reference layout; if `shop_actions` is present, it uses the dense layout. `shop_rows(obs)` returns the packed
  populated (decision, action, row) triples of shop and pack_opening decisions. Each 108-wide row is rebuilt as
  `[base with NCARDS = n/5, card t1, t2, t3]`, with zeros for an absent target.
  - The actor scores those triples with the head's layers (`score_rows`) and writes the logits back with
    `index_put`. Every other index in those phases gets NEG.
  - The critic pools the same triples: the sum with `index_add`, the max with `scatter_reduce` amax into zeros
    (`include_self=False`, so a decision with no rows pools to 0).
  - `V3ActorExtractor` and the critic leave the four shop-row keys out of their flattened inputs.
    `extract_features` preprocesses the observation once and passes it to both extractors.
  - `sell_rule` is refused.
- `scripts/shop_head.py`: pure-refactor hooks: `_shop_row_shape`, `shop_context` and `score_rows`. ShopHeadPolicy
  stays byte-identical on v2 observations. The test builds the 69fc2b143 module beside the new one and compares
  parameters and logits with `th.equal`, for 62 and 63 columns.
- The dense layout (obs v2, and S0's v3 placeholder) keeps ShopHeadPolicy's dense actor scoring. Its critic now uses
  the same packed pooling (same values; the summation order differs).

## Micro-benchmark (Linux, an indication only)

`bench_policy.py`, 2 torch threads, one process per variant. The batch is synthetic: 70% hand play (8 cards, hands and
discards left, so the slot head is on: 1,451 of 2,048), 28% shop or pack with 5-60 refs, and 2% packs with 300-600
refs. Each figure is the median of 5 `evaluate_actions` forward + backward passes. The box carried a load average of
4-5 from other jobs, so the times vary by about 30% between runs. Raw lines are in `bench_linux.jsonl`. The dense
baseline rebuilds and scores all 2,304 rows. It does not fit in memory at B = 2,048 (about 8 GB or more), so the dense
comparison is at B = 512.

| Variant | B | Total ms | Critic extractor ms | Actor trunk ms | Slot head ms | Peak RSS MiB |
|---|---:|---:|---:|---:|---:|---:|
| dense | 512 | 8,275 | 3,916 | 80 | 491 | 3,755 |
| packed | 512 | 756 | 20 | 107 | 493 | 899 |
| packed | 2,048 | 3,304 | 98 | 459 | 2,313 | 2,468 |

At B = 2,048, 33,412 rows are populated. The shop head and the menu bias take about 236 ms
(`ms_menu_slot_shop_heads` minus the slot head). For comparison, Neon measured the pre-S5 dense V3Policy on this box
at 2.82 s per minibatch with 32 rows and 640 actions (`advisor/v3_caps_review_neon.md`). Most of that floor was already
there before S5.

What now limits an update (measured on this box):
- **The slot head (S4a, unchanged from shop13c) is 70% of a minibatch.** It builds 436 slot features over 8 x 15 card
  rows for every hand-play decision, which is 2,313 ms of 3,304.
- **The actor trunk is 14%.** Its input is 12,438 wide, and 11,520 of those columns are the five 2,304-long menus
  (plan 2.6 keeps them). The trunk includes the 2,304-wide `action_net`.
- `preprocess_obs` copies nothing for float32 keys (`.float()` returns the same tensor, which the test checks), so
  preprocessing once saves only the second pass over the dict.

At 8,192 steps per update with n_epochs 5 (20 minibatches), the Linux figure gives about 66 s of training per update.
The 450 steps/s gate needs about 18 s for the whole update, including the rollout. The Mac A6 night decides it. If it
fails, the first two places to look are the slot head and the menu inputs to the trunk, not the shop rows.

## For the integrator

- After merging S1, run `tests/test_v3_policy_refs.py::test_native_v3_env_rows_and_logits_match_the_dense_reference`.
  It skips until the native env emits `shop_refs` under v3. It plays deals 1097300-1097301 for 400 steps and checks
  two things: no legal move gets NEG, and the packed logits equal the dense rebuild on real observations. Its loop
  already ran on the S0 placeholder env.
- `tests/test_v3_trainer.py`: the `obs` fixture and `has_obs_v3()` now take the action count from
  `v3_shapes.ACTIONS_V3`. Without that change, once S1 sets it to 2,304 the v3 half (A1, N4, replay) would have skipped
  silently on "obs v3 needs actions=2304". `has_obs_v3()` now skips only for a module from before S0; any other
  `ValueError` fails the test. Rerun the file after S1. N4 (exact resume) has run only on the dense layout so far, so
  the reference actor path needs that rerun. `v3_space()` (192 x 93 `shop_actions`, 640 menus) is a shape no v3 env
  emits any more. Its two policy tests still pass on the dense layout, which V3Policy keeps.
- The recipe needs `--actions 2304` (`RECIPE` in `test_v3_trainer.py` and plan 2.7 still say 640).
- `train_ppo_baseline.py` needed no change. Under `--policy v3` it reads no `shop_actions` observation, only the
  `--shop-actions` env flag, which S1 decides the meaning of under v3.
- No native file or `public_view.V2_SOURCES` file changed, so no closed-round digest re-pin was needed.
