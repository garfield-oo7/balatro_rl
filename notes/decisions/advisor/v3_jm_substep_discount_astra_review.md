# Pre-launch review of b54a15b8

**Blocker 1. Batch 1 cannot score any V3_DEV games.** Both discounts in `notes/decisions/v3/jm_silu_disc/launchers/batches.tsv:2` enter the training manifest through `scripts/train_ppo_baseline.py:571-574,1080`. Neither appears in `scripts/v3_eval.py:308-313`. When `copy_spec` checks the launch and recovery entries at `scripts/v3_eval.py:414-416`, `manifest_arm` exits at lines 320-322. This stops `notes/decisions/v3/jm_silu_disc/launchers/eval_batch.sh:24` before panel validation.

I passed the parsed Batch 1 arguments through `check_args` and then `manifest_arm(vars(args), "Batch 1")`. The trainer accepted them. The evaluator rejected both `jm_substep_gamma` and `jm_substep_lambda` as unknown.

Add both keys to `TRAIN_ARGS` and cover the discounted no-AO manifest in `tests/test_v3_eval.py:375-377`. Verify it selects `V3` and keeps `joker_moves=True` in the environment flags.

VERDICT: BLOCKED (1 blocker)
