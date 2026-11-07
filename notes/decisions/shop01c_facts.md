# shop01c: facts before the plan (7 Nov 2026, shop01c thread)

Gathered under the owner's standing flow (facts, then the advisor plans, then a fresh Fable advisor freezes). Scope:
shop01c (a sell decision rule on the three shop01b heads, no training), the BC learning-curve diagnostic and the
shop02 steps/s smoke, as approved in `owner_questions.md` round 1. Every line cites its source; "measured" means run
here today.

## 1. Where a decision rule can live

- **The head's logits are mask-blind.** `ShopHeadPolicy._logits_from_latent` (`scripts/shop_head.py:112-125`) writes
  the head's 32 row logits for every decision whose `obs["global"][3]` (shop) or `[4]` (pack_opening) is set, and
  `NEG = -1e8` past the cap. It never sees the action mask.
- **The mask is applied later, in sb3-contrib.** `MaskableActorCriticPolicy._predict` is
  `self.get_distribution(observation, action_masks).get_actions(deterministic=deterministic)`
  (`sb3_contrib/common/maskable/policies.py:253-267`); `get_distribution` calls `apply_masking`; deterministic is
  `argmax(probs)` (`distributions.py:148`). The mass rule compares masked probabilities, so it must sit in an override
  of `_predict` (or `get_distribution`) on `ShopHeadPolicy`, not in the logits.
- **Both panel paths reach `_predict` with `deterministic=True`.** `reevaluate.py:164-165` (plain greedy row, the
  primary verdict's input) and `scripted_shop.py:739` (arms A-D) call `model.predict(obs, action_masks=m,
  deterministic=True)`. A rule in `_predict` keeps the panel mode "greedy" and applies in both.
- **Training never calls `_predict`**: PPO rollouts use `forward`, BC uses `shop_logits` directly
  (`train_bc.py:189-194`). A deterministic-only rule changes evaluation only.
- **Which rows are SellJoker:** `obs["shop_actions"][:, i, 4] > 0` (column `TYPE.start + SHOP_TYPES.index(SELL_JOKER)`,
  `shop_view.py:42,48`); row i describes action index i (`describe`, `shop_view.py:82-110`). `diag3.py` and
  `evaluate_shop` use the same column.
- **How a rule can travel with a model.** `MaskablePPO.load` rebuilds the policy from the zip's saved
  `policy_kwargs`; shop01b's zips carry `{'offers': True}`, `num_timesteps 0`, 593,720 policy parameters (measured).
  Two ways to name shop01c agents: (a) a new constructor kwarg (e.g. `sell_rule`) and derived zips
  `runs/shop01c_sK/final.zip` = shop01b_sK's weights with the kwarg added (parameters checkable with `th.equal`);
  then `model_set("shop01c")`, `reevaluate` and `scripted_shop` need only registry rows (`RECIPE_FLAGS`,
  `reevaluate.py:83-88` pattern). (b) set an attribute from the agent name at load in each script: more call sites.

## 2. What the rule table measured, and what it did not

- `logs/shop01b/result_review/diag3.py` (advisor's script, copied from /tmp): softmax over the masked head logits,
  rule decision on **every** state, scored only on full-slot shop states (`dec & fs`). The table in
  `advisor/shop01b_result.md` 2b is on shop01b_s1 only.
- **Measured here, all three heads** (`logs/shop01c/facts_rule_scope.py`, log `facts_rule_scope.log`, 15 s,
  1.0 GB, 2 threads; held-out games from each `bc_log.json`, 597 per seed, rounds 0-2 mixed). Share of states where the
  rule picks a SellJoker row (count, per held-out game):

  | head | rule | full-slot, C sells (493/506/502) | full-slot, C does not (7,033/7,117/6,855) | shop, not full, SellJoker row present (6,830/6,856/6,615) | pack_opening with SellJoker row (419/444/449) |
  |---|---|---|---|---|---|
  | s1 | argmax | 0.385 (0.318) | 1.04 % (0.122) | 0 | 0 |
  | s1 | mass > best other | 0.517 (0.427) | 1.83 % (0.216) | 0 | 0 |
  | s1 | logits + ln 3 | 0.651 (0.538) | 3.44 % (0.405) | 0 | 0 |
  | s2 | argmax | 0.451 (0.382) | 1.64 % (0.196) | 2 states | 0 |
  | s2 | mass > best other | 0.567 (0.481) | 2.53 % (0.302) | 2 states | 1 state |
  | s2 | logits + ln 3 | 0.690 (0.585) | 4.20 % (0.501) | 3 states | 1 state |
  | s3 | argmax | 0.361 (0.303) | 0.88 % (0.101) | 0 | 0 |
  | s3 | mass > best other | 0.474 (0.399) | 1.53 % (0.176) | 0 | 0 |
  | s3 | logits + ln 3 | 0.604 (0.508) | 2.54 % (0.291; corrected 7 Nov, was 0.254) | 0 | 0 |

  s1 reproduces `diag3.log` exactly (0.385 / 1.04 %, 0.517 / 1.83 %, 0.651 / 3.44 %). Per-game counts here are over
  all held-out games (rounds 0-2), not r0 only, so they differ from the advisor's per-r0-game column.
- **C never sells outside full-slot shop states** in the labels: first 600 r0 games (`runs/shop01_labels_r0`), 473
  SellJoker labels, all in phase shop with five or more jokers; 0 of 7,110 non-full shop states and 0 of 451
  pack_opening states with a SellJoker row (measured, inline script in this thread). Offline the rules almost never
  fire there either (table). Own play can reach other states; restricting the rule's scope to "shop phase, five or
  more jokers" would match what was measured, at the cost of one more condition (and the Negative / Antimatter slot
  count, which `full_slot_sells` ignores by using ">= 5 jokers").

## 3. Gates: what G2 can and cannot see

- `scripts/shop01_gates.py:58-67` G2 compares the agent's **arm C** rows (agent hand play + shop C) with the recorded
  `<base>+shopC` rows. In arm C `ShopController.act` returns a decision for every shop and pack_opening state
  (`scripted_shop.py:487-503`), so the model never predicts there: **a shop-phase rule is invisible to G2**. Re-running
  G2 for shop01c costs an arm-C panel (summed 2,254-2,348 worker-seconds per seed in shop01b, `results.json`) and can
  only fail if the change leaks outside the shop phases.
- A check that does see the rule: in arm A (own shop), every game in which the rule never changes a decision must
  equal shop01b_sK's arm-A row (blinds, steps, jokers_at_end), and every game must equal shop01b's event prefix up to
  the first changed decision. This needs the policy to count overrides (not built). A unit test can also assert
  `_predict` equals shop01b's on recorded non-shop observations and on shop observations where the rule does not fire
  (pattern: `tests/test_shop01b.py:28,50`, the oracle fixture `tests/fixtures/shop01b_oracle.npz`).
- `scripted_shop.py --record` refuses arm A unless the agent's plain rows already exist in `per_seed.csv`
  (`scripted_shop.py:1173-1182`): plain row first, then arm A. `--record` and `reevaluate.py` both rewrite
  `data/jackdaw_42404f6/*.csv`: one at a time (handoff).

## 4. Cost facts

- **Plain row** (`reevaluate.py --agents shop01b_sK --workers 1`): 4 min 20 s / 4 min 8 s / 4 min 27 s
  (`logs/shop01b_lanes.log` lines 4-5, 12-13, 19-20); 24,243 / 24,756 / 25,169 steps (`results.json` arm A rows,
  identical games). **The primary verdict needs only these rows.**
- **Arm A** inside a 6-worker A+C panel: summed 2,694 / 2,731 / 2,802 worker-seconds for the same games, about 10x the
  plain row. Arm A's controller only does bookkeeping (`observe`, `record_action`, lines 408-446). Neither
  `reevaluate.py` nor `scripted_shop.py` sets torch threads (grep), so 6 workers at torch's default thread count
  probably oversubscribe the 8 cores; unverified. Arm A alone may cost far less than "13 min per seed".
- **Learning curve:** `train_bc.py` has no subsample flag (`add_argument` list, lines 318-337). Held-out and validation
  seeds come from `default_rng(seed)` over all seeds (lines 269-273); passing fewer folders (e.g. r0 only) would change
  the held-out set and the round mix. Keeping the held-out games identical needs a flag that drops training games
  after the split, from a separate rng so the default path (and its batch order) stays bit for bit. BC s1 took 682 s,
  3.65 GB (campaign log 2026-11-02T09:35:18Z).
- **shop02 smoke:** `train_ppo_baseline.py` has no `--shop-actions` flag and no shop-head init (`add_argument` list;
  `make_env` at line 31). `--resume runs/shop01b_s1/final.zip` would load ShopHeadPolicy (`num_timesteps 0`, n_steps 512,
  batch 1024, n_epochs 10, ent 0.01, lr 3e-4; measured) but the env lacks `obs["shop_actions"]`. Under PPO the
  optimizer covers every parameter (`shop_head.py:79`); BC froze the trunk only through `requires_grad`
  (`train_bc.py:262-266`), which a reload resets. So the smoke needs a small trainer change either way.
- **steps/s references:** the handoff's "about 1,300" is **run07's** recipe (README "Throughput"). The encoding
  shop02 inherits is run10's (discard menu, 640 actions): about 360 steps/s alone, estimated
  (`run10_preregistration.md:32,67`); run10 logs show fps 72 (`logs/run10_s1.log`) and 104 (`logs/run10_s2.log`),
  conditions (side by side or not) not checked. ft01 (run10 encoding + C in the loop): 29 steps/s alone, 16 each
  three side by side (`ft01_preregistration.md:54,166`). Own-shop play in the plain row: about 93 steps/s on one
  process, batch-1 predict, including load (24,243 steps in 260 s).

## 5. Box

8 physical cores, 14.5 GB, 8.5 GB free (`machine.py`); budget 5 workers while the Spectral thread runs (1 core).
Nothing of this campaign running; no reboot since 6 Nov 08:46 SGT. Label seeds 0-5999 used; smoke seeds 6000-6299.

## 6. Open questions for the plan (for the advisor, not the owner)

1. Rule scope: everywhere the head acts, or shop phase with five or more jokers only?
2. One arm (mass rule) or two (plus logits + ln 3)? Per-seed offline false-sell rates differ (s2 the highest).
3. Primary rule: shop01c own shop minus shop01b own shop, paired per panel seed (the rule's effect), or vs
   ft01_sK@1M + C (the shop01 / shop01b non-inferiority rule)? The design source says the main value is the price of a
   false sell, which suggests the first, with C as a secondary readout.
4. Hand-play identity: replace G2 (blind to the rule) with the arm-A prefix check plus a unit test?
5. Arm A panels for readouts (sells by ante, false-sell cost), or plain rows plus a cheaper event logger?
6. Learning curve: half the training games by a new flag with held-out fixed; which seed(s)?
7. shop02 smoke: what trainer change (a `--shop-actions` env flag plus `--resume` from shop01b), frozen trunk or not
   for the smoke, how many envs under the 5-worker budget, how many steps.
