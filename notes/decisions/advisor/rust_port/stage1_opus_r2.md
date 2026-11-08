# Stage 1 council round 2: Opus 5.5 review (env layer of the jackdaw Rust port)

Reviewer: Claude Opus 5.5 (`claude-opus-5-5`). Brief: `stage1_brief_r2.md`. Reviewed commit **9ac7bd3** (code as of
178c838). Linux, core 7 only (`taskset -c 7`, `OMP_NUM_THREADS=1`); `uptime` load 0.62 at the start. Game seeds: only the
existing Stage 1 tapes and test seeds the suite uses (710001-710411, 711001-711005, `FIXR1_*`). No panel or pilot seed. I
consulted the built-in advisor tool (Fable) twice, before writing and before finishing, and checked each of its points
against code or output.
I ran no Fable sub-agents. Outputs went to `/tmp/opus_s1r2/` only.

## Verdict

**AGREE.** No open objection. Stage 1 meets its plan row with G182 and G12-obs admitted. Three refinements follow;
none is a condition on the gate. R1 is a one-line record fix that can land with the
Stage 1 commit. R2 and R3 are Stage 3 notes.

## Refinements (no open objection)

**R1. One stale G182 line remains.** `notes/decisions/rust_port/stage1/classify/report.md:47` still says "RULE FIX
(Stage 0 O); unconfirmed against vanilla per Stage 0". `stage1.md:74`, `:118` and `stage0.md:164` are corrected.
`stage0.md:247` is a historical log line, so it can stay. Exact change: add "(superseded: confirmed live upstream,
11580aa `docs/parity/gaps.md:130`; see stage1.md:74)" to report.md:47.

**R2. Stage 3 note: Chaos the Clown under Crimson Heart is upstream G15. It is not an obs_compat defect.** v0.2.3
`blind.rs:411-430`: Crimson Heart frees every joker and debuffs one pick through `set_debuff`. `cards.rs:49-77`
(`set_debuff_at`) calls `remove_from_deck(id, true)` on a joker it debuffs, and `cards.rs:182-185`
then does `free_rerolls -= 1` and `calculate_reroll_cost` for Chaos. That is vanilla (card.lua:526-538). 42404f6
`engine/card.py:418-419` `set_debuff` only sets the flag. Upstream lists this as **G15**
(`11580aa:docs/parity/gaps.md:35`), and G11 covers Crimson Heart (`:31`). Effect: in an Ante 8 Crimson Heart round with
Chaos, Rust's native [22] (`observation.rs:693`) drops while 42404f6's stays. [21] changes only if a later SellJoker or
UseConsumable re-read lands in that round with the D6 Tag's `temp_reroll_cost` still set. G15 is not on the Stage 1
admission list, and the Stage 1 tapes cannot reach it. Stage 3's Ante 7-8 T should expect it, as a G15 rule fix with a
reproducer.

**R3. Optional: pin the `in_stretch_new` totals now.** They are 21 / 22 / 21 today (verified below). Assert them under
`JRU_P1_STRICT=1` until Stage 3 brings in `IN_STRETCH_ALLOW`. Then a change in the count fails the suite and cannot
drift unnoticed. This makes no test weaker.

## Answers

### 1. My round-1 objections

| # | Status | Evidence |
|---|---|---|
| 1 G182 record | **Resolved** (R1 fixes the last stale line) | `stage1.md:74,118`; `stage0.md:164` correction note. I re-verified: `git merge-base --is-ancestor 11580aa v0.2.3` returns true; `11580aa:docs/parity/gaps.md:130` says "Confirmed live since ... all 12 seeds tried (G182T000-G182T011, BalatroBot `add` at the first blind)"; `v0.2.3:crates/jackdaw-core/src/hand_eval.rs:62-66` keeps "Confirmed live" over `PAIRS_ORDER`. |
| 2 G12-obs reproducer | **Resolved** | `tests/test_rs_g12_obs.py` (read in full, 5 tests pass). See point G12-obs below. |
| 3 [21] after a consumable | **Resolved** | `obs_compat.py:196`: re-reads on `USE_CONSUMABLE` (11) once the round's fields are read. The fix's correction stands: Wraith makes a Rare and The Soul a Legendary, so only Judgement and Ankh can add a Chaos, and Hex can destroy one. Other ways Chaos enters or leaves during a round (Riff-raff, Madness, Ceremonial Dagger) happen at setting_blind, which the SelectBlind read covers. Invisible Joker works through SellJoker. The one remaining path, a debuff, is R2. |
| 4 `run_dir` / `--resume` | **Resolved** | `balatro_wrappers.py:346-360`: resume requires the folder and returns it. The name is validated first. `train_ppo_baseline.py:326` passes `resume=bool(args.resume)`. `test_run_dir_resume_reuses_only_an_existing_folder` covers both branches. |
| 5 harness hole | **Resolved as a Stage 3 obligation** | See the overlapping-divergences point below. |
| 6 `install_game` | **Resolved** | `test_rs_support.py:243-286`: resets every counter that `reset` clears, and the docstring names the lifetime tallies it keeps. It returns the observation through `_output` and then calls `apply`, the same order as `compat_env.py:220-222` (reset) and `:247-248` (step). |
| 7 weak assertions | **Resolved** | `aura_exact` now also checks the generator word and the MaskablePPO mask (`test_rs_support.py:151-155`). R6 asserts `trunc and not term` and exactly 5 agent steps (`test_rs_run_wrapper.py:153-154`). |
| 8 t=76/77 | **Resolved** | `stage1.md:125`: t=76 is the action step, t=77 the state after it. |

**The points the brief asks to settle:**
- **G182: admit.** Upstream's evidence is enough. The row at 11580aa records that an older oracle comment
  claimed a live confirmation (seed LSVZ27Z7) with no capture behind it, and gives the 12-seed check in its place. To Do List draws over the
  12-hand order, so a wrong order would not match on 12 of 12 seeds. Two caveats belong in the record. First, the
  capture is upstream's, not ours. Second, our tapes exercise only `G182_todo_hand` and `G182_todo_payout`; the
  Orbital Tag and The Ox tie-break cases are backed by source only (the same `PAIRS_ORDER`). The $4 payout follows
  from the hand (`build/out_7/repro_7.txt` `G182_payout_downstream`).
- **G12-obs: admit.** The test changes only `$.blind.*` and `$.game.chips` (asserted). It checks
  `matched_diff == {}` against the native Rust state at t=21, and every residual path maps to a named convention.
  It also checks that Rust's empty blind equals the native state's blind. The claim holds: Rust stays at blind
  select with `disabled` False and [123] 0, while 42404f6's tape has 1. Both controls work. Without the
  normalisation, the run reaches round_eval, which is the earlier invalid transfer. With only class C normalised,
  Rust's Luchador disables the stale Hook ([123] 1), so the difference comes from class B alone. The direction
  matches vanilla (`blind.lua:336`; Luchador acts only on a current Boss, `card.lua:2355-2358`).
- **Overlapping divergences: confirmed as a Stage 3 obligation.** Reporting them without failing is acceptable at
  Stage 1. Plan section 5 gates T only to the first divergence, so the new report already does more than the
  frozen row asks. The `fix_r1/notes.md` section 3 design is sound: a separate `IN_STRETCH_ALLOW` compared both
  ways under strict mode, a mechanical check of each cascade label, a planted named-class control, and
  content-key matching. The two named classes among the 64 entries are G35 and G50, and both are on the admission
  list.
- **Obs exactness: fixed, and no lossy inverse remains.** 42404f6 computes `base_score_val` from `best_hand_name`
  and `hand_levels` (`env/observation.py:887-898`). `best_hand_name` is the first non-empty type in `HAND_ORDER`
  (`engine/hand_eval.py:475-480`), and indicator j is set exactly when `full_results[_HAND_TYPES[j]]` is non-empty
  (`observation.py:613-615`). So the first set indicator in [211:223] is the best hand, and "NULL" means no
  indicator and a base of 0. `best_hand_base_score` computes the product in integers from the engine's integer
  level. I also read the rest of `_rebuild` and `_reroll_rule`. [13], [14], [19], [20] and [234] use record
  integers or floats that the engine gives directly, and [21] uses integer `to_dict()` fields. Nothing else
  inverts a feature.

### 2. Gate

**Yes.** With G182 and G12-obs admitted, every row test passes, or its deferral is recorded and accepted (as in my
round-1 Q1). The strict T run has no unexplained event, and the observation gates show 0 differing columns.

### 3. New problems from the fixes (`git diff 7ae5c20 178c838 -- scripts tests`)

None. I read the whole diff. The points below are correct behaviour, not bugs:
- `run_dir(resume=True)` pointed at a 42404f6 run (`runs/<name>`, not `runs/jackdaw_0.2.3/<name>`) raises
  FileNotFoundError. A 42404f6 run cannot be resumed on 0.2.3, so this is right.
- The USE_CONSUMABLE re-read costs one `to_dict()` (1.3 ms) per consumable used in hand play, and only in a round
  where the rule has read. That is negligible.
- `in_stretch_new` is additive: `events`, `ALLOWLIST` and `strict_problems` are unchanged
  (`test_rs_p1_replay.py:111-134`).
- Four obs tests now depend on the `py-42404f6` install and skip without it. In my run none were skipped.

### 4. Verdict

**AGREE.** No open objection. Blocking: none. Refinements: R1 (record line), R2 (Stage 3 note on G15), R3 (optional count pin).

## What I verified

- Full suite, `JRU_P1_STRICT=1`, core 7, output to `/tmp/opus_s1r2/out`: **101 passed in 220.80 s, none skipped**
  (`/tmp/opus_s1r2/suite.log`). The P1 aggregate is 120 tapes, 3,342 steps, 3,067 gated, 46 events,
  `in_stretch_new` 21, 0 obs steps differing.
- Strict T rerun on the other two sets: deep, 1 passed (29.0 s): 3,710 steps, 3,379 gated, 53 events,
  `in_stretch_new` 22. tapes3, 1 passed (25.7 s): 3,175 / 2,828 / 44, `in_stretch_new` 21. These match `fix_r1`
  (64 in total). The planted-class control `test_in_stretch_new_class_is_reported_planted_control` is in the suite
  and passed.
- Upstream G182: I checked the ancestry, `11580aa:docs/parity/gaps.md:130` in full, and
  `v0.2.3:hand_eval.rs:55-70`.
- 42404f6 sources: `env/observation.py:585-620, 860-956`; `engine/hand_eval.py:449-480`; `engine/card.py:418-419`
  and the Chaos lines at 779-787 and 849-853; the Crimson Heart lines in `engine/blind.py`.
- v0.2.3 sources: `cards.rs:40-120, 170-190`; `free_rerolls` uses (`git grep`); Crimson Heart in `blind.rs:405-430` (read);
  upstream gaps G11, G15, G139 and G261.
- Read in full: `tests/test_rs_g12_obs.py`, the `scripts/` diff, and the diffs of `test_rs_p1_replay.py`,
  `test_rs_support.py`, `test_rs_run_wrapper.py` and `test_rs_scripts.py`. Also `obs_compat.py` (docstring,
  `apply`, `_reroll_rule`, `_rebuild`), `compat_env.py:214-250`, `stage1.md:110-129` and `fix_r1/notes.md`.
- Not read line by line: the new `test_rs_obs_compat.py` and `test_rs_harness.py` bodies. I ran them and read
  their description in `fix_r1/notes.md`.
- `run_panel_both.json` in the suite output uses game seeds 710001+, which are test seeds, not the eval panel.
- No repo file was written except this one. There were no commits, training runs, panels, `data/` writes or
  upstream changes.
