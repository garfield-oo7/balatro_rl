# shop26 Stage C build: design and work split (24 Nov 2026)

Build thread, branch `shop26-stageC-build`. The plan is frozen: `shop26/stageC_prereg.md` (sha256 d2e8fd03...) and
`stageC/freeze_receipt.md`; `rust_port/shop26_plan.md` v4.1 sections 4-9 where the prereg does not change them. This
note fixes the data shapes and file ownership so three workers can build in parallel. It changes nothing in the plan.

Base commit for the workers: 9db93b3e6 (`joker_order_rule`: `ANTES_AO1`, `in_scope(..., antes)`, `config(antes)`,
pure `decide(d) -> Decision(board, reason, choice, moves)` shared by `fire` and the training layer).

## W1: native scripted step, the training layer, T1-T7, T9 (owner of `native/`, `scripts/native_vec_env.py`,
`scripts/joker_order_layer.py`, the `--joker-layer` trainer flag)

- **Rust** `NativeEnv::step_scripted(a, sort_id) -> StepOut`. Guards, each a hard error (the lane stops): live game in
  the Shop phase; `a < table.len()`; `table[a]` is SwapJokersLeft (type 15); the entry is legal in the engine's base mask
  (not the idle-masked wrapper mask); the joker at the entry's index has `sort_id`; afterwards that joker sits one place
  left, the reward is 0 and the step neither terminates nor truncates. Semantics = the evaluation route's scripted step
  (`balatro_wrappers.RunWrapper.step` with `scripted=True` plus `play_moves`' `_max_steps += 1`): the full `step` stack
  (memo, ObsCompat with the swap's action type, table enumeration and its RNG, observation, shop rows, over-cap
  counter) except `run.before_step` (no agent step, no action count) and `R_STEP`; `base.max_steps += 1` first, so the
  cap is not consumed. `reset` restores `max_steps` to the configured cap. Python binding `step_one_scripted(i, a,
  sort_id)` (`py_vec.rs`), `NativeVecEnv.step_one_scripted` (`native_vec_env.py`). The policy mask stays the idle mask,
  `shop_swaps` stays off, the shop observation stays 62 columns.
- **Layer** `JokerOrderLayer(VecEnvWrapper)`, modes `ao1` (arms O, OT) and `record` (arm P: counts only, steps
  nothing). `step_async` keeps a **copy** of the actions. `step_wait`, before the vector step: for each env whose
  sampled action `a < len(table)` is NextRound in a shop with `jor.in_scope("shop", d, jor.ANTES_AO1)`, exactly one
  `jor.decide(d)`; each move plays through `step_one_scripted` (entry re-read by the moving joker's current index);
  the board must equal `decision.target_sids`; NextRound is re-resolved in the final table and must be legal in the
  agent mask; it replaces the action in the copy only. A `reset` between `step_async` and `step_wait` drops the queue.
  Per-episode counters go into the done step's info, then reset: AO1 exits, firings, changing firings, swaps, no-op
  reasons; copier exposure (agent shop buys and pack picks of Blueprint and Brainstorm, sales of them, shop exits and
  games holding one). One jsonl line per finished episode (env, deal name, counters) for readout 5. The manifest
  records the layer config, `jor.config(jor.ANTES_AO1)`, the module hashes and each env's first deal. The layer refuses
  to combine with the other layers (spectral, AM search, shop swaps, late starts).
- **Tests** (`tests/test_shop26c_native.py`): T1, T2 (charged steps 598/599, multi-swap exit, the 600th decision),
  T3 (the real rollout buffer), T5 (whole transition equals the evaluation route on the same live state, Ante 1 moving
  copier board and an Ante 3-8 board, reset between async and wait, a second env finishing normally, the next table
  draw), T6 (flag off: golden records of the native env at the shop19 F flags equal the base module's), T7 (`decide`
  on native snapshots equals the evaluation route's, Antes 1-2 and 3-8, 0 unreadable), T9 (illegal swap, stale sort
  id, NextRound missing each raise; the settled order equals the target).

## W2: the bank, the OT teacher, the probe tool (owner of `scripts/shop26_bank.py`, `scripts/shop_teacher.py`,
`scripts/shop26_probe.py`, the `--shop-teacher-*` trainer flags)

- **Bank** `shop26_bank.py`: derive the fit and probe manifests from the committed listing
  (`stageC/facts/out/ao1_k_rerank_list.json`, sha256 27c9887a...) with the frozen rule of
  `stageC/facts/scripts/bank_manifest.py`, byte-identical JSON; refuse unless the sha256s equal the receipt's
  (fit 1e30f81c..., probe 9d7c85f1...) and the floors hold per lineage (40 fitting Blueprint trades, 20 full-board pairs,
  10 full-board probe paths). Labels load from the Kk side files under a given out root (read-only; Linux
  `~/personal_projects/balatro_rl/jobs/shop26/run/out`, never written): observation, full mask, row, kind, copier, ante,
  with each `obs_sha` recomputed and the row legal in its mask.
- **Teacher** `shop_teacher.attach(...)`: after each PPO `train()`, while completed updates <= 195, one step of masked
  cross-entropy of the labelled row over the saved full mask, coefficient 1.0, batch `min(256, n)` drawn without
  replacement in a fixed seeded order; every batch at least half Blueprint rows and at least one Blueprint sale and one
  Blueprint buy row. Off from update 196 (test). Logged per update: loss, KL of the teacher step on rollout states,
  agreement by copier, decision type (direct, sale, buy) and ante band (1-2, 3-8). Refuses `--resume` (restart from the
  parent only).
- **Probe** `shop26_probe.py`: for a checkpoint (bound to its sidecar's completed update count) and a lineage, per
  AO1-consistent full-board Blueprint probe path P(K's sale | saved obs, mask) x P(buy | saved post-sale obs, mask); the
  median per copy for (took) >= 0.05 and (stayed) >= 0.01 and >= 10x P; direct buys and Brainstorm descriptive. The
  saved-state check (prereg section 6) runs first: `shop26_stage_b.Rebuilt` reproduces each used label's observation
  sha256, mask and table, and `sale_reaches_buy` each used probe path.

## W3: evaluation arms, the Blueprint recorder, the AO1 parent scan, the Stage C admission (owner of
`scripts/rust_scripted_shop.py`, `scripts/rust_shop_panel.py`, `scripts/shop26_stage_c.py`, `tests/test_ao_rule.py`,
`scripts/ao_check.py` if it needs changes)

- Arms carry `ao=True, ao_antes=jor.ANTES_AO1`; the controller passes the scope to `jor.in_scope`; the panel identity
  writes `jor.config(scope)`. Existing arms keep Antes 3-8 with byte-identical firings and identities (T8).
- The evaluation arm (P, O, OT alike) adds the Stage C recorder (prereg 5.1, 5.3): acquisitions by sort id (shop buy or
  pack pick, phase, blinds completed), sales of copiers (with a board snapshot just before the sale, its live target
  on the actual order and under an immediate AO1 exit), live blind entries (`jor.COMPAT` target on the actual order),
  at every shop decision holding a Blueprint its current target and its AO1-exit target, and the per-deal first
  Blueprint opportunity with plan 3.3's eligibility test (`copier_trade_rule`), followed by sort id to purchase, loss
  from the shelf or exit; per-visit counts and Buffoon-pack picks beside.
- The AO1 parent-scan arm: Stage B's AO26 scan with AO1 scope and K ranked in AO1 order (see
  `stageC/facts/scripts/ao1_k_rerank.py`), giving each deal's first eligible K exit and its stratum. Stage B's AO26
  and every s26 fence stay as they are.
- Admission: an explicit Stage C route in `rust_shop_panel.py` before the generic `--deal-list` path; a manifest binds
  the stage, expected cells, model and code sha256s and the ordered deal lists, with stage-specific deal blocks
  (C1 971000-971999 + 973000-973999; AO1 probe-block scan and screens 925500-926999; C2 parent scan 934000-938999;
  C2/C2-O 939000-939999 + 974000-974999; a fixture block distinct from all of them). Accepted and refused crosses
  with Stage B are tested; recording needs AO evidence (`ao_check`).

## Shared files and merge
`scripts/train_ppo_baseline.py` gets two small, separate additions (W1 `--joker-layer`, W2 `--shop-teacher-*`); the
build thread merges them. No worker edits another's files. The lane script (shop19_mac_lanes.sh pattern, three arms,
`--keep-ckpt 2 --keep-ckpt-at` parent + 250k, 499,200, 500k, 750k) comes after the merge.
