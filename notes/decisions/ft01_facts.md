# ft01: facts gathered before the pre-registration (29 Oct 2026)

Gathered by the ft01 thread (owner's global instruction: facts first, with evidence, then an advisor plans). Every
figure below was measured here; the rows are in `notes/decisions/ft01_campaign.tsv`. The proposal being sized is
`advisor/gapw01_closeout.md` section 3: PPO fine-tune of the frozen gapw01_sK clones with scripted shop C in the loop.

## 1. What `--resume` loads from a clone (`runs/gapw01_s1/final.zip`, read directly)
- `num_timesteps` 0, `_n_updates` 0, `seed` 1 (the clone's seed; s2 and s3 carry 2 and 3), `n_envs` 1, n_steps 512,
  batch 1024, ent_coef 0.01, gamma 0.99, 10 epochs, learning rate 3e-4, policy class `slot_head.SlotHeadPolicy`.
- `policy.optimizer.pth` has **no Adam state** (BC trained with its own optimizer, `train_bc.py`), lr 3e-4, 17 parameter
  tensors including the slot head's four. So PPO starts with a fresh Adam at lr 3e-4 over every weight.
- SB3's `load` (`base_class.py`) sets `n_envs` from the env passed in and calls `_setup_model`, which rebuilds the
  rollout buffer for 8 envs (4,096 steps per update) and calls `set_random_seed(seed)` with the clone's seed.
  `--timesteps N` therefore trains N steps (remaining = N - 0). `--lr` is ignored on resume
  (`train_ppo_baseline.py:303-306`); an lr change needs `custom_objects` (tooling, only if the KL gate fires).
- `--seed-in-prefix` (run10, audit item 9) deals seed K's workers `TRAIN<K>x<worker>_<episode>`; it must be passed,
  else all three seeds play the same games. `--seed K` must equal the clone's seed (it only feeds the prefix).

## 2. Speed (20k-step smokes on copies of the clones; logs/ft01_smoke*.log)
Command: `train_ppo_baseline.py --resume <clone> --timesteps 20000 --n-envs 8 --seed K --discard-menu --discard-draws 6
--actions 640 --seed-in-prefix --subproc --shop C --shop-pool P --torch-threads 1`.

| Setup | steps/s per run (incl. PPO updates) | box total |
|---|---|---|
| 1 run, shop pool 0 | 16 (rollout alone 20.7) | 16 |
| 1 run, shop pool 2 | 23 | 23 |
| 1 run, shop pool 4 (run08's setting) | 29 | 29 |
| 2 runs side by side, pool 4 | 21 / 21 | 42 |
| 3 runs side by side, pool 4 | 16 / 16 / 16 | 48 |

- Far below the advisor's 50-90 estimate and its 40 steps/s line. Two expensive parts add up, neither measured
  apart here: the discard menu (run09m without it ran about 630 steps/s on this box, run10 with it 72-117) and shop C
  valuing 32 sampled hands per board (9.2 shop visits and 22.9 scripted shop steps per 49.6 agent steps; training mean
  ante 3.6). The pool scaling (16 -> 29 as the shop's hands spread over helpers) says the shop is a large share.
  Not profiled; a profile would decide whether a speed-up is worth trying. A PPO update costs about 53 s of each
  4,096-step window at pool 0 (window 16.3 vs rollout-only 20.7: 251 s vs 198 s).
- One run is lockstep-bound: load 1.9-2.8 on 8 cores, each env worker about 20% busy.
- Peak memory 0.90-0.93 GB per trainer (plus workers, about 0.19 GB each): three runs fit in 14.5 GB.
- **Determinism**: seed 1's policy after 20k steps is bit-identical (policy.pth sha256 6deec536...) at pool 0, 2 and 4
  and alone, two-lane or three-lane. Pool and lanes are infrastructure only.

Cost of N steps per seed: 1M = 9.4 h alone / 17 h for three side by side; 2M = 19 h alone / 35 h for three side by
side. Plus panels (a 300-seed + C panel took about 30 min at 6 workers in gapw01; at 2 workers beside training about
1.5 h, and it slows training).

## 3. First contact of PPO with the clone (smoke, seed 1, five updates)
approx_kl 0.0064 / 0.0069 / 0.0068 / 0.0063, clip fraction 0.061 / 0.053 / 0.059 / 0.046 (run09/run10 stop lines 0.02
/ 0.15; run10 at 5M ran 0.010-0.012 / 0.085-0.089), explained variance 0.63 then 0.59 (the critic fitted to the
teacher's returns predicts this policy's returns well), entropy loss -1.20 to -1.27 (run10 at 5M: -0.98 to -1.03),
training mean ante 3.39 -> 3.58, dead ends 0, truncations 0. No sign of a destructive first update at lr 3e-4.

## 4. Tooling the plan needs (none written yet)
- Panel registration: `scripted_shop.py` and `reevaluate.py` know gapw01 (`RECIPE_FLAGS`, `ROWS`) but not ft01, and
  `scripted_shop.CHECKPOINTS` has only 2M and 3.35M. The checkpoint callback saves every 50k steps
  (`ckpt/ppo_<step>_steps.zip`), so a 500k / 1M tag only needs registering.
- Batch-2 agreement on a PPO checkpoint: `agreement_readout.py --run` wants a train_bc folder (`final.zip`,
  `bc_log.json`); a `--model` path override (the clone's folder still names the games it trained on) is needed.
- `--lr` on resume: only if the KL gate fires.

## 5. Reference numbers the verdict will sit beside (panel, greedy, + shop C, per_seed.csv)
gapw01_sK + C 10.97 / 10.75 / 10.49 (the baseline); run07_sK + C copies-mean 11.44; run08 + C 11.54 / 11.28 / 11.35;
lookahead + C 13.09. Three-copy half-width about 0.29-0.34 (gapw01); per-seed about 0.50.

## 6. Where the time goes (cProfile, 1 env, DummyVecEnv, shop pool 0, 1,024 steps; `/tmp/ft01_prof.out`, logs/ft01_prof.log)
Of 172 s inside `learn` (profiler overhead included): env steps 162.5 s, of which shop C (`scripted_shop._decide`,
511 calls) 136.1 s = **79%**, nearly all in `pure_score` / jackdaw `score_hand` (228k hands scored; `_pickle.loads`
15.9 s of copying); the discard menu (`discard_menu.compute_discard_menu`) 22.2 s = 13%; the slot head's forward pass
5.0 s = 3%; the two PPO updates 7.6 s. The slot head is not the bottleneck. A faster shop must stay bit-identical to
the panel's arm C (`tests/test_scripted_shop.py` checks boards and whole games), which makes it a tooling project of its
own; more pool helpers per run is the cheap lever (pool 0 -> 2 -> 4: 16 -> 23 -> 29 steps/s).
