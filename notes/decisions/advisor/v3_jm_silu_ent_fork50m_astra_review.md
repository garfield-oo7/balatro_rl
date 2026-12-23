# GPT-6.3-Astra Pre-Launch Blocker Review — `v3_jm_silu_ent_fork50m` (Option B)

- **Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`) — read-only
- **Reviewed commit:** `eac97f8f` on branch `v3-jm-silu-ent-fork50m`
- **Date:** 23 Dec 2026
- **Verdict:** `BLOCK` -> All 3 blockers + 1 shell nit fixed and verified before merge/launch.

## Findings & Resolutions

1. **Incorrect training seed 3 parent manifest hash** (`notes/decisions/v3/jm_silu_ent_fork50m/prereg.md:27`)
   - Finding: Typo in `v3_ent100_jm200_s3/manifest.json` sha256.
   - Fix: Corrected to exact sha256 `426cfd8643715cc81a6eba97465e51b4f807a6431441bca59e4d6b6577648d43`.

2. **Move probabilities silently round to zero under FP32 cancellation** (`scripts/v3_train.py:567`)
   - Finding: `1.0 - exp(lse_real - lse_legal)` lost small move probabilities (`~5e-10` on restored `s1` observations) to `0.0`.
   - Fix: Compute `move_mask = masks & ~real_mask`, `lse_move = vp._masked_lse(logits, move_mask)`, and `p_move = exp((lse_move - lse_legal).clamp(max=0.0))` guarded by `has_mv_legal`. Verified with a unit test at `p_move ~ 1e-10`.

3. **Fork cumulative throughput includes inherited steps** (`scripts/train_ppo_baseline.py:169`)
   - Finding: `balatro/steps_per_sec_cum` divided total `num_timesteps` by elapsed time without subtracting starting `num_timesteps` at `_on_training_start`, overstating throughput by ~33% on a 50M->200M fork.
   - Fix: Capture `self._t0_steps = int(self.num_timesteps)` in `_on_training_start` and divide `(self.num_timesteps - self._t0_steps)` by elapsed time.

4. **Heartbeat shell variable expansion nit** (`notes/decisions/v3/jm_silu_ent_fork50m/launchers/guard.sh:86`)
   - Finding: `s$k_sell=` expanded `$k_sell` instead of `${k}_sell`.
   - Fix: Changed to `s${k}_sell=${sg_k}`.

## Verified Checks (from Astra)
- Loaded all three actual 50M checkpoint ZIPs and `.resume.pkl` bundles; verified ledger hashes, Adam state, VecNormalize stats, RNG restoration, and exact replay of all 24 in-flight games.
- Parsed smoke and production flags against actual parent manifests; LR continuity, entropy schedule, recovery flag compatibility, and `v3_eval.py` admission passed.
- Simulated checkpoint crossings and pruning; both 100M and 150M milestones survive for every copy.
- Confirmed native `SellJoker` counting, compact obs handling, Torch RNG invariance, and parameter-version invariance in `phase_diagnostics`.
- Recomputed lost-blind statistics from the completed parent panel (585 / 631 / 587 lost blinds; all 3 agent names matched).
- Shell syntax (`bash -n`) and plist validation (`plutil -lint`) passed.
