# shop02 facts (gathered 7 Nov 2026, before the plan)

shop02 trains the shop head with PPO, starting from the three shop01b clones. The hand-play network (the trunk) stays
frozen. The owner fixed the design in round 2 (`owner_questions.md`, "go with the recommendations"). This note records
what the code and the logs say before anything is built. Evidence: `logs/shop02/facts_zip.py` and its log, the files
and lines cited.

## 1. What a shop01b zip carries (`logs/shop02/facts_zip.log`)

| field | s1 / s2 / s3 |
|---|---|
| num_timesteps | 0 (BC wrote the zip), so `--timesteps 1000000` trains 1M steps |
| learning_rate | 3e-4 (from ft01 via `build_from`) |
| n_steps, batch, epochs | 512, 1024, 10 |
| ent_coef, vf_coef, gamma, gae, clip, max_grad_norm, target_kl | 0.01, 0.5, 0.99, 0.95, 0.2, 0.5, None |
| seed | 1 / 2 / 3 |
| policy_kwargs | `{'offers': True}` (sell_rule absent, so the rule is off) |
| optimizer | Adam over all 27 tensors, empty state |

Parameters (s1): `mlp_extractor.policy_net` 252,224; `mlp_extractor.value_net` 252,224; `action_net` 41,600;
`slot_head` 8,833; `menu_weights` 5; `value_net` 65; shop head (`key_emb`, `shop_row`, `shop_ctx`, `shop_mid`,
`shop_out`, `shop_offer`) 38,769. The features extractor has **no parameters** (`ShopFreeExtractor` only flattens), and
the policy and value MLPs are separate branches.

## 2. What `--resume` does today (`scripts/train_ppo_baseline.py`, `main`)

- `MaskablePPO.load(args.resume, env=env, ...)` passes no hyperparameters, so **`--lr` and `--ent-coef` are ignored**: the
  run trains at the zip's lr of 3e-4. The smoke manifest (`runs/shop02_smoke/manifest.json`) shows the default `lr` 3e-4.
  It gives no evidence either way.
- SB3's `load` (`base_class.py` around line 738) applies `model.__dict__.update(kwargs)` **before** `_setup_model()`.
  `_setup_model` rebuilds the lr schedule and the policy and calls `set_random_seed(self.seed)`
  (`ppo_mask.py:143`). So `load(..., learning_rate=1e-4, ent_coef=0.01)` would set lr 1e-4. MaskablePPO's `train()`
  calls `_update_learning_rate(self.policy.optimizer)` every update (`ppo_mask.py:316`), which overrides the lr stored
  in the optimizer state.
- The seed comes from the zip (1/2/3), not from `--seed`. `--seed` only sets the env prefix (`TRAIN<seed>x<i>` with
  `--seed-in-prefix`). The two match when the run is launched with `--seed K` on `shop01b_sK`.
- `set_parameters` loads the saved `policy.optimizer` state into the freshly built optimizer. A frozen-trunk optimizer
  must therefore be built **after** `load`. Building it before would make it a different size from the saved state.
- `reset_num_timesteps=not args.resume`, so the count starts at 0 and the TensorBoard log continues in `runs/<name>/tb`.
- Checkpoints come every `50_000 // n_envs` calls, which is 50k steps, in `runs/<name>/ckpt/ppo_<N>_steps.zip`.
  250k, 500k, 750k and 1M are all on that grid.

## 3. Freezing the trunk under PPO (not built)

- The head's logits read `latent_pi` from `mlp_extractor.policy_net` (`shop_head.py` `_logits_from_latent`, the context
  of `shop_logits`). Gradients from the head's loss therefore flow into the policy trunk unless that branch is frozen.
- `ShopHeadPolicy.__init__` rebuilds the optimizer over `self.parameters()`, which is every parameter.
- `train_bc.py --policy shop` froze the trunk through requires_grad and a head-only optimizer, and never trained the
  critic.
- The head writes only rows in the shop and pack_opening phases (`_logits_from_latent`, `idx` from `obs["global"][3]`
  and `[4]`). In every other phase the logits come from the trunk alone. With `menu_weights`, `policy_net`,
  `action_net` and `slot_head` frozen, **hand play, blind selection and cash-out stay exactly ft01's**: same weights,
  same distribution. A frozen-trunk build can test this with `th.equal` on those tensors before and after an update.
- **The critic.** shop01b's value branch is ft01's, unchanged by BC. ft01 trained with shop C in the loop
  (`runs/ft01_s1/manifest.json`: `shop: C`, 8 envs), so shop-phase observations were never agent steps for it. Its
  values on shop states are untrained extrapolation, and its values elsewhere assume C's shop. The value branch
  (`mlp_extractor.value_net` + `value_net`, 252,289 parameters) can train without touching hand play: the extractor
  has no parameters and the branches are separate. Freezing the critic would leave PPO's advantages biased on every
  shop decision.
- `max_grad_norm` clips over `policy.parameters()`. Frozen tensors have `grad None` and are skipped.

## 4. What the smoke measured (`logs/shop01c_smoke.log`; every parameter trainable, lr 3e-4, 4 envs, 1 torch thread)

- 75 steps/s steady (window), 79 cumulative, 20,480 steps.
- Share of agent actions over the last window: PlayHand 0.296, Discard 0.159, SelectBlind 0.132, CashOut 0.114,
  NextRound 0.114, Reroll 0.076, BuyCard 0.060, OpenBooster 0.017, PickPackCard 0.015, SellJoker 0.008,
  UseConsumable 0.007, SkipPack 0.002. **About 30% of steps are head decisions** (shop and pack phases). The rest are
  the trunk's.
- About 81 agent steps per episode, so 1M steps is about 12,000 training games.
- approx_kl rose from 0.007 to 0.024 across the 10 updates, and clip_fraction was 0.04-0.07. SB3 averages both over
  all samples. With a frozen trunk, about 70% of samples have a ratio of exactly 1, so the shop-step KL is about 3x the
  logged value. Pre-registered KL and clip rules must say which one they read.
- Training blinds (sampled, rolling window): 9.2 at 2k steps, about 9.5-9.9 by 20k. On the panel, shop01b plays
  greedily (own shop): 10.27 / 10.44 / 10.61 blinds (`data/jackdaw_42404f6/eval_summary.csv`).

## 5. Readouts available without touching the panel

- **Held-out agreement with C's labels.** Each shop01b seed has its own held-out set: 597 games (seeds listed in
  `runs/shop01b_sK/bc_log.json` `heldout_seeds`) from `runs/shop01_labels_r0..r2`. Final held-out accuracy at
  BC end: s1 0.926 (NLL 0.203, hard 0.816), s2 0.926 (0.217, 0.836), s3 0.929 (0.213, 0.818). `train_bc.load_shop_games`
  plus `evaluate_shop` compute this for any checkpoint (latent recomputed per checkpoint; the trunk is frozen, so the
  latent is the same).
- **Sells per game, action shares, training blinds** from TensorBoard (`run/sells`, `actions/*`,
  `balatro/mean_rounds_beaten`), free at every rollout. These are sampled-policy numbers on training deals.
- Panel numbers for the primary: plain greedy rows via `reevaluate.py --agents`, about 4 min per agent at 1 worker
  (handoff). Per-checkpoint panel rows would be peeking unless pre-registered as readouts.

## 6. Throughput and the box

- 8 physical cores, 9.6 GB available (`scripts/machine.py`). Owner's budget: **5 workers** (6 total with the
  Spectral thread). The Spectral thread's status is `completed` (t3_thread_list, updated 04:14Z), but the 5-worker
  budget stands as instructed.
- Rollout and PPO update alternate. During the update the env workers are idle, so `--n-envs 5 --torch-threads 4`
  peaks near 5 busy cores. The suggested second smoke has not been measured yet. 5 envs x 512 = 2,560 samples per
  rollout, which is not a multiple of batch 1024, so SB3 warns and the last minibatch is 512. 4 envs give 2,048, an
  exact multiple.
- A frozen trunk drops the gradient through `policy_net` (252k) and `action_net` (41.6k). The forward pass is
  unchanged.
- **Panel workers do not cap torch threads.** `reevaluate.py` and `scripted_shop.py` use `ProcessPoolExecutor` with no
  `torch.set_num_threads`, so each worker starts torch's default thread pool. This is the likely cause of shop01c's
  3-5x slowdown beside other jobs. The owner's Q7 asks for a 20-seed replay check before capping.

## 7. Reward and horizon

run10's wrapper reward (`balatro_wrappers.py` lines 157-160, 273-285): +1 per blind beaten, +1 per new ante, +10 for
a win, -1 for a loss, and 0 for truncation. gamma 0.99 with about 81 steps per game. A shop decision pays off one to
three blinds later, about 10-30 steps.

## 8. Open points for the plan

1. Code: a `--freeze-trunk` (head plus value branch trainable) and hyperparameter overrides on `--resume`, with a test
   that hand-play tensors stay `th.equal` after an update. The test can also check that the optimizer holds only the
   trainable tensors.
2. Should the critic train (recommended above), and does it need a warm-up (value-only updates first)?
3. Choose the stop rule and the drift readout thresholds: held-out C-agreement, sells per game, training blinds, and
   shop-only KL.
4. The second smoke's configuration within 5 workers.
5. The thread-cap replay design (20 recorded seeds, compare rows byte for byte).
