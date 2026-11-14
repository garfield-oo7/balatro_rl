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
  `--late-starts <bank_K> --late-frac 0.5` (section 4).
- **shop13c_sK**: the same +1M without the flags (the plain trainer, flag-absent path unchanged), same seed, flags,
  training-deal naming scheme and module (the treatment's extra seeded resets shift its fresh deals, section 4).

## 3. The bank (training deals only)
- Copy K's start model (shop12c_sK final) plays fresh numeric deals 13,000,000 + K x 100,000 + j (j = 0..9,999; never
  the panel 100000-100299, never shop12's label deals 31K000-31K599, never the training deals `TRAIN{seed}x{i}_n`),
  greedy, no AO, on the trainer's own vector env (`train_ppo_baseline.native_vec_env`, the lane's flags). The recorder
  notes every blind-select decision from Ante 4 on; one per game is drawn uniformly (RNG seeded by K and the deal);
  games that end before Ante 4 give none. Unfiltered by outcome. A bank entry is (deal, the actions up to that
  decision, its ante, the state hash there).
- Size: 10,000 games per copy, so no entry is used twice (1M policy steps at 50% late starts is about 6,700 late
  starts). Running out stops the lane (stop rule). The bank's ante histogram is reported.

## 4. Restore: deterministic replay, no `native/` change (amended before any review, 14 Nov about 15:30 SGT)
- A late start is a replay on the same env: `reset_one(i, deal)`, then `step_one(i, a)` for each recorded action. With
  obs v2 the table RNG is a constant at every reset (S9, `native.rs` reset), so the game, the base counters and the
  whole wrapper state (blind and step counters, the observation's round record, memo, score check) are exactly those
  the recorder saw. The spike (section 1) showed that injecting a snapshot misses the wrapper state; replay avoids it.
- Every restore compares the state hash with the bank entry's and stops the lane on a mismatch (the exact-replay gate
  on every late start, not a sample).
- Training hook (`scripts/late_starts.py` `LateStartLayer`, a VecEnvWrapper like `spectral_layer.SpectralLayer`, used
  only with `--late-starts`): after each vector step, for every env whose game ended (autoreset done in Rust) a draw
  with probability 0.5 (a hash of the training seed, the env index and its episode number) replaces the fresh game by
  the next unused bank entry; the observation row is spliced, `reset_infos[i]` replaced, the ended game's
  `terminal_observation` and info untouched. Replayed steps are not policy steps (the budget counts policy steps). A
  seeded reset advances the env's deal counter, so the treatment's fresh games use other training deals than the
  control's (both training-only).
- Counters are the replayed game's, so the reward pays only blinds beaten after the start, the 600-step cap counts from
  Ante 1, and the stop rules S1-S3 read whole-game counts in their reference and check windows alike.
- The layer logs every late start (env, episode, bank index, ante) and every episode end (late or not, policy steps);
  a recovery (`--resume`) continues after the highest bank index in the log.

## 5. Evaluation and rule
Panel 100000-100299, greedy, obs v2: 2 arms x 3 copies x arms A and AO = 12 cells (`rust_shop_panel.py --agents
shop13l_sK+ov2 shop13c_sK+ov2 --arms A AO`), every game from Ante 1.

- **Exposure gate (before the verdict):** in every shop13l copy at least 25% (AM1: 0.15, section 8) of training steps are taken in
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
1. `scripts/late_starts.py` (bank recorder, layer) and trainer flags `--late-starts DIR --late-frac P` (absent by
   default), with unit tests and the **exact-replay test** (hard gate): on 10 non-panel deals a game restored by replay
   continues identically to the original (state hash, observation, reward, terminated/truncated, mask at every step).
2. No clean-clone regression: `native/` and the observation code are unchanged (AGENTS.md tests rule).
3. Pins: start models (shop12c finals) and the module sha256 (the shop10 pinned module, unchanged).
4. Smoke: one shop13l and one shop13c lane at about 100k steps on a small bank; it starts, saves, passes its gates,
   logs late starts and records provenance.
5. Banks (3 x 10,000 source games; usable entries reported), then two waves of three lanes (shop13c, then shop13l), then the 12-cell panel, validity,
   record, readout.
Reviews: Sol at this plan (one round; block only on what makes a number wrong) and at the result.

## 7. Stop rules
- The exact-replay test fails on any deal: no training; diagnose.
- A lane's S1-S3 fire, a gate fails, or the bank runs out: stop that copy, report, no silent replacement.
- Validity fails (a cell not 300 deals once each, a masked action taken, a dead end, a truncation, an identity off its
  pin): INVALID RUN.

## 8. Amendment AM1 (14 Nov 2026, 15:28 SGT, campaign row 07:28:04Z; smoke data only, no panel data; before the production start 15:33 SGT)
The smoke (copy 1, 102,400 steps) measured late-started games at 32.0 policy steps on average against 103.0 for fresh
games (712 and 771 episodes): at `--late-frac 0.5` (Round 14 Q4, unchanged) the designed share of policy steps in
late-started games is about 32 / (32 + 103) = 0.24 (smoke: 0.223). The 25% exposure threshold of section 5 rested on an
assumed late-game length and cannot be met by a correctly working layer. The gate threshold becomes **at least 0.15 of
policy steps in every shop13l copy** (a layer firing half as often, about 0.13, fails); the readout prints the
late-episode share and the mean late and fresh lengths beside it. The treatment is unchanged. Dose stated plainly:
half the training games start late, about a quarter of the training steps.
The smoke stopped for a configuration error (gates must sit on the 50k checkpoint grid: GATE_EVERY 51,200 is off it);
it is rerun in a fresh clone at the final code with GATE_EVERY 50,000 and must end ALLDONE (this supersedes the
campaign row saying the smoke would not be rerun).
