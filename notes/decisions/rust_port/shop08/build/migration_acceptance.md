# shop08 build: model migration and acceptance A2, A3a, A3b, A4

Plan: `notes/decisions/shop08_plan.md` 3.5 and section 4 (A2, A3a, A3b, A3 escalation, A4). Run on the Mac,
12 Nov 2026, 10:55-10:59 SGT (02:55-02:59 UTC). Results file: `a2_a4_20261112T0257Z.json` in this folder
(sha256 `94ae2eff17a7aa5405344a247d450afd48cdb17f9ab54e2c6acae23e30618d6d`; Mac original
`~/jru/shop08_work/acceptance/a2_a4_20261112T0257Z.json`, per-copy parts beside it in `parts_20261112T0257Z/`).

## Result in one paragraph

**A3 escalates on all three copies.** Greedy picks a swap on 85.45% (s1), 65.86% (s2) and 70.24% (s3) of the shop
states with a represented swap, above the 25% threshold. Under the plan this stops the build and goes to the owner and
Sol; this sub-agent reports and decides nothing. The other gates pass. A2: the migrated copies act exactly as shop04c
under the old mask on every state, with a legal-logit difference of 0.0. A4: no state has a Left entry at index 32 or
more, so the share is 0%. A3b: 0 invariant failures, 0 truncations and 0 forbidden swaps. The untrained greedy rollouts
show the escalation as behaviour: 72% to 73% of agent swaps are immediate undos, and 279 of 305 (s1), 221 of 302 (s2)
and 205 of 283 (s3) shop visits reach the 10-swap cap.

## Commands (Mac, `~/jru/shop08_work/mig`, a clone of `~/jru/shop08_work/dev` with this worktree rsynced in)

Interpreter `~/jru/venvs/py-rust023/bin/python` (official jackdaw 0.2.3 wheel, sb3 2.9.0, sb3-contrib 2.9.0, torch
2.14.1, gymnasium 1.4.0, numpy 2.5.4), `OMP_NUM_THREADS=1`, torch 1 thread, at most 3 processes.

```bash
P=~/jru/venvs/py-rust023/bin/python; R=~/jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581
for K in 1 2 3; do $P scripts/shop08_migrate.py $R/shop04c_s$K/final.zip ~/jru/shop08_work/migrated/shop08r_init_s$K.zip; done
$P -m pytest -q tests/test_shop08_migrate.py
for K in 1 2 3; do $P scripts/shop08_acceptance.py copy $K $R/shop04c_s$K/final.zip \
    ~/jru/shop08_work/migrated/shop08r_init_s$K.zip ~/jru/shop08_work/acceptance/parts_20261112T0257Z/s$K.json & done; wait
$P scripts/shop08_acceptance.py merge ~/jru/shop08_work/acceptance/a2_a4_20261112T0257Z.json parts_20261112T0257Z/s{1,2,3}.json
```

The acceptance reads the migrated zips from disk and hashes them; it never migrates again. Deals 797500-797519 only;
the script refuses any deal outside that block.

**Code provenance.** The run used the worktree at commit `7acc1ac` (shop08 build WIP) plus its uncommitted files,
rsynced to the Mac just before the acceptance. The JSON records the sha256 of the eight files involved
(`env.code_sha256`: shop08_acceptance, shop08_migrate, shop_swap_rule, balatro_wrappers, rust_shop_view, shop_view,
shop_head, evaluate). All eight equal the Linux worktree's files at the time of writing.

## Migrated zips (`~/jru/shop08_work/migrated/`)

| Copy | Migrated `shop08r_init_sK.zip` sha256 | Parent `shop04c_sK/final.zip` sha256 | num_timesteps |
|---|---|---|---|
| s1 | `7a287f985554fc1cbedd7b3e44f047af78181d67679faeb567b3355623a5447d` | `4ef81db9d98a15b6ad6b5d63a0e314de22be1ab450bafdd36059186e34ba0dea` | 3,003,392 |
| s2 | `dcd73a08c56084938046479dacc3b2279cb8beb0daecf32fff581f261e68ab78` | `a7967a0a8e1be269200cdcea9253be0a6057d86b1a70b0b0900da0cfa51d0bc4` | 3,002,992 |
| s3 | `db50d3c1f1c7ae09ed88595c5655364a80705965bcba48b839bb01b5fa269647` | `1da68d9e67e31c8310180e896582313df9cb8bdd2daf90e1a0f1432b273aa6ed` | 3,003,392 |

The migration is deterministic. A fresh migration of each parent, run after the acceptance on the final code, gave the
same three sha256s. The per-copy migration summaries are on the Mac as `shop08r_init_sK.migrate.json`.

## Migration (plan 3.5) and M0

`scripts/shop08_migrate.py` rewrites the zip member by member and never calls `model.save`:
- **`data`:** only the `observation_space` entry is replaced. `shop_actions` goes from (32, 62) to (32, 63) with the
  same bounds, dtype and key order. The JSON is re-dumped with `indent=4`, which reproduces the parent's text byte for
  byte (checked).
- **`policy.pth`:** only `shop_row.weight` changes, to `W'[:, 0:61] = W[:, 0:61]`, `W'[:, 61] = 0`,
  `W'[:, 62:70] = W[:, 61:69]`. The script refuses a missing or unexpected key, any other shape change, and a
  `shop_row.weight` that is not (64, 69).
- **`policy.optimizer.pth`:** each state entry is matched to its parameter by name, through the optimizer's parameter
  list and object identity in both models. The old model comes from SRC; the new policy is built on the 63-wide space.
  The moments of `shop_row.weight` get the column map, with the new column zero. Step counts and param_groups are
  kept. All 27 parameters have Adam state, and `shop_row.weight` is optimizer index 18 in both models; its Adam step
  is 33,240 (s1, s3) and 33,210 (s2).
- **Other members:** `pytorch_variables.pth`, `_stable_baselines3_version` and `system_info.txt` are copied byte for
  byte. The member order, dates and compression are the parent's.

`verify`, run after every write and again inside the acceptance (M0), checks the following:
- **Loading:** OUT loads with `MaskablePPO.load(out, env=<flag-on env>)`, and its space equals that env's. A flag-off
  env is refused with SB3's "Observation spaces do not match". `verify` checks the Python route (`evaluate.make_env`).
  A separate one-off check in the devmod venv covered the training route for s1:
  `MaskablePPO.load(shop08r_init_s1.zip, env=SwapLayer(NativeVecEnv([...], shop_actions=True, shop_swaps=True)))`
  loads, with `num_timesteps` 3,003,392, `_last_obs` None and `shop_actions` (32, 63), and a flag-off `NativeVecEnv`
  is refused. A6 covers the native route in full.
- **Tensors and optimizer state:** every tensor and every Adam state field matches the parent by parameter name,
  with the column map on `shop_row.weight` and its two moments only. The new column is zero in the weight and in both
  moments. Buffers and param_group hyperparameters are equal, and `num_timesteps` equals START for each copy.
- **untrunk:** `shop02_checks.untrunk(parent, migrated)` loads both zips and gives `moved_trunk = []` over 11 trunk
  tensors. Its `ok` is False by design, because nothing outside the head moved.

**Whole-zip diff, identical for all three copies.** Only these four fields differ, and all four are expected:

| Member | Field | Change |
|---|---|---|
| `data` | `observation_space.shop_actions` | Box (32, 62) -> Box (32, 63) |
| `policy.pth` | `shop_row.weight` | (64, 69) -> (64, 70), the column map |
| `policy.optimizer.pth` | `state[18].exp_avg` | (64, 69) -> (64, 70), the column map |
| `policy.optimizer.pth` | `state[18].exp_avg_sq` | (64, 69) -> (64, 70), the column map |

- **Unchanged:** every other `data` field is equal to the parent's. That includes `num_timesteps`,
  `_total_timesteps`, `_num_timesteps_at_start`, `_n_updates` (12710 for s1), schedules, hyperparameters,
  `policy_kwargs`, `_last_obs`, `ep_info_buffer` and `start_time`. The other members are byte-identical, the file list
  is equal, and there are 0 unexpected differences.
- **Disclosure (`_last_obs`):** the zip keeps the parent's `_last_obs`, which is 62 columns wide, because the
  whole-zip rule requires it. This is harmless: `MaskablePPO.load(..., env=...)` has `force_reset=True`, which sets
  `_last_obs` to None (verified in the test and in `verify`), so training resets the env first.

## A2 (migration identity, old mask)

| Copy | M0 | Decision states | Action mismatches | Max legal logit diff | Max legal log-prob diff | Hash mismatches | Pass |
|---|---|---|---|---|---|---|---|
| s1 | ok | 2,285 | 0 | 0.0 | 0.0 | 0 | yes |
| s2 | ok | 2,192 | 0 | 0.0 | 0.0 | 0 | yes |
| s3 | ok | 2,261 | 0 | 0.0 | 0.0 | 0 | yes |

How the lockstep works:
- **Two envs, one action:** shop04c_sK plays arm A greedily on a flag-off Python env, exactly as `rust_scripted_shop`
  does: `model.predict(obs, action_masks=mask, deterministic=True)`, with the reevaluate.ROWS flags, prefix EVAL and
  the 600-step cap. A flag-on env takes the same action every step.
- **Checks at every step:** the state hashes agree after every step, all 20 games per copy end by termination on both envs (60 of 60, 0 truncated), the
  action tables are equal, and the old mask equals the new mask without type 15. The observations agree on every key
  and on the first 62 shop columns, except on the described swap rows.
- **Raw logits:** they are captured on the same `get_distribution` path that `predict` uses. The argmax of the raw
  logits agrees with `predict` on every state.

## A3a (fixed states, new mask), A4

| Copy | Shop states | Set 1 (>= 2 jokers) | Set 2 (represented swap) | Set 3 (>= 2 jokers, none represented) | Mean swap mass (set 2) | Median mass | Greedy changed | Greedy picks a swap | Exact ties | Near ties (1e-4) | A4 rows past 32 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| s1 | 762 | 701 | 701 | 0 (N/A) | 86.20% | 99.99% | 599 / 701 = 85.45% | 599 / 701 = **85.45%** | 0 | 0 | 0 / 701 = 0% |
| s2 | 765 | 706 | 706 | 0 (N/A) | 65.51% | 97.07% | 465 / 706 = 65.86% | 465 / 706 = **65.86%** | 0 | 0 | 0 / 706 = 0% |
| s3 | 771 | 709 | 709 | 0 (N/A) | 71.95% | 95.80% | 498 / 709 = 70.24% | 498 / 709 = **70.24%** | 0 | 0 | 0 / 709 = 0% |

- **Sets and A4:** sets 1 and 2 are nonempty and identical, so every shop state with two or more jokers has a Left
  entry below index 32. Set 3 is empty, so its metrics are N/A. A4 is 0% on every copy, so no amendment is needed.
- **Swap mass:** there are no exact zeros. The minimum mass is 1.5e-11 (s1), 1.5e-9 (s2) and 2.3e-14 (s3); two s3
  states are below 1e-12. On average there are 3.4-3.5 legal swaps per state in set 2.
- **Jokers held:** set 1 holds 2-5 jokers on s1 and 2-6 jokers on s2 and s3 (14 and 15 states with 6 jokers).
- **Greedy changes:** every greedy change from shop04c's action is a swap; "changed" equals "picks a swap" on every
  copy.

**Escalation check (plan 4 A3, per copy).** Mean mass is between 65.5% and 86.2%, far above the 0.5% floor, so mass
does not escalate. The greedy swap share is above 25% on every copy (integer test `picks x 100 > 25 x n`), so **A3
ESCALATES on s1, s2 and s3**. A4 does not trigger.

## A3b (migrated copies, untrained greedy rollouts, new mask and cap, AO off, 20 deals)

| Copy | Games | Invariant failures | Truncations | Dead ends | Wins | Mean blinds | Mean / max steps | Shop visits | Agent swaps | Swaps per visit (all / with swaps) | Visits at cap | Immediate undos | Max swaps in a visit | Games with a swap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s1 | 20 | 0 | 0 | 0 | 0 | 15.25 | 252.5 / 346 | 305 | 2,793 | 9.16 / 9.90 | 279 | 2,050 (73.4%) | 10 | 20 |
| s2 | 20 | 0 | 0 | 0 | 0 | 15.10 | 220.9 / 316 | 302 | 2,237 | 7.41 / 9.60 | 221 | 1,635 (73.1%) | 10 | 20 |
| s3 | 20 | 0 | 0 | 0 | 0 | 14.15 | 210.0 / 297 | 283 | 2,087 | 7.37 / 9.19 | 205 | 1,509 (72.3%) | 10 | 19 |

The rule held on every copy: 0 forbidden swaps taken (type 16, hand phase), 0 swaps at index 32 or more, and 0
over-cap rows. The visits counted include visits without swaps.

**What this does and does not mean.** The starting swap logit is not set by the zero-initialised SWAP column. It comes
from the old weights on the columns a swap row fills (JOKER, KEY embedding, ENTITY, AFFORD, VALID) and the shared
context (plan 3.5). In these copies that logit usually beats every other shop row, so the untrained policy spends most
visits swapping back and forth up to the cap. The blinds above are 20 non-panel deals with no shop04c comparison in
this run, so they say nothing about strength. This is a measurement of the starting point, not a training result.
Whether to run anyway or to change the initialisation is a plan amendment for the owner and Sol (plan 4 A3); the build
thread does not choose.

## Tests (`tests/test_shop08_migrate.py`)

All 26 tests pass on the Mac in both `~/jru/venvs/py-rust023` and `~/jru/shop08_work/devmod/venv`. 22 are synthetic
and need only torch and SB3:
- the column-map layout;
- function preservation for SWAP values 0, 1 and 3.7;
- the state-dict map and five refusals (missing key, unexpected key, other shape, wrong new row shape, wrong old row
  shape);
- optimizer names by identity, and the optimizer map by name on modules registered in a different order. This test
  caught a bug in the first draft: param_groups were listed in the old order.
- refusal of other parameter names;
- the whole-zip diff: expected differences only, and seven planted unexpected differences (a data field, a tensor, a
  moment, an Adam step, param_groups, a member's bytes, an unmapped row).

4 tests use the real model and skip when `shop04c_s1/final.zip` or jackdaw is absent:
- migrate and verify, with the exact set of differences;
- loads flag-on only, `_last_obs` is None after load, and the parent refuses the flag-on env;
- untrunk;
- determinism.

With `SHOP04C_S1_ZIP=/nonexistent` the file gives 22 passed and 4 skipped (the skip path a machine without models takes).

## Wall time

| Step | Time |
|---|---|
| Migration and verify (s1, timed) | 0.92 s real, 0.79 s user |
| Tests | 0.9 s |
| Acceptance per copy | 111 s (s1), 100 s (s2), 111 s (s3): lockstep 65-75 s, A3b 34-41 s |
| Acceptance, three copies in parallel | about 2 min wall |
