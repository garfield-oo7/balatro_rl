# shop13 plan: late-game training starts on the shop12c finals (obs v2)

Thread "shop13 next pass", 14 Nov 2026. Round 14 decided by recommendation (`notes/decisions/owner_questions.md`, Round 14).
Never a reward term: the reward table, the network and the evaluation are unchanged; only where some training games
begin changes.

## 1. Facts (checked 14 Nov 2026)
- Runs end in Ante 5-6 (517 of 900 shop10v+AO games, `rust_port/shop12/owner_play/`); a +1M continuation spends most of
  its steps in Antes 1-4, which every copy already clears about 11 of 12 blinds of (shop12 readout, Antes 1-4 blinds).
- shop12 closed NO MEASURED READING (teacher +0.097 +/- 0.310); Sol's next-pass note 9 (`advisor/shop12_eval_sol_r1.md`):
  late-game starts with the plain comparator, panel from Ante 1.
- Restore spike (`rust_port/shop13/build/restore_spike.py`, `spike_out.json`, model shop12c_s1, deals 990001-990012):
  11 games reached an Ante 4 blind select; restoring the engine snapshot into a fresh env and replaying the same actions
  gave 0 state-hash mismatches over 32-73 steps each (through the next blinds and shops), so the engine snapshot carries
  the full game including its RNG. The existing API did not restore the wrapper's carried state (`base.ep_blinds`,
  `ep_max_ante`, `step_count`, `last_action_type`; `wrapper.memo`, `obs_compat.rec.*`, `run.*`, `score_check.*`): the
  observation differed and the reward was +2.98 instead of -0.02 at step 0. All of it is serde-serialisable
  (`native/.../state.rs`), so one native setter restores it.
- Costs (shop10-12): training 21 min per wave of 3 lanes; 12-cell panel 26 min at W=12; a greedy game about 2 s.

## 2. Arms
- **shop13l_sK** (K = 1-3): shop12c_sK/final.zip continued +1M steps on obs v2 with shop12c's recipe and flags, plus
  `--late-starts <bank_K> --late-frac 0.5`.
- **shop13c_sK**: the same +1M without the flags (the plain trainer, flag-absent path unchanged), same seed, flags,
  deal streams and module.

## 3. The bank (training deals only)
- Copy K's start model (shop12c_sK final) plays fresh deals with prefix `LATE{K}_` (never the panel 100000-100299, never
  the training prefixes), greedy, no AO. At every blind-select boundary from Ante 4 on the full state is saved:
  engine snapshot, `wrapper_state_json` (base counters + wrapper state) and the table RNG. One boundary per game is
  drawn uniformly (RNG seeded by K); games that end before Ante 4 give none. Unfiltered by outcome.
- Size: enough games that every late start uses a different state (about 1M / 105 steps x 0.5 = about 4,800 starts per
  copy; bank 6,000 per copy). A state is never reused; running out stops the lane (stop rule).
- The bank's ante histogram is reported.

## 4. Restore (native, the only `native/` change)
- `NativeVecEnv.restore_one(i, snapshot, state_json)`: env i's game from the snapshot (`Game::from_snapshot`), the base
  counters and wrapper state from the JSON, the table RNG; `seed_prefix` and `episode_count` stay env i's own. Returns
  env i's observation and info as a fresh reset would.
- Training hook (`native_vec_env.py`, used only with `--late-starts`): after each vector step, for every env whose game
  ended (autoreset done in Rust) a draw with probability 0.5 (own RNG, seeded from `--seed`) replaces the fresh game by
  the next unused bank state; the returned observation row and `reset_infos[i]` become the restored ones;
  `terminal_observation` is untouched. Masks are read from the env after the swap.
- Counters are restored, so the reward pays only blinds beaten after the start, the 600-step cap counts from Ante 1, and
  the stop rules S1-S3 read whole-game counts in both their reference window and their check windows.
- Per rollout the hook logs: episodes ended, late starts made, steps taken in late-started games.

## 5. Evaluation and rule
Panel 100000-100299, greedy, obs v2: 2 arms x 3 copies x arms A and AO = 12 cells (`rust_shop_panel.py --agents
shop13l_sK+ov2 shop13c_sK+ov2 --arms A AO`), every game from Ante 1.

- **Exposure gate (before the verdict):** in every shop13l copy at least 25% of training steps are taken in
  late-started games (from the hook's log). Below it in any copy: INADEQUATE EXPOSURE, no verdict.
- **P (primary):** shop13l+AO minus shop13c+AO, blinds beaten, deal-paired copies-mean, 95% CI 1.96 x sd / sqrt(300)
  (`logs/shop01c_primary.py`), per-copy differences beside it. HELPS: lower end above 0 and the loophole review clean;
  HURTS: upper end below 0; else NO MEASURED READING. **Expected half-width about 0.31** (shop08 0.305, shop10 0.31,
  shop12 0.310): HELPS needs about +0.31; NO MEASURED READING is the likely outcome, stated before data.
- **Descriptive (no rule):** arm A; Antes 1-4 blinds (does less early practice cost early play?); blinds from Ante 5 on
  among games that reach Ante 5; wins and the 18+ tail; final-ante histogram; shop action shares; vs the recorded
  shop12c+AO.
- What follows: shop14 = the owner's shop habits as a test-time rule (Round 14 Q9), whatever P says; HELPS also makes
  shop13l the base for shop14.

## 6. Build and run (minimum list, `notes/minimum_tests.md`)
1. Native setter + Python hook + trainer flags + bank recorder (`scripts/late_starts.py record`), with unit tests of the
   changed files and the **exact-replay test** (hard gate): for 10 non-panel deals, restore a saved state into a fresh
   env and replay the original actions; state hash, observation, reward, terminated/truncated and mask equal at every
   step to the original game.
2. Clean-clone regression (`native/` changed; shop10 `build/regression_run.sh` pattern): the golden records and the
   flag-absent vector env unchanged.
3. Pins: start models (shop12c finals) and the new module sha256.
4. Smoke: one shop13l and one shop13c lane at about 100k steps on a small bank; it starts, saves, passes its gates,
   logs late starts and records provenance.
5. Banks (3 x 6,000 games), then two waves of three lanes (shop13c, then shop13l), then the 12-cell panel, validity,
   record, readout.
Reviews: Sol at this plan (one round; block only on what makes a number wrong) and at the result.

## 7. Stop rules
- The exact-replay test fails on any deal: no training; diagnose.
- A lane's S1-S3 fire, a gate fails, or the bank runs out: stop that copy, report, no silent replacement.
- Validity fails (a cell not 300 deals once each, a masked action taken, a dead end, a truncation, an identity off its
  pin): INVALID RUN.
