# Stage 1 build, steps 2-3 and the decision 2 encoder

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_build_23.md`). I made no commits, started no sub-agents and
installed nothing. **Core use went over the brief's 1 core twice**: the background table suite ran on core 6 while
other tests ran on core 7 (two overlaps of about 80 s, so 2 cores then). Everything else ran on one core
(`OMP_NUM_THREADS=1`).

**HEAD is inconsistent.** The coordinator's commit `99b449a` ("log: quick speed check ...") includes my rewritten
`scripts/balatro_wrappers.py`, which imports `compat_env`. It does not include `scripts/compat_env.py`,
`scripts/obs_compat.py`, `tests/test_rs_*.py` or this folder. A checkout of HEAD raises ImportError in `py-rust023`.
Fix: one commit that adds the untracked files. Game seeds: 710001 and
up in new tests, and the Stage 0 walk seeds 700101-700143 in the transferred-state and lockstep data. No panel or
pilot seed is used. These are Stage 1 build results, not the stage gate.

## What was built

| File | What |
|---|---|
| `scripts/compat_env.py` (new) | Step 2: the Stage 0 (vi) prototype promoted. `PyAdapter` (composition around `DirectAdapter`, so the Python-table path is taken). `CompatGymEnv(max_free_moves=None, on_refusal="raise")`. A full copy of upstream `_enumerate_actions` with edits (a)-(e); (e) is now unconditional (the `VI_ROUND_EVAL_NO_SELL` switch is gone) and `AURA_EXPAND` is kept as a test switch only. The copied `_subsample`, `_card_combos`, `_cached_card_actions`, `_card_actions`, `CARD_COMBO_BUDGET`. `step` is a copy of upstream's Python-path step that also surfaces `info["not_ported"]` and counts it in `not_ported_count`. `last_mask` keeps the last `GameActionMask` (for `forced_card`). `hand_view()` is a per-reset/step memo of `Game.hand`, shared by the Aura expansion and `RunWrapper`'s cache. Seams: `set_action_space` (rebinds `_jw.MAX_ACTIONS` and `_jw._MASK_TABLE`), and `set_combo_budget` / `install_full_card_table`, which change the copy's globals only. `table_for_game` is a test and diagnostic tool. |
| `scripts/balatro_wrappers.py` (rewritten below the docstring) | Step 3: `make_base_env` builds `CompatGymEnv`. New `StateCache` (phase, ante, dollars, `won`/`done` from `game_state()`, the hand only in hand play through `hand_view`, `forced_card` from `last_mask`), invalidated after every reset and every step, scripted ones included. `RunWrapper` reads only the cache; `raw_state` is removed (decision 3). `won` comes from `game_state().won`. `install_fast_enumeration` is kept as a documented no-op, as are `_orig_card_combos` and `_orig_factored_action` (so `test_fast_enumeration.py` passes unchanged). New docstring note 9. |
| `scripts/obs_compat.py` (new) | Decision 2: `ObsCompat`, the base-observation compatibility layer (section "Encoder" below). It is called on every observation `CompatGymEnv` hands out. |
| `tests/test_rs_support.py` | Test support, no tests: case-file paths (environment variables with the Linux defaults; a missing file skips with the command that makes it), `compare_case` (the T1-T8 comparison), a copy of Stage 0's `state_diff` plus `KNOWN_TIMING`, and **`install_game`, the one test-only helper of decision 7**. Pinned to the 0.2.3 wheel, it writes `DirectAdapter._game`, `BalatroEnvironment._state` and `_free_moves`, then rebuilds the table, mask, hand memo, encoder record and RunWrapper counters as `reset` would. No production module touches these attributes. |
| `tests/test_rs_seams.py`, `test_rs_tables.py`, `test_rs_cap_refusal.py`, `test_rs_run_wrapper.py`, `test_rs_p1_replay.py`, `test_rs_obs_compat.py` | The tests below. |

Data generated here: the Stage 0 (vi) cases, regenerated with the unchanged `stage0/vi/export_py.py` into
`/tmp/jru/stage1_build/cases_vi.jsonl.gz` (2,208 cases, drift 0). Everything else is reused: step 1's data in
`/tmp/jru/stage1_testdata/` (coordinator message; `../testdata/report.md`, `manifest.tsv`), and Q2's
`/tmp/jru/obsdiff/lock43.jsonl.gz` and `cases_obs.jsonl.gz`. Summaries: `/tmp/jru/stage1_build/tables_*.json`,
`p1_replay.json`, `obs_lockstep.json`.

## Tests (`py-rust023`): 59 passed

| Test | What it checks | Result |
|---|---|---|
| `test_rs_seams.py` (8) | `set_action_space(640)` then `(500)`: `MAX_ACTIONS`, `_MASK_TABLE.shape` (641, 640)/(501, 500) and the mask length follow; budget and full-table seams change the copy and leave `_jw` alone; full table = 218 lexicographic combos and 452 entries, legacy 200; `make_base_env` is a `CompatGymEnv` on the Python path with `None`/`"raise"`; `install_fast_enumeration` is a no-op; a seeded reset reseeds the numpy generator, an unseeded one keeps it | pass (seen failing first: module missing) |
| `test_rs_tables.py::test_tables_equal_or_aura_only` (9 case files) | T1-T6, T8, M4 on every transferred state, 4 configs: entries, generator state, MaskablePPO mask, mask parts (card mask, forced card, min/max, types 0-14, entity masks), `consumable_target_info`, no 21/22 | pass, see counts |
| `test_rs_tables.py::test_round_eval_control_raw_mask_offers_sells` | T7 control: the raw 0.2.3 mask offers a sell at round eval, and the table (with (e)) equals 42404f6's | pass |
| `test_rs_tables.py::test_fixture_tables` | the 15 fixtures with a table (Bell 8/10/12, Ante 8 win x 5, loss x 2, Sixth Sense x 4, refusal) | 60/60 builds equal |
| `test_rs_cap_refusal.py` (6) | C1 cap tape (seed 710031): 12 idle moves in a row, tables and flags equal to 42404f6 at every step. Control: with `max_free_moves=10` the raw mask stops offering free moves after ten. Refusal: the Bell combo without the forced card is masked by RunWrapper, raises `IllegalActionError` out of `step`, and `to_dict()` is unchanged. T9: a `NotPortedError` reaches `info["not_ported"]` and the count; control: upstream's Python-path step drops it (F7); 0 `not_ported` in random play on 710040-710059 | pass |
| `test_rs_run_wrapper.py` (21) | M1 (random play on 710101-710110: idle entries in the table, never legal); M2 on the real-Bell fixtures (8 cards: 218 lexicographic plays and discards, 99 + 99 legal, all with the forced card; 10/12 cards: 183/167 legal as on 42404f6); M3 dead end (all-false mask, truncation, honest metrics, the record's fields); M5 (the fallback); R1/R4 cap and loss; R6; R7 scripted steps; R2 win at each of the 5 Ante 8 finishers (round eval, `won` True, ante 9, `run/ante` 9, reward = step + blind + ante + win); R3 Ante 8 boss loss (game over, `run/won` False, `run/ante` 8, `r_loss`, while raw `Game.won` is True, G260); K1; K2 (counting `Game.hand`: at most 1 read per step with 3 readers, 0 outside hand play; with an Aura held, expansion and cache share one read); the both-tables lockstep from `test_full_combo_table.py` | pass |
| `test_rs_p1_replay.py` | the 120 P1 tapes (42404f6 `RunWrapper`, seeds 710001-710030, 4 configs) replayed: table, both masks (hex), full PCG64 state before and after, phase, reward, flags, `run/*`, no 21/22, idle masked, and the observation | pass, see counts |
| `test_rs_obs_compat.py` (8) | decision 2 gates: lockstep (control with the layer off; gate with it on), the 2,251 transferred states through the env, the rebuilt formulas against 42404f6's on synthetic records | pass |
| `tests/test_fast_enumeration.py` (existing, unchanged) | the patch stays absent | pass in `py-rust023` |

Test-first, as it happened. The seams test was written first and seen failing (no module). The P1 replay and the
lockstep were seen failing before the encoder: 1,440 of 3,333 P1 steps had differing observations, then 75, then 7,
then 0. The compat env and `RunWrapper` were written before their table and wrapper tests (the prototype already
existed). Their controls show the tests can fail: the T7 control (sells without (e)), the C1 cap control, the T9
upstream control, the encoder-off lockstep (463/1,054 steps differ), and the M2 counts (wrong at first because of the
generator seed). The four 42404f6 env-layer tests that use `raw_state` (`test_forced_card.py` x 2,
`test_full_combo_table.py::test_game_outcome_identical_under_both_tables`, `test_win_terminates.py`) fail in
`py-rust023`, as decision 3 expects; they stay unchanged as the record. In the frozen checkout (`py-42404f6`) the six
files pass (15 passed, 1 skipped).

## Counts

**Tables (T1-T8, M4)**: 12,067 states (non-game-over), 48,268 builds, 8,948,075 entries, 0 load failures.
- 43,476 equal, 4,175 Aura with an exact shift of n - 1, 617 Aura over the slot count, **0 differ**. "Aura over the
  slot count" is checked exactly: the expanded table built without the whole-table cut, then cut with 42404f6's
  subsampler on the same generator, gives Rust's table and generator state. In every Aura state, with the expansion
  off, the table and generator equal 42404f6's.
- Mask parts: 0 failures. `consumable_target_info`: 10,335/10,335 equal. Types 21/22 in a table: 0.
- Round eval: 2,056/2,056 builds equal; in 65 states the raw 0.2.3 mask offers a sell that (e) removes.
- Coverage gap families (real Spectral packs, Aura in real packs, Buffoon/Celestial with a held targeted consumable,
  Negative joker at full slots, stickers held and for sale, Ante 8 blind select / boss / round eval) are all equal or
  Aura-only. **No rule-fix mask change was found**: Negative at full slots and sticker sell legality agree.
- Per file (equal / Aura exact / Aura over the slot count): `cases_vi` 8,428 / 57 / 347 (Stage 0 had 8,404 equal + 404
  Aura + 24 sells; the 24 are now equal under (e)); `p1_*` (6 files) 30,172 / 2,170 / 270; `s0gap_*` 4,816 / 1,948 / 0;
  fixtures 60 / 0 / 0.

**P1 replay**: 120 tapes, 3,333 steps compared.
- Mask, base mask, generator (before and after), phase, reward, flags, `run/*`, idle, 21/22: **0 mismatches**.
  `not_ported`: 0.
- One table divergence: `p1_710021_b200_a640` t=47 (pack opening, 42404f6 11 entries, Rust 18). It comes after a
  game-state divergence at t=23 (selling a joker, see below). It is reported, not classified (step 7).
- Observation: **0 differing steps while the states agree** (about 2,602 gated steps; the gate stops at each tape's
  first divergence outside `KNOWN_TIMING`). 73 steps differ after that point, and all 73 are in six tapes, downstream
  of three real game-state divergences: deck order after a Standard pick (G38-like: 710004 b218_a500, 710018
  b200_a500, 710018 b218_a640), `reroll_cost` at SelectBlind (710008 b200_a640, 710008 b218_a500) and secret-hand
  visibility (710015 b218_a500). No other tape has an observation difference anywhere.
- Game-state divergences outside `KNOWN_TIMING` (first per tape, 42 tapes): pack-card `costs` after OpenBooster (13);
  `suit_nominal_original` after a pick or a Tarot (6); `to_do_poker_hand` (3); `shop_free` (2); `boss_rerolled` after
  SkipBlind (2); discard-pile `debuff` after selling a joker (3) or a Tarot (1); deck or discard order after a Standard
  pick or a play (10, G38-like); Loyalty's `loyalty_remaining` (1); `reroll_cost` 5 vs 0 at SelectBlind
  (710008 b200_a640, a D6 Tag seed); the three secret hands made visible by one Celestial pick on 42404f6 and none on
  Rust (710015 b218_a500 t=17). Many are converter conventions that `KNOWN_TIMING` does not list. Step 7 classifies
  them. The last two are not in `stage0/conv_classes/report.md` and look like rule-fix candidates (open items 2, 3).

**Decision 2 gates**: lockstep 43 seeds, **1,054 steps, 0 differing columns** (layer off: 463 differ; Q2 counted 888
and 354 because 8 runs stopped at the G203 sells, which (e) removes). Transferred: **2,251/2,251 equal** through the
env path (`install_game`, layer included).

Speed (sanity only, not the step 8 protocol): `RunWrapper(make_base_env())`, random legal play, 5,000 steps, one core:
6,452 steps/s (42404f6 plain env 2,269, entry 37).

## Encoder (`scripts/obs_compat.py`)

A per-episode last-round record is written at the first out-of-round step after hand play. It holds the last
hand-play row's blind columns ([18], [122]-[129]), its blind chips and `blind_on_deck`, and the post-round chips,
hands and discards. In round eval, shop, pack opening and blind select the layer rebuilds [13], [14], [18]-[20],
[122]-[129], [226] and [234] with 42404f6's formulas. In round eval, shop and pack opening, until the next blind
select, it also applies rule D ([6]-[9]: the next blind) and rule A ([130]-[132]: Small, after a boss). Hand play and
game over pass through. An installed state passes through until its first native round end. Facts that came from the
data, not from the Q2 report:
- 42404f6 starts a run with hands 0 and discards 0 (P1 tapes, t=0). The report's "(0 and 0 before the first round)"
  is right; its t=0 example has the engines swapped.
- After the round end, 42404f6 applies Rust's out-of-round changes to the current round's hands and discards for
  `d_size` jokers (Drunkard; 42404f6 `engine/card.py:765-775, 835-845`). It does not apply them for vouchers
  (Wasteful, Hieroglyph; `engine/vouchers.py:257-320` change `round_resets` only) or at the cash-out refill. The layer
  applies Rust's deltas except on `RedeemVoucher` steps (`CompatGymEnv.step` passes the action type). Without this,
  710003, 710012, 710021 and 710026 differ in [13]/[14].
- [226] and [234] need the best hand's base score. The layer reads it back from [223]/[224] (log2(1+x) of integer
  base chips and mult, rounded back). Checked by the P1 pack-opening steps and the formula test.
- Not reached by any lockstep, so rule from source only: [6] (never written), [123], [129] (copied with the blind
  columns), [131], [132] (rule A writes 0), and [234] with a non-zero value (0 after every beaten blind on both
  engines). The formula test covers them on synthetic records.

## Commands

```
cd notes/decisions/rust_port/stage0/vi && OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 taskset -c 6 \
  ~/.cache/jdvenvs/py-42404f6/bin/python export_py.py /tmp/jru/stage1_build/cases_vi.jsonl.gz      # 2,208 cases, drift 0
cd <worktree> && OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 taskset -c 6 \
  ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q tests/test_rs_*.py tests/test_fast_enumeration.py  # 59 passed, about 2 min
cd ~/.t3/worktrees/balatro_rl/pre-rust-port && taskset -c 6 ~/.cache/jdvenvs/py-42404f6/bin/python -m pytest -q \
  tests/test_forced_card.py tests/test_full_combo_table.py tests/test_run_wrapper_dead_end.py \
  tests/test_win_terminates.py tests/test_wrapper_terminals.py tests/test_fast_enumeration.py        # 15 passed, 1 skipped
```
Environment variables: `JRU_CASES` (colon-separated globs), `JRU_FIXTURES`, `JRU_TAPES`, `JRU_S0_TAPES`, `JRU_LOCK`,
`JRU_OBS_CASES`, `JRU_OUT`, `JRU_P1_STRICT=1` (also fail on a P1 table divergence).

Input sha256: `cases_vi.jsonl.gz` 52d2ddf3...; `lock43.jsonl.gz` 842b7c74...; `cases_obs.jsonl.gz` baa54464...;
`fixtures.jsonl.gz` c4606c34...; `p1_710001_710005` a30650f8..., `_710006_710010` abdce628..., `_710011_710015`
4f890471..., `_710016_710020` 6e499803..., `_710021_710025` f9679aec..., `_710026_710030` d040c621...;
`s0gap_700101_700121` 42d6ba67..., `_700122_700143` 9a62c409...; tapes as in `../testdata/manifest.tsv`;
`stage0/convert.py` 9674e4de... (the pin). Code as built: `compat_env.py` 555f3f85..., `obs_compat.py` a65b92af...,
`balatro_wrappers.py` be064385... (the hashes change with any later edit).

## Open issues

1. **P1 game-state divergences** (42 first divergences, above): step 7 must classify them. `KNOWN_TIMING` lists only
   the converter classes this build needed. Pack-card `costs`, `suit_nominal_original`, `to_do_poker_hand`,
   `shop_free`, `boss_rerolled` and the discard `debuff` look like conventions or unread fields, but are not yet
   cited.
2. **Secret-hand visibility** (710015 b218_a500 t=17, one Celestial pick): 42404f6 sets Five of a Kind, Flush Five and
   Flush House visible together; Rust sets none. The observation changes ([34], [39], [44]). Not in the Stage 0 rule-fix
   list. It needs the Lua line and a reproducer before any admission; otherwise it is an owner question.
3. **`reroll_cost` at SelectBlind** (710008 b200_a640 t=24): at SelectBlind 42404f6 has 5 and Rust has 0
   (`temp_reroll_cost` null vs 0). [21] differs in hand play. Not classified. Also in 710008 b218_a500 at t=24. Traced
from t=18: both engines hold 0/0 (or 1/0) through the shop. At SelectBlind 42404f6 resets `reroll_cost` to 5 and
clears `temp_reroll_cost`; Rust carries the shop's values into the round. Both runs end before the next shop, so it
is not yet known whether the values converge there. **This is a decision-2 consequence:** if step 7 classes it as a
timing convention (same game), outcome (ii) requires the layer to rebuild [21] in hand play, where the layer now
passes through. The encoder is not complete until this is settled.
4. **Ante 8 win/loss expectations** are 42404f6's state outcome (fixture `py_result`: phase, won, ante) plus the frozen
   `RunWrapper` formula on an installed state (counters as after a reset into it). No 42404f6 `RunWrapper` was run on
   the installed fixture, because the fixtures carry no 42404f6 state to install.
5. **K2 exception**: an Aura offered in `pack_opening` (an Arcana or Spectral pack with a dealt hand) reads
   `Game.hand` once, through the same memo, for edit (c). That is the only hand read outside hand play. The dead-end
   record (item 6) is another, in a diagnostic path.
6. **Dead-end record on 0.2.3**: `blind` is the blind key (42404f6 wrote the blind's name); `shop` counts the shop's
   jokers (42404f6 read a `raw_state["shop"]` key its state lacks, so it always wrote 0); `hand` is read in any phase
   through the memo (diagnostics only, outside K2's per-step path).
7. **Edit (b) makes `max_free_moves` irrelevant to the table**: idle entries come from 42404f6's legality, so under
   `CompatGymEnv` the cap reaches only the raw mask. With `None` this is 42404f6's behaviour (C1).
8. **The ported both-tables lockstep sets each env's budget before its step.** The 42404f6 original builds both envs
   first, so the process-wide budget is 200 for both and it never compares a full table with a legacy one (a latent
   weakness of the record test, left unchanged).
9. **Not ported** from `test_wrapper_terminals.py`: the two `needs_model` tests (`run07_s1` model, `shop_in_loop`)
   and `test_curve_exporter_knows_the_menu_weights_and_action_shares`. They are Stage 3 consumers. From
   `test_run10_recipe.py` only the 640-slot behaviour is covered (`test_rs_seams.py`); its menu part is Stage 2.
10. **Two copies of the Stage 0 (vi) cases**: `/tmp/jru/stage1_testdata/cases/s0vi_700101_700143.jsonl.gz` (step 1,
   Mac) equals my `/tmp/jru/stage1_build/cases_vi.jsonl.gz` in content (`../testdata/report.md`). The default
   `JRU_CASES` reads mine only, so the set is not counted twice.
11. Not done here (other steps): Aura execution A1-A4 (step 4), `evaluate.py`/`sim_smoke.py` (step 5), Sixth Sense
   lockstep (step 6), T classification (step 7), the speed table (step 8). The Mac batch and the Linux 10% rerun were
   not run; the full case set ran on Linux in about 80 s.
