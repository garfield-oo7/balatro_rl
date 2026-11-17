# Stage 1 council round 1 fixes (Sol objections 1, 3, refinements 4, 5; Opus objections 3, 4, 6, 7, 8)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_fix_r1.md`, plus the coordinator's mid-task additions A-E from
`notes/decisions/advisor/rust_port/stage1_opus.md`). I made no commits, pushes or installs, and started no sub-agents.
Everything ran on core 5 (`taskset -c 5`, `OMP_NUM_THREADS=1`), one process at a time. I did not use the Mac. Game
seeds used: the existing tape sets 710001-710090, and new off-panel test seeds 711001, 711003, 711004 and 711005, plus
the string seeds `FIXR1_*`. No panel seed (100000-100299) or pilot seed (200000-200029) was used.

## Result

- **Sol 1 (blocking), obs exactness: fixed.** [226] and [234] now use 42404f6's integer base score. The input is the
  best hand type and its level. No lossy feature is inverted anywhere in `obs_compat.py`. Sol's boundary case and a
  real pack-opening path both give 0.44846144, which is 42404f6's value. HEAD's code gives 0.44846147 on the same
  real path (red), and the new code gives 0.44846144 (green).
- **Sol 3 (blocking), G12-obs: the transferred-state reproducer exists** (`tests/test_rs_g12_obs.py`, 5 tests). The
  B/C normalization is audited, there are two controls, and the tape and a direct 42404f6 run supply the 42404f6
  side. Whether to admit G12-obs is still the coordinator's decision. `OBS_ALLOW` is unchanged.
- **Sol 4, harness: partly closed. The rest is a Stage 3 obligation.** The replay now reports new classes inside
  ungated stretches (`in_stretch_new`), and a planted-class control checks it. These cases are reported but not
  strict: 64 of them, mostly cascades, are not labelled yet.
- **Sol 5 and Opus 6, `install_game`: fixed.** It resets every episode counter and returns the observation through
  `_output`. A test reuses an env that has already played.
- **Opus additions A-E: done** (sections below).
- **Gates: green.** Full suite `JRU_P1_STRICT=1`: **101 passed** (139.7 s; the earlier 87 plus 14 new). Lockstep: 1,054
  steps, 0 differing. Transferred states: 2,251/2,251 equal. T strict on all three sets: no strict problems, no gated
  mismatch, 0 unexplained obs columns. Steps, gated steps and events equal notes_7 (P1 3342/3067/46, deep
  3710/3379/53, tapes3 3175/2828/44).

## 1. Obs exactness (`scripts/obs_compat.py`)

**Change.** `_unlog` is deleted. The base score is now `best_hand_base_score(v, game)`:
- The hand type is the first set indicator of `v[211:223]`, read in `HAND_ORDER`. 42404f6 sets indicator j exactly
  when `full_results[_HAND_TYPES[j]]` is non-empty. `get_best_hand` returns the first non-empty type in `HAND_ORDER`
  (hand_eval.py:449-480), and `HAND_ORDER == list(HandType) == _HAND_TYPES`, which the test checks. The indicators
  are exactly 0.0 or 1.0, so reading them loses nothing. Every observation gate also compares both encoders'
  [211:223].
- The level is `int(game.hand_levels[name].level)`. This is an exact integer from the engine.
- The score is `max(0, s_chips + l_chips*(L-1)) * max(1, s_mult + l_mult*(L-1))`, computed in integers. This is
  42404f6's `chips_at * mult_at` (observation.py:870-904, 949-956; hands.py:56-62). `HAND_BASE` is copied from 42404f6
  hands.py:70-188, and the test checks it against 42404f6's own file.
- [226] and [234] then use the same float64 formulas as before.

**Read and cost.** `Game.hand_levels` (`_view("hands")`) takes 74 µs (timeit, 2,000 calls). It is read only in
`_rebuild`, and only when an indicator is set. In an active out-of-round phase, that is a pack opened with a hand
(Arcana or Spectral). Round eval, the shop and blind select have no hand, so they do not read it. Each such step
reads it at most once.

**Audit of the rest of `obs_compat.py`.** The blind columns are float32 copies of the last hand-play row, not
inversions. [19] and [20] use `game_state().chips` and `.blind_chips` directly. [13] and [14] use integer hands and
discards. The [21] rule uses integer `to_dict()` fields. `_unlog` was the only inverse of a lossy feature.

**Tests (`tests/test_rs_obs_compat.py`).**
- The oracle `_py_global_cols` takes the integer base from `_py_base_score`. That function loads 42404f6's installed
  `engine/data/hands.py` from its file (dataclasses and enum only) and calls `HAND_BASE[ht].chips_at(L) *
  mult_at(L)`. The old oracle repeated the inverse log.
- `test_hand_table_is_42404f6s`: the table and the order equal 42404f6's, and the base score is equal for levels
  -3..299, 76,127, 1,000,007 and 2^31-1 on all 12 hands.
- `test_no_hand_type_means_no_base_score_and_no_level_read`: with no hand type, [226] and [234] are 0, and the hand
  levels are not read.
- `test_base_score_boundary_is_exact`: Sol's case, adapted. The indicators and a hand-level stand-in replace the
  logs. It asserts the old inverse gives 761,266, the new [226] is 0.44846144, and [234] is exact.
- `test_base_score_boundary_through_a_real_pack_opening`: game seed 711001. The test steps SelectBlind, then uses the
  test-only install to put in the hand-play state with every hand at a boundary level (search:
  `boundary_levels.py` / `.txt`), blind chips 1e12 and chips 1e12-1. A native PlayHand wins the round and the layer
  records blind chips 1e12. Then CashOut and OpenBooster on the Arcana pack. At pack_opening the best hand is High
  Card, and [226] = 0.44846144.
- Red: `red_obs_old_code.txt`. The real-path test against HEAD's `obs_compat.py` fails with 0.44846147. The unit tests
  fail on HEAD with AttributeError, because the interface changed.

**Gates rerun.** The lockstep gives 1,054 steps, 0 differing, and 0 stopped at a table difference
(`/tmp/jru/fixr1/suite/obs_lockstep.json`). The 2,251 transferred states pass, and so does the control with the layer
off (463 differing). The transferred states pass through `installed()`, so the lockstep and the new real-path test
are what exercise `_rebuild`.

## 2. G12-obs reproducer (`tests/test_rs_g12_obs.py`)

**Case.** Deeper tape 710035 b218_a640, t=21 → 22: SellCard jokers 3 (Luchador) at blind select after The Hook was
beaten. The fixture first replays the tape natively on Rust to t=21.

**Normalization.** The test applies it locally to conv(S_21) and changes exactly two fields (the test asserts that
the raw-to-normalized diff touches only `$.blind.*` and `$.game.chips`):
- **Class B, `blind`.** 42404f6 keeps the defeated blind until SelectBlind (game.py:179). Rust empties it at defeat
  (blind.rs:543-545; Lua `Blind:defeat`, blind.lua:276-344). The field is set to Rust's empty blind, which is
  `Game.new().to_dict()["blind"]`. The test asserts it equals the native Rust state's blind at t=21.
- **Class C, `game.chips`.** 42404f6 resets the chips at SelectBlind (game.py:180). Rust resets them at cash out
  (shop.rs:33). The field is set to 0, which equals the native Rust value.

**Audit.** These checks hold:
- `matched_diff(42404f6 S_21, native Rust S_21) == {}` and `matched_diff(normalized, native) == {}`.
- The full residual diff between normalized and native consists only of named conventions: playing-card costs
  (IGNORE A6/K); `current_round.hands_left` and `discards_left` (H, BS_IGNORE); `most_played_poker_hand`,
  `rng.streams.*` and `sim.last_blind_was_boss` (KNOWN_TIMING); `orbital_choices` (IGNORE A4).
- The installed table equals the tape's table at t=21.

**Claim (asserted).**
- 42404f6, from the tape's own observations: [123] is 0 at t=21 and 1 at t=22, both at blind select. A direct
  42404f6 run (`classify/repro_p1.py` G12_luchador, output in `g12_py42404f6.txt`) gives `blind.key` bl_hook,
  `disabled` true and phase blind_select.
- Rust on the normalized transfer: phase blind_select (no spurious round transition), blind key "", `disabled` false,
  [123] 0.
- The native Rust replay agrees: blind_select, [123] 0, and [123] is the only column that differs from 42404f6's
  observation at t=22.
- The transferred observation differs from 42404f6's at t=22 in exactly [18, 19, 20, 122, 123, 124]. An installed
  state passes the layer through until its first native round end, so the class B and C columns there are Rust's own:
  [18] blind chips, [122] boss, [124] blind mult (B); [19] chips (C); [20] (B, C).

**Controls.**
- (a) Raw conv(S_21) → Rust goes to round_eval. This reproduces the invalid transfer: the stale Hook is disabled and
  1,100 chips beat its 600.
- (b) Only C normalized, the stale Hook kept → Rust's Luchador disables it: [123] 1, still blind_select. So Rust
  implements the sale, and the emptied blind (class B) alone accounts for the difference.

## 3. Harness (Sol refinement 4; Opus objection 5)

**Change** (`tests/test_rs_p1_replay.py`). `replay()` keeps the set of class names seen since the current ungated
stretch began. On an ungated step after an ungated step, a name not yet in the set is recorded in
`out["in_stretch_new"]`, with t, the new names, the phase, the ante and the previous action. The aggregate counts
them. The events and `ALLOWLIST` and `strict_problems` are unchanged, so no existing check is weaker.

**Measured** (`t_summary.txt`): P1 21 in 11 tapes, deep 22 in 14, tapes3 21 in 11. They are mostly `ORDER:deck`,
`ORDER:hand`, `ORDER:discard`, `MOVE:*`, `$.pack.dealt[*]`, `last_score.*`, and card fields after a different draw.
These are the cascades of notes_7 open issue 4. Two are named classes: G35 on P1 710018 b200_a500 t=52, and G50 in
tapes3. Labelling all 64 by hand is not cheap, so they are reported, not strict.

**Negative control.** `test_rs_harness.py::test_in_stretch_new_class_is_reported_planted_control`: P1 tape 710003
b218_a500 is ungated from t=8. A path planted at t=12 appears in `in_stretch_new` at t=12, while the events stay [8].
That is the old blind spot, now seen.

**Stage 3 obligation (design).** For Stage 3's T (greedy + C and lookahead + C, Antes 7-8):
1. Every `in_stretch_new` entry gets a label in a separate `IN_STRETCH_ALLOW` (tape → [(t, new names, label)]).
   Valid labels are a documented class, or "cascade of event (t0, class)". A cascade label needs a mechanical
   check: its names are in the cascade set (ORDER/MOVE/pack.dealt/last_score/card base fields) and the stretch began
   at a labelled event.
2. Under `JRU_P1_STRICT=1`, entries are compared both ways, as for ALLOWLIST. An unlabelled entry blocks.
3. Keep the planted control, and add one planted named-class path (for example a `$.round_resets.*` key).
4. Rank matching after a lost or created card (open issue 4) should match by a content key (front, center, edition,
   seal) where sort ids diverge. Otherwise the cascades swamp the labels.

## 4. `install_game` (Sol refinement 5; Opus objection 6, addition C)

`tests/test_rs_support.py::install_game` now also clears the counters below. Each is something `reset` clears:
- upstream's `_step_count` (the base step cap), `episode_length` and `episode_won`;
- CompatGymEnv's `_episode_blinds_beaten`;
- RunWrapper's `_blinds`, `_agent_steps` and `_action_counts`.

It already reset `episode_ante`, `_episode_max_ante`, `_max_ante`, `_won`, `_prev_phase`, the cache, the memo, the
table and the layer.

It does not clear `not_ported_count`, `hand_reads`, `_episode_count` or `_np_rng`. `reset` does not clear them
either: they are env-lifetime tallies, and an unseeded reset keeps the generator. The docstring now says this.

It now returns `base._output(base._build_obs(...))`, as reset and step do, and the layer is applied to that output.

Tests (`tests/test_rs_harness.py`):
- `test_install_game_after_real_steps_resets_every_episode_counter`: game seed 711003. SelectBlind and 3 plays win
  the Small Blind (blinds 1, agent steps 4, step count 4). After installing `Game.new(seed="FIXR1_INSTALL")`, every
  counter is 0. The new run loses in 5 steps with no truncation under `max_steps=8`, and the episode-end `run/*` and
  `balatro/*` info show 5 agent steps and 0 blinds. Before the fix, the first assertion failed with `(1, 4, {...})`
  (`red_obs_old_code.txt`), and the cap would have truncated at the 4th step.
- `test_install_game_hands_out_the_observation_as_step_does`: with copy=False, the returned arrays are the env's
  `_obs_views`, and their values equal those of a copy=True env. Before the fix this was seen failing.

## Opus additions

- **A, the [21] rule after a consumable (Opus 3).** `obs_compat` re-reads the reroll fields after a UseConsumable
  (type 11) in hand play, as it does after a SellJoker, once the round's fields are read. Source: 42404f6 recomputes
  the price on every Chaos add and remove (engine/card.py:779-787, 849-853). Judgement and Ankh can add
  Chaos; Hex destroys it. (Opus also listed Wraith and The Soul; see Disclosures.)
  - Test `test_rule_21_rereads_after_a_consumable_changes_the_jokers`, on a stand-in: jokers [Joker, Chaos],
    free_rerolls 1 → Hex → 0. [21] goes 0 → 0.5, a second read happens, and the next play uses the cache.
  - Written first and seen failing: first with AttributeError (no constant), then, with only the constant added, as
    an assertion `0.0 == 0.5` (`red_obs_old_code.txt`).
  - The cost is one `to_dict()` (1.3 ms) per UseConsumable in hand play, during a round in which the rule has read.
- **B, `run_dir` and `--resume` (Opus 4).** `run_dir(name, root=RUNS_ROOT, *, resume=False)`:
  - resume=True returns the existing folder and raises FileNotFoundError if it is missing.
  - resume=False keeps the exclusive mkdir.
  - `train_ppo_baseline.py:325-326` calls `run_dir(args.run_name, resume=bool(args.resume))`.
  - Tests: `test_run_dir_resume_reuses_only_an_existing_folder` (both branches, the folder's contents kept, a bad
    name still refused), and `test_train_ppo_baseline_uses_run_dir` now checks the resume call. Both failed first.
- **C**: see section 4.
- **D, weak assertions (Opus 7).**
  - (a) `compare_case`'s `aura_exact` now also requires the generator word to equal 42404f6's `rng_after`, and the
    MaskablePPO mask to equal the expanded table's mask (every expanded entry legal, as 42404f6's mask is over its
    table). The tables test still passes (the full suite above ran after this change).
  - (b) `test_r6_agent_step_cap_counts_only_agent_steps` asserts `trunc and not term`, `run/agent_steps == 5` and 5
    rewards (game seed 710203).
- **E, G13 t=76 vs t=77 (Opus 8).** t=76 is the step whose action is `UseConsumable(0, [1, 4])` (The Magician under
  The Pillar). `repro_7.py` starts from conv(S_76) and applies that action. t=77 is the state after it, where the
  replay sees the state difference (the onset in `events_tapes3.md:32`, `ALLOWLIST`). notes_7.md:120 gives the event
  (state) step, and repro_7.txt gives the action step. Both describe the same event.

## Not changed

These files are unchanged: `ALLOWLIST`, `OBS_ALLOW`, `scripts/compat_env.py` and `classify/scan.py`.

The admission decisions for G12-obs and G182 belong to the coordinator. On G182, Opus objection 1 cites upstream
11580aa as the live confirmation. I did not check that claim.

## Files

New:
- `tests/test_rs_g12_obs.py`
- `fix_r1/`: this file, `sol_repro_before.txt`, `red_obs_old_code.txt`, `boundary_levels.py` and `.txt`,
  `g12_obs_tests.txt`, `g12_py42404f6.txt`, `suite.txt`, `strict_deep_tapes3.txt`, `t_summary.txt`.

Edited:
- `scripts/obs_compat.py`, `scripts/balatro_wrappers.py` (`run_dir`), `scripts/train_ppo_baseline.py` (2 lines).
- `tests/test_rs_obs_compat.py`, `test_rs_harness.py`, `test_rs_support.py`, `test_rs_p1_replay.py`,
  `test_rs_scripts.py`, `test_rs_run_wrapper.py`.

sha256 (first 16 characters):

| File | sha256 |
|---|---|
| `obs_compat.py` | ea433b1477a0ebc4 |
| `balatro_wrappers.py` | f5c2d695436ba907 |
| `test_rs_support.py` | 4b2da14e6636b51b |
| `test_rs_harness.py` | 2dde32e833243197 |
| `test_rs_obs_compat.py` | 953afda0f8ec1cf3 |
| `test_rs_g12_obs.py` | 37fbc9c5dd709a03 |

After the full suite, three files changed: the `test_rs_p1_replay.py` docstring, the `obs_compat.py` [21] docstring,
and the `test_rs_obs_compat.py` 42404f6 path and docstring. `test_rs_p1_replay.py`, `test_rs_harness.py` and
`test_rs_obs_compat.py` were then rerun under `JRU_P1_STRICT=1`: 25 passed (34 s; the last line of `suite.txt`). The
hashes above are of the final files.

## Disclosures

- **New test dependency on the py-42404f6 install.** `test_rebuilt_formulas_match_42404f6` (4 parameter sets) used
  to run unconditionally. It now loads 42404f6's own `engine/data/hands.py` as its oracle, as do
  `test_hand_table_is_42404f6s`, `test_base_score_boundary_is_exact` and the real pack-opening test. All of them skip
  when the file is missing. The path follows `JRU_PY42`, as in `test_rs_scripts.py`, and can be overridden with
  `JRU_PY42_HANDS`. Check that the venv exists on any machine that runs the suite, for example the Mac.
- **Correction to Opus objection 3's list.** Wraith creates a Rare joker and The Soul a Legendary one. Chaos the
  Clown is Common, so neither can add it. Judgement and Ankh can add it, and Hex can destroy it. The re-read fires on
  every UseConsumable regardless, so the mechanism does not depend on this list.
- The unit tests for the new interface were seen failing only with AttributeError on HEAD. The assertion-level red
  comes from the real-path test and Sol's reproducer.

Scratch: `/tmp/jru/fixr1/` (run outputs), `/tmp/jru/fixr1_red/` (a copy of HEAD's `obs_compat.py` for the red run),
`/tmp/jru/explore_*.py`.

## Commands

```
R=~/.cache/jdvenvs/py-rust023/bin/python; P=~/.cache/jdvenvs/py-42404f6/bin/python; T=/tmp/jru/stage1_testdata
E="PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1"
env $E taskset -c 5 $R /tmp/jru_sol_repro.py                                    # Sol's reproducer on HEAD: 761266
env $E taskset -c 5 $R fix_r1/boundary_levels.py                                 # boundary level per hand
env $E JRU_P1_STRICT=1 JRU_OUT=/tmp/jru/fixr1/suite taskset -c 5 $R -m pytest -q -p no:cacheprovider \
    tests/test_rs_*.py tests/test_fast_enumeration.py                            # 101 passed, 139.7 s
for s in deep_tapes tapes3; do env $E JRU_P1_STRICT=1 JRU_TAPES=$T/$s JRU_OUT=/tmp/jru/fixr1/$s taskset -c 5 \
    $R -m pytest -q -p no:cacheprovider tests/test_rs_p1_replay.py; done         # 1 passed each
(cd stage1/classify && env $E taskset -c 5 $P -I repro_p1.py $T/deep_tapes G12_luchador)   # 42404f6 side
# red: copy of scripts/ and tests/ in /tmp/jru/fixr1_red with HEAD's obs_compat.py, the same pytest selection
```
