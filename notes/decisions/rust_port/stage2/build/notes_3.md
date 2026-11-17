# Stage 2 build, step 3: `rust_score.Board`, the RNG modes, `score_guard`

9 Nov 2026, Opus 5.5 helper, brief `../helper_brief_build_3.md`. One core (`taskset -c 5`, `OMP_NUM_THREADS=1`). Game
seeds 754001-754131 only (the step's block is 754001-754999). No commit, no install, no sub-agent. Nothing outside the
three new paths below was edited; `tests/parity/` was not touched. Advisor: the built-in advisor tool (Fable),
consulted before the build and at close-out.

Seed strings used as Rust run seeds or NOPEEK numbers: game seeds `"754101"`-`"754131"` (Rust) and 754001-754010
(42404f6 env, prefix `S2B3`); NOPEEK bases 754001, 754200, 754300, 754400-754419, 754500-754519, 754600, and base 0
(`NOPEEK0`-`NOPEEK2` in the mode test, `NOPEEK0`-`NOPEEK233` in the trace's `indep_hf` arm, which mirrors
`nopeek_check.py:75`); `SEQ754001`; the mutated twin's `MUTATED754`. None is a panel or pilot seed.

## Files and functions built

- `scripts/rust_score.py` (new, Rust 0.2.3 only; imports `jackdaw.core.Game`, nothing under `jackdaw.engine`, not
  `pure_score`):
  - `set_rng_mode(mode, seed_base=0)`, `rng_mode()`, `RNG_MODES`: as 42404f6 `pure_score.py:66-125`, including the
    import-time read of `BALATRO_SCORE_RNG` (default `"copy"`, `ValueError` otherwise) and the restart of the counter
    at `seed_base` in either mode.
  - `take_seed()`: the NOPEEK counter's one consumption point: `"NOPEEK<n>"` in independent mode, `None` (nothing
    consumed) in copy mode. Step 4 maps 42404f6's three points onto it: one per `Scorer` build, one per `pure_score`
    call (each builds one `Board`), one per `best_low` call (a `Board` or a bare `take_seed()`).
  - `pseudohash(s)` (copied from 42404f6 `rng.py:269-290`, as `stage0/ii/nopeek_board.py`) and `fresh_rng(seed)`.
  - `Board(live, edit=None, *, seed=None, route=None)`: `.game`, `.seed`, `.route`, `.preview(combo)`.
    - Routes: no edit in copy mode is `live.clone()` ("clone"). Otherwise `to_dict()`, the caller's `edit(d)` in place,
      the RNG section, then `clone().replace_state(d)` when `d["phase"]` equals the live phase, else `Game.from_dict(d)`.
      `route=` forces one of the two; `replace_state` with a changed phase raises `ValueError`.
    - RNG: copy mode keeps the snapshot's live RNG. Independent mode, or an explicit `seed=`, sets
      `rng = {seed, hashed_seed: pseudohash(seed), streams: {}}` built before the snapshot is read, and
      `run.seed = seed`. An explicit seed (Stage 3's `SEQ<k>`) takes nothing from the counter.
    - `preview(combo)` = `Game.preview_play(combo)`, the real play on a clone of the board; the board does not advance.
  - `set_guard(on)`, `guard_enabled()`, `score_guard(live)`, `ScoreGuardError`: `Game.state_hash()` before and after the
    block; `live` is a `Game` or anything with `.game` (`StateCache`). `BALATRO_SCORE_GUARD` read at import as 42404f6
    (`not in ("", "0")`). With the guard on, every `Board` build and `preview` runs inside `score_guard(live)`.
  - Re-exported constants: `_nullcontext`, `SCORE_ROLL_KEYS`, `RANDOM_JOKERS`, `HANDS_LEFT_JOKERS` (same values).
  - Left out, per the brief: `Scorer`, `bounds` (step 4), `BoardSequence` (Stage 3), `scoring_view`, `mismatch_reasons`,
    `score_total`, `pure_score`. Also `roll_counts`, see open issue 2.
- `tests/test_rs_score_board.py` (new, 15 tests, run in `py-rust023`).
- `notes/decisions/rust_port/stage2/build/nopeek_trace_py.py` (new): the 42404f6 recorder, and its output
  `nopeek_trace_42404f6.jsonl.gz` (2,141 events, 6 KB).

`stage0/convert.py` is not imported: every test state is a `GameBuilder` state, and the counter test is a trace replay
that needs no converted state.

## Red, then green

1. Before `scripts/rust_score.py` existed: collection error, `ModuleNotFoundError: No module named 'rust_score'`.
2. With a stub that had the names and no behaviour (`Board` = `live.clone()`): 14 failed, 1 passed. The pass was
   `test_copy_mode_sees_the_roll[clone]`, which a bare clone satisfies by construction.
3. With the module: 15 passed in 2.3 s.

## Tests

| Test | What it checks | Result |
|---|---|---|
| `test_pseudohash_matches_rust` | `pseudohash` equals Rust's own `hashed_seed` (`Game.new(seed).to_dict()`) for 6 strings (`NOPEEK0`, `NOPEEK1`, `NOPEEK754001`, `NOPEEK754912`, `SEQ754001`, `754101`) | pass |
| `test_set_rng_mode_returns_previous_and_restarts_counter` | returns the previous mode; copy takes nothing; independent gives `NOPEEK0, 1, 2`; base 754001 restarts at `NOPEEK754001`; no base restarts at 0; a bad mode raises and leaves the mode | pass |
| `test_env_vars_read_at_import` | subprocess imports: unset gives `copy`/guard off; `independent` + `1` read; `""` and `bogus` raise, as 42404f6 | pass |
| `test_copy_mode_sees_the_roll[clone, replace_state, from_dict]` | Misprint, 20 warm games on seeds 754101-754120 (the live `misprint` stream exists): the board's preview of card 0 equals the real play's total, on each route; three repeat previews give the same total | pass (20/20 on each route) |
| `test_routes_agree_on_an_edited_snapshot` | the same edit (`hands_left + 1`, `probabilities_normal = 2`) through `replace_state` and `from_dict`: equal previews on 4 combos and equal `state_hash`, copy and independent, 5 seeds | pass |
| `test_route_auto_picks_replace_state_only_in_the_same_phase` | auto route is `replace_state` in the same phase (hand play and blind select), `from_dict` after a phase edit; a forced `replace_state` across phases raises | pass |
| `test_independent_board_rng_is_seed_only` | on both routes the board's `rng` is exactly `{seed: NOPEEK<n>, hashed_seed: pseudohash, streams: {}}` and `run.seed` equals it; one seed per build; `seed="SEQ754001"` takes none | pass |
| `test_independent_provenance_mutated_live_rng_changes_nothing` | 20 warm games (blind chips 1e9, one card played so the live `misprint` stream exists); the twin has every stream value, `run.seed`, `rng.seed` and `hashed_seed` mutated. Independent previews (4 combos, same NOPEEK seed) are unchanged; the copy-mode control on the same pairs must change on at least 10 | pass: unchanged 20/20, control changed 20/20 |
| `test_independent_predictions_do_not_follow_the_live_roll` | Misprint, 20 seeds: independent preview vs the real play, at most 5 matches | pass: 1/20 |
| `test_nopeek_sequence_equals_42404f6_call_for_call` | replays the recorded 42404f6 trace: every `set_rng_mode(mode, base)`, then per call a `Board` build (`scorer`, `pure_score`) or a `take_seed()` (`best_low`); each seed must equal 42404f6's, `None` where 42404f6 took none | pass: 2,136 calls, 1,146 seeds, all equal |
| `test_guard_holds_on_the_live_game` | guard on; copy and independent; `Game` and a `.game` holder; builds with and without an edit, auto and `from_dict` routes, 4 previews each; `state_hash` unchanged | pass |
| `test_guard_fires_on_a_planted_write` | `debug_set(money=99)` inside `score_guard(game)`, and a real `PlayHand` inside `score_guard(holder)`: both raise `ScoreGuardError` | pass |
| `test_board_preview_guard_catches_a_write_to_the_live_game` | guard on: a real board's preview passes; a planted board whose preview writes to the live game raises | pass |

Mutation checks (scratch scripts in `/tmp/s2b3`, not tests):
- provenance: a leaky `fresh_rng` that returns the live game's own `rng` section gives 0 of 20 unchanged, so the test
  fails on a leak;
- copy mode: a copy board that keeps the live seed but drops the live streams matches the real play on 20 of 20 cold
  games (a fresh game has no `misprint` stream yet) and on 1 of 20 warm games. The copy test therefore uses warm games;
  the first version used cold games and could not have caught a dropped stream (found by the advisor review).

## The 42404f6 trace

`nopeek_trace_py.py` runs the frozen checkout's own `pure_score`, `discard_menu`, `diagnose_hand_play` and
`evaluate.make_env` (asserted to load from `~/.t3/worktrees/balatro_rl/pre-rust-port/scripts`) in `py-42404f6`. It
wraps `pure_score.set_rng_mode` (and after each call reinstalls a logging iterator over `_nopeek_seeds`),
`pure_score._freeze` (kind by calling frame: `Scorer.__init__` or `pure_score`) and `discard_menu.best_low`. A random
masked policy (numpy seed 754900) plays game seeds 754001-754010, prefix `S2B3`, `max_steps=300`, in four arms in the
nopeek_check order:

| Arm | Mode, base | Env | Extra | Calls |
|---|---|---|---|---|
| `copy_hf` | copy, 0 | `hand_features`, `scored_menu` | 2 `score_combo` per hand-play state | 234 (none consume) |
| `indep_hf` | independent, 0 | same | same | 234 |
| `indep_dm_base` | independent, 754001 | `discard_menu` | same | 912 |
| `copy_dm` | copy, 0 | `discard_menu` | none | 756 (none consume) |

Counts by (kind, mode): scorer copy 156, scorer independent 156, pure_score copy 156, pure_score independent 312,
best_low independent 678, best_low copy 678. Run time 2 s. Random play ends games early, so each game gives few hand-play
states; the trace still covers all three kinds, both modes and a nonzero base.

## Commands

```bash
cd /home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade
taskset -c 5 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python -I \
    notes/decisions/rust_port/stage2/build/nopeek_trace_py.py          # writes nopeek_trace_42404f6.jsonl.gz
taskset -c 5 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider \
    tests/test_rs_score_board.py                                       # 15 passed in 2.3 s
```

Timings (Linux box, one core, 200-1,000 repeats): clone route 0.002 ms; `replace_state` route 2.54-2.57 ms; `from_dict`
route 2.55 ms (both dominated by `to_dict` plus the rebuild, so `replace_state` saves nothing here); `preview` 0.016 ms;
`state_hash` 0.45 ms.

## Open issues

1. **The counter test proves the counter, not the callers.** No Rust caller exists at step 3, so the test replays
   42404f6's recorded consumption sequence through `take_seed`/`Board`. It shows restart, base, copy-mode
   non-consumption and one seed per event. It does not show that the ported `Scorer`, `pure_score`, `best_low`,
   `HandSummaryWrapper` and discard menu reach the consumption point the same number of times in the same order. That
   is an obligation for steps 4 and 5: rerun the same nopeek_check-style loop on the Rust env (same game seeds, same
   policy stream) and compare the two seed sequences directly. `nopeek_trace_py.py` is the 42404f6 half.
2. **`roll_counts` is not provided.** It is on the facts section 7 keep-list (nopeek_check:35, deck_precheck). Nothing
   at step 3 can fill it: it needs a per-preview diff of `rng.streams` (a `to_dict` per preview, 1.35 ms) or goes with
   the readout in Stage 3 (facts section 3). Exporting an empty `Counter` would make nopeek_check report 0 rolls
   silently, so it is left out; a caller that needs it fails at import. Decision for step 4 or Stage 3.
3. **The guard names no field.** 42404f6's guard names the changed top-level keys. A hash cannot; the message gives the
   two hash prefixes. A caller that needs names can diff `to_dict()` before and after at 1.35 ms each.
4. **The guard covers the snapshot only.** `state_hash` is the canonical snapshot's hash, so runtime that no snapshot
   carries (the deck limit, highlights; `Game.replace_state` docstring) is outside it. The plan accepts this.
5. **The independent `replace_state` route is new.** Stage 0 (ii) proved seeded boards through `from_dict` only. Here
   both routes give equal previews and equal `state_hash` on the tested boards (`test_routes_agree_on_an_edited_snapshot`,
   5 seeds), and the seed-only `rng` section survives `replace_state`. Wider coverage (Cerulean Bell highlights, the
   shop-origin boards) comes with the step 4 field-parity states.
6. **Collection on `main`.** Like every `tests/test_rs_*.py`, this file imports `jackdaw.core` and fails collection in
   the 42404f6 `.balatro/` env; it needs whatever exclusion the Stage 1 files get.
