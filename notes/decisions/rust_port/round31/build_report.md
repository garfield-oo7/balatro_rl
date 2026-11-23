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

## Fix round 1 (code review r1)

Written 24 Nov 2026 by the fix child (Opus 5.5, pstack poteto-mode, Bug fix playbook) from `round31/fix_brief_r1.md`.
It fixes every blocking and should-fix item of `advisor/round31_code_review_sol_r1.md` on branch `t3/round31-ld-fix1`,
started from `t3/round31-ld-build` at f53c8c9f2. The same rules held: no game, no Mac job, fixtures and world records
only, and the pinned files unedited. The pinned files are `lookahead_hand_rule.py`, `lhf_rule.py`, `rust_score.py`,
`public_view.py` and the other `V2_SOURCES`, `rust_baselines.py`, `obs_compat.py`, `blind_recorder.py`,
`crash_capture.py` and `native/`, and their diff from f53c8c9f2 is empty. Each item has its failing tests committed
before its fix. Where one commit fixes two items, the tests for both came first.

Python `~/.cache/jdvenvs/py-rust023` (official jackdaw 0.2.3), `nice -n 10 taskset -c 0-3`. The reviewer's
repros were rebuilt as tests: the missing `lhf_exec` and `lhf_decisions` 1 to 42, the Hook row with no reason,
`truncated by a step cap`, the late record at t=11 against 10.5 s, the second cell starting on battery, D=8 making 16
evaluations against 32, and the repeat with both traces absent.

| Review item | Red tests | Fix | Tests (file::name) |
|---|---|---|---|
| 1 comparator | 03ac18fe1 | ad152bb95 | `test_round31_check::test_played_reference_needs_every_lhf_field_and_stream`, `::test_fill_reference_normalises_only_zero_lhf_summaries`, `::test_malformed_prefix_fails` (7 faults) |
| 2 F3(c) coverage | a08e137ba, 38a1e07a2, bd4acaa64 | 674f360e8 | `test_round31_check::test_f3c_coverage_rejects_unbound_or_misclassified_rows` (12 faults), `::test_hook_row_needs_its_named_reason_and_the_control_action`, `::test_live_ld_failures_reject_an_excluded_board`, `::test_coverage_is_part_of_every_gate`, `::test_coverage_baseline_fixture_passes`; `test_round31::test_live_ld_rows_obey_the_checkers_binding_class_and_route_rules` (7 live cases), `::test_screen_validates_archive_row_fields_first` |
| 3 stops 8 and 9 | bd4acaa64 | 674f360e8 | `test_round31_check::test_stop_8_reads_the_terminal_record` (5), `::test_stop_9_is_kept_apart_from_stop_8`; `test_round31_dispatch::test_worker_assert_records_its_stop_in_the_ledger`; `test_round31::test_ld_information_leak_assert_fires_on_a_leaking_board` (3) |
| 4 deadline | 7b2b773f6 | 2c121cab3 | `test_round31_dispatch::test_a_late_record_cannot_complete_the_run`, `::test_a_record_committed_or_checked_after_expiry_is_late`, `::test_workers_are_terminated_at_expiry_while_a_record_is_being_checked`, `::test_the_wait_is_bounded_by_the_active_time_left`, `::test_the_ledger_carries_the_hash_of_the_checked_bytes`, `::test_accepted_ledger_is_authoritative_for_rechecks_and_merge` |
| 5 power | 7b2b773f6, 923e16779 | 2c121cab3, 2c11e85c2 | `test_round31_dispatch::test_power_is_sampled_at_each_cell_opening_before_dispatch`, `::test_f5_invocation_runs_under_power_supervision`; `test_round31::test_f5_worker_process_times_a_capture_under_supervision` |
| 6 F5 fallback, F8 receipt, launch gates | 923e16779, 5a0c124d7 | 2c11e85c2, 31d7435d1 | `test_round31::test_f5_fallback_checks_correctness_and_repeat_at_its_own_d`; `test_round31_dispatch::test_f8_receipt_computes_r_and_r_by_the_plan_and_binds_its_inputs`, `::test_f8_receipt_refuses_incomplete_or_unbound_inputs` (11), `::test_pilot_launch_requires_the_bound_f8_receipt`, `::test_linux_smoke_or_pilot_needs_a_frozen_launch_amendment`, `::test_pilot_checker_needs_the_complete_smoke_and_shadow_sets`; `test_round31_check::test_repeat_needs_both_traces_present_and_complete` |
| 7 F3(a-b) fixtures | none: test-only item | 495ee13d5 | `test_round31::test_f3_ab_money_effects_reach_the_actual_play_and_stay_under_u` (6), `::test_f3_ab_high_bound_covers_forced_roll_outcomes[bootstraps_business, bootstraps_parking]` |
| S readouts | b849b49e4 | 57c8ae538 | `test_round31_check::test_readouts_are_complete_and_refuse_incomplete_timing`, `::test_readouts_on_fixture_runs` |
| S host, list and threshold binding | 2679dd009 | 4eb217d12 | `test_round31_check::test_record_binds_the_launched_host_pin_arm_and_baseline_thresholds` |
| S per-game AO | c0994e8dd | 8c0ebcca0 | `test_round31_check::test_each_game_reconciles_its_ao_firings_with_its_exits` (6) |
| S hashes on read and merge | 7b2b773f6 | 2c121cab3 | `test_round31_dispatch::test_accepted_ledger_is_authoritative_for_rechecks_and_merge`, `::test_merge_builds_one_panel_that_ao_check_and_finalize_read` |
| S trace steps, contiguous trace, driver fixture | fa2ca1a0b | e0a1fe74e, 2a11ae1ca | `test_round31::test_driver_trace_carries_engine_steps_through_scripted_shop_actions`, `test_round31_check::test_production_gate_needs_a_complete_trace`, `test_shop07_ao::test_engine_play_seed_fires_once_per_exit_and_leaves_by_next_round` |
| S baseline fields in `ld_log` | a08e137ba | 674f360e8 | `test_round31::test_live_ld_rows_obey_the_checkers_binding_class_and_route_rules` |

### What changed, by item

1. **Comparator** (`round31_check.py`). Round 31 now has its own end-to-end rule instead of Round 29's.
   - A played LHF reference keeps its `lhf_*` row summaries and the `lhf_exec` stream. Both sides must carry them,
     and they must be equal.
   - A fill accepts the summaries only absent or at integer 0. The fill's replay must show no F activity anywhere:
     no LHF-marked `lh_log` row, no `lhf_exec` record and no nonzero summary.
   - Prefix mode first requires every step-cut stream (`lh_log`, `ao_log`, `rr_log`, `hand_events`, `hands`,
     `rr_track`, and `lhf_exec` on a played reference) to be present on both sides, with an integer step on every
     row. It also requires integer blind entry and end steps. Only then does it cut.
   - The cut needs exactly one replay row. The cut-row fields include the LHF markers present on either side.
   - A fill's F activity is counted through the cut, the cut row's markers included.
2. **F3(c)** (`round31_check.bound_failures`, `row_failures`).
   - **The join.** LD rows join one to one to the archived candidate rows through the cut, or through the whole
     zero-action replay. Each row's `CUT_FIELDS` and baseline play must equal the archive's.
   - **Rules the checker applies itself.** The class: hidden from the archive's plain markers, The Hook from the
     archived blind, an excluded board from `ld_rule.EXCLUDED_JOKERS`. The reasons: every guard `ld_rule` records.
     Static or not: `rust_score.CHANCE_JOKERS` and `CHANCE_CARDS` on the logged board and hand, shown equal to
     `ld_rule`'s own value on 7 live fixtures. The route: preview means U equals the archived `best_score`.
   - **Per-row checks.** U is a finite number. A no-bound row declines with its named reason and keeps the control
     action. The executed index must be the trace's action at that step. A row that kept the control action needs
     the replay's hand at step + 1 equal to the archived hand.
   - **The gates.** Coverage fails the per-game gate in shadow, smoke and pilot, and fails the pilot status.
     `live_ld_failures` also rejects an excluded board.
   - **`ld_rule.note`.** The row now carries `base_index`, `exec_index` and the control row's `BASE_FIELDS`. This
     also covers the should-fix on baseline fields.
   - **Lists.** `round31_lists.marker_failures` validates the LHF markers (`path`, `m_size`, `lhf`) before the screen.
     `--check` still regenerates all 17 lists byte for byte.
3. **Stops 8 and 9.**
   - `round31_check.termination_failures` reads `game_end` directly. A missing, doubled, truncated, dead-end or
     contradicting record is stop 8, and Round 28's gate 6 messages are no longer filtered.
   - The dispatcher files a worker error as stop 9 when its text is one of the listed leak and isolation asserts
     (`STOP9_ERRORS`), and as stop 8 otherwise; LD's offered-discard assert is stop 8. The ledger records `stop` on
     every failed record, and `check_run(failed=)` reports stop 9 from the ledger.
   - `ld_rule.leak_check` raises `LDLeak` (an `AssertionError`) unless what LD's scorer and ranker read passes four
     checks: the hand is the visible hand in slot order; the pile and known discards are stand-ins above the live id
     counter; the pile is in public-key order and its keys are the live pile's; and the ranker's pool is that pile.
     Its fixture builds a leaking board from the true pile (with its live ids, in its true order, or as the ranker's
     pool), and the assert fires.
4. **Deadline** (`Dispatcher`).
   - Each wait is bounded by the active time left, and the deadline is checked before every dispatch. Expiry while
     paused still closes the run.
   - Each record carries `t_commit` (the worker's monotonic time at publish) and `t_checked`. A commit or pass
     after the deadline is `late`, never `pass`.
   - The check runs under `call_with_timeout(left)`. At expiry the in-flight workers are terminated while the check
     still runs.
   - The ledger's `sha256` is taken from the bytes the checker parsed. `accepted(OUT)` reads only accepted records,
     each verified against that hash, and the standalone check, `merge` and the pilot's reference sets read runs only
     through it.
5. **Power.**
   - Each cell opening takes one gating sample (`power()` returns the verdict and the `pmset` line it read) and
     applies it before dispatch. Pause and resume are stamped when the signal is sent.
   - F5 times each invocation in a supervised worker process (`supervised`, `f5_worker_main`). The power gate
     pauses that worker, and only the overlap with its own monotonic window is subtracted.
6. **F5 and F8.**
   - **F5.** `f5_result_failures` requires equality with the shadow row only at the capture's own D, which captures
     now record. At the D = 8 fallback, each state runs twice and must repeat exactly. It must also give the
     shadow's U, level and candidate targets, D evaluations per ranked candidate, and a choice among the targets.
   - **The F8 receipt.** `round31_dispatch.py f8 --smoke-out --shadow-out --out` writes the receipt. It reads both
     runs through their accepted ledgers and re-checks the 36-game smoke set with the pilot stops other than the
     repeat. It requires complete, pause-corrected timing, takes the archived seconds from `round30_check.archive_c`
     and re-sums S over the 1,245 trigger games. It computes r and R = 1.42 r 155,686 / 43,200 + 0.25, and passes
     only at R ≤ 7.0. It binds the head, the LD config, the platform, W, both manifests' and ledgers' sha256 and the
     8.0 h cap.
   - **The pilot launch.** The launcher requires `--f8-receipt` with its logged `--f8-receipt-sha256`
     (`pilot_gate_failures`). `launch_shape_failures` enforces the Mac at W = 12 and the pilot's 8.0 h. A Linux
     smoke or pilot needs a committed `FROZEN` launch amendment with a `launch: <mode> linux workers=W hours=H` line.
     The pilot's gate refuses to start without every smoke and shadow record.
   - **The repeat.** `repeat_failures` requires both traces present and complete first.
7. **F3(a-b).** Six fixtures play the Pair on the engine (`env.step`) and read the scored total from the round's
   chips. The total is at most U, and the money moves the intended component against the same play with the effect
   off. The Tooth with Bull: $12 to $10, 104 to 96. The Tooth with Bootstraps: $10 to $8, 168 to 112. The Ox, with the
   Pair set as the most played hand, with Bull: $10 to $0, 96 to 56. The Ox with Bootstraps: 168 to 56. Matador at The
   Flint with Bull: +$8, 43 to 59. Matador at The Flint with Bootstraps: 115 to 161. On these static boards U is the
   actual total. Bootstraps with Business Card and with Reserved Parking joined the forced-roll classes. Two probes
   did not trigger and are not used: cards added after the blind is set are not debuffed, so The Club never
   triggered Matador, and The Tooth does not trigger Matador's payout on this engine.

Should-fix:
- **Readouts.** By cell and copy they now give distinct deals, LD discards per game, truncations, failed and missing
  records, active seconds, seconds per game and per trigger, and the cost ratio against the `archive_c` seconds of the
  same games. Times come only from the ledger's validated, pause-corrected active seconds. Per-trigger seconds come
  only from games that no pause overlapped. Every decision input is None on incomplete timing, `elapsed_factor`
  included.
- **Binding.** `record_binding_failures` binds each record to its list's arm, the baseline thresholds and the launched
  platform's pinned wheel.
- **AO.** `ao_failures` checks each game: one firing per in-scope shop exit at Antes 3-8, in order, with increasing
  visits and row counts equal to the stream's. All 3,000 archive records satisfy this. The aggregate
  changed-reorder gate on the merged panel is unchanged.
- **Trace steps.** `rust_scripted_shop.scripted_trace` gives scripted trace entries their engine steps. The per-game
  gate requires one entry per engine step, 0..n-1. `test_shop07_ao`'s trace assertion moves from `[None, None, 2]` to
  `[0, 1, 2]`. The driver fixture plays the RRAO arm: AO's swaps land at steps 0 and 1, the agent's NextRound at
  step 2, and a cut after it compares equal.

### Advisor round before hand-off

The advisor tool (Fable) read the work before hand-off and found one real defect and four gaps in the tests.

| Finding | Commit | Tests (file::name) |
|---|---|---|
| `run_job` writes no `arm` key, so the new arm binding would fail every real record. Records now take their arm from the file name (`shop13c_sK+ov2_<arm>_<deal>.jsonl`, `load_record`). `accepted()` and `merge` find files by name under OUT, so a run moved between machines still reads. | f29d43a30 | `test_round31_check::test_a_run_job_shaped_line_passes_the_full_gate_and_binds_its_arm_by_name` |
| Stop 9 was tested only on the error text, not through a worker. | 8b600992d | `test_round31_dispatch::test_stop_9_text_survives_the_real_worker` |
| `leak_check` was not tested on honest boards with special cards in the deck and hand. | 8b600992d | `test_round31::test_leak_check_passes_honest_boards_with_special_cards` (2) |
| The launcher's pilot branch was tested only through `pilot_gate_failures`. | 8b600992d | `test_round31_dispatch::test_pilot_launch_branch_refuses_without_its_inputs` |
| The live binding cases did not cover LHF's plain and hidden paths; `call_with_timeout` and a worker exit under `supervised` had no direct test. | ac617afa0 | `test_round31::test_live_ld_rows_on_lhf_paths_obey_the_checkers_rules` (2), `test_round31_dispatch::test_call_with_timeout_returns_or_times_out`, `::test_supervised_reports_a_worker_exit` |

A comment pass (pstack no-comments) then removed three comments that restated the code, corrected the
`game_checker` docstring (coverage fails the gate in every mode) and `power_probe`'s return type (7642ccdc5).
The final advisor check found that `readouts` computed the elapsed factor inline, so `elapsed_factor`, which the
incomplete-timing test exercised, ran only in tests. `readouts` now calls `elapsed_factor(manifest, timing)`, which
reads the ledger timing through `timing_check`. The test-only `ld_rule_hook` was removed; the class rule reads
`ld_rule.HOOK` directly (719d05bed).

**Evidence that a shop's trace entries carry engine steps.** Besides the scripted shop, the RR and B1 rule paths
write their traces. Each appends one entry per engine step with an integer action
(`replacement_rule.py:584-586`, `1539-1541`, `1822-1835`), so `trace_failures` holds for them by construction.

**Red evidence.** The red commits were run at their own trees. The dispatcher and LD tests failed as expected. At
bd4acaa64 (scripts and tests checked out in this worktree, then restored) the item 3 checker tests failed: each of
the five `test_stop_8_reads_the_terminal_record` cases (`truncated`, `dead_end`, `no_game_end`, `two_game_ends`,
`won_mismatch`) with `assert 8 in {}`, and `test_stop_9_is_kept_apart_from_stop_8` with `module 'round31_dispatch'
has no attribute 'stop_of_error'`: 6 failed.

**Entry points on a scratchpad fixture.** `round31_check.py smoke` on a 3-record fixture run reported STOP with named
stops (33 missing records as stop 8, and a stop 2 identity failure from the fixture's fill records carrying `lhf`) and
readouts of 110 s per game and a cost ratio of 1.029. `round31_dispatch.py f8` on the same fixture wrote an INVALID
receipt that named each failing input, with S re-summed to 155,685.79 s.

### Open points (fix round 1)

17. **A whole LD-arm fixture game takes about 10 minutes.** The driver fixture therefore plays RRAO. As a one-off
    probe, the LD arm on the same fixture (`LHF2RR78LDAOa4`, PrefModel) took 582 s for 42 engine steps. Its trace was
    contiguous with 42 entries, and AO's scripted swaps had real steps.
18. **LD on an LH v2-path decision with face-down cards.** `ld_rule.dig` declines only LHF's `hidden` path. On an LH
    v2 decision with a face-down hand card, `lhf_rule.canonical_snapshot` would raise "the plain path with a hidden
    hand card", which the dispatcher files as stop 8. No archived candidate row has this shape: all 1,242 candidate
    rows without `path` have `n_face_down` 0. The checker's class rule would flag such a row as hidden. Not changed:
    the frozen rule is outside this brief.
19. **The check timeout counts wall time.** A power pause during a record's check can only end the run early, never
    late.
20. **Stop 9 is classified by error text.** The worker reports `type: message`, and the table `STOP9_ERRORS` names the
    leak and isolation asserts. A new isolation assert needs a line in that table.
21. **F8 and the standalone check load the archive seconds through `round30_check.archive_c`.** It verifies every
    checkpoint file's sha256 and takes about 85 s.

22. **`D_SHADOW` stands in for a capture's D.** Shadow captures written before captures recorded their D read as
    D = 16 (`doc.setdefault("draws", D_SHADOW)`). Captures written now carry `draws`. Re-capturing the shadow set,
    or writing `draws` into the old captures, would remove the default.
23. **`rows[grp]["games"] += 0` in `readouts`** makes sure a group with no passed game still has a row. It reads as
    a no-op; a defaultdict entry made explicitly would say so.

### Test results (fix round 1)

Run at 719d05bed, the last code commit, with `nice -n 10 taskset -c 0-3`. The report commits after it change no
code. No test in the item tables above was skipped.

| Set | Result |
|---|---|
| `test_round31_check.py` with the archive sweep (`ROUND31_SWEEP=1`) | 60 passed, 177 s |
| `test_round31.py`, `test_round31_dispatch.py`, `test_ao_rule.py`, `test_shop07_ao.py` | 234 passed, 15 skipped, all in `test_shop07_ao`: 4 need the `shop04c_s1` model, absent here; 11 are jokers no crafted hand triggers (skipped by design) |
| `test_round29.py -k "ao or arm or hooks or identity or lhf"` | 4 passed, 1 skipped (`test_whole_lhf_games_against_the_recorded_control`: model absent) |
| `test_round30.py -k "d1 or pin"` | 2 passed, 1 skipped (`test_d1_route_is_outside_the_network_table_mask_and_schema`: shop13c finals absent) |
| Shop test files that read traces (run at ac617afa0; later commits touch none of the code they run) | 128 passed, 43 skipped, 1 failed: `test_shop22::test_run_job_refuses_builder_off` needs the shop13c training manifest, absent here (the cause of open point 16), and fails before this round too |
| `round31_lists.py --check` (at 7642ccdc5) | all 17 lists match |
| Diff from f53c8c9f2 of the pinned files (all 12 `V2_SOURCES`, the files the brief names, `native/`, Round 29's `REPO_PINS`) | empty |

Minimum tests (`notes/minimum_tests.md`): item 1 (unit tests of the changed files) ran on Linux at 719d05bed, not on
the Mac, as the brief allows; item 5 (`test_ao_rule.py`) passed in the same run.

Branch `t3/round31-ld-fix1`; code head 719d05bed, and the commits after it change only this report.

## Fix round 2

Brief: `round31/fix_brief_r2.md` (on `round31`). Review fixed: `advisor/round31_code_review_sol_r2.md`. Branch
`t3/round31-ld-fix2` from `t3/round31-ld-fix1` (68308bc7e). Each item has a red commit with its failing tests, then the
fix commit. The pinned files are unedited (see the test results below).

### Coordinator decisions taken

- **Item 5, Linux.** A Linux smoke or pilot refuses to launch with `LINUX_REFUSED`, which names plan section 4, Machine
  (Sol r2 item 1). All three gates refuse: `launch_shape_failures`, `f8_receipt` (a smoke whose manifest is not the Mac)
  and `pilot_gate_failures`. The launch-amendment path is deleted: `amendment_failures`, `git_committed`,
  `--linux-amendment`, and the `linux_amendment_sha256` fields of the manifest and the receipt. The shadow (F6) and F5
  still run on Linux.
- **Item 6, the D = 8 or exclusion route.** F8 checks the shadow at this head's pins and LD config: `check_run` shadow
  mode (identity, including the LD module hash, D and the exclusion list) and each shadow record's `ld` block against
  this head's config in shadow mode. It does not compare commit heads. A failure says: "an F5 change of D or any F3
  exclusion needs a fresh F6 shadow run at the amended head and LD config before F8" (`FRESH_SHADOW`). **So an F5 change
  of D, or any F3 exclusion, needs a fresh F6 shadow run at the amended head and LD config before F8.** Its cost is a
  second shadow run: about 467 games, on the Mac if idle and on AC, else Linux (plan F6). F5's retime now checks the
  choice against the frozen score and tie rule (`round31_check.rule_choice`), at either D.

### Items, commits and tests

| Item | Red / fix commit | Tests (file::name) |
|---|---|---|
| 1. Every acted LD row bound to what the game executed. `acted` is every row with `acted == 1` or an executed index other than its baseline index, whatever `row` says. `live_ld_failures` checks every acted row, after the cut as at it, from the row's own fields. Stop 5: an "ld" row with no reason, one hand and a discard left, not hidden, no Hook, no Mr. Bones, no excluded board, U finite below need, and the route its board and hand give (static: preview, U = `best_score`). Stop 8: a unique integer step, an offered discard that is the rule's choice (`rule_choice`), `chosen` and `would_*`, and the execution record at its step. The record is the trace's index, plus the executed type and targets that `LDHand.before_live` stamps on the row (`live_type`, `live_targets`) from the play loop's final table entry, after every replacement. Archive totals stay scoped through the cut. | b04cf2a72 / ec49cee37 | `test_round31_check::test_a_second_dig_after_the_cut_passes`, `::test_every_acted_ld_row_is_bound_to_what_the_game_executed` (11), `::test_the_cut_action_needs_the_chosen_target_executed`, `::test_rule_choice_is_the_frozen_score_and_tie_rule`; `test_round31::test_the_play_loops_executed_action_is_stamped_on_the_ld_row` |
| 2. Every LH row at the cut counted, step-asides included, on both sides (exactly one, the matching decision). | dc7d37898 / 867c25ea2 | `test_round31_check::test_every_lh_row_at_the_cut_counts_asides_included` |
| 3. The deadline is enforced apart from probes, reads and checks. Each record's read and check, and each power probe, runs in a daemon helper call (`Call`). The dispatcher waits on it in slices of the active time left and samples and applies power between slices (`_wait`, `_sample`). A probe that errs or has not answered within `POWER_TIMEOUT` (20 s) reads as no AC, which pauses the workers and blocks dispatch. `pmset` runs under `PMSET_TIMEOUT` (10 s) and reads as "" (not AC) on a stall, for the launch, the dispatcher and F5. The commit and check cutoffs count active time. `call_with_timeout` is removed. | 6e0a59566 / 6603f275f | `test_round31_dispatch::test_a_slow_power_probe_cannot_outrun_the_deadline`, `::test_a_stalled_probe_fails_closed_for_dispatch`, `::test_a_pause_during_a_check_is_applied_and_the_check_cutoff_counts_active_time`, `::test_pmset_has_a_timeout_and_a_stalled_pmset_is_no_ac`, `::test_call_returns_waits_or_reraises` |
| 4. The timing that prices F8 is validated: `ledger_timing_failures`. Pause intervals must be complete, finite, ordered and non-overlapping. Each accepted record's active seconds must equal its window less its overlap with them. The accepted ledger's timing must equal the manifest's pass records. A manifest without `pauses` is incomplete. The same check runs in `f8_receipt` and in the standalone `timing_check`, so the readouts and the elapsed factor use it too. The pilot preflight checks both actual ledger sha256s, a finite R at most 7.0 h and the bound `pilot_hours` 8.0. `f8` checks smoke and shadow records against their own manifests' platforms. | 0ca7b08f0 / 59877f5b7 | `test_round31_dispatch::test_f8_receipt_validates_the_timing_that_prices_it` (6), `::test_pilot_preflight_checks_the_ledgers_the_estimate_and_the_cap`, `::test_f8_checks_each_record_against_its_own_runs_platform`; `test_round31_check::test_standalone_timing_check_validates_pauses_and_reconciles_the_ledger` |
| 5. Linux smoke and pilot refuse (coordinator decision above). | 9bc2c9d1f / e9ee177f4 | `test_round31_dispatch::test_linux_smoke_and_pilot_refuse_to_launch` |
| 6. F8's refusal names the fresh-shadow rule and checks each shadow record's LD config. F5's choice must follow the frozen rule. | 9d460e0aa / aa60ebf43 | `test_round31_dispatch::test_f8_refusal_names_the_fresh_shadow_rule`, `::test_f5_choice_follows_the_frozen_score_and_tie_rule` |
| Should-fix: the standalone report keeps each ledger failure under its own stop (`ledger_stops`; coverage lines stay coverage; a worker error keeps the ledger's stop) and counts truncations in rejected records. `ScoreGuardError` is stop 9. The trace gate needs an integer `engine_steps`. A standalone pilot verdict needs `--smoke` and `--shadow` with every listed game accepted. | 754a37661 / 468033dc7 | `test_round31_check::test_standalone_report_keeps_each_ledger_stop_and_counts_rejected_truncations`, `::test_score_guard_error_is_stop_9`, `::test_trace_gate_needs_the_engine_step_count`, `::test_standalone_pilot_verdict_needs_complete_smoke_and_shadow_inputs` |
| Should-fix: game workers run `machine.cap_torch_threads(1)` (`WORKER_THREADS`, the panel's `--worker-threads` default). The manifest records it and F8 requires it of the smoke. F5 records its launch power sample, and its JSON `pass` is False on any mismatch. | 9d460e0aa / aa60ebf43 | `test_round31_dispatch::test_persistent_workers_cap_torch_threads_as_the_panel_does`, `::test_f5_records_its_launch_power_and_its_pass_flag_counts_mismatches` |
| Should-fix: the stop-classification test waits for the worker's readiness marker, then for each result in turn (one request outstanding, 300 s limit, a named failure), instead of a fixed 10 s window. | ecfad2933 | `test_round31_dispatch::test_stop_9_text_survives_the_real_worker` |

### Red evidence

Each red commit's new tests ran at the code before its fix. Where a test's only failure would have been a changed
signature, the behaviour was also run at the base.
- Item 1: 10 failed (the 8 stop cases the base missed, the changed cut target, `rule_choice`). Three cases already
  failed at the base, so they passed there: offered, U at need, hidden path. `test_the_play_loops_executed_action_is_
  stamped_on_the_ld_row` failed with `KeyError: 'live_type'`.
- Item 2: `AssertionError: ([], [])`, the reviewer's small repro.
- Item 3: run at the base with the `call` keyword dropped. All three behaviours failed: the slow probe ran past t = 5;
  the stalled probe logged no pause; the record checked during a pause was `late` and should pass.
- Item 4: 10 failed, every new case except `open_pause`, which the base already refused.
- Item 5: the receipt and pilot gate accepted Linux (the reviewer's repro). The new signature also failed with
  `TypeError`.
- Item 6 and the F5 and thread should-fixes: 4 failed.
- Checker should-fixes: 4 failed.

**The reviewer's probes rerun at the final code.** `/tmp/round31_cr_sol2/repro.py` was ported to the new
signatures; both `repro.py` and `small_repro.py` were rerun at the final code:
- the slow `pmset` is terminated at t = 5.0, not 21;
- the impossible pause-corrected receipt is INVALID;
- the preflight with R = 9 and unrelated ledger hashes is refused, and so is the Linux pilot at 99 h;
- the aside at the cut is stop 3;
- `exec_index` 9999 after the cut is stop 8, and so is the changed cut target;
- the D = 16 shadow under a D = 8 head fails identity, as the item 6 decision intends.

### Open points (fix round 2)

24. **`ld_rule.py` changed** (it is not pinned): `LDHand.before_live` stamps `live_type` and `live_targets`. Its
    module sha256, and so the `ld` identity block, differ from fix round 1. No run exists yet, so nothing has to be
    redone, but a shadow run must be made at this head or later.
25. **The live checks reject a declined row that changed the control's index.** `acted` now includes every row with
    `exec_index != base_index`, whatever `row` says. Such a row becomes the cut and fails stop 5. The archive sweep
    passes with this rule.
26. **The F8 shadow check is by identity pins, not by commit.** A code change that touches neither the LD module nor
    any gameplay pin does not force a new shadow run. The item 6 decision says only an F5 change of D or an F3
    exclusion does.
27. **A stalled probe abandons its thread.** The helper is a daemon thread and is never joined, so a stuck checker
    cannot keep the launcher alive past its end. An abandoned check can still hold its record's bytes in memory until
    it returns.
28. **F5 records the launch power sample but does not refuse on battery.** `supervised` waits for AC before each
    invocation, as before. The sample is in the output for F7's record.

### Advisor round and comment pass (fix round 2)

The advisor tool (Fable) read the work before hand-off. It found one real defect and one test gap; I checked both
against the code before acting.

| Finding | Red / fix commit | Tests (file::name) |
|---|---|---|
| The pilot gate wrote the smoke repeat and F6 overlap failures without a `stop N:` prefix. The ledger filed them under the record's lowest named stop (2 by default), and the standalone report could not show stop 7. The earlier should-fix test fed a hand-written "stop 7:" line. Now `reference_failures` writes them as "stop 7:" and "stop 2:". | 4fc605c78 / 5b1522dff | `test_round31_dispatch::test_reference_failures_reach_the_ledger_under_their_own_stops` |
| No real LD row had been through the new acted-row checks, only `ld_row` fixtures. LD's own acted rows (static, chance joker, LHF plain, Cerulean Bell), stamped by `before_live` and given the loop's trace entry, pass `live_ld_failures` with no stop. All four fixtures acted; none skipped. | (passed at once) | `test_round31::test_real_acted_ld_rows_pass_the_checkers_action_checks` (4) |
| The `live_*` stamp was read only on acted rows, so the shadow could not prove it. `row_failures` now requires `live_* == exec_*` on every LD row in the archive span. | 4fc605c78 / 5b1522dff | `test_round31_check::test_f3c_coverage_rejects_unbound_or_misclassified_rows[live_record_differs]` |
| No test ran the scheduler with the production `Call`. One now does: a pass, a checker failure and a checker exception, with no deadline. The thread-cap test now restores `rss.play_seed`. | 4fc605c78 | `test_round31_dispatch::test_the_dispatcher_runs_with_the_real_helper_call` |

The pstack no-comments pass (one Comment Sicko sub-agent) then ran on this round's diff (60a3ad63b, comments only).
It removed 18 comments that restated code or docstrings and corrected four docstrings: one said a record takes stop
7, where the code gives the lowest named stop. The dispatcher's stop-9 sentence now names `ScoreGuardError`. Its
two remaining flags are open points 29 and 30.

29. **`WORKER_THREADS = 1` copies `rust_shop_panel`'s `--worker-threads` default by hand.** A shared constant would
    tie them in code. This was not done, to keep the round to the review's items.
30. **`worker_main` times games by replacing `rss.play_seed`.** Tests that call it in-process must restore it, as
    the thread-cap test now does. A timing hook would remove the patch. Not changed in this round.

### Test results (fix round 2)

Run at 60a3ad63b, the final code commit, with `nice -n 10 taskset -c 0-3` and the brief's Python. The report commit
after it changes no code.

| Set | Result |
|---|---|
| `test_round31.py`, `test_round31_check.py`, `test_round31_dispatch.py`, `test_ao_rule.py`, `test_shop07_ao.py`, run 1 | 337 passed, 16 skipped, 131 s |
| The same set, run 2 straight after run 1 | 337 passed, 16 skipped, 134 s |
| `test_round31_check.py` archive sweep (`ROUND31_SWEEP=1`) | 1 passed, 156 s |
| `test_round29.py -k "ao or arm or hooks or identity or lhf"` | 4 passed, 1 skipped (model absent) |
| `test_round30.py -k "d1 or pin"` | 2 passed, 1 skipped (shop13c finals absent) |
| Diff from 8dacc273d of the 12 `V2_SOURCES`, LH, LHF, `rust_baselines.py`, `obs_compat.py`, `blind_recorder.py`, `crash_capture.py`, `native/` and Round 29's `REPO_PINS` | empty |

The 16 skips in the set are the sweep (run on its own, above) and the same 15 `test_shop07_ao` skips as in fix round
1: 4 need the `shop04c_s1` model, absent here, and 11 are jokers no crafted hand triggers. The real-worker stop-code
test (`test_stop_9_text_survives_the_real_worker`) passed in both runs. An earlier pair of runs at b2b67fd50, before
the advisor round, gave 330 passed and 16 skipped twice, and the sweep passed. No game was played and no Mac job ran.

Branch `t3/round31-ld-fix2`; code head 60a3ad63b.

## Fix round 3 (coordinator, 24 Nov 2026)

Code review r3 (`advisor/round31_code_review_sol_r3.md`, CODE: NEEDS FIXES, three blocking items) fixed by the Round 31
thread itself (T3 rule: small review findings are fixed by the coordinator), red tests first on branch
`t3/round31-ld-fix3` from `t3/round31-ld-fix2` ce900b316.

| Review item | Fix | Test |
|---|---|---|
| 1 on-time check during a pending power probe | `Call` stamps `t_done` on the dispatcher's clock when its function returns; `_finish` harvests a check that finished while `_wait` was inside a probe (`h.wait(0)`) and judges the cutoff by `t_done` | `test_a_check_that_passed_before_the_deadline_stays_on_time_while_a_power_probe_is_pending` (real helper threads; red on ce900b316: `late`) |
| 2 idle worker exit | a poll result for a worker with no game in flight goes to `_worker_exit`: dispatch closes as `worker_exit`, the exit is logged; unplayed pairs stay stop 8 in the standalone report | `test_an_idle_worker_exit_closes_dispatch_and_is_logged_without_crashing` (red: `KeyError: 1`) |
| 3 amended-config shadow from another head | `f8_receipt` requires the shadow manifest's head to equal the head when D is not the frozen 16 or exclusions are set (`FROZEN_DRAWS`) | `test_f8_refuses_an_amended_config_shadow_run_from_another_head`; `test_f8_refusal_names_the_fresh_shadow_rule` now pins the amended head |
| should-fix: post-cut trigger | `trigger_field_failures`: every acted row needs an exact-zero `best_value`, a baseline PlayHand and the plain-path markers (stop 5) | `test_an_acted_row_needs_the_baseline_trigger_fields` |
| should-fix: first-largest target | `rule_choice` requires the first offered discard with the most cards (as `ld_rule.candidates` picks it) | `test_rule_choice_first_largest_must_be_the_first_largest_offered_discard`; the old case now gives `offered_disc` |
| should-fix: paused workers at shutdown | `ProcessRunner.close` sends SIGCONT before closing stdin | (signal path; covered by the stand-in worker tests) |

Tests at the final code (Linux, 4 cores, `nice -n 10`): Round 31 check, dispatch and rule suites with the archive sweep
(`ROUND31_SWEEP=1`) plus `test_ao_rule.py` and `test_shop07_ao.py`: 343 passed, 15 skipped (the shop07 skips as
before). Pins: Round 30 D1 and the Round 29 arm identity and inert-hook tests, 3 passed. `git diff 8dacc273d` on
`lookahead_hand_rule.py`, `lhf_rule.py`, `rust_score.py`, `public_view.py`, `native/`: empty. `ld_rule.py` unchanged in
this round, so the LD module hash stays 1c1faeda...

## Fix round 4 (coordinator, 24 Nov 2026)

Code review r4 (`advisor/round31_code_review_sol_r4.md`, CODE: NEEDS FIXES, two blocking items) fixed by the Round 31
thread, red tests first (commit "fix r4 red").

| Review item | Fix | Test |
|---|---|---|
| 1 F5 rejected a valid first-largest fallback (a regression from fix round 3: `rule_choice` now needs `offered_disc`, which F5's five result fields lack) | `f5_result_failures` passes the captured row's `offered_disc` into `rule_choice`; the five-field equality check is unchanged | `test_f5_accepts_a_valid_first_largest_fallback_at_both_draw_counts` |
| 2 idle worker exit: no ledger at startup; `BrokenPipeError` at submission after an exit during a cell-opening probe | `launch` creates an empty `ledger.jsonl` at once; a submission that meets a closed pipe (`OSError`) puts the job back, goes to `_worker_exit` (dispatch closes as `worker_exit`, cause logged) and the unplayed game stays missing (stop 8); `ProcessRunner.close` closes every worker's stdin and ignores a broken pipe | `test_a_worker_that_exits_during_the_next_cells_power_probe_closes_dispatch` (real subprocess, code 41; red: `BrokenPipeError`), `test_a_worker_that_exits_at_startup_closes_dispatch` (real subprocess) |
| should-fix: malformed offer | `rule_choice` parses `offered_disc` under a guard and gives None | `test_rule_choice_gives_none_on_a_malformed_offer` |

Tests at the final code: the Round 31 check, dispatch and rule suites with the archive sweep, `test_ao_rule.py` and
`test_shop07_ao.py`, with `-W error::pytest.PytestUnraisableExceptionWarning`: 347 passed, 15 skipped. `ld_rule.py`
unchanged (1c1faeda); pinned files unchanged.

## Mac minimum tests (24 Nov 2026)

The minimum list ran on the Mac job copy at c268e501 after the shop13c training `manifest.json` files were copied
next to the finals (they were missing from the job copy; source `archive/jru/shop19_work/aov/runs/...`, sha256
checked). Four failures were left, and three after the golden-test fix below:
- Two Round 30 fixtures that expect the Linux wheel. They failed the same way before Round 31.
- `test_round29.py::test_checker_reference_worlds_and_lists` (pin-archive). It reads
  `archive/round27/from_mac/B??_*/results.json`, the Linux layout. On the Mac those files are the machine's own results
  under `archive/round27/out/`. The test fails the same way at the pre-build base `8dacc273d` on the Mac, so Round 31
  did not cause it. No change.
- `test_round30.py::test_d1_control_golden_states_equal_the_frozen_reference`. It skips on Linux (no finals in
  `runs/`) and runs on the Mac. Round 31 changed the scripted trace entries from `(None, action, hash)` to
  `(engine step, action, hash)` (`rust_scripted_shop.scripted_trace`), so the trace no longer equals the Round 30
  reference. With `scripted_trace` patched back to the old label rule, the Mac replay printed
  `EQUAL_WITH_OLD_LABELS True`: states, decisions and hashes are unchanged. The test now applies that patch, with the
  reason in its docstring. Test-only change; no script, list or pin changed.
