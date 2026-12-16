# Code Review: v3.1 Tests L and S (`e7d009e4`)

## Verdict: GO

No blockers found in `git diff 66bafe5a e7d009e4` (`scripts/v31_policy.py`, `scripts/train_ppo_baseline.py`, `tests/test_v31_arms.py`, `tests/test_v3_trainer.py`). Both single-change arms match `notes/decisions/v3/v31_tests/hypothesis.md`, flags-off behavior is bit-for-bit identical to the `v3.1` job code, and training, resume, and `scripts/v3_eval.py` evaluation all work end to end.

---

## Verification Summary (by checklist item)

### 1. Contract fidelity (Arm L and Arm S)

- **Arm L (`--v31-latent-norm` -> `latent_norm=True`)**
  - `scripts/v31_policy.py:229-230, 288-299`: `self.latent_ln = th.nn.LayerNorm(latent)` (weight=1, bias=0) is applied at the top of `_logits_from_latent` before all three actor heads: `action_net(latent_pi)` (line 291), `hand_logits(obs, latent_pi, menu)` (line 292), and `shop_context(obs, latent_pi)` -> `shop_head` (line 297).
  - Every SB3 actor path (`forward`, `evaluate_actions`, `get_distribution`, `_predict`) routes through `_get_action_dist_from_latent` -> `_logits_from_latent` (`scripts/scored_menu.py:58-86`).
  - Critic untouched: `value_net(latent_vf)` never enters `_logits_from_latent`. Verified on 400 real obs v3 (`hand_cap=32`) decisions: scaling `latent_ln.weight` changes logits in blind select (`max diff 5.49e-3`), hand play (`0.492`), and shop/pack (`0.0815`), leaves `predict_values` / `forward` values / `evaluate_actions` values bit-for-bit equal, and `predict_values(obs).sum().backward()` leaves `grad is None` on `latent_ln` and all actor parameters.
- **Arm S (`--v31-shop-direct` -> `shop_direct=True`)**
  - `scripts/v31_policy.py:226-228, 231-232, 268-283`: `ctx` width is `256 + 235 + 120 + 28 + 32 + 32 = 703` (`[latent (256), global (235), joker (8x15), consumable (4x7), held-joker key_emb sum (KEY_EMB=32), offer sum + max (2*OFFER=32)]`), using `self.pi_features_extractor.key_emb` (actor's) and `self.shop_offer = Linear(KEY_EMB + 8, OFFER)`.
  - Verified against a direct reference implementation of `scripts/shop_head.py:119-141` on 400 real decisions covering shop/pack phases, 0 and >0 held jokers, and 0 and >0 valid offers: `max_err = 0.00e+00`.
  - Masking & empty sets: `E_JOKER=1`, `E_SHOP_ITEM=3` match `SETS` (`scripts/v31_policy.py:76`); key decoding `round(col0 * n_keys).long().clamp(0, n_keys)` matches `V31Extractor.encode` and `ShopHeadPolicy`. Fill-masking via `th.where` verified invariant to padded `shop_item` rows and padded `joker` keys, returns exact zeros on empty counts, and produces finite zero gradients (no `NaN`) in backward when `valid.any(1)` is False.
- **Parameter registration, optimizer, and zero-init outputs**
  - `scripts/v31_policy.py:219-234`: `hand_head`, `shop_head`, `latent_ln`, and `shop_offer` are all created before `self.optimizer` is rebuilt on line 234. Verified all 86 parameters (Arm L, Arm S) and 88 (L+S) are in `pol.optimizer.param_groups[0]["params"]`.
  - Both `hand_head["out"]` (`scripts/v31_policy.py:222-223`) and `shop_head["out"]` (`scripts/v31_policy.py:197-198`) start with exact zero weight and bias.
  - Verified real `MaskablePPO.learn` updates move `latent_ln.{weight,bias}` (Arm L) and `shop_offer.{weight,bias}`, `shop_head.ctx.weight`, `shop_head.out.weight`, `pi_features_extractor.key_emb.weight` (Arm S once shops are visited).

### 2. Flags-off identity

- `git diff 50fa836c 66bafe5a -- scripts/v31_policy.py scripts/train_ppo_baseline.py` is empty (`tests/test_v31_arms.py` `BASE_COMMIT = 50fa836c` matches parent `66bafe5a`).
- `tests/test_v31_arms.py` ran cleanly (5 passed, 0 skipped), including `test_the_v31_final_loads_with_the_same_logits` on real observations (400 decisions from `test_v31_policy_real.natural`) with woken heads on fresh weights and trained weights from `~/personal_projects/balatro_rl/jobs/v31/run/runs/jackdaw_0.2.3/v3_1_s1/final.zip`.
- Independently verified `v3_1_s1/final.zip` loads with `(latent_norm, shop_direct) == (False, False)` and matches `66bafe5a:scripts/v31_policy.py` bit-for-bit across all five policy entry points (`get_distribution`, `predict_values`, `forward`, `evaluate_actions`, `_predict`).

### 3. Trainer flags, manifest, resume, and `scripts/v3_eval.py`

- `scripts/train_ppo_baseline.py:551-554, 581, 607-608`: both flags use `default=argparse.SUPPRESS` (no keys added to old manifests) and are refused unless `--policy v31`.
- `scripts/train_ppo_baseline.py:679, 689, 860`: flags flow into `policy_kwargs_of(args)` (`{"latent_norm": True}` / `{"shop_direct": True}`), `manifest["args"]`, and `check_effective_v3` (`manifest["effective"]["v3"]`).
- Resume refusal verified in every mismatch direction (no writes before exit): arm run resumed flagless (`tests/test_v3_trainer.py:375-397`), arm L resumed with `--v31-shop-direct`, arm S resumed with `--v31-latent-norm`, and base `v31` resumed with either flag.
- N4 exact stop-and-resume (`--stop-at` at step 512 + `--resume` to 768) verified bit-for-bit identical to a straight 768-step run for both Arm L and Arm S.
- `scripts/v3_eval.py` CLI verified in a fresh subprocess (`--block V3_DEV --n 2 --workers 1`) on saved Arm L and Arm S `final.zip` runs: `copy_spec`, `play`, and `summarize` succeed and `MaskablePPO.load` restores `latent_norm=True` / `shop_direct=True` from the zip's saved `policy_kwargs`.

### 4. 5M comparison & tests

- `tests/test_v3_trainer.py:283-292`: `V31L` and `V31S` differ from `V31` only in `{flag, "run_name"}`. `scripts/v3_train.py:41-82` keys LR and entropy schedules solely on `num_timesteps / schedule_steps`, so `--timesteps 5000000 --schedule-steps 30000000` sits on the exact same schedule trajectory as `V31` at 5M.
- Pytest results on `~/personal_projects/balatro_rl/.venvs/py-v31run/bin/python`:
  - `tests/test_v31_arms.py tests/test_v31_policy.py tests/test_v31_policy_real.py tests/test_v3_eval.py`: **61 passed**
  - `tests/test_v3_trainer.py`: **51 passed, 2 skipped** (expected pre-S0/pre-Track-N refusal tests)
- Quick 2048-minibatch fwd+bwd timing on 2 CPU threads: base `642 ms`, Arm L `637 ms`, Arm S `761 ms` (within normal overhead; no compute surprise).
