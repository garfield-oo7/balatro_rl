# Round 31 build report (LD, the last-hand dig)

Written 23 Nov 2026 by the build child (Opus 5.5, pstack poteto-mode, Feature playbook) from
`round31/build_brief.md`. Specification: `round31_plan.md` v3 (FROZEN, sha256 9999c71a..., unchanged on this branch)
and `round31/amendment_A1.md`. No game, smoke, shadow run or training ran. Every test used fixture states (the
shop09 fixture route) or world records read from the Round 29 archive. Python: `~/.cache/jdvenvs/py-rust023`
(official jackdaw 0.2.3, `rust_score.api_available()` False), `nice -n 10`, at most 4 cores.

## What was built

| Deliverable (brief) | Where | State |
|---|---|---|
| 1. `LDHand(lhf_rule.LHFHand)`, `module_sha256()`, `config()` | `scripts/ld_rule.py` | built, tested |
| 2. Arms LHF2RR78LDAOa4 / LHF2RR78LDsAOa4, `ROUND31_ARMS` in `PINNED_ROUTES`, `ARM_THRESHOLDS` | `rust_scripted_shop.py`, `tests/test_ao_rule.py` | built, tested |
| 3. Route P admission, hand-event steps, `ld` identity block | `rust_scripted_shop.py`, `rust_shop_panel.py` | built, tested |
| 4. Per-step traces; the live step on shop and pack events | `rust_shop_panel.run_job`, `rust_scripted_shop._play_seed` / `event` | built; not exercised by a whole game (open point 3) |
| 5. List script and committed lists with a sha256 manifest | `scripts/round31_lists.py`, `round31/lists/` | built, tested, every plan count reproduced |
| 6. Archive comparator, F3(c) and F6 checks, stops 1-9, readouts | `scripts/round31_check.py` | built, tested on world-record fixtures |
| 7. Dispatcher and launcher for F5, F8 and Stage P | `scripts/round31_dispatch.py` | built, tested on fixtures and stand-in processes |
| 8. Tests for F1, F2, F3(a-b), F4 items 1-7 | `tests/test_round31.py` | pass (table below) |

### `scripts/ld_rule.py`

- `choose` captures `k`, calls `super().choose` once, and returns `out` unless the trigger state holds. The candidate
  predicate is the archive's: a PlayHand with no step-aside, `hands_left == 1`, `discards_left > 0`, and a non-empty
  `last_options` whose maximum is exactly 0, on either path.
- At a candidate, `dig` records every failing guard in `reasons`: `hidden`, `mr_bones` (debuffed or not),
  `the_hook`, `excluded_class`, `no_offered_discard`, `u_missing`, `u_at_or_above_need`. `offered_disc` is
  recomputed with `lhf_rule.offered(table, mask, rw.forced_card_index())`.
- U is computed for every plain candidate outside The Hook, declined or not, so F3(c) gets its audit values. The
  hidden path and The Hook get no bound.
- U on a static board (`rust_score.is_static_deterministic` on LD's public board) is LH's `best_score`. Otherwise it
  is `Scorer._high_pair()` plus `Scorer._play(...)` on LD's own board. `bounds()` is never called and `rust_score.py`
  is unedited.
- LD's public board is `lhf_rule.canonical_snapshot(lhf_rule.project(d, [], True, True, forced))`. The visible hand
  stays in slot order. The draw pile is rebuilt from its sorted public keys as stand-ins with synthetic ids. U, the
  candidates and the ranker all read this board.
- `candidates()` implements C1, C2 and first-largest, with the Bell rules. `rank()` uses
  `default_rng([909540, k])` and `Generator.choice(len(pool), size=min(len(t), len(pool)), replace=False)`, with
  the sampled order kept. It scores `min(1, best / need)` over `structural_combos_v2`, or 0 for an empty hand. The
  sampler is pinned in `config()["sampler"]`.
- `pick()` ranks by highest mean, then fewer cards, then the smaller tuple. D = 16 and the excluded classes
  (`EXCLUDED_JOKERS`, empty) are in `config()`, so an F5 change of D or an F3 exclusion shows in the identity
  block.
- Seeds: everything runs inside `rng_context("independent", seed_base(909540, k))`, opened after LH's context
  closed. The span is asserted, and LD's seed count is logged as `ld_seeds`; `seeds_used` is never written.
- `note` passes the saved baseline index to `super().note`, so the `lh_log` row is the control's. It then appends
  the `ld_log` row: `row` "ld" or "declined", reasons, U and its route, static, offered discards, the board's joker
  keys, the hand's public keys, the candidates with scores, the level, the chosen target, the would-be, baseline and
  executed actions, `acted`, evals, `ld_seeds` and `seconds`.
- Shadow mode (`mode="shadow"`) runs the same code and returns `out`. A test pins that its `ld_log` row differs from
  the act row only in `mode`, `exec_*` and `acted`.
- F5 support: with `LD_CAPTURE_DIR` set (the dispatcher sets it for shadow runs only), each would-act state is saved
  (snapshot, table, mask, forced card, k, out, `best_score`, path). `time_capture` re-runs `dig` alone on a capture.

### Wiring

- `ARMS` holds two new arms: `{**LHF2RR78AOa4, "ld": True}` and `{..., "ld": "shadow"}`. `ld_rule` is imported for
  them only (tested in a fresh interpreter). `ARM_THRESHOLDS` holds both at `THRESHOLDS`, which is the baseline's
  value (LHF2RR78AOa4 has no entry and falls back to it).
- `ld_log` is a stream of the LD arms only (`LD_STREAMS`). `identity()` adds an `ld` block (`ld_rule.config(mode)`)
  for those arms only.
- Route P: `ROUND31_ARMS`, `ROUND31_ROUTES = {"P": ((980000, 980999),)}`, `ROUND31_ROUTE_ARMS`, and
  `ROUND31_LIST_SHA256`, which pins the 17 committed list files.
- `round31_admits` admits an LD arm on a named (copy, deal) only from an admitted list whose bytes hash to its pinned
  sha256. Each list plays in its own arm: the shadow list in the shadow arm, the others in the LD arm.
- `check_deal` bypasses `check_round29_deal` for admitted games, in the `:545-546` pattern, and then applies
  `check_round31_deal`, which refuses an LD arm everywhere else. `ROUND30_RESERVED` and `ROUND30_HELD` are untouched.
- `route_records()` turns on hand-event steps and the per-step `(step, action, state_hash)` trace (the existing
  `play_seed(trace=...)`) under route P. `run_job` writes `trace` on each checkpoint line and refuses a cached line
  without one.
- `event(..., step=)`: under route P every shop and pack event carries its live pre-action step. All seven append
  sites are covered: the main site, OH, R, RB, RR, B1 and K. AO writes no events.

### Lists (`scripts/round31_lists.py`, `round31/lists/manifest.json`)

The script loads `round30_check.world()` (pinned) and validates the archive row fields the screen reads. It asserts
every plan count and stops on a mismatch. All reproduced: 1,245 trigger games (399 / 427 / 419, 729 deals), 138
hidden-only, 1,617 with no candidate, 12 Hook, 334 roll-board, the 14 cell sizes (152, 16, 1, 195, 150, 8, 340,
108, 2, 200, 19, 4, 43, 7), 107 Ante 8 Boss deals, shadow (i) 377, (ii) 60, (iii) 30, and 40 Ante 8 Boss games in
the shadow list.

| File | Games | sha256 |
|---|---|---|
| shadow.txt | 467 | a6cd70e3... |
| smoke.txt | 36 | 320d007b... |
| screen.txt | 60 | 41d8724f... |
| pilot_01_a8_boss ... pilot_14_a4_big | 1,245 | manifest.json |

`round31_lists.py --check` regenerates every byte from the world (tested).

### `scripts/round31_check.py`

- **Strip.** Both sides lose the `ld` identity block, the arm label, every `ld_*` row field, `ld_log`, `trace`, and
  the replay-only event `step`.
- **Identity.** The checker validates `round29_check.want_identity(k, LHF2RR78AOa4)` plus the arm's `ld` block, the
  copy's model pin and a frozen platform wheel.
- **End-to-end mode.** Used for zero-LD replays. It applies Round 29's rule with hand-event steps kept, since the
  Stage B archive records them on all 179 hand events. A fill reference also needs zero LHF activity in the replay.
- **Prefix mode.** The replay is cut at its first executed LD action. Stop 4 fires unless the cut is the archived
  terminal candidate. The checker verifies that the archived cut is the terminal losing PlayHand of the last blind
  and that the cut blind matches (ante, key, entry step). It then compares the completed blinds, the entry fields,
  `lh_log`, `ao_log`, `rr_log`, `hand_events` and `lhf_exec` before the cut, the hand rows through it, and `rr_track`
  by Round 28's rule.
- **Shop and pack at the cut.** The full ordered archived event stream must equal the replay's events strictly before
  the cut, with the step dropped. The archived visits must equal the replay's completed visits before the cut. Stop 3
  fires on the cut row's fields (`CUT_FIELDS` plus the LHF row keys present).
- **Bounds.** At each replay candidate through and including the cut (all of them in a zero-LD replay), every
  archived candidate row needs a replay `ld_log` row (one to one). Each supported plain row with a U must match one
  archived PlayHand at step + 1 in the same blind. U below that total is stop 6 (A1 item 1). In the shadow, a
  static-board U must equal the total (F3(c)). `roll_coverage` reports the 334 roll-board candidates.
- **F6 overlap.** `overlap_failures` compares the shadow and pilot traces, `(step, action, state hash after the
  step)` with scripted shop actions as step None. Every entry before the first entry at the pilot's cut step must be
  equal; with no LD action the traces must be equal end to end. `round31_check.py pilot OUT --shadow SHADOW_OUT` and
  `round31_dispatch.py run pilot --shadow-out SHADOW_OUT` apply it, as stop 2.
- **Stops 1-9** are applied per game. A missing record is stop 8. A dead end or truncation
  (`round28_check.termination_failures`) is stop 8. An executed action outside its row's offered discards is stop 8.
- **Readouts.** By cell and by copy: triggers, LD actions, saves, blinds and wins gained, paired losses, fallback
  levels, decline reasons, failures and seconds. Also: the Ante 8 Boss save rate (count, given an action, exact
  Clopper-Pearson interval, deal-cluster interval), the deal-level blinds difference over all 1,000 deals, the bound
  route split, seconds per trigger, the control clears after a candidate with the replay's row at each, and the
  measured elapsed factor from the dispatcher manifest.

### `scripts/round31_dispatch.py`

- **`Dispatcher`** is pure, with an injected clock, runner, checker, power probe and sleep. Cell barriers apply to
  the pilot only: the screen list is cell 0, then the 14 cells in the plan's order. The smoke and the shadow run as
  one block with no barriers (A1 item 2).
- **Per-game gate.** A worker is released only after its record passes the checker. A failure, a worker error or a
  checker exception closes dispatch. A checker exception is recorded as that game's failure. In-flight games then
  finish and are checked.
- **Deadline.** The hard deadline is in active seconds from the first game. Finished records are polled and checked
  first. When the deadline is reached, in-flight work is terminated and recorded as `terminated`.
- **Power pauses.** While the probe says no, every worker process group gets SIGSTOP. The interval is logged on
  `time.monotonic()`, the clock of each game's play window. A game's `active` is its window less the overlap.
- **`ProcessRunner`** runs W persistent workers, each in its own session. A worker plays one game per
  `rust_shop_panel.run_job` call into `OUT/partial/<agent>_<deal>/`, then moves the finished line to `OUT/ckpt/`.
  The play window comes from wrapping `rss.play_seed`. A killed game leaves only its partial folder, which no reader
  takes.
- **`launch`** requires a clean committed head, an empty `--out`, F7's host pins (no score API, the platform's pinned
  wheel, compared on the three fields a game identity records, with `official` true), and the Mac on AC at
  launch. It refuses on battery so that the owner can be asked. It logs `pmset` at
  launch and at each cell opening (`power_log.json`). `manifest.json` binds the head, the list sha256s, the arm, the
  workers, every record (file, sha256, window, active seconds, check result), the pauses and the closure. Each
  finished, failed or terminated game is also appended to `ledger.jsonl` as it happens, and `manifest.json` is
  written on every exit path, an exception included.
- **`merge OUT`** copies the passed records into `OUT/panel/` (`results.json`, one checkpoint per copy, a manifest
  with the lists and completeness). `ao_check.py` and `finalize_panel.py` then read the run as one arm.
- **`f5 CAPTURES`** orders the captured terminal trigger states (Ante 8 Boss first, then
  sha256("round31-cost:{copy}:{deal}:{step}")). It stops if fewer than 100 qualify. It times `dig` single-threaded
  at D = 16 or 8, checks each result against its shadow row, and reports the 99th smallest of 100 against 10 s.

## Stage F build-level items: evidence

| Item | Test(s) | Result | Evidence |
|---|---|---|---|
| F1 | `test_f1_lhf_plain_all_zero_is_lh_v2s_all_zero` | pass | `LHFLook.options is _LV2.options`. On an Ante 5 Mark fixture with every hand card face up, LHF's plain path logs `best_value` 0, and `decide_plain`'s maximum over LH v2's options is 0. LD acts on both paths. |
| F2 routing, rows | `test_ld_acts_at_a_trigger_and_logs_the_control_row` (both a changed LD action and the control row), `test_f1_...` (the LHF plain responding path), `test_f2_step_asides_write_no_ld_row_and_advance_k_once` (LH v2 gate F at an Ante 8 Wheel; LHF gate J at an Ante 5 Wheel), `test_f2_hidden_path_candidate_gets_an_audit_decline_row`, `test_candidate_predicate_needs_an_exact_all_zero_play`, `test_screen_validates_archive_row_fields_first` | pass | The `lh_log` row equals LHFHand's on the same state. `k` advances once. A step-aside writes no LD row. A value of 1/64 is not a candidate. A malformed archive field stops the screen. |
| F3(a-b) | `test_f3_ab_high_bound_covers_forced_roll_outcomes` x 25 classes | pass, weaker than it reads (open point 14) | Each named class (Misprint, Bloodstone, Space Joker, Lucky mult and money, Lucky Cat, Business Card, Reserved Parking, Bull with Business, Parking and Lucky money, Bootstraps with Lucky money, Oops! All 6s, 8 Ball, Glass in hand, Acrobat, Dusk, The Tooth, The Ox, Matador outside The Hook, Red-seal, Hack and Sock and Buskin retriggers of Lucky cards, Mime with Reserved Parking, Blueprint and Brainstorm copies of Misprint) has U ≥ the total on 200 roll outcomes, and U equals it where the route is the preview. Each rolling class shows more than one total. |
| F4.1 | `test_f4_1_bell_forced_card_in_every_ld_action`, `test_ld_acts_...` | pass | Under Cerulean Bell (Ante 8) the action is in the mask and holds the forced card, and so does every candidate. |
| F4.2 | `test_f4_2_3_public_inputs_only[equal_keys,shuffle,nonpublic]`, `test_f4_2_short_and_empty_pool_follow_the_rule` | pass | Candidates, scores and the choice are unchanged under these changes. A short pool draws `min(len, pool)` cards. An empty new hand scores 0 with no preview. |
| F4.3 | `test_f4_2_3_public_inputs_only[rng_streams]` | pass | The live `rng` seed and streams were replaced. |
| F4.4 | every decision in `tests/test_round31.py` runs under `rust_scripted_shop.isolation_state` | pass | |
| F4.5 | `test_f4_5_every_ld_scorer_is_independent_in_lds_span` | pass | Every Scorer built during the decision is independent. LD's builds fall in LD's span and LH's in LH's. The counts equal `ld_seeds` and the row's `seeds`. |
| F4.6 | `test_f4_6_non_trigger_decision_is_untouched`, `test_f4_7_declines_return_the_control_action` | pass | The action, `k`, `seeds_used` and the row are the same with LD on and off. |
| F4.7 | `test_f4_7_declines_*` (Mr. Bones, debuffed Mr. Bones, The Hook, no offered discard, U at or above need), the step-aside and hidden-path tests, `test_candidate_predicate_...` (nonzero search value) | pass | U at or above need: a Space Joker with odds 10^6 and an empty pile; the high board levels the hand up. |

The F3(a-b) fixtures do not force rolls through `roll_bound`, because the official wheel lacks it. Each of the 200
outcomes is a board whose RNG is built from a distinct NOPEEK seed string (`rng_context("independent", 7e12 + i e7)`),
the way the dict route builds every independent board. Source inspection, the "exact live predicates" log and the
415-exclusion count are Stage F's work (open point 6).

## Checks on the whole archive and the launch path (no game)

Run after the advisor's completeness review, at commit 0f16810eb.

- **Archive sweep** (`ROUND31_SWEEP=1 pytest tests/test_round31_check.py -k sweep`, 132 s): pass.
  - All 3,000 world records, replayed as themselves with an `ld_log` row at every archived candidate, pass end to end
    in both modes with full F3(c) coverage. Every plain candidate outside The Hook has exactly one archived control
    PlayHand at step + 1.
  - All 1,718 control fills fail `round29_check.eligible` (F2).
  - All 1,233 non-Hook trigger games pass prefix mode with an LD action at the terminal candidate and the blind
    cleared, with and without a same-ante shop after the cut. All 12 Hook triggers hit stop 5, as they should.
- **Launch path** (`test_host_pins_and_admission_on_this_host` and a one-off script):
  - `host_failures("linux")` is `[]` on this host and `host_failures("mac")` refuses. Before the fix it refused the
    pinned Linux host, because it compared the full `engine_provenance()` dict with the 3-field pin.
  - Route P admits all 467 shadow, 36 smoke and 1,305 pilot jobs in their own arm and refuses each in the other arm.
    A shadow-list game is refused in the LD arm.
  - The real worker, started through `ProcessRunner` with no admission env, returned exactly one `ok: false` JSON
    line in 3.8 s. It refused because the shop13c models are not in this worktree. Nothing else reached stdout.

## Tests run (final head)

All runs used `nice -n 10 taskset -c 0-3 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider`.

| Files | Code | Result |
|---|---|---|
| `test_round31.py`, `test_round31_check.py`, `test_round31_dispatch.py` | 0f16810eb (final code) | 87 passed, 1 skipped (the opt-in sweep), 78 s |
| `test_round31_check.py -k sweep` with `ROUND31_SWEEP=1` | 0f16810eb | 1 passed, 132 s |
| `test_ao_rule.py`, `test_round29.py -k "ao or arm or hooks or identity or lhf"` | 0f16810eb | 15 passed, 1 skipped (model absent), 18 s |
| all seven files: the three above plus `test_ao_rule.py`, `test_round29.py`, `test_round30.py`, `test_round30_check.py` | dfc1c1f8c | 1 failed, 265 passed, 9 skipped, 25 min 15 s |

Between dfc1c1f8c and 0f16810eb, the only code change the earlier-round files import is `ld_rule`'s declined-row
`hand` field. The Round 31 files and the arm enumerations were rerun at the final code (rows 1 and 3).

The failure is `test_round30.py::test_worker_checks_admission_before_reset_and_before_cached_rows`. It has nothing to
do with this branch. At line 647 it builds a cached line with `rust_shop_panel.identity(model_path, ...)`, which calls
`check_trained_version` and needs the shop13c training manifest. `runs/` does not exist in this worktree, so the
call raises `SystemExit` outside the test's `pytest.raises`. At the base commit 45b0e530c, `identity()` already
makes the same call, and this branch does not change it. The test has no model-absent skip; on a machine with the
finals it should pass. The 9 skips are all "model absent" or "the frozen shop13c finals are not in runs/".

Failing-first evidence (saved runs):
- Unit 2 (arms and identity): 4 failed before the wiring.
- Unit 3 (admission and steps): 5 failed before the code.
- `ld_rule.py`, `round31_check.py` and the dispatcher were written before their tests; see open point 1.

## Deviations and open points

1. **Test-first order.** `ld_rule.py`, `round31_check.py` and `round31_dispatch.py` were written before their tests.
   For `ld_rule` the only red run is an import error with the module removed. For the checker, two mutants were
   run: dropping the shop comparison fails 3 tests, and widening stop 6 past the cut fails 1. The stop-6 test was
   tightened after the first mutant passed it. For the dispatcher, its tests found one real bug before commit
   (`_cell_done` matched records by cell name, so a no-barrier block never completed).
2. **`test_round29.py` edits.** Two arm enumerations in `test_round29.py`
   (`test_arm_identity_block_and_baseline_digests`, `test_hooks_are_inert_for_every_other_arm`) now name the LD arms,
   as Round 30 did for its DC arm. No pin changed: `LH_BLOCK_SHA`, the `lhf` block, the digests and the D1 pin in
   `test_round30.py` are unchanged.
3. **Trace and event-step plumbing.** The trace and the live step on shop and pack events have not run in a whole
   game. The brief allows fixture states only, and the shop13c models are not in this worktree. `run_job` refuses a
   cached route P line without a trace. The comparator fails closed on a replay event with no step. The first whole
   games to exercise this are the F6 shadow run's, under the end-to-end comparator.
4. **Pilot cell order namespace.** The plan names no hash namespace for the order within a pilot cell. The lists use
   "round31-pilot". The shadow list's order is (i) by the "round31-shadow" hash, then (ii), then (iii); the plan
   fixes membership, not order.
5. **The 8.0 h cap's start.** The dispatcher counts active time from the first dispatched game of the run. In the
   pilot that is the first screen-check game, which is the conservative reading of "from the first pilot game".
6. **Stage F work not in the build.** F3(a-b) source inspection, the live-predicate log, the 415 exclusion count,
   F3(c) on real candidates, F5, F6, F7 and F8 are Stage F's. The build supplies their tools: `round31_check.py
   shadow`, `round31_dispatch.py f5`, `run shadow`, `run smoke`. Any F3 exclusion goes into
   `ld_rule.EXCLUDED_JOKERS` by amendment, and a lower D goes into `ld_rule.D`. Both change the identity block, so
   a change after the smoke forces a new F8.
7. **Static route.** On a static board U is LH's own `best_score`. That is computed on LH's view: `player_view_v2`
   for LH v2, or the canonical snapshot for the LHF plain path. The static test itself runs on LD's canonical
   public board, which holds the same visible hand and jokers. F6 checks U equals the executed total on every static
   candidate it reaches.
8. **Per-game setup cost.** A worker calls `run_job` once per game, so each game reloads the model and the env
   outside its play window. That time is not in the per-game `seconds`, nor in `active`, which is the play window.
   It is in the run's active wall time, and so in the measured elapsed factor, which the smoke measures.
9. **Stops 8 and 9.** An isolation or information-leak assert inside a game ends that game with an error. The
   dispatcher records it as a failed game and closes dispatch. The checker files a missing record as stop 8, and the
   error text says which assert fired.
10. **Finalization.** `merge` builds the panel that `ao_check.py` and `finalize_panel.list_pairs` accept (tested on
    fixture records). A full `finalize_panel.py OUT/panel --list ...` run on real outputs has not happened yet.
11. **Minimum tests on the Mac.** `notes/minimum_tests.md` item 1 ran on Linux, not the Mac, because the brief says
    no Mac jobs. The plan's section 7 asks for a Mac run at the final code before the smoke. The two Linux-only
    Round 30 fixture failures on the Mac (`test_round30.py:700`, `:773`) are pre-existing and not fixed here.
12. **Decline audit.** A candidate declined for Mr. Bones or for no offered discard still gets a U (F3(c)'s audit).
    A Hook, hidden-path or excluded-class candidate gets `u = None` and no bound claim, and returns the control's
    action with its reason.
    Declined rows log the hand: the canonical public keys on supported rows, and the scrubbed public keys with
    face-down cards as None on hidden, Hook and excluded-class rows.
13. **F8's R and r.** No tool computes F8's reprice values R and r from the smoke manifest. `round31_check.readouts`
    gives the elapsed factor and seconds per trigger; the arithmetic is left to the coordinator.
14. **F3(a-b) static classes.** On a preview route U is the preview, and each of the 200 outcomes is scored by the
    same preview, so U equal to the total there is close to a tautology. The Tooth and The Ox fixtures have no Bull,
    and the Matador fixture's play never triggers The Club's debuff. The test shows that the high bound covers the
    rolling classes; for the static classes it shows only that the route choice is the preview. F6's equality of U
    with the executed control total on every static candidate is the real check.
15. **Deadline race.** A worker that finishes between the last poll and the kill can move its line into `ckpt/`
    while the ledger says `terminated`. `merge` copies passed records only, so the merged panel never counts it.
    `round31_check.py pilot OUT` reads `OUT/ckpt/` directly and would check that complete game like any other; the
    run is already closed by the deadline, so this changes no gate. Polling before the cutoff makes the window one
    kill call wide.
16. **Pre-existing test failure without models.** See "Tests run": `test_round30.py:625` fails in any checkout without
    the shop13c finals in `runs/`. Not fixed here: the brief pins Round 30's tests.

## Branch and head

- Branch: `t3/round31-ld-build` (pushed to origin; not merged anywhere).
- Code head: 0f16810eb. The commit that adds this report's final results comes after it and changes only this file.
- Tests: Round 31 files 87 passed, 1 opt-in skip; archive sweep passed; earlier-round files 265 passed, 9 skipped,
  1 pre-existing failure (models absent).
