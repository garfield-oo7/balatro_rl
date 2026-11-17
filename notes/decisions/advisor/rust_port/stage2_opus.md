# Stage 2 council, round 1: Opus 5.5 review

Reviewer: Claude Opus 5.5 (`claude-opus-5-5`), 9 Nov 2026. Brief: `stage2_brief_r1.md`. Commit reviewed: 87c0b73
(`git diff 5066526 87c0b73 -- scripts tests`). Plan sha256 checked: `3ea36fa8...04d1be`, matches the freeze.
Limits kept: read-only apart from this file, `taskset -c 7`, no panel or pilot seeds, no commits, no sub-agents. The
built-in advisor tool was consulted once, before writing.

## Verdict: AGREE WITH CHANGES

Nothing I found blocks Stage 2. Every test in the plan row (plan:159) is present and passes or is covered by a
recorded decision I accept. I found no unexplained mismatch. The three changes below are small and should land
before the gate is recorded as passed. The refinements can wait for later stages.

**Required changes (before the gate is recorded):**

- **C1. Fail on skips at gate runs.** About 30 gate tests skip when their tmpfs data is absent (list in Q5). Strict
  mode (`JRU_P1_STRICT=1`) only tightens the P1 allowlist (`tests/test_rs_p1_replay.py:271`). It does not turn a skip
  into a failure. The zero-skip evidence is one log, `/tmp/jru/suite_s2_final.log` (398 passed, 0 lines with "skip").
  That log is on tmpfs, and so is the data. Add a gate switch: either a `tests/conftest.py` hook that fails any skipped
  `test_rs_*` test when `JRU_GATE=1` is set, or let `JRU_P1_STRICT=1` do it. Then record the gate run with the switch
  on. As an alternative, record this as a Stage 3 obligation with a named owner. Stage 1 already asked for "zero skips
  at gate runs", and today only discipline enforces it.
- **C2. Correct the face-down coverage statement in `stage2.md`.** The results row says the minimums "800 / 50 / 4" are
  met with "1,158 / 305 / 4". The 4 face-down states are the four injected SWAP states (751201-751204). The
  regenerated walks hold **0** natural face-down hand states. I counted the honest golden files: 2,151 records, 4 with
  a `facing: back` hand card, all at `step == -1`. The frozen panel walk had 5 natural states plus 4 injected
  (`notes/decisions/jackdaw_upgrade_facts.md:109`). The minimum is met, but by injection alone. Say so, and name the
  natural face-down evidence: the engine-chosen 2.3 fixtures (Wheel, House, Mark, Fish), the step 11 T at 760014, and
  decision 18's 120 game-over fixtures.
- **C3. Fix two wording items.**
  - Decision 9 cites "Lua `card.lua:1467-1474` is the shared Wheel/Ectoplasm/Hex target pool". Those lines are where
    the pool is used. The pool is built at `card.lua:4209-4224`, with no debuff test. `notes_9_10.md` and
    `test_rs_rulefix_debuffed_targets.py:5-7` already cite both.
  - The commit message and the Q5 claim say "one state-diff definition". That holds for `norm_ids`, `IGNORE` and
    `CLASSES` in `test_rs_support.py`. It does not hold for the comparison code itself: `tests/test_rs_convert.py:75-103`
    (`tdiff`) re-implements `matched_diff` (`tests/test_rs_support.py:401-445`) without the skips, line for line.
    Either fold it into `matched_diff(..., skip=False)` or state the exception.

**Refinements (later stages may settle these; none affects a Stage 2 number):**

- R1. `tests/test_rs_obs_compat.py:146-148` holds a dead `pytest.skip` and dead `if paired` branches. The assert at
  `:127` already fails when the Stage 1 data is missing. Delete them, so no reader thinks the attribution check can be
  skipped.
- R2. The speed table runs on random Ante 1 play (8.8 steps per game, 2 random boards in 3,942). A random board costs
  13.3 ms on Rust against 0.76 ms on 42404f6, a 17x gap; a deterministic board is 5x. With a trained policy, more
  boards hold jokers, so the ratio is likely below 0.19-0.25x. Before the owner decides on retraining or on the
  optimisation step, measure the same table on a checkpoint-driven trajectory (C's run07_s1 and run10_s1 drivers). Also
  put the Stage 7 cost on the owner page: the plan forecasts 30-40 h (B) or 80-120 h (A) for retraining, and the env is
  up to about 4x slower (`notes_11_13.md:262-263`). I found neither "retrain" nor a Stage 7 figure in
  `stage2/explainer/index.html`.
- R3. Mapping regexes are copied in three places: `tests/parity/convert.py:467` (`MAPPING_PATHS`),
  `tests/test_rs_convert.py:36` (`PATHS`, which deliberately widens B and I), and `tests/test_rs_obs_compat.py:100`
  (`LAYER_PATHS`). Add one test that pins the copies to the source, so the copies cannot drift apart.
- R4. The attribution in decision 14 is weak on purpose: it shows that a differing case's snapshot moved on some
  B/C/D/H path, not that this path caused the column difference. The strong half is that every column outside
  `REBUILT_COLS` is equal on all 2,251. I accept the pair. Stage 3 should not reuse the weak form as evidence for a
  new class.
- R5. `tests/test_rs_feat_ported.py:78-85` (`test_feature_cost_is_small`) is a wall-clock assert, under 5 ms per
  `compute_features` call, in the gate suite. The speed table's median is 3.06 ms (`notes_11_13.md`), so the bound
  leaves 1.6x of headroom. On this box today (load 10-11 on 8 cores, CPU at about 1.4 GHz, `Game.to_dict` at 6.35 ms
  CPU against 1.26 ms in the speed notes), it failed in my suite run and in three solo reruns, at 39.6-40.7 ms wall
  and 19.9 ms CPU per call. That is load, not a code fault: the same commit passed in the coordinator's run. Measure
  CPU time (`time.process_time`) with a wider bound, or move cost checks out of the pass/fail gate into the speed
  table. Otherwise a gate run on a loaded box fails for a reason unrelated to parity.

## 1. Gate (plan:159)

| Row item | Present and passing? | My reading |
|---|---|---|
| A on the regenerated golden walks | Yes: `test_rs_feat_legacy.py:29`, `test_rs_honest_gate.py:30`, swap states `:47` | Per-combo totals, bounds and dollars, `mismatch_reasons`, menus, hand summary, `menu_hidden`, `global`, `hand_card`. Differences come only from `dna_held_copy` (3) and `red_seal_held` (7 combos, dollars only). Pinned counts carry their attribution (each class is named in the assert). |
| Golden counts (decision 6) | Accepted | The row's 2,357 + 2,353 are the panel walks; the row itself says "non-panel seeds", so other counts follow. The frozen tests' minimums (`test_pure_score.py:98`, `test_honest_view.py:172-173`) are the right carry-over. See C2 for the face-down minimum. |
| "Every field `Scorer.bounds` returns", per decision 1 | Yes | `COMPARED_FIELDS` has 11 fields with `saved` (`rust_score.py:199`). The golden gates score with `full=True` (`test_rs_feat_support.py:128-131`), and `field_eq` for `saved` needs a real bool (`test_rs_score_support.py:95-96`), so a `None` cannot pass. `breakdown` raises `NotProducedError` (`rust_score.py:248-250`). `saved` is True only on the 22 `stage2_saved` fixtures. The golden walks reach no saving state: I counted 10,572 honest and 5,275 legacy golden answers with a `saved` field, all False. And the fixtures check their own claims on 42404f6 first (`test_rs_score_saved.py:48`). |
| Discard-menu intermediates | Yes: `test_rs_discard_gate.py` | 396 / 396 native-lockstep states: seeds, draws, drawn cards, 27,129 low totals, `best_low`. The committed `discard_menu.pkl` random part is equal on 133 / 133. |
| Discard fixtures (Blue, Steel/Stone, Driver's License, Acrobat/Dusk, enhanced draws) and rare cases | Yes | Differences come only from `dollar_buffer` (44 / 44), `ox_matador` and `crimson_stencil`. |
| Converter round-trip and field audit | Yes: `test_rs_convert*.py`, `check_convert.py` | Each mapping class shows with its mapping off and is gone with it on (`test_rs_convert.py:173`). The history mappings A, M, F and SF have a negative control that clears the history (`:192`, `:207`). Part B: 20 / 20 boards. |
| C on 300 non-panel games | Yes: `test_rs_c2_inplay.py` (driver B on four envs, plus two checkpoint drivers) | Coverage is limited to Antes 1-2 for driver B and Ante 6 at most for the checkpoints (decision 17). The plan asks for 300 games per env with the score check on, and that is met. The unreached rules (G40, G23, G27, The Ox, Crimson Heart) have step 9 reproducers. I accept this. |
| Honest-menu speed table | Present | The row asks for the table, not a threshold. See Q6 and R2. |

## 2. Coordinator decisions 2-18

| # | Ruling | Evidence I checked |
|---|---|---|
| 2 | Confirm | 42404f6's `hide_in_base_obs` recomputed `global[211:235]` with `encode_global_context(view)` over the face-up hand (frozen `honest_view.py:63-77`). The 42404f6 encoder already analyses `_face_up(full_hand)` (`env/observation.py:339-348`). The only column that uses `len(full_hand)` is [232] (`observation.py:937-941`). So the identity holds everywhere else, and decision 18's one-column scatter is exactly the remainder. |
| 3 | Confirm | `ORDER:<area>` is reported by `matched_diff` (`test_rs_support.py:437-441`). The discard menu indexes `Game.deck` in list order (`discard_menu.py:106`). |
| 4, 5, 7 | Confirm | Inference-only drivers. The seed blocks are disjoint from the panel and pilot seeds. |
| 6 | Confirm, with C2 | See section 1. |
| 8 | Confirm | Upstream `select.rs` `blind_select_build` rolls this ante's three hands only when `orbital_choices` lacks the ante, and runs at every blind-select entry. `tags.rs` reads `held.orbital_hand.expect(...)`. So the only state that cannot be transferred is a built blind select whose next action is a SkipBlind that awards an Orbital Tag. Later native blind selects roll for themselves. That is what `convert.orbital_skip_tag` plus `next_action` refuse (`convert.py:514-524, 600-614`). The refusal and four controls are tested on 42404f6 (`test_rs_rulefix_g40.py:65`), and the 15 offered-but-not-skipped rows are counted (`:81`). The native lockstep reproducer is the right replacement for the impossible transferred one. The Stage 3 obligation (`next_action` on every transfer-then-play caller) is correctly recorded. |
| 9 | Confirm, with C3 | Rule 1 lets the council admit a named Rust fix with a source line and a reproducer. Each of these has a switched-off control (Q3). |
| 10 | Confirm | Subsample: the 218-combo subsampler draws from the env's own generator, which no snapshot carries (`notes_678.md:123-127`). The menus are then compared on 42404f6's slots, so no value goes unchecked. Out-of-round `global`: see 14. |
| 11 | Closed | `test_rs_obs_compat.py` and `test_rs_harness.py` now load from `tests/parity/convert.py`. The only prototype use left is `check_convert.py:118-124`, which asserts that the final converter with every mapping off equals the prototype. That is a control, not a second converter. |
| 12 | Confirm | A Stage 3 obligation that keeps the tapes3 710071 t=22 case. |
| 13 | Confirm | Failing rather than skipping when the frozen checkout is absent is right. |
| 14 | Confirm, with R1 and R4 | `ObsCompat.installed()` is called only by the test-only `install_game` (`test_rs_support.py:295`). No production path reaches it, so the 863 cases are a property of the parity harness on installed states, not of native play. Every column outside `REBUILT_COLS` is equal on all 2,251. Stage 1's lockstep remains the evidence for the rebuilt columns. |
| 15 | Confirm | 42404f6 sets `saved` only when `gs["hands_left"] == 0` and the cumulative chips are below the blind (`engine/scoring.py:1003-1009`; debuffed hand `:578-583`). The legacy view keeps the live `hands_left` (≥ 1), so legacy never saves; the honest view lowers it by one (frozen `honest_view.py:83`). Rust's legacy board adds one and the play takes one away. The honest board is live, and the play takes one away. So both engines can only save on the honest and discard views, on the live last hand. That matches. The second clone with one more hand avoids Rust's round end. It must score exactly as the plain play and still be selecting a hand, or `BoundsRouteError` is raised (`rust_score.py:591-604`). The Acrobat and Dusk refusal fails closed, which is correct. The owner's debuffed Mr. Bones case and its control both pass. |
| 16 | Confirm the treatment, with R2 | See Q6. |
| 17 | Confirm | See section 1. |
| 18 | Confirm | Check against the code: 42404f6 [232] = face-up debuffed / face-up count (0 when none is face up). The port computes exactly that, in float64 stored to float32 (`honest_view.py:94`). `any_phase_hand` reads the hand through the env's per-step memo, and the K2 test asserts at most one read per step in every stack (`test_rs_feat_legacy.py:64-99`). |

## 3. Admission

I read these Lua 1.0.1o lines myself in `/tmp/balatro_src_1.0.1o`:
- Red seal: `functions/state_events.lua:813`, `next(eval) and (next(effects[1]) or #effects > 1)`.
- Mime: `card.lua:3388`, the same test.
- G23: `card.lua:1470`, `pseudorandom('wheel_of_fortune') < G.GAME.probabilities.normal/self.ability.extra`.
- G27: `card.lua:1494-1497`, `ecto_minus` grows.
- Stencil: `card.lua:4203-4207`, which counts every Stencil and has no debuff test.
- Swashbuckler: `card.lua:4240-4247`, which adds every other joker's `sell_cost` with no debuff test. `sell_cost` is
  set at `:382`, independent of debuff.
- Wheel, Ectoplasm and Hex pools: `card.lua:4209-4224`, every editionless Joker with no debuff test.

Every Lua citation I read supports the stated rule.

Each row in `notes_9_10.md` holds the Rust, 42404f6 and Lua lines. Each test asserts the difference before it asserts
the switched-off equality, so a no-op switch fails. G26 and the crimson case also have controls showing that each half
of the switch is needed. G27 (`test_rs_rulefix_g27.py:38-43`), the debuffed targets (`test_rs_rulefix_debuffed_targets.py:61-65`,
plus the undebuffed control) and G23 (`test_rs_rulefix_g26.py:116-119`) each have a switched-off board that gives
42404f6's value. G40's evidence is a native lockstep, by decision 8.

**Admit all ten.** None needs to be held. The owner should be told what G26 means for the retrained recipes: run07 and
run10 learned with bare editions from Wheel, Aura, Ectoplasm and Hex. Stage 7 retrains anyway, so this is information
for the owner, not a question to answer.

## 4. Soundness

- **Board routes.** `Board` and `Scorer._board` use `clone()` + `replace_state` when the phase is unchanged, and
  `from_dict` otherwise (`rust_score.py:177-187, 515-529`). The Scorer never edits the phase, so production always takes
  `replace_state`. `test_rs_score_board.py` compares the three routes on the same snapshot. Each preview runs on a
  clone, so the board never advances.
- **NOPEEK.** 42404f6 consumes one seed per `_freeze`, that is, per `Scorer` build and per `pure_score` call (frozen
  `pure_score.py:184, 214, 229`), plus one per `best_low` call (`discard_menu.py:66-67`). `Scorer.bounds` consumes none
  (`:239-245`). Rust takes exactly one per `Scorer.__init__` (`rust_score.py:477`), and therefore one per `pure_score`
  and one per `best_low`. `test_rs_score_nopeek.py` asserts exactly one per call and equality with the 42404f6 trace,
  call for call (912 + 756 calls).
- **Bounds.**
  - High board: N = 1e9, so every chance effect is certain, and Misprint min = max. Python's high `_BoundRandom`
    forces every roll to fire, so the two agree.
  - Low board: N is the largest code-constant odds the played cards reach that the live odds make certain, otherwise
    1e-300. Each chance joker gets odds N if certain at the live odds, otherwise 1e308.
  - I walked the cases for normal = 1, 2, 4, 8 and ≥ 16. A stream edit happens only for the Lucky streams at
    4 ≤ normal < 15. The Glass edit can never fire, which is harmless.
  - `_check_rolls` replays each moved stream from its pre-state. It fails closed on more advances than the bound, on
    any roll of exactly 0.0, and on an edited roll below its threshold (`:634-652`).
  - `lucky_roll_bound` takes each retrigger source's own `extra`, so it handles Hanging Chad's value whichever it is.
    The bound is an upper bound guarded by the advance check.
  - The static deterministic class versus 42404f6's dynamic `low_rng.calls == 0` is tested (Q6).
- **Compatibility layer.** I checked The Hook × Matador specifically. 42404f6's `Blind.debuff_hand` resets `triggered`
  for any enabled boss before its checks (`engine/blind.py:226-230`), so a stale `triggered` from the previous real Hook
  play cannot pay Matador in a hypothetical. Rust's disabled Hook pays nothing either. `test_rs_score_compat.py:116`
  confirms equality. The Tooth: the legacy and discard views pre-charge, the honest view lets the engine charge, and only
  the exact honest patch is accepted (`rust_score.py:663-671`).
- **Stale `discards_left` memo.** 42404f6 writes the top-level key in exactly one place, `engine/game.py:671`, inside
  `play_hand`, as `cr["discards_left"]`. I grepped the whole package. Nothing between the press and line 671 changes
  the counter. `DiscardsLeftMemo.before_step` records `game.discards_left` before every PlayHand stepped through the
  wrapper and clears at reset (`rust_view.py:125-142`, `hand_features.py:263, 321`). That is an exact reproduction for
  every play routed through the wrapper. The Stage 3 obligation for scripted plays is recorded.
- **Converter mappings and history.** Covered in section 1. The history-dependent mappings have negative controls.
  `shop_free` comes from tape memory and is tested to persist until the next cash out (`test_rs_convert.py:207-219`).

## 5. Harness integrity

- **Skips.** These tests skip when their data is missing:
  - `test_rs_convert_data.py:25`, `test_rs_convert_g12.py:28`, `test_rs_convert.py:33`, `test_rs_convert_partb.py:27`;
  - `test_rs_discard_gate.py:29-30`, `test_rs_honest_gate.py:26-27`, `test_rs_feat_legacy.py:24-25`;
  - `test_rs_honest_facedown.py:35-36`, `test_rs_g12_obs.py:39`, `test_rs_rulefix_crimson.py:37`,
    `test_rs_rulefix_g40_native.py:35`, `test_rs_rulefix_support.py:36`;
  - `test_rs_score_bounds.py:16-17`, `test_rs_score_compat.py:17`, `test_rs_score_saved.py:26`,
    `test_rs_score_board.py:199`, `test_rs_t2_replay.py:36`, `test_rs_c2_inplay.py:50, 61`;
  - `test_rs_p1_replay.py:243`, `test_rs_aura.py:80, 126`, `test_rs_run_wrapper.py:276`, `test_rs_discard_recipe.py:174`.

  This is the C1 issue.
- **Early returns.** `test_rs_discard_recipe.py:103` and `test_rs_score_nopeek.py:71` return after their asserts or
  inside a helper. Neither is a vacuous pass.
- **Pinned counts.** Every pinned count I read carries its attribution: classes are named in the asserts, and
  `"combo_class|None" not in x` or `not any(k.endswith("|None"))` rejects any unnamed difference.
- **Controls.** Controls that can fail exist for the table class, the obs_compat class, C's acceptance, every mapping
  class, the history, the G40 refusal and every rule fix.
- **One converter.** Yes (decision 11 above).
- **One state-diff definition.** Not literally (C3).

## 6. Speed

The measurement is sound for what it measures: same trajectory hash on both engines and both machines, interleaved
repeats, spread of 1% or less, and the arithmetic closes (`notes_11_13.md:239-255`). The call-site probe correctly
withdrew the "10 `to_dict` per decision" reading.

The coordinator's treatment is right:
- The table is a row deliverable with no threshold.
- Sharing the avoidable reads is a design-internal fix. It is superseded by the score-with-edits work.
- That API, and any further optimisation, change the route. They belong in a plan amendment, gated bit-equal to the
  A, T and C outputs recorded here, before retraining.

Nothing about speed must be done before Stage 2 passes. R2 should be done before the owner's retrain decision.

## Suite run

My run: `OMP_NUM_THREADS=1 JRU_P1_STRICT=1 taskset -c 7 py-rust023 -m pytest -q -rfEs tests/test_rs_*.py
tests/test_fast_enumeration.py`, log at `/tmp/jru/opus_s2_review_suite.log`.

**Result: partial.** The run hit my session's 30-minute background limit and was stopped after 155 of the 398 tests,
up to `test_rs_honest_facedown.py::test_debuffed_share_scatter_and_its_control`. The box was loaded: load 10-11,
roughly 5x slower than in the speed notes. I did not restart it, because at that speed the rest would take about an
hour and a half.
- **154 passed.** They cover `test_rs_allowlist` through `test_rs_honest_facedown`, including:
  - the C acceptance (`test_rs_c2_inplay`);
  - the converter tests (`test_rs_convert*`);
  - the discard gate and recipe;
  - the legacy A gate (`test_rs_feat_legacy`);
  - `test_rs_feat_support`, `test_rs_g12_obs`, `test_rs_harness` and `test_rs_honest_facedown`.
- **1 failed:** `test_rs_feat_ported.py::test_feature_cost_is_small`, a wall-clock bound that fails under load (R5). No
  parity assertion failed.
- **No skip was reported** in the part that ran.

**Rerun separately:** `tests/test_rs_rulefix_*.py` and `tests/test_rs_score_saved.py`, same flags, core 7: **77 passed**,
no skip (43.8 s). So the admission reproducers and the `saved` fixtures behind Q3 and decision 15 are my own evidence.

**Not rerun by me:** the rest of the 243, among them the honest A gate, the rule-fix reproducers, the score tests (bounds,
compat, nopeek, saved) and the T replay. For those I rely on the coordinator's clean log, `/tmp/jru/suite_s2_final.log`:
398 passed, and grep finds no "skip".
