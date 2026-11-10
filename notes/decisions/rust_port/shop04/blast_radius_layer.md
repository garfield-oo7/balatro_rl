# Blast radius: the shop04 Spectral layer (before the build, 10 Nov 2026)

**Change.** New `scripts/spectral_layer.py` (a `VecEnvWrapper` over `NativeVecEnv`: after each policy vector step it
drains scripted steps per env with `step_one`, splices the observation, sums rewards into the policy transition, ends
and resets an env whose scripted step ends the game); two new `NativeVecEnv` methods; trainer flags `--spectral-nudge`,
`--pack-rules` and a layer sidecar per checkpoint; evaluation arm `AS` (arm A plus the pack rules) in `play_seed`, with
the rule version in the panel cache identity.

**The fact it is safe because of** (proven to step 2 here, to step 4 by the layer's tests):
the control arm shop04c and every existing evaluation arm never enter the new code. shop04c trains with shop03's flags
and no layer; `play_seed` branches only when `ARMS[arm]["pack_rules"]` is set, and `identity()` adds the rule field
only for such arms (arm A caches stay valid). For shop04s, the scripted reset is the vector's own autoreset:
`vector.rs` `step` calls `env.reset(None)` on the same `NativeEnv` that `reset_one(i, None)` resets, and the vector keeps
no per-env state of its own (Mac test: step_one + reset_one equals the vector step).

**Checked and cleared.**
- Masks: MaskablePPO reads them from the env at the start of each step (`sb3_contrib/ppo_mask/ppo_mask.py:227-228`,
  `common/maskable/utils.py:16-17`, `env_method` forwarded by `VecEnvWrapper`, `base_vec_env.py:419-420`), so a drained
  env's next mask is fresh; the stored action, mask and log-probability are the policy's (`ppo_mask.py:230,261-269`).
- Timeout bootstrap: `ppo_mask.py:249-258` reads `infos[i]["terminal_observation"]` and `TimeLimit.truncated`; the layer
  sets both for a scripted cap truncation, with `truncated and not terminated` (`native_vec_env.py:161`).
- Engine facts (official wheel probe, `/tmp/probe/p3.py`): OpenBooster is legal only when affordable (money 3: no opens;
  money 50: all four); the open pack's `pack.kind` is `Spectral` / `Celestial` from the booster; The Soul's pick is
  legal with a free joker slot and absent from the legal actions at full slots. Booster cost: `costs.cost`.
- Gate scripts take START as an argument (`shop02_checks.py:117`); the drift readout compares with shop02_sK
  (monitoring only, unchanged meaning: drift from the shop02 trunk).
- `play_seed` has 27 call sites; none passes the new arm.

**Risks kept.** (1) Episode statistics: the native RunWrapper counts scripted steps as agent steps (`run/agent_steps`,
action shares): disclosed; the layer reports policy and simulator steps separately. (2) Speed: one snapshot per shop
step in nudged games and per pack step with rules on (0.73 ms each, Mac probe): measured in the smoke. (3) Recovery:
a missing or mismatched layer sidecar must refuse `--resume` (test). (4) The engine's 600-step cap counts scripted
steps (`env.rs:241`); shop03's games used at most 185 steps.
