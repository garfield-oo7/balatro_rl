# Stage 1: env layer (report for the council)

**Gate: PASSED 9 Nov 2026.** Council round 2: Sol AGREE (`../advisor/rust_port/stage1_sol_r2.md`), Opus AGREE
(`../advisor/rust_port/stage1_opus_r2.md`); no open objection. G182 and G12-obs admitted.

Plan row 1 (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:158`), sections 4 and 5. Facts: `stage1/facts.md`;
build plan: `stage1/plan_draft.md` (steps 0-9). Decision log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## Decisions taken before the build (council confirms at the gate)

Taken by the coordinator after the advisor (9 Nov, built-in advisor tool); each can be objected to at the Stage 1 gate.

1. **Q1 test and model packages:** install the frozen checkout's `requirements.txt` pins except jackdaw into
   `py-rust023` on both machines (plan section 8 already makes `requirements.txt` the frozen pins with jackdaw swapped);
   check the jackdaw wheel hash is unchanged afterwards. Not an owner question.
2. **Q2 base observation in T: (A), measured.** `stage1/obsdiff/report.md`: on the same state the encoders agree on
   2,251/2,251 transferred states; in native lockstep 354/888 steps differ, all in 16 `global` columns, only outside a
   round, all known timing conventions (Stage 0 classes B, C, D, H, A), none an encoding difference or rule fix. Stage 1
   builds the base-key compatibility encoder (a per-episode last-round record + the D and A rules, plan:327-336
   outcome (ii)) and gates it in T: 0 differing columns in lockstep, the transferred states stay equal.
3. **Q3 `RunWrapper.raw_state`:** removed in Stage 1 (a shim would make the one-`Game.hand`-read-per-step test K2 pass
   trivially). The 22 later-stage readers are listed in the report as Stage 2/3 dependencies; until their stage they stay
   green in the frozen checkout.
4. **Q4 converter:** Stage 1 uses the Stage 0 prototype `stage0/convert.py` as frozen test tooling, pinned by sha256 in
   this report; Stage 2 reruns the Stage 1 table gate with the final converter.
5. **Refining R1-R7:** the draft's recommendations (ported tests seed 710001 upwards, 42404f6 tests unchanged as the
   record; the mask-fallback test as worded in the draft; a `run_dir(name)` helper for `runs/jackdaw_0.2.3/<name>/` now,
   manifests in Stage 4; Aura table side now, `shop_view` row content at Stage 3; `sim_smoke.py` two labelled lines; both
   readings of "targeted cards in Buffoon/Celestial packs"; rule fixes found in T admitted only with source line and a
   transferred-state reproducer, else an owner question (the standing Stage 0 rule)).
6. **T acceptance:** the P1 tapes (fixed policy recorded on 42404f6, replayed on Rust) may diverge at named rule fixes
   (G38, G22, Sixth Sense debuffed six, ...); classified first divergences pass, any unclassified one blocks.
7. **Test-only plumbing:** installing a converted `Game` into upstream's adapter goes through one named test helper,
   commented as test-only and pinned to the 0.2.3 wheel; no production code reaches into upstream's private attributes.

## What was built (branch `jackdaw-rust-upgrade`; code runs in `py-rust023`, the 0.2.3 wheel)

| File | What |
|---|---|
| `scripts/compat_env.py` | `CompatGymEnv` on upstream's Python-table path (composition `PyAdapter` over `DirectAdapter`): edits (a) types 21/22 skipped, (b) idle legality (types 15-20) from 42404f6, (c) Aura expanded per editionless hand card, (d) 42404f6's numpy `_subsample`, (e) no SellJoker/SellConsumable at round eval; `info["not_ported"]` surfaced; last `GameActionMask` stashed for `forced_card`; `set_action_space` rebinds `MAX_ACTIONS` and `_MASK_TABLE`; `set_combo_budget` / `install_full_card_table` patch only the copy |
| `scripts/balatro_wrappers.py` | `StateCache` (phase, ante, dollars, `won`/`done` via `game_state()`, one lazy `Game.hand` read in hand play); `RunWrapper` reads only the cache; `raw_state` removed (decision 3); `run_dir(name)` -> `runs/jackdaw_0.2.3/<name>/` refusing to overwrite; engine version label from package metadata |
| `scripts/obs_compat.py` | decision 2 layer: per-episode last-round record + the D and A rules rebuild the `global` timing columns outside a round; the [21] reroll-price rule (G53); [34], [39], [44] (G35), [15] (G265), [123] (G12-obs) pass through |
| `scripts/evaluate.py`, `scripts/sim_smoke.py`, `scripts/train_ppo_baseline.py` | engine line; two labelled speed lines (compat env, fast path); `run_dir` at lines 325-326 |
| `tests/test_rs_*.py` | 87 tests (below); `tests/test_rs_support.py` holds the test-only `install_game` (decision 7) and the diff tools; `tests/test_rs_allowlist.py` the `(tape, t) -> class` allowlist |

Pinned test tooling (decision 4): `notes/decisions/rust_port/stage0/convert.py` sha256 `9674e4de6e6c36e4...` (Stage 2 reruns
the table gate with the final converter).

## Results against the plan row's tests

| Plan row test | Result | Evidence |
|---|---|---|
| Tables entry for entry vs 42404f6 (500/640 slots, budgets 200/218, oversized hands and tables, forced selection, Aura) | 12,067 states, 48,268 builds: 43,476 equal, 4,792 differ only by the Aura expansion (checked exactly), 0 other; round eval 2,056/2,056 equal with (e); `consumable_target_info` 10,335/10,335; types 21/22 0 times; no rule-fix mask change (Negative at full slots, stickers agree) | `stage1/build/notes_23.md`, `tests/test_rs_tables.py` |
| Masks: idle never legal; Bell keeps the 99 of 218 with the forced card; no all-false mask; 21/22 never legal; fallback never reaches a suppressed action | pass (M1-M5) | `tests/test_rs_run_wrapper.py`, `test_rs_tables.py` |
| Rewards and terminals: blind, ante, win at the Ante 8 boss, **loss at the Ante 8 boss is not a win** (raw `Game.won` True), truncation, dead end, `max_agent_steps`, scripted steps, action counts | pass (R1-R7), Ante 8 fixtures from the Stage 1 test data | `tests/test_rs_run_wrapper.py` |
| Cap and refusal reachability with a fixed tape | pass (C1: 12 idle moves accepted with `max_free_moves=None`; refusal raises on both, run unchanged) | `tests/test_rs_cap_refusal.py` |
| Cache invalidation on reset and scripted steps; at most one `Game.hand` read per step | pass (K1, K2); one documented exception: an Aura offered in `pack_opening` reads the hand once through the same memo for edit (c) | `test_rs_run_wrapper.py`, notes_23 open issue 5 |
| Aura: capacity, pack and held use, no editionless target masked, editioned first card, each target executes and the hand matches vanilla's rule | 11,420 targeted Aura actions executed (held, Arcana, Spectral): edition and stream value equal 42404f6's `poll_edition` on the same state, negative control fails; all-editioned and first-editioned cases; table side of the `shop_view` row test (content at Stage 3) | `tests/test_rs_aura.py`, `build/notes_456.md` |
| T of the plain env, fixed action tape, 30 non-panel seeds | three tape sets of 30 seeds x 4 configs (P1 710001-710030; deep 710031-710060; tapes3 710061-710090, policy never selling or skipping): 143 events, every first divergence and onset classified (allowlist, strict mode), 0 unexplained; gated steps 0 mismatches in mask, generator, reward, flags, `run/*`; observation 0 unexplained columns; 0 `not_ported` | `build/notes_7.md`, `classify/report.md`, `tests/test_rs_p1_replay.py` |
| Base observation (decision 2) | encoders equal on 2,251/2,251 transferred states; lockstep 0 differing columns with the layer (463 without) | `obsdiff/report.md`, `tests/test_rs_obs_compat.py` |
| `evaluate.py` | `run_panel` random policy equal on both engines for seeds 710001-710005 (shallow: 42 steps) | `tests/test_rs_scripts.py` |
| Speed table of the plain env only | Linux 42404f6 2,771 vs compat 6,974 steps/s (2.5x); Mac 5,301 vs 17,155 (3.2x); fast path 41,354 / 107,088; same trajectories | `stage1/speed/report.md` |
| Stage 0 obligations landing here | edit (e) table equality (above); Sixth Sense debuffed six: Rust destroys it and makes a Spectral, 42404f6 does not, score equal | `tests/test_rs_sixth_sense.py` |

Tests: 87 pass in `py-rust023` with `JRU_P1_STRICT=1` (coordinator rerun). Counts by file: aura 7, cap_refusal 6, harness 6,
obs_compat 7, p1_replay 1 (strict, three tape sets), run_wrapper 14, scripts 7, seams 8, sixth_sense 4, tables 3, plus the
unchanged `test_fast_enumeration.py`. The six 42404f6 env-layer files pass unchanged in the frozen checkout (15 passed, 1
skipped); the four old tests that read `raw_state` fail in `py-rust023` by design (decision 3) and stay the record.

## Divergence classes found by T (all classified; Rust, 42404f6, Lua 1.0.1o lines and reproducers in `classify/report.md`, `build/notes_7.md`)

| Class | Kind | Counts P1 / deep / tapes3 (events) |
|---|---|---|
| G38 Standard pick to the deck bottom; pack routing (+G60 Grim); bought playing card | rule fix | 15 / 13 / 19; 3 (2) / 0 / 0; 0 / 0 / 1 |
| G50 suit tiebreak | rule fix | 10 / 8 / 11 (2 via Death) |
| G57 The Hook discard order | rule fix | 8 / 16 / 0 |
| G182 To Do List hand / payout | rule fix (confirmed live upstream: 11580aa `docs/parity/gaps.md:130`, `v0.2.3:hand_eval.rs:62-66`; payout is its consequence) | 4 / 9 / 12; payout 0 / 0 / 6 |
| G13 re-debuff (discard only; after an enhancement change, score-reading on 710074) | rule fix | 4 / 0 / 1; 0 / 0 / 1 |
| G41 `boss_rerolled`, G42 `shop_free`, G59 Loyalty countdown | rule fix or missing state, unread | 2 / 4 / 0; 3 / 0 / 0; 1 / 0 / 0 |
| G35 secret-hand visibility (obs [34], [39], [44]) | rule fix | 1 / 0 / 0 |
| G55 Marble Stone shuffle, G37 hand growth draws, G265 lost round's events (obs [15]) | rule fix | 0 / 1, 2, 1 / 0 |
| G30 Death copies the whole ability | rule fix (upstream lists it fixed) | 0 / 0 / 1 |
| K/A6 pack-card costs, G53 reroll price, I Investment Tag | conventions (unread, or rebuilt in obs) | in KNOWN_TIMING |
| G12-obs (Luchador at blind select after a beaten boss, obs [123] one step) | rule fix, observation only (coordinator decision) | deep 710035 t=22 |

**Rule-fix candidates up for admission at this gate** (each with Rust line, 42404f6 line, Lua line and a transferred-state
reproducer, except G12-obs whose evidence is native only because the pinned converter lacks classes B and C): G13, G30,
G35, G37, G38 (pick, pack routing, bought card), G41, G42, G50, G55, G57, G59, G60, G182, G265, G12-obs, Sixth Sense
debuffed six. G203 is never admitted (edit (e)).

## Open items and limits

1. T reaches Ante 6 at most (tapes3: 83 of 120 runs end in Ante 1; median 1 blind); Antes 7-8 are covered only by the
   hand-built Ante 8 win/loss fixtures. Stage 3's T (greedy + C, lookahead + C) is the deep divergence test.
2. The strict replay flags an event only when the state matched just before; a new class starting while an earlier
   divergence is still open is not caught (`notes_7.md` open item).
3. Stage 2 converter obligations from T: class B (empty blind outside a round) and class C (chips 0 outside a round), so a
   transferred state with a stale beaten boss cannot have a Luchador or Chicot sale end a finished round; `shop_free` from
   tape memory.
4. `train_ppo_baseline.py` still calls `reevaluate.jackdaw_commit()` in its manifest (raises on the wheel): Stage 4. Readers
   of `runs/<name>/` do not yet know the `jackdaw_0.2.3/` level.
5. The 22 later-stage readers of `raw_state` (facts F3) move with their stages (2 and 3).
   **Stage 6 obligation:** `pytest -q` on `main` must pass after activation, so the four old tests that read `raw_state`
   (`test_forced_card.py`, `test_win_terminates.py`, `test_full_combo_table.py`, `test_wrapper_terminals.py`) are ported or
   retired by then; until then they stay green in the frozen checkout as the record.
6. Not ported here: `test_wrapper_terminals.py`'s two `needs_model` tests and the curve-exporter test (Stage 3 consumers);
   `test_run10_recipe.py`'s menu part (Stage 2).
7. Linux core use: two overlaps of about 80 s on 2 cores (builder, steps 2-3) and short utility runs without `taskset`
   (step 7 builder); otherwise one core per helper. Mac: up to 8 processes.
8. Every helper report was saved by the coordinator where the helper harness refused the write; condensed copies keep every
   number and line.

## Council round 1 and the changes made (9 Nov)

Sol: OBJECT (`advisor/rust_port/stage1_sol.md`); Opus: AGREE WITH CHANGES (`stage1_opus.md`). Changes
(`stage1/fix_r1/notes.md`; suite 101 passed with `JRU_P1_STRICT=1`, coordinator rerun):

| Objection | Change |
|---|---|
| Sol 1 (BLOCKING) obs [226]/[234] rebuilt from float32 logs | `_unlog` deleted; base score from the best hand's type ([211:223]) and its level (`Game.hand_levels`, 74 us, read only when a pack opens with a hand); oracle is 42404f6's installed `hands.py`; Sol's boundary case and a real pack-opening case (seed 711001: 0.44846144 fixed, 0.44846147 old) as regressions; no other lossy inverse in the layer |
| Sol 2 (BLOCKING) G182 unconfirmed | record corrected: confirmed live upstream (11580aa `docs/parity/gaps.md:130`, ancestor of v0.2.3; `v0.2.3:hand_eval.rs:62-66`), as Opus 1 showed; the payout is its consequence (`build/out_7/repro_7.txt` `G182_payout_downstream`) |
| Sol 3 (BLOCKING), Opus 2: G12-obs reproducer | `tests/test_rs_g12_obs.py`: transferred 710035 b218_a640 t=21 with only `blind` (class B) and `game.chips` (class C) normalised, audited; 42404f6 [123] = 1, Rust 0 and stays in blind select; controls: without normalisation Rust ends the round; with the stale boss kept Rust disables it |
| Sol 4, Opus 5: overlapping divergences | replay now reports new classes inside ungated stretches (planted-class control catches it): 21 / 22 / 21 such onsets on the three sets, reported, not yet failing; labelling them is a **Stage 3 obligation** (design in `fix_r1/notes.md`) |
| Sol 5, Opus 6: `install_game` | resets every counter `reset` clears and returns the observation through `_output`; test reuses an env after a won blind |
| Opus 3: [21] with Chaos via a consumable | re-read after a used consumable; test written first, failed first (correction: Wraith and The Soul cannot make Chaos the Clown, which is Common; Judgement, Ankh add, Hex destroys) |
| Opus 4: `run_dir` vs `--resume` | `run_dir(name, *, resume=False)`; resume requires the folder; `train_ppo_baseline.py` passes `resume=bool(args.resume)`; both branches tested |
| Opus 7: weak assertions | `aura_exact` compares generator and mask; step-cap test asserts truncation at exactly 5 agent steps |
| Opus 8: t=76/77 | t=76 is the step whose action is The Magician; t=77 the state after it |

Admission after round 1: G12-obs now has its transferred-state reproducer (with the Stage 0 class B/C normalisation);
G182 is confirmed live upstream. Both are proposed for admission with the rest of the list. New test dependency: four obs
tests need the `py-42404f6` install (skip otherwise; override `JRU_PY42`, `JRU_PY42_HANDS`).

## Council round 2 (9 Nov): both AGREE

Sol and Opus each re-ran the gates independently (Sol: 72 tests, lockstep 1,054 steps with 0 differing columns, strict T
on all three tape sets with 0 problems; Opus: full suite 101 passed, none skipped). Refinements carried forward:

1. **Opus R1 (done):** the stale G182 "unconfirmed" line in `stage1/classify/report.md:47` now points to the correction.
2. **Opus R2, Stage 3 obligation:** Chaos the Clown debuffed by Crimson Heart is upstream **G15** (`11580aa:docs/parity/gaps.md:35`;
   v0.2.3 `cards.rs` `set_debuff_at` calls `remove_from_deck`, which takes away Chaos's free reroll; 42404f6
   `engine/card.py:418-419` only sets the flag). Rust's [22] drops in such a round, 42404f6's does not. Not on the Stage 1
   admission list and not reachable by the Stage 1 tapes; Stage 3's Ante 7-8 T must expect it as a G15 rule fix with a
   reproducer (coordinator checked `gaps.md:35` and the `cards.rs` Chaos branch).
3. **Opus R3, Stage 3 obligation:** pin the `in_stretch_new` totals (21 / 22 / 21; **now 21 / 22 / 23** on the final converter, tapes3 710071 t=22 a G182 interest difference that the old class-A window no longer hides; `stage2/build/notes_9_10.md` open issues 2 and 7) under `JRU_P1_STRICT=1` until
   `IN_STRETCH_ALLOW` replaces them, so a change in the count fails the suite.
4. **Sol note, standing rule for later gates:** tests that compare against 42404f6 skip when `py-42404f6` is absent; a
   skipped comparison is not evidence of equality, so every gate run must provision it and report zero skips.
